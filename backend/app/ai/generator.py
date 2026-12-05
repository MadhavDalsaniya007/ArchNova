import copy
import math
import random
from typing import Any

from app.ai.compliance import buildable_box, evaluate_compliance
from app.ai.cost import estimate_cost
from app.ai.ml_models import (
    extract_layout_features,
    pick_diverse_top,
    predict_cost_rate_sqft,
    score_candidate_ml,
)
from app.ai.vastu import VASTU_IDEAL_ZONES, evaluate_vastu, point_to_zone

FT_PER_M = 3.28084

TARGET_AREAS = {
    "living": 200.0,
    "dining": 115.0,
    "kitchen": 100.0,
    "master_bedroom": 165.0,
    "bedroom": 135.0,
    "bathroom": 40.0,
    "pooja": 28.0,
    "study": 85.0,
    "balcony": 50.0,
    "utility": 35.0,
}

MAX_AREAS = {
    "living": 340.0,
    "dining": 180.0,
    "kitchen": 155.0,
    "master_bedroom": 250.0,
    "bedroom": 210.0,
    "bathroom": 64.0,
    "pooja": 48.0,
    "study": 140.0,
    "balcony": 95.0,
    "utility": 55.0,
}

MIN_DIMS = {
    "living": 10.0,
    "dining": 8.0,
    "kitchen": 7.0,
    "master_bedroom": 9.5,
    "bedroom": 9.0,
    "bathroom": 4.0,
    "pooja": 3.5,
    "study": 7.0,
    "balcony": 4.0,
    "utility": 4.0,
}


def _q(val: float) -> float:
    return round(round(val * 4.0) / 4.0, 2)


def _to_plot(
    u: float,
    v: float,
    rw: float,
    rd: float,
    env_box: tuple[float, float, float, float],
    facing: str,
    mirror_u: bool = False,
) -> tuple[float, float, float, float]:
    bx0, by0, env_w, env_h = env_box
    u_w = env_w if facing in ("N", "S") else env_h
    if mirror_u:
        u = u_w - (u + rw)
    if facing == "S":
        return round(bx0 + u, 2), round(by0 + v, 2), round(rw, 2), round(rd, 2)
    if facing == "N":
        return round(bx0 + u, 2), round(by0 + env_h - (v + rd), 2), round(rw, 2), round(rd, 2)
    if facing == "E":
        return round(bx0 + v, 2), round(by0 + u, 2), round(rd, 2), round(rw, 2)
    return round(bx0 + env_w - (v + rd), 2), round(by0 + u, 2), round(rd, 2), round(rw, 2)


def _default_setbacks(pw: float, pd: float) -> dict[str, float]:
    return {
        "f": round(max(4.0, min(10.0, pd * 0.1)), 1),
        "r": round(max(3.0, min(8.0, pd * 0.08)), 1),
        "l": round(max(2.5, min(6.0, pw * 0.08)), 1),
        "rt": round(max(2.5, min(6.0, pw * 0.08)), 1),
    }


def _build_room_specs(req: dict[str, Any]) -> list[list[dict[str, Any]]]:
    floors_n = int(req.get("floors", 1))
    beds = int(req.get("bedrooms", 2))
    baths = int(req.get("bathrooms", 2))
    kitchen_type = req.get("kitchen_type", "closed")
    living_dining = req.get("living_dining", "combined")
    pooja = bool(req.get("pooja", True))
    study = bool(req.get("study", False))
    balcony = bool(req.get("balcony", True))

    floor_specs: list[list[dict[str, Any]]] = [[] for _ in range(floors_n)]

    # Ground floor core
    floor_specs[0].append({"type": "living", "name": "Living Hall" if living_dining == "combined" else "Living Room"})
    if living_dining == "separate":
        floor_specs[0].append({"type": "dining", "name": "Dining"})
    k_name = "Open Kitchen" if kitchen_type == "open" else ("Island Kitchen" if kitchen_type == "island" else "Kitchen")
    floor_specs[0].append({"type": "kitchen", "name": k_name})
    if pooja:
        floor_specs[0].append({"type": "pooja", "name": "Pooja Room"})

    # Distribute bedrooms across floors (at least 1 on ground if floors>1 or all if 1)
    if floors_n == 1:
        gf_beds = beds
        upper_beds = 0
    else:
        gf_beds = max(1, math.ceil(beds / floors_n))
        upper_beds = beds - gf_beds

    bed_idx = 1
    for i in range(gf_beds):
        if i == 0:
            floor_specs[0].append({"type": "master_bedroom", "name": "Master Bedroom"})
        else:
            bed_idx += 1
            floor_specs[0].append({"type": "bedroom", "name": f"Bedroom {bed_idx}"})

    # Distribute bathrooms
    gf_baths = max(1, math.ceil(baths / floors_n)) if floors_n > 1 else baths
    rem_baths = baths - gf_baths
    for i in range(gf_baths):
        floor_specs[0].append({"type": "bathroom", "name": f"Bath {i + 1}"})

    if study and floors_n == 1:
        floor_specs[0].append({"type": "study", "name": "Study"})

    # Upper floors
    for fl in range(1, floors_n):
        floor_specs[fl].append({"type": "living", "name": f"Family Lounge F{fl}"})
        per_fl_beds = math.ceil(upper_beds / max(1, floors_n - fl))
        for _ in range(per_fl_beds):
            bed_idx += 1
            floor_specs[fl].append({"type": "bedroom", "name": f"Bedroom {bed_idx}"})
        upper_beds -= per_fl_beds

        per_fl_baths = max(1 if per_fl_beds > 0 else 0, math.ceil(rem_baths / max(1, floors_n - fl)))
        for b in range(per_fl_baths):
            floor_specs[fl].append({"type": "bathroom", "name": f"Bath F{fl}.{b + 1}"})
        rem_baths = max(0, rem_baths - per_fl_baths)

        if study and fl == 1:
            floor_specs[fl].append({"type": "study", "name": "Study"})
        if balcony:
            floor_specs[fl].append({"type": "balcony", "name": "Balcony"})

    return floor_specs


def _bsp_paired(
    box: tuple[float, float, float, float],
    specs: list[dict[str, Any]],
    rng: random.Random,
) -> list[tuple[dict[str, Any], tuple[float, float, float, float]]]:
    x, y, w, h = box
    n = len(specs)
    if n == 0:
        return []
    if n == 1:
        return [(specs[0], (round(x, 2), round(y, 2), round(w, 2), round(h, 2)))]

    weights = [TARGET_AREAS.get(s["type"], 100.0) * rng.uniform(0.9, 1.1) for s in specs]
    total = sum(weights)
    target = total * 0.5
    acc = 0.0
    best_idx = 1
    best_err = 1e18
    for i in range(1, n):
        acc += weights[i - 1]
        err = abs(acc - target)
        if err < best_err:
            best_err = err
            best_idx = i

    left_specs = specs[:best_idx]
    right_specs = specs[best_idx:]
    w_left = sum(weights[:best_idx])
    w_right = max(sum(weights[best_idx:]), 1e-6)
    ratio = w_left / (w_left + w_right)

    min_l = max(MIN_DIMS.get(s["type"], 4.0) for s in left_specs)
    min_r = max(MIN_DIMS.get(s["type"], 4.0) for s in right_specs)

    prefer_vertical = w >= h
    if rng.random() < 0.15:
        prefer_vertical = not prefer_vertical

    if prefer_vertical and w > (min_l + min_r):
        split_w = _q(max(min_l, min(w - min_r, w * ratio)))
        if len(left_specs) == 1 and left_specs[0]["type"] in MAX_AREAS:
            max_w = _q(MAX_AREAS[left_specs[0]["type"]] / max(h, 4.0))
            if max_w >= min_l and (w - max_w) >= min_r:
                split_w = min(split_w, max_w)
        if len(right_specs) == 1 and right_specs[0]["type"] in MAX_AREAS:
            max_w = _q(MAX_AREAS[right_specs[0]["type"]] / max(h, 4.0))
            if max_w >= min_r and (w - max_w) >= min_l:
                split_w = max(split_w, _q(w - max_w))
        return _bsp_paired((x, y, split_w, h), left_specs, rng) + _bsp_paired(
            (x + split_w, y, round(w - split_w, 2), h), right_specs, rng
        )
    elif h > (min_l + min_r):
        split_h = _q(max(min_l, min(h - min_r, h * ratio)))
        if len(left_specs) == 1 and left_specs[0]["type"] in MAX_AREAS:
            max_h = _q(MAX_AREAS[left_specs[0]["type"]] / max(w, 4.0))
            if max_h >= min_l and (h - max_h) >= min_r:
                split_h = min(split_h, max_h)
        if len(right_specs) == 1 and right_specs[0]["type"] in MAX_AREAS:
            max_h = _q(MAX_AREAS[right_specs[0]["type"]] / max(w, 4.0))
            if max_h >= min_r and (h - max_h) >= min_l:
                split_h = max(split_h, _q(h - max_h))
        return _bsp_paired((x, y, w, split_h), left_specs, rng) + _bsp_paired(
            (x, y + split_h, w, round(h - split_h, 2)), right_specs, rng
        )
    elif w > (min_l + min_r):
        split_w = _q(max(min_l, min(w - min_r, w * ratio)))
        return _bsp_paired((x, y, split_w, h), left_specs, rng) + _bsp_paired(
            (x + split_w, y, round(w - split_w, 2), h), right_specs, rng
        )
    else:
        split_w = _q(max(2.5, min(w - 2.5, w * ratio)))
        return _bsp_paired((x, y, split_w, h), left_specs, rng) + _bsp_paired(
            (x + split_w, y, round(w - split_w, 2), h), right_specs, rng
        )


def _build_walls_doors_windows(
    rooms: list[dict[str, Any]],
    facing: str,
    floors_n: int,
    level: int,
    height: float,
    stair_box: tuple[float, float, float, float] | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], dict[str, Any] | None, list[dict[str, Any]]]:
    # Collect unique wall segments from room edges split at intersections
    xs = sorted({round(r["x"], 2) for r in rooms} | {round(r["x"] + r["w"], 2) for r in rooms})
    ys = sorted({round(r["y"], 2) for r in rooms} | {round(r["y"] + r["h"], 2) for r in rooms})

    walls: list[dict[str, Any]] = []
    wall_owners: list[list[dict[str, Any]]] = []

    def rooms_touching_h(x0: float, x1: float, y: float) -> list[dict[str, Any]]:
        mid_x = (x0 + x1) / 2.0
        hits = []
        for r in rooms:
            if r["x"] - 0.05 <= mid_x <= r["x"] + r["w"] + 0.05:
                if abs(r["y"] - y) < 0.08 or abs((r["y"] + r["h"]) - y) < 0.08:
                    hits.append(r)
        return hits

    def rooms_touching_v(x: float, y0: float, y1: float) -> list[dict[str, Any]]:
        mid_y = (y0 + y1) / 2.0
        hits = []
        for r in rooms:
            if r["y"] - 0.05 <= mid_y <= r["y"] + r["h"] + 0.05:
                if abs(r["x"] - x) < 0.08 or abs((r["x"] + r["w"]) - x) < 0.08:
                    hits.append(r)
        return hits

    # Horizontal segments (omit dividing walls between two adjacent corridor segments, tracking connectivity)
    corridor_links: list[tuple[str, str]] = []
    for y in ys:
        for i in range(len(xs) - 1):
            x0, x1 = xs[i], xs[i + 1]
            if x1 - x0 < 0.5:
                continue
            owners = rooms_touching_h(x0, x1, y)
            if owners:
                if len(owners) >= 2 and all(r["type"] == "corridor" for r in owners):
                    corridor_links.append((owners[0]["id"], owners[1]["id"]))
                    continue
                is_ext = len(owners) == 1
                walls.append(
                    {
                        "x1": x0,
                        "y1": y,
                        "x2": x1,
                        "y2": y,
                        "thick": 0.75 if is_ext else 0.45,
                        "external": is_ext,
                    }
                )
                wall_owners.append(owners)

    # Vertical segments (omit dividing walls between two adjacent corridor segments, tracking connectivity)
    for x in xs:
        for i in range(len(ys) - 1):
            y0, y1 = ys[i], ys[i + 1]
            if y1 - y0 < 0.5:
                continue
            owners = rooms_touching_v(x, y0, y1)
            if owners:
                if len(owners) >= 2 and all(r["type"] == "corridor" for r in owners):
                    corridor_links.append((owners[0]["id"], owners[1]["id"]))
                    continue
                is_ext = len(owners) == 1
                walls.append(
                    {
                        "x1": x,
                        "y1": y0,
                        "x2": x,
                        "y2": y1,
                        "thick": 0.75 if is_ext else 0.45,
                        "external": is_ext,
                    }
                )
                wall_owners.append(owners)

    doors: list[dict[str, Any]] = []
    windows: list[dict[str, Any]] = []
    d_idx = 1
    w_idx = 1

    # Main entrance on Ground Floor (external road-facing wall of living/dining)
    if level == 0:
        ext_indices = [i for i, w in enumerate(walls) if w["external"] and math.hypot(w["x2"] - w["x1"], w["y2"] - w["y1"]) >= 3.8]
        if ext_indices:
            def entry_score(wi: int) -> float:
                w = walls[wi]
                owners = wall_owners[wi]
                mx = (w["x1"] + w["x2"]) / 2.0
                my = (w["y1"] + w["y2"]) / 2.0
                has_living = any(r["type"] == "living" for r in owners)
                has_bad = any(r["type"] in ("staircase", "bathroom", "pooja", "parking", "kitchen") for r in owners)
                face_score = 0.0
                if facing == "N":
                    face_score = -my
                elif facing == "S":
                    face_score = my
                elif facing == "W":
                    face_score = -mx
                else:
                    face_score = mx
                return (80.0 if has_living else 0.0) - (60.0 if has_bad else 0.0) + face_score

            main_wi = max(ext_indices, key=entry_score)
            main_len = math.hypot(walls[main_wi]["x2"] - walls[main_wi]["x1"], walls[main_wi]["y2"] - walls[main_wi]["y1"])
            doors.append(
                {
                    "id": f"d{d_idx}",
                    "mark": f"D{d_idx}",
                    "wall": main_wi,
                    "pos": 0.5,
                    "w": min(3.5, round(max(2.6, main_len - 0.8), 2)),
                    "h": 7.0,
                    "swing": "in-left",
                }
            )
            d_idx += 1

    # Interior doors via architectural circulation spanning tree (Union-Find)
    connected_pairs: set[tuple[str, str]] = set()
    non_park_ids = [r["id"] for r in rooms if r["type"] != "parking"]
    parent: dict[str, str] = {rid: rid for rid in non_park_ids}

    def _find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def _union(a: str, b: str) -> bool:
        ra, rb = _find(a), _find(b)
        if ra == rb:
            return False
        parent[ra] = rb
        return True

    for ca, cb in corridor_links:
        if ca in parent and cb in parent:
            _union(ca, cb)

    def _add_interior_door(wi: int, r1: dict[str, Any], r2: dict[str, Any], seg_len: float) -> None:
        nonlocal d_idx
        pair = tuple(sorted((r1["id"], r2["id"])))
        if pair in connected_pairs:
            return
        connected_pairs.add(pair)
        is_bath = r1["type"] == "bathroom" or r2["type"] == "bathroom"
        is_circ = r1["type"] in ("staircase", "corridor") or r2["type"] in ("staircase", "corridor")
        dw = 2.5 if is_bath else (min(3.8, seg_len - 0.5) if is_circ else 3.0)
        doors.append(
            {
                "id": f"d{d_idx}",
                "mark": f"D{d_idx}",
                "wall": wi,
                "pos": 0.5,
                "w": round(max(2.25, min(dw, seg_len - 0.6)), 2),
                "h": 7.0,
                "swing": "in-right" if d_idx % 2 == 0 else "in-left",
            }
        )
        d_idx += 1

    interior_walls: list[tuple[int, dict[str, Any], dict[str, Any], float]] = []
    for wi, w in enumerate(walls):
        if w["external"]:
            continue
        seg_len = math.hypot(w["x2"] - w["x1"], w["y2"] - w["y1"])
        if seg_len < 2.8:
            continue
        owners = wall_owners[wi]
        if len(owners) >= 2:
            r1, r2 = owners[0], owners[1]
            if r1["type"] == "parking" or r2["type"] == "parking":
                continue
            interior_walls.append((wi, r1, r2, seg_len))

    def _pair_cost(r1: dict[str, Any], r2: dict[str, Any], seg_len: float) -> tuple[float, float]:
        t1, t2 = r1["type"], r2["type"]
        pair = frozenset((t1, t2))
        if pair == frozenset(("living", "corridor")) or pair == frozenset(("living", "staircase")):
            return (0.0, -seg_len)
        if pair == frozenset(("corridor", "staircase")):
            return (0.5, -seg_len)
        if pair in (frozenset(("living", "dining")), frozenset(("living", "kitchen")), frozenset(("dining", "kitchen"))):
            return (1.0, -seg_len)
        if pair in (
            frozenset(("corridor", "master_bedroom")),
            frozenset(("corridor", "bedroom")),
            frozenset(("corridor", "study")),
            frozenset(("corridor", "bathroom")),
            frozenset(("corridor", "kitchen")),
            frozenset(("corridor", "dining")),
            frozenset(("master_bedroom", "bathroom")),
        ):
            return (1.5, -seg_len)
        if pair in (frozenset(("living", "pooja")), frozenset(("dining", "pooja")), frozenset(("corridor", "pooja"))):
            return (2.0, -seg_len)
        if "corridor" in pair or "living" in pair or "dining" in pair:
            if "bathroom" in pair:
                return (3.0, -seg_len)
            return (2.5, -seg_len)
        if pair in (frozenset(("bedroom", "bathroom")), frozenset(("bedroom", "balcony")), frozenset(("master_bedroom", "balcony"))):
            return (4.0, -seg_len)
        # Penalize bad transitions strongly (only used if room would otherwise be isolated)
        if pair in (
            frozenset(("pooja", "bathroom")),
            frozenset(("kitchen", "bathroom")),
            frozenset(("bathroom", "bathroom")),
            frozenset(("staircase", "bathroom")),
        ):
            return (80.0, -seg_len)
        if "staircase" in pair or "pooja" in pair or "kitchen" in pair:
            return (25.0, -seg_len)
        return (12.0, -seg_len)

    ranked_walls = sorted(interior_walls, key=lambda item: _pair_cost(item[1], item[2], item[3]))

    # Spanning tree pass: connect every room to the circulation hub without bad room chains
    for wi, r1, r2, seg_len in ranked_walls:
        if _union(r1["id"], r2["id"]):
            _add_interior_door(wi, r1, r2, seg_len)

    # Extra natural circulation openings (e.g., living<->staircase, living<->kitchen, dining<->kitchen)
    for wi, r1, r2, seg_len in ranked_walls:
        cost, _ = _pair_cost(r1, r2, seg_len)
        if cost <= 1.2:
            _add_interior_door(wi, r1, r2, seg_len)

    # Windows on external walls for every habitable room + bath
    room_win_count: dict[str, int] = {}
    for wi, w in enumerate(walls):
        if not w["external"]:
            continue
        seg_len = math.hypot(w["x2"] - w["x1"], w["y2"] - w["y1"])
        if seg_len < 3.2:
            continue
        owner = wall_owners[wi][0]
        if owner["type"] == "parking":
            continue
        rid = owner["id"]
        if room_win_count.get(rid, 0) >= 2:
            continue
        # Don't collide with main door on same wall
        if any(d["wall"] == wi for d in doors) and seg_len < 9.0:
            continue
        pos = 0.28 if any(d["wall"] == wi for d in doors) else 0.5
        if owner["type"] == "bathroom":
            ww, wh, sill = min(2.5, seg_len - 1.0), 2.0, 5.0
        else:
            ww = min(5.0, max(3.5, round(seg_len * 0.42, 1)))
            wh, sill = 4.5, 3.0
        windows.append(
            {
                "id": f"w{w_idx}",
                "mark": f"W{w_idx}",
                "wall": wi,
                "pos": pos,
                "w": round(ww, 2),
                "h": wh,
                "sill": sill,
            }
        )
        room_win_count[rid] = room_win_count.get(rid, 0) + 1
        w_idx += 1

    # Stairs
    stairs_obj = None
    if floors_n > 1 and level < floors_n - 1 and stair_box is not None:
        sx, sy, sw, sh = stair_box
        risers = max(16, math.ceil((height * 12.0) / 7.2))
        if min(sw, sh) < 5.0:
            stype = "straight"
        elif min(sw, sh) >= 6.0 and max(sw, sh) >= 8.5:
            stype = "U"
        else:
            stype = "L"
        stairs_obj = {
            "type": stype,
            "x": round(sx, 2),
            "y": round(sy, 2),
            "w": round(sw, 2),
            "h": round(sh, 2),
            "risers": risers,
            "tread": 10.5,
        }

    # Furniture placement inside rooms
    furniture: list[dict[str, Any]] = []
    for r in rooms:
        cx = round(r["x"] + r["w"] / 2.0, 2)
        cy = round(r["y"] + r["h"] / 2.0, 2)
        rt = r["type"]
        if rt == "living":
            furniture.append({"type": "sofa", "x": cx, "y": round(cy - 1.2, 2), "rot": 0})
            furniture.append({"type": "coffee_table", "x": cx, "y": round(cy + 1.0, 2), "rot": 0})
        elif rt == "dining":
            furniture.append({"type": "dining_table", "x": cx, "y": cy, "rot": 0})
        elif rt == "kitchen":
            furniture.append({"type": "kitchen_counter", "x": round(r["x"] + 1.4, 2), "y": cy, "rot": 90})
        elif rt in ("master_bedroom", "bedroom"):
            furniture.append({"type": "bed", "x": cx, "y": cy, "rot": 0 if r["w"] >= r["h"] else 90})
        elif rt == "bathroom":
            furniture.append({"type": "wc", "x": round(r["x"] + 1.5, 2), "y": round(r["y"] + 1.5, 2), "rot": 0})
        elif rt == "study":
            furniture.append({"type": "desk", "x": cx, "y": cy, "rot": 0})
        elif rt == "pooja":
            furniture.append({"type": "altar", "x": cx, "y": round(r["y"] + 1.4, 2), "rot": 0})
        elif rt == "parking":
            furniture.append({"type": "car", "x": cx, "y": cy, "rot": 0 if r["w"] > r["h"] else 90})

    return walls, doors, windows, stairs_obj, furniture


def _pack_rooms_linear(
    box: tuple[float, float, float, float],
    specs: list[dict[str, Any]],
    horizontal: bool,
    rng: random.Random,
) -> list[tuple[dict[str, Any], tuple[float, float, float, float]]]:
    x, y, w, h = box
    n = len(specs)
    if n == 0:
        return []
    if n == 1:
        return [(specs[0], (round(x, 2), round(y, 2), round(w, 2), round(h, 2)))]

    total_span = w if horizontal else h
    other_span = h if horizontal else w
    mins = [MIN_DIMS.get(s["type"], 4.0) for s in specs]
    targets = [TARGET_AREAS.get(s["type"], 100.0) * rng.uniform(0.92, 1.08) for s in specs]
    raw_sizes = [max(mins[i], targets[i] / max(other_span, 4.0)) for i in range(n)]
    max_sizes = [
        MAX_AREAS[s["type"]] / max(other_span, 4.0) if s["type"] in MAX_AREAS else total_span
        for s in specs
    ]
    raw_sizes = [min(raw_sizes[i], max(mins[i], max_sizes[i])) for i in range(n)]

    # Scale to fill total_span while respecting minimums and service-room maximums
    sum_raw = sum(raw_sizes)
    if sum_raw <= 0:
        sizes = [total_span / n] * n
    else:
        sizes = [_q(total_span * (r / sum_raw)) for r in raw_sizes]
        for i in range(n):
            sizes[i] = max(mins[i], min(max_sizes[i], sizes[i]))
        diff = round(total_span - sum(sizes), 2)
        if abs(diff) > 0.01:
            # Absorb remainder in habitable rooms first
            flex = [i for i, s in enumerate(specs) if s["type"] not in ("bathroom", "pooja", "utility")] or list(range(n))
            per = diff / len(flex)
            for idx in flex:
                sizes[idx] = _q(max(mins[idx], sizes[idx] + per))
            sizes[-1] = round(sizes[-1] + (total_span - sum(sizes)), 2)

    out: list[tuple[dict[str, Any], tuple[float, float, float, float]]] = []
    cur = x if horizontal else y
    for i, sp in enumerate(specs):
        sz = sizes[i]
        if i == n - 1:
            sz = round((x + w - cur) if horizontal else (y + h - cur), 2)
        rect = (round(cur, 2), round(y, 2), round(sz, 2), round(h, 2)) if horizontal else (
            round(x, 2),
            round(cur, 2),
            round(w, 2),
            round(sz, 2),
        )
        out.append((sp, rect))
        cur = round(cur + sz, 2)
    return out


def _layout_zoned_canonical(
    req: dict[str, Any],
    env_box: tuple[float, float, float, float],
    pw: float,
    pd: float,
    facing: str,
    floor_specs: list[list[dict[str, Any]]],
    rng: random.Random,
    mirror_u: bool,
) -> tuple[list[list[dict[str, Any]]], tuple[float, float, float, float] | None] | None:
    _, _, env_w, env_h = env_box
    u_w = env_w if facing in ("N", "S") else env_h
    v_d = env_h if facing in ("N", "S") else env_w
    floors_n = len(floor_specs)
    parking_n = int(req.get("parking", 1))
    plot_area = pw * pd

    gf_specs = floor_specs[0]
    living_sp = next((s for s in gf_specs if s["type"] == "living"), gf_specs[0])
    dining_sp = next((s for s in gf_specs if s["type"] == "dining"), None)
    kitchen_sp = next((s for s in gf_specs if s["type"] == "kitchen"), None)
    pooja_sp = next((s for s in gf_specs if s["type"] == "pooja"), None)
    study_sp = next((s for s in gf_specs if s["type"] == "study"), None)
    gf_beds = [s for s in gf_specs if s["type"] in ("master_bedroom", "bedroom")]
    gf_baths = [s for s in gf_specs if s["type"] == "bathroom"]

    # Determine Ground Floor parking & footprint in canonical (u, v) where road is v = v_d
    parking_uv = None
    front_wing = None
    rear_block = None
    house_rect = (0.0, 0.0, u_w, v_d)

    gf_target_sum = sum(TARGET_AREAS.get(s["type"], 100.0) for s in gf_specs)
    desired_house_area = gf_target_sum * 1.24 + (70.0 if floors_n > 1 else 0.0) + 50.0
    max_cov_area = max(500.0, plot_area * 0.63)

    if parking_n > 0:
        car_w = _q(min(u_w * 0.44, max(9.25, parking_n * 8.75)))
        car_d = _q(min(v_d * 0.42, 16.0))
        if u_w - car_w >= 13.0 and v_d - car_d >= 19.5:
            parking_uv = (0.0, round(v_d - car_d, 2), car_w, car_d)
            avail_house_max = max(550.0, max_cov_area - car_w * car_d)
            target_house = min(avail_house_max, max(desired_house_area, 760.0))
            h_w = min(u_w, _q(max(car_w + 15.0, 26.0 + len(gf_beds) * 8.0)))
            h_d = v_d
            if h_w * v_d - car_w * car_d > target_house * 1.05:
                ratio = math.sqrt(target_house / max(h_w * v_d - car_w * car_d, 1.0))
                h_w = _q(max(car_w + 13.0, min(h_w, h_w * max(0.76, ratio))))
                max_hd_by_cov = car_d + max(19.5, (avail_house_max - (h_w - car_w) * car_d) / max(h_w, 18.0))
                h_d = _q(max(car_d + 19.5, min(v_d, max_hd_by_cov)))
            elif v_d > 38.0:
                max_hd_by_target = car_d + max(20.0, (target_house - (h_w - car_w) * car_d) / max(h_w, 18.0))
                h_d = _q(max(car_d + 20.0, min(v_d, max_hd_by_target)))
            front_wing = (car_w, round(v_d - car_d, 2), round(h_w - car_w, 2), car_d)
            rear_block = (0.0, round(v_d - h_d, 2), round(h_w, 2), round(h_d - car_d, 2))
        elif u_w - car_w >= 22.0 and v_d >= 18.0:
            park_w = _q(min(11.5, car_w))
            parking_uv = (0.0, 0.0, park_w, v_d)
            house_rect = (park_w, 0.0, round(u_w - park_w, 2), v_d)
        elif v_d - car_d >= 20.0 and u_w >= 16.0:
            parking_uv = (0.0, round(v_d - car_d, 2), car_w, car_d)
            house_rect = (0.0, 0.0, u_w, round(v_d - car_d, 2))
    else:
        if u_w * v_d > min(max_cov_area, desired_house_area * 1.25):
            ratio = math.sqrt(min(max_cov_area, desired_house_area * 1.15) / max(u_w * v_d, 1.0))
            h_w = _q(max(min(u_w, 24.0), min(u_w, u_w * ratio)))
            h_d = _q(max(min(v_d, 26.0), min(v_d, v_d * ratio)))
            house_rect = (0.0, round(v_d - h_d, 2), h_w, h_d)

    # Wide-shallow single-block topology (e.g. 30x50 E with side parking -> ~33x21)
    if front_wing is None and house_rect[2] > house_rect[3] * 1.28 and house_rect[2] >= 28.0 and house_rect[3] >= 18.5:
        return _layout_wide_shallow_canonical(
            req, env_box, house_rect, parking_uv, floor_specs, rng, mirror_u, facing
        )

    # Convert single deep house_rect into front_wing + rear_block
    if front_wing is None:
        hx, hy, hw, hh = house_rect
        if hw < 18.0 or hh < 23.0:
            return None
        front_d = _q(min(14.5, max(10.5, hh * 0.34)))
        front_wing = (hx, round(hy + hh - front_d, 2), hw, front_d)
        rear_block = (hx, hy, hw, round(hh - front_d, 2))

    fw_u, fw_v, fw_w, fw_d = front_wing
    rb_u, rb_v, rb_w, rb_d = rear_block
    if rb_w < 20.0 or rb_d < 19.0:
        return None

    # Cap rear_block depth on very deep plots so rooms/corridors stay human-scale
    if rb_d > 26.5 and not (len(gf_beds) >= 3 and rb_d <= 30.0):
        trim_d = _q(rb_d - 26.0)
        rb_v = round(rb_v + trim_d, 2)
        rb_d = round(rb_d - trim_d, 2)

    # Split rear_block into Mid Service/Circulation Row + Rear Private Row
    rear_d = _q(min(13.5, max(10.25, rb_d * 0.51)))
    mid_d = round(rb_d - rear_d, 2)
    if mid_d > 12.5:
        extra_m = _q(mid_d - 12.5)
        rear_d = _q(min(14.5, rear_d + extra_m))
        mid_d = round(rb_d - rear_d, 2)
    if mid_d < 8.5:
        rear_d = _q(max(9.5, rb_d - 8.5))
        mid_d = round(rb_d - rear_d, 2)
    if rear_d < 9.5 or mid_d < 8.0:
        return None

    mid_v = round(rb_v + rear_d, 2)

    gf_uv_rooms: list[tuple[str, str, str, tuple[float, float, float, float]]] = []

    # 1. Front Wing: Living Hall (+ Dining if separate and wide enough)
    extra_mid_specs: list[dict[str, Any]] = []
    if dining_sp and fw_w >= 19.0:
        liv_w = _q(max(10.5, fw_w * 0.58))
        if rng.random() < 0.5:
            gf_uv_rooms.append(("r_living", living_sp["type"], living_sp["name"], (fw_u, fw_v, liv_w, fw_d)))
            gf_uv_rooms.append(("r_dining", dining_sp["type"], dining_sp["name"], (round(fw_u + liv_w, 2), fw_v, round(fw_w - liv_w, 2), fw_d)))
        else:
            din_w = round(fw_w - liv_w, 2)
            gf_uv_rooms.append(("r_dining", dining_sp["type"], dining_sp["name"], (fw_u, fw_v, din_w, fw_d)))
            gf_uv_rooms.append(("r_living", living_sp["type"], living_sp["name"], (round(fw_u + din_w, 2), fw_v, liv_w, fw_d)))
    else:
        gf_uv_rooms.append(("r_living", living_sp["type"], living_sp["name"], (fw_u, fw_v, fw_w, fw_d)))
        if dining_sp:
            extra_mid_specs.append(dining_sp)

    # Build seamless T-shaped Hallway if needed (vertical stem + horizontal bedroom/bath bar)
    # Stem: (corr_u, mid_v + 3.5, corr_w, mid_d - 3.5)
    # Bar:  (bar_u, mid_v, bar_w, 3.5) spanning from Bath/Master side to Bed 2 side!
    bar_h = 3.75 if mid_d >= 10.5 else 3.5
    stem_h = round(mid_d - bar_h, 2)

    if rb_w < 24.0:
        # Compact plot (e.g. 30x50 N): keep full-depth vertical corridor + wide lobby or T-bar
        corr_w = 3.5
    else:
        corr_w = 3.75

    corr_min_u = max(rb_u + 7.5, fw_u + 1.0)
    corr_max_u = min(rb_u + rb_w - corr_w - 7.5, fw_u + fw_w - corr_w - 1.0)
    if corr_min_u > corr_max_u:
        corr_u = _q(max(rb_u + 5.5, min(rb_u + rb_w - corr_w - 5.5, fw_u + (fw_w - corr_w) * 0.5)))
    else:
        corr_u = _q(rng.uniform(corr_min_u, corr_max_u))

    left_mid_w = round(corr_u - rb_u, 2)
    right_mid_u = round(corr_u + corr_w, 2)
    right_mid_w = round(rb_u + rb_w - right_mid_u, 2)

    stair_uv = None
    stair_on_left = rng.random() < 0.5
    if floors_n > 1:
        sw = _q(min(7.0, max(5.25, rb_w * 0.2)))
        if stair_on_left and (left_mid_w < sw + 4.5 and right_mid_w >= sw + 4.5):
            stair_on_left = False
        elif not stair_on_left and (right_mid_w < sw + 4.5 and left_mid_w >= sw + 4.5):
            stair_on_left = True

        if stair_on_left and left_mid_w >= sw:
            stair_uv = (round(corr_u - sw, 2), mid_v, sw, mid_d)
            left_rem = (rb_u, mid_v, round(left_mid_w - sw, 2), mid_d)
            right_rem = (right_mid_u, mid_v, right_mid_w, mid_d)
        elif right_mid_w >= sw:
            stair_uv = (right_mid_u, mid_v, sw, mid_d)
            left_rem = (rb_u, mid_v, left_mid_w, mid_d)
            right_rem = (round(right_mid_u + sw, 2), mid_v, round(right_mid_w - sw, 2), mid_d)
        else:
            return None
        gf_uv_rooms.append(("r_stair", "staircase", "Staircase", stair_uv))
    else:
        left_rem = (rb_u, mid_v, left_mid_w, mid_d)
        right_rem = (right_mid_u, mid_v, right_mid_w, mid_d)

    # Rear Private Row: Bedrooms + En-suite Master Bath (aligned >= 3.25 ft with Hallway bar)
    if floors_n > 1 and stair_on_left:
        split_u = _q(max(rb_u + 10.0, min(rb_u + rb_w - 9.5, corr_u + 3.5)))
    elif floors_n > 1 and not stair_on_left:
        split_u = _q(max(rb_u + 10.0, min(rb_u + rb_w - 9.5, right_mid_u - 3.5)))
    else:
        split_u = _q(max(rb_u + 10.0, min(rb_u + rb_w - 9.5, corr_u + corr_w / 2.0)))

    master_sp = gf_beds[0]
    other_gf_beds = gf_beds[1:]
    has_ensuite = len(gf_baths) >= 1
    bath1_sp = gf_baths[0] if has_ensuite else None
    common_baths = gf_baths[1:] if has_ensuite else []

    master_on_left = rng.random() < 0.5
    left_rear_w = round(split_u - rb_u, 2)
    right_rear_w = round(rb_u + rb_w - split_u, 2)
    if master_on_left and left_rear_w < (14.0 if has_ensuite else 10.0) and right_rear_w >= (14.0 if has_ensuite else 10.0):
        master_on_left = False
    elif not master_on_left and right_rear_w < (14.0 if has_ensuite else 10.0) and left_rear_w >= (14.0 if has_ensuite else 10.0):
        master_on_left = True

    def _place_master_wing(wu: float, ww: float, bath_outer_left: bool) -> None:
        if bath1_sp is not None:
            bw = _q(min(5.25, max(4.0, ww * 0.28)))
            if ww - bw >= 9.5:
                if bath_outer_left:
                    gf_uv_rooms.append(("r_bath1", "bathroom", bath1_sp["name"], (wu, rb_v, bw, rear_d)))
                    gf_uv_rooms.append(("r_master", master_sp["type"], master_sp["name"], (round(wu + bw, 2), rb_v, round(ww - bw, 2), rear_d)))
                else:
                    mw = round(ww - bw, 2)
                    gf_uv_rooms.append(("r_master", master_sp["type"], master_sp["name"], (wu, rb_v, mw, rear_d)))
                    gf_uv_rooms.append(("r_bath1", "bathroom", bath1_sp["name"], (round(wu + mw, 2), rb_v, bw, rear_d)))
                return
        gf_uv_rooms.append(("r_master", master_sp["type"], master_sp["name"], (wu, rb_v, ww, rear_d)))

    if len(gf_beds) == 1:
        _place_master_wing(rb_u, rb_w, bath_outer_left=master_on_left)
    else:
        if master_on_left:
            _place_master_wing(rb_u, left_rear_w, bath_outer_left=True)
            bed_box = (split_u, rb_v, right_rear_w, rear_d)
        else:
            _place_master_wing(split_u, right_rear_w, bath_outer_left=False)
            bed_box = (rb_u, rb_v, left_rear_w, rear_d)

        if len(other_gf_beds) == 1:
            b2 = other_gf_beds[0]
            gf_uv_rooms.append(("r_bed2", b2["type"], b2["name"], bed_box))
        else:
            if bed_box[2] >= 18.5:
                for idx_b, (sp_b, rect_b) in enumerate(_pack_rooms_linear(bed_box, other_gf_beds, True, rng)):
                    gf_uv_rooms.append((f"r_bed_r{idx_b}", sp_b["type"], sp_b["name"], rect_b))
            else:
                b2 = other_gf_beds[0]
                gf_uv_rooms.append(("r_bed2", b2["type"], b2["name"], bed_box))
                extra_mid_specs.extend(other_gf_beds[1:])

    # T-Hallway: vertical stem from Living + horizontal bar at bottom of Mid Row
    service_on_right = stair_on_left
    serv_box = right_rem if service_on_right else left_rem
    far_box = left_rem if service_on_right else right_rem

    bar_left = round(min(corr_u, split_u - 3.75), 2)
    bar_right = round(max(corr_u + corr_w, split_u + 3.75), 2)
    if stair_uv is not None:
        if stair_on_left:
            bar_left = max(bar_left, corr_u)
        else:
            bar_right = min(bar_right, right_mid_u)

    s_u, s_v, s_w, s_d = serv_box
    if common_baths and s_w >= 11.5 and mid_d >= 11.25:
        # Stack Kitchen (top, >= 7.0 ft deep, full s_w to exterior wall) and
        # Hallway bar + Common Bath (bottom, >= 4.25 ft deep, touching exterior wall & Hallway!)
        need_k_h = 8.0 if any(s["type"] == "dining" for s in extra_mid_specs) else 7.0
        bath_h = _q(min(5.25, max(4.25, mid_d - need_k_h)))
        k_h = round(mid_d - bath_h, 2)
        cb = common_baths[0]
        cb_w = _q(min(7.5, max(5.75, s_w * 0.45)))
        gf_uv_rooms.append(("r_corr", "corridor", "Hallway", (corr_u, round(mid_v + bath_h, 2), corr_w, k_h)))
        if service_on_right:
            bar_r = round(s_u + s_w - cb_w, 2)
            gf_uv_rooms.append(("r_corr_bar", "corridor", "Hallway", (bar_left, mid_v, round(bar_r - bar_left, 2), bath_h)))
            gf_uv_rooms.append(("r_bath2", "bathroom", cb["name"], (bar_r, mid_v, cb_w, bath_h)))
            top_specs_r = [kitchen_sp] + ([study_sp] if study_sp else []) + extra_mid_specs
            for idx_k, (sp_k, rect_k) in enumerate(_pack_rooms_linear((s_u, round(mid_v + bath_h, 2), s_w, k_h), top_specs_r, s_w >= k_h, rng)):
                gf_uv_rooms.append((f"r_sk_{idx_k}", sp_k["type"], sp_k["name"], rect_k))
        else:
            bar_l = round(s_u + cb_w, 2)
            gf_uv_rooms.append(("r_corr_bar", "corridor", "Hallway", (bar_l, mid_v, round(bar_right - bar_l, 2), bath_h)))
            gf_uv_rooms.append(("r_bath2", "bathroom", cb["name"], (s_u, mid_v, cb_w, bath_h)))
            top_specs_l = [kitchen_sp] + ([study_sp] if study_sp else []) + extra_mid_specs
            for idx_k, (sp_k, rect_k) in enumerate(_pack_rooms_linear((s_u, round(mid_v + bath_h, 2), s_w, k_h), top_specs_l, s_w >= k_h, rng)):
                gf_uv_rooms.append((f"r_sk_{idx_k}", sp_k["type"], sp_k["name"], rect_k))
        if far_box[2] >= 4.0:
            if pooja_sp:
                if far_box[3] >= 7.5 and far_box[2] >= 4.25:
                    ph = _q(min(5.5, far_box[3] * 0.45))
                    gf_uv_rooms.append(("r_pooja", "pooja", pooja_sp["name"], (far_box[0], round(far_box[1] + far_box[3] - ph, 2), far_box[2], ph)))
                    gf_uv_rooms.append(("r_util", "utility", "Utility / Store", (far_box[0], far_box[1], far_box[2], round(far_box[3] - ph, 2))))
                else:
                    gf_uv_rooms.append(("r_pooja", "pooja", pooja_sp["name"], far_box))
            else:
                gf_uv_rooms.append(("r_util", "utility", "Utility / Store", far_box))
        elif pooja_sp:
            # Carve Pooja from top of Living/Dining transition or beside Kitchen
            for idx_r, (rid, rt, rn, rc) in enumerate(gf_uv_rooms):
                if rid == "r_sk_0" and rc[2] >= 12.0:
                    pw_p = 4.25
                    gf_uv_rooms[idx_r] = (rid, rt, rn, (round(rc[0] + pw_p, 2), rc[1], round(rc[2] - pw_p, 2), rc[3]))
                    gf_uv_rooms.append(("r_pooja", "pooja", pooja_sp["name"], (rc[0], rc[1], pw_p, rc[3])))
                    break
    else:
        left_specs: list[dict[str, Any]] = []
        right_specs: list[dict[str, Any]] = []
        far_avail = far_box[2] >= 4.0
        if kitchen_sp:
            (right_specs if service_on_right else left_specs).append(kitchen_sp)
        if common_baths:
            for cb in common_baths:
                if far_avail and not (p_w := s_w) >= 11.5:
                    (left_specs if service_on_right else right_specs).append(cb)
                else:
                    (right_specs if service_on_right else left_specs).append(cb)
        if pooja_sp:
            if far_avail and len(left_specs if service_on_right else right_specs) == 0:
                (left_specs if service_on_right else right_specs).append(pooja_sp)
            else:
                (right_specs if service_on_right else left_specs).append(pooja_sp)
        if study_sp:
            (left_specs if (far_avail and len(left_specs) <= len(right_specs)) else right_specs).append(study_sp)
        for sp_ex in extra_mid_specs:
            (left_specs if (far_avail and len(left_specs) <= len(right_specs)) else right_specs).append(sp_ex)

        if left_rem[2] < 3.5 and left_specs:
            right_specs = left_specs + right_specs
            left_specs = []
        if right_rem[2] < 3.5 and right_specs:
            left_specs = right_specs + left_specs
            right_specs = []

        if not left_specs and left_rem[2] >= 4.0:
            if len(right_specs) >= 2:
                left_specs.append(right_specs.pop())
            elif stair_uv and left_rem[2] < 7.0:
                stair_uv = (rb_u, mid_v, round(left_mid_w, 2), mid_d)
                gf_uv_rooms = [(rid, rt, rn, stair_uv) if rid == "r_stair" else (rid, rt, rn, rc) for (rid, rt, rn, rc) in gf_uv_rooms]
                left_rem = (rb_u, mid_v, 0.0, mid_d)
            else:
                left_specs.append({"type": "utility", "name": "Utility"})
        if left_specs and len(left_specs) == 1 and left_specs[0]["type"] == "pooja" and left_rem[2] * left_rem[3] > 65.0:
            left_specs.append({"type": "utility", "name": "Utility / Store"})
        if not right_specs and right_rem[2] >= 4.0:
            if len(left_specs) >= 2:
                right_specs.append(left_specs.pop())
            elif stair_uv and right_rem[2] < 7.0:
                stair_uv = (right_mid_u, mid_v, round(right_mid_w, 2), mid_d)
                gf_uv_rooms = [(rid, rt, rn, stair_uv) if rid == "r_stair" else (rid, rt, rn, rc) for (rid, rt, rn, rc) in gf_uv_rooms]
                right_rem = (right_mid_u, mid_v, 0.0, mid_d)
            else:
                right_specs.append({"type": "utility", "name": "Utility"})
        if right_specs and len(right_specs) == 1 and right_specs[0]["type"] == "pooja" and right_rem[2] * right_rem[3] > 65.0:
            right_specs.append({"type": "utility", "name": "Utility / Store"})

        gf_uv_rooms.append(("r_corr", "corridor", "Hallway", (corr_u, round(mid_v + bar_h, 2), corr_w, stem_h)))
        bar_l = round(min(corr_u, split_u - 3.5), 2)
        bar_r = round(max(corr_u + corr_w, split_u + 3.5), 2)
        if stair_uv is not None:
            if stair_on_left:
                bar_l = max(bar_l, corr_u)
            else:
                bar_r = min(bar_r, right_mid_u)
        if service_on_right:
            bar_r = min(bar_r, right_mid_u)
        else:
            bar_l = max(bar_l, corr_u)
        gf_uv_rooms.append(("r_corr_bar", "corridor", "Hallway", (bar_l, mid_v, round(max(corr_w, bar_r - bar_l), 2), bar_h)))

        if left_rem[2] >= 3.5 and left_specs:
            for idx_l, (sp_l, rect_l) in enumerate(_pack_rooms_linear(left_rem, left_specs, left_rem[2] >= left_rem[3], rng)):
                gf_uv_rooms.append((f"r_ml_{idx_l}", sp_l["type"], sp_l["name"], rect_l))
        if right_rem[2] >= 3.5 and right_specs:
            for idx_r, (sp_r, rect_r) in enumerate(_pack_rooms_linear(right_rem, right_specs, right_rem[2] >= right_rem[3], rng)):
                gf_uv_rooms.append((f"r_mr_{idx_r}", sp_r["type"], sp_r["name"], rect_r))

    # Build Floor 0 plot rooms
    floors_rooms: list[list[dict[str, Any]]] = []
    gf_rooms_plot: list[dict[str, Any]] = []
    for idx, (rid, rtype, rname, (u, v, rw, rd)) in enumerate(gf_uv_rooms):
        px, py, pw_r, ph_r = _to_plot(u, v, rw, rd, env_box, facing, mirror_u)
        gf_rooms_plot.append(
            {
                "id": rid if rid else f"r_{idx + 1}",
                "type": rtype,
                "name": rname,
                "x": px,
                "y": py,
                "w": pw_r,
                "h": ph_r,
                "area": round(pw_r * ph_r, 1),
            }
        )
    if parking_uv is not None:
        px, py, pw_r, ph_r = _to_plot(*parking_uv, env_box, facing, mirror_u)
        gf_rooms_plot.append(
            {
                "id": "r_park",
                "type": "parking",
                "name": "Garage / Parking",
                "x": px,
                "y": py,
                "w": pw_r,
                "h": ph_r,
                "area": round(pw_r * ph_r, 1),
            }
        )
    floors_rooms.append(gf_rooms_plot)

    # Upper floors aligned strictly on stair_uv inside (rb_u .. rb_u + rb_w, rb_v .. v_d)
    if floors_n > 1 and stair_uv is not None:
        su, sv, sw, sh = stair_uv
        for lvl in range(1, floors_n):
            uf_uv = _layout_upper_floor_canonical(
                floor_specs[lvl],
                lvl,
                floors_n,
                stair_uv,
                front_wing,
                rear_block,
                corr_u,
                corr_w,
                rng,
            )
            uf_plot: list[dict[str, Any]] = []
            for idx, (rid, rtype, rname, (u, v, rw, rd)) in enumerate(uf_uv):
                px, py, pw_r, ph_r = _to_plot(u, v, rw, rd, env_box, facing, mirror_u)
                uf_plot.append(
                    {
                        "id": rid if rid else f"r_{idx + 1}",
                        "type": rtype,
                        "name": rname,
                        "x": px,
                        "y": py,
                        "w": pw_r,
                        "h": ph_r,
                        "area": round(pw_r * ph_r, 1),
                    }
                )
            floors_rooms.append(uf_plot)

        stair_box_plot = _to_plot(*stair_uv, env_box, facing, mirror_u)
    else:
        stair_box_plot = None

    return floors_rooms, stair_box_plot


def _layout_upper_floor_canonical(
    specs: list[dict[str, Any]],
    lvl: int,
    floors_n: int,
    stair_uv: tuple[float, float, float, float],
    front_wing: tuple[float, float, float, float],
    rear_block: tuple[float, float, float, float],
    corr_u: float,
    corr_w: float,
    rng: random.Random,
) -> list[tuple[str, str, str, tuple[float, float, float, float]]]:
    su, sv, sw, sh = stair_uv
    fw_u, fw_v, fw_w, fw_d = front_wing
    rb_u, rb_v, rb_w, rb_d = rear_block

    lounge_sp = next((s for s in specs if s["type"] == "living"), specs[0])
    balcony_sp = next((s for s in specs if s["type"] == "balcony"), None)
    uf_beds = [s for s in specs if s["type"] in ("master_bedroom", "bedroom")]
    uf_baths = [s for s in specs if s["type"] == "bathroom"]
    uf_study = next((s for s in specs if s["type"] == "study"), None)

    uf_rooms: list[tuple[str, str, str, tuple[float, float, float, float]]] = [
        ("r_stair", "staircase", "Stairwell" if lvl == floors_n - 1 else "Staircase", stair_uv)
    ]

    # Family Lounge sits right above Stairwell + Corridor in the front zone (aligned over Living Hall)
    lounge_d = _q(min(fw_d, 11.5))
    lounge_u = _q(max(fw_u, min(su, corr_u)))
    lounge_w = _q(min(fw_u + fw_w - lounge_u, max(11.0, sw + corr_w + 4.0)))
    if lounge_u + lounge_w > fw_u + fw_w:
        lounge_u = round(fw_u + fw_w - lounge_w, 2)
    # Ensure lounge touches stair_uv at v = sv + sh (= fw_v)
    if lounge_u > su + sw - 2.0:
        lounge_u = su
    if lounge_u + lounge_w < su + 2.0:
        lounge_w = round(su + sw - lounge_u, 2)
    uf_rooms.append(("r_lounge", lounge_sp["type"], lounge_sp["name"], (lounge_u, fw_v, lounge_w, lounge_d)))

    # Balcony right in front of Family Lounge if space in front_wing
    if balcony_sp:
        bal_d = round(fw_d - lounge_d, 2)
        if bal_d >= 4.0:
            uf_rooms.append(("r_balcony", "balcony", balcony_sp["name"], (lounge_u, round(fw_v + lounge_d, 2), lounge_w, bal_d)))
        else:
            # Trim lounge_d to carve 4.5 ft front balcony
            bal_d = 4.5
            new_ld = round(fw_d - bal_d, 2)
            if new_ld >= 9.5:
                uf_rooms[-1] = ("r_lounge", lounge_sp["type"], lounge_sp["name"], (lounge_u, fw_v, lounge_w, new_ld))
                uf_rooms.append(("r_balcony", "balcony", balcony_sp["name"], (lounge_u, round(fw_v + new_ld, 2), lounge_w, bal_d)))

    # Corridor directly beside Stairwell (same as Floor 0's corridor!)
    uf_corr_u = corr_u
    uf_corr_w = corr_w
    # If private rooms exist, add corridor & pack rooms in a compact proportional wing!
    private_specs = uf_beds + uf_baths + ([uf_study] if uf_study else [])
    if not private_specs:
        return uf_rooms

    # Decide compact wing on the side of Stairwell/Corridor (or rear row) sized to actual room areas!
    uf_rooms.append(("r_corr", "corridor", "Hallway", (uf_corr_u, sv, uf_corr_w, sh)))

    # Check if 1 bedroom + 1 bath (+ optional study) fits cleanly beside Corridor on the opposite side of Stairwell
    stair_left_of_corr = su + sw <= uf_corr_u + 0.1
    wing_u = round(uf_corr_u + uf_corr_w, 2) if stair_left_of_corr else rb_u
    wing_w = round(rb_u + rb_w - wing_u, 2) if stair_left_of_corr else round(uf_corr_u - rb_u, 2)

    if len(uf_beds) == 1 and len(uf_baths) <= 1 and not uf_study and wing_w >= 13.5:
        # Compact side-wing right next to Corridor & Lounge (leaves rest of GF roof as open terrace!)
        b_sp = uf_beds[0]
        bed_w = _q(min(13.5, max(10.0, wing_w * 0.65)))
        if uf_baths:
            bath_w = _q(min(5.25, max(4.25, wing_w - bed_w)))
            bath_h = _q(min(sh, 8.5))
            if stair_left_of_corr:
                # Bath next to Corridor, Bedroom next to Bath (Wait: Bedroom needs to touch Corridor or Lounge!)
                # Put Bedroom next to Corridor (wing_u .. wing_u + bed_w) and Bath on outer edge (wing_u + bed_w ..)
                uf_rooms.append(("r_ubed1", b_sp["type"], b_sp["name"], (wing_u, sv, bed_w, sh)))
                uf_rooms.append(("r_ubath1", "bathroom", uf_baths[0]["name"], (round(wing_u + bed_w, 2), sv, bath_w, bath_h)))
            else:
                uf_rooms.append(("r_ubath1", "bathroom", uf_baths[0]["name"], (round(wing_u + wing_w - bed_w - bath_w, 2), sv, bath_w, bath_h)))
                uf_rooms.append(("r_ubed1", b_sp["type"], b_sp["name"], (round(wing_u + wing_w - bed_w, 2), sv, bed_w, sh)))
        else:
            uf_rooms.append(("r_ubed1", b_sp["type"], b_sp["name"], (wing_u, sv, bed_w, sh)))
        return uf_rooms

    # Otherwise use rear row directly behind Corridor (bounded cleanly to realistic bedroom+bath sizes!)
    rear_h = _q(min(13.0, max(10.0, sv - rb_v)))
    rear_y = round(sv - rear_h, 2)
    need_w = sum(MIN_DIMS.get(s["type"], 4.0) for s in uf_beds) + sum(4.5 for _ in uf_baths) + (8.0 if uf_study else 0.0)
    span_w = _q(min(rb_w, max(min(rb_w, need_w + 3.0), min(rb_w, len(uf_beds) * 13.0 + len(uf_baths) * 5.0 + (9.0 if uf_study else 0.0)))))
    start_u = _q(max(rb_u, min(rb_u + rb_w - span_w, uf_corr_u + uf_corr_w / 2.0 - span_w / 2.0)))

    # Order specs so bedrooms sit directly under Corridor and baths sit at outer ends of bedrooms
    ordered: list[dict[str, Any]] = []
    if uf_baths and uf_beds:
        ordered = [uf_baths[0]] + uf_beds + uf_baths[1:] + ([uf_study] if uf_study else [])
    else:
        ordered = uf_beds + uf_baths + ([uf_study] if uf_study else [])

    for idx_u, (sp_u, rect_u) in enumerate(_pack_rooms_linear((start_u, rear_y, span_w, rear_h), ordered, True, rng)):
        uf_rooms.append((f"r_up_{idx_u}", sp_u["type"], sp_u["name"], rect_u))

    return uf_rooms


def _layout_wide_shallow_canonical(
    req: dict[str, Any],
    env_box: tuple[float, float, float, float],
    house_rect: tuple[float, float, float, float],
    parking_uv: tuple[float, float, float, float] | None,
    floor_specs: list[list[dict[str, Any]]],
    rng: random.Random,
    mirror_u: bool,
    facing: str,
) -> tuple[list[list[dict[str, Any]]], tuple[float, float, float, float] | None] | None:
    hx, hy, hw, hh = house_rect
    floors_n = len(floor_specs)
    gf_specs = floor_specs[0]

    living_sp = next((s for s in gf_specs if s["type"] == "living"), gf_specs[0])
    dining_sp = next((s for s in gf_specs if s["type"] == "dining"), None)
    kitchen_sp = next((s for s in gf_specs if s["type"] == "kitchen"), None)
    pooja_sp = next((s for s in gf_specs if s["type"] == "pooja"), None)
    study_sp = next((s for s in gf_specs if s["type"] == "study"), None)
    gf_beds = [s for s in gf_specs if s["type"] in ("master_bedroom", "bedroom")]
    gf_baths = [s for s in gf_specs if s["type"] == "bathroom"]

    if hw < 28.0 or hh < 18.5 or len(gf_beds) > 2:
        return None

    pub_w = _q(min(13.5, max(10.5, hw * rng.uniform(0.30, 0.36))))
    bed_w = _q(min(13.8, max(10.0, hw * rng.uniform(0.31, 0.36))))
    mid_w = round(hw - pub_w - bed_w, 2)
    if mid_w < 8.5:
        pub_w = _q(min(12.5, max(10.5, hw * 0.32)))
        bed_w = _q(min(13.0, max(10.0, hw * 0.32)))
        mid_w = round(hw - pub_w - bed_w, 2)
        if mid_w < 8.5:
            return None

    liv_d = _q(min(13.5, max(10.5, hh * rng.uniform(0.51, 0.59))))
    low_d = round(hh - liv_d, 2)
    if low_d < 7.5:
        return None

    corr_h = 3.5
    svc_top_d = _q(max(7.5, min(10.5, (hh - corr_h) * rng.uniform(0.49, 0.56))))
    svc_bot_d = round(hh - corr_h - svc_top_d, 2)
    if svc_bot_d < 6.5:
        svc_top_d = _q(max(7.5, hh - corr_h - 6.5))
        svc_bot_d = round(hh - corr_h - svc_top_d, 2)
        if svc_bot_d < 6.5:
            return None

    gf_uv_rooms: list[tuple[str, str, str, tuple[float, float, float, float]]] = []
    # Left public column: Living (front), Stair + Pooja (back)
    gf_uv_rooms.append(("r_living", living_sp["type"], living_sp["name"], (hx, round(hy + low_d, 2), pub_w, liv_d)))
    stair_uv = None
    if floors_n > 1:
        sw = _q(min(pub_w, max(6.0, pub_w - (4.0 if pooja_sp else 0.0))))
        stair_uv = (round(hx + pub_w - sw, 2), hy, sw, low_d)
        gf_uv_rooms.append(("r_stair", "staircase", "Staircase", stair_uv))
        if pooja_sp and pub_w - sw >= 3.75:
            gf_uv_rooms.append(("r_pooja", "pooja", pooja_sp["name"], (hx, hy, round(pub_w - sw, 2), low_d)))
    elif pooja_sp:
        gf_uv_rooms.append(("r_pooja", "pooja", pooja_sp["name"], (hx, hy, _q(min(5.5, pub_w)), low_d)))
        if pub_w > 5.5:
            extra_sp = dining_sp or study_sp or {"type": "utility", "name": "Foyer / Utility"}
            gf_uv_rooms.append(("r_foy", extra_sp["type"], extra_sp["name"], (round(hx + _q(min(5.5, pub_w)), 2), hy, round(pub_w - _q(min(5.5, pub_w)), 2), low_d)))
    else:
        extra_sp = dining_sp or study_sp or {"type": "utility", "name": "Utility"}
        gf_uv_rooms.append(("r_foy", extra_sp["type"], extra_sp["name"], (hx, hy, pub_w, low_d)))

    # Middle column: Horizontal Corridor + vertical bedroom lobby + Kitchen/Dining (top) + Baths (bottom)
    mid_u = round(hx + pub_w, 2)
    bed_u = round(mid_u + mid_w, 2)
    corr_v = round(hy + svc_bot_d, 2)
    if mid_w >= 11.0 and len(gf_beds) >= 2:
        lobby_w = 3.5
        stem_w = round(mid_w - lobby_w, 2)
        split_bd_v = _q(max(hy + 9.5, min(hy + hh - 9.5, corr_v + corr_h / 2.0)))
        lobby_v = round(max(hy, min(corr_v - 3.5, split_bd_v - 4.0)), 2)
        lobby_top = round(min(hy + hh, max(corr_v + corr_h + 3.5, split_bd_v + 4.0)), 2)
        lobby_h = round(lobby_top - lobby_v, 2)
        gf_uv_rooms.append(("r_corr", "corridor", "Hallway", (mid_u, corr_v, stem_w, corr_h)))
        gf_uv_rooms.append(("r_corr_lob", "corridor", "Hallway", (round(mid_u + stem_w, 2), lobby_v, lobby_w, lobby_h)))
    else:
        stem_w = mid_w
        gf_uv_rooms.append(("r_corr", "corridor", "Hallway", (mid_u, corr_v, mid_w, corr_h)))
        split_bd_v = round(hy + hh * 0.52, 2)

    top_specs = [s for s in (kitchen_sp, dining_sp if (dining_sp and stem_w >= 15.0) else None, study_sp) if s is not None]
    if dining_sp and dining_sp not in top_specs:
        # Place Dining in lower public slot (r_foy) if available; otherwise leave merged with Living Hall
        for idx_r, (rid, rt, rn, rc) in enumerate(gf_uv_rooms):
            if rid == "r_foy" and min(rc[2], rc[3]) >= 7.5:
                gf_uv_rooms[idx_r] = ("r_dining", "dining", dining_sp["name"], rc)
                break
    if not top_specs:
        top_specs = [{"type": "utility", "name": "Utility"}]
    for idx_t, (sp_t, rect_t) in enumerate(_pack_rooms_linear((mid_u, round(corr_v + corr_h, 2), stem_w, svc_top_d), top_specs, stem_w >= svc_top_d, rng)):
        gf_uv_rooms.append((f"r_wt_{idx_t}", sp_t["type"], sp_t["name"], rect_t))

    bot_specs = gf_baths if gf_baths else [{"type": "utility", "name": "Store"}]
    for idx_b, (sp_b, rect_b) in enumerate(_pack_rooms_linear((mid_u, hy, stem_w, svc_bot_d), bot_specs, True, rng)):
        gf_uv_rooms.append((f"r_wb_{idx_b}", sp_b["type"], sp_b["name"], rect_b))

    # Right column: Bedrooms touching Corridor / Lobby
    if len(gf_beds) == 2:
        b1, b2 = gf_beds[0], gf_beds[1]
        gf_uv_rooms.append(("r_bd_0", b1["type"], b1["name"], (bed_u, hy, bed_w, round(split_bd_v - hy, 2))))
        gf_uv_rooms.append(("r_bd_1", b2["type"], b2["name"], (bed_u, split_bd_v, bed_w, round(hy + hh - split_bd_v, 2))))
    else:
        for idx_bd, (sp_bd, rect_bd) in enumerate(_pack_rooms_linear((bed_u, hy, bed_w, hh), gf_beds, False, rng)):
            gf_uv_rooms.append((f"r_bd_{idx_bd}", sp_bd["type"], sp_bd["name"], rect_bd))

    floors_rooms: list[list[dict[str, Any]]] = []
    gf_plot: list[dict[str, Any]] = []
    for idx, (rid, rtype, rname, (u, v, rw, rd)) in enumerate(gf_uv_rooms):
        px, py, pw_r, ph_r = _to_plot(u, v, rw, rd, env_box, facing, mirror_u)
        gf_plot.append({"id": rid, "type": rtype, "name": rname, "x": px, "y": py, "w": pw_r, "h": ph_r, "area": round(pw_r * ph_r, 1)})
    if parking_uv is not None:
        px, py, pw_r, ph_r = _to_plot(*parking_uv, env_box, facing, mirror_u)
        gf_plot.append({"id": "r_park", "type": "parking", "name": "Garage / Parking", "x": px, "y": py, "w": pw_r, "h": ph_r, "area": round(pw_r * ph_r, 1)})
    floors_rooms.append(gf_plot)

    if floors_n > 1 and stair_uv is not None:
        su, sv, sw, sh = stair_uv
        for lvl in range(1, floors_n):
            specs = floor_specs[lvl]
            lounge_sp = next((s for s in specs if s["type"] == "living"), specs[0])
            balcony_sp = next((s for s in specs if s["type"] == "balcony"), None)
            uf_beds = [s for s in specs if s["type"] in ("master_bedroom", "bedroom")]
            uf_baths = [s for s in specs if s["type"] == "bathroom"]
            uf_study = next((s for s in specs if s["type"] == "study"), None)

            uf_uv: list[tuple[str, str, str, tuple[float, float, float, float]]] = [
                ("r_stair", "staircase", "Stairwell" if lvl == floors_n - 1 else "Staircase", stair_uv)
            ]
            if balcony_sp and liv_d >= 12.0:
                bal_d = 4.0
                uf_uv.append(("r_lounge", lounge_sp["type"], lounge_sp["name"], (hx, round(hy + low_d, 2), pub_w, round(liv_d - bal_d, 2))))
                uf_uv.append(("r_balcony", "balcony", balcony_sp["name"], (hx, round(hy + hh - bal_d, 2), pub_w, bal_d)))
            else:
                uf_uv.append(("r_lounge", lounge_sp["type"], lounge_sp["name"], (hx, round(hy + low_d, 2), pub_w, liv_d)))

            uf_uv.append(("r_corr", "corridor", "Hallway", (mid_u, corr_v, mid_w, corr_h)))
            if uf_baths:
                # Cap bath width to realistic <= 6.0 ft and touch Hallway at v = corr_v
                ub_w = _q(min(mid_w, max(4.75, min(6.25, mid_w * 0.55)))) if len(uf_baths) == 1 else mid_w
                ub_u = round(mid_u + mid_w - ub_w, 2)
                ub_h = _q(min(svc_bot_d, 7.5))
                ub_v = round(corr_v - ub_h, 2)
                for idx_ub, (sp_ub, rect_ub) in enumerate(_pack_rooms_linear((ub_u, ub_v, ub_w, ub_h), uf_baths, True, rng)):
                    uf_uv.append((f"r_ub_{idx_ub}", sp_ub["type"], sp_ub["name"], rect_ub))
            if uf_study:
                uf_uv.append(("r_ustudy", uf_study["type"], uf_study["name"], (mid_u, round(corr_v + corr_h, 2), mid_w, svc_top_d)))
            if uf_beds:
                min_bed_top = round(corr_v + corr_h - hy + 1.0, 2)
                bed_h = round(min(hh, max(min_bed_top, 12.5 * len(uf_beds))), 2)
                for idx_ubd, (sp_ubd, rect_ubd) in enumerate(_pack_rooms_linear((bed_u, hy, bed_w, bed_h), uf_beds, False, rng)):
                    uf_uv.append((f"r_ubd_{idx_ubd}", sp_ubd["type"], sp_ubd["name"], rect_ubd))

            uf_plot = []
            for idx, (rid, rtype, rname, (u, v, rw, rd)) in enumerate(uf_uv):
                px, py, pw_r, ph_r = _to_plot(u, v, rw, rd, env_box, facing, mirror_u)
                uf_plot.append({"id": rid, "type": rtype, "name": rname, "x": px, "y": py, "w": pw_r, "h": ph_r, "area": round(pw_r * ph_r, 1)})
            floors_rooms.append(uf_plot)
        stair_box_plot = _to_plot(*stair_uv, env_box, facing, mirror_u)
    else:
        stair_box_plot = None

    return floors_rooms, stair_box_plot


def _generate_single_candidate(req: dict[str, Any], seed: int) -> dict[str, Any]:
    rng = random.Random(seed)
    unit = req.get("unit", "ft")
    factor = FT_PER_M if unit == "m" else 1.0
    pw = round(float(req.get("plot_width", 30)) * factor, 2)
    pd = round(float(req.get("plot_depth", 50)) * factor, 2)
    facing = str(req.get("facing", "E")).upper()
    sb = req.get("setbacks") or _default_setbacks(pw, pd)
    plot = {"w": pw, "d": pd, "unit": unit, "facing": facing, "setbacks": sb}

    bx0, by0, bx1, by1 = buildable_box(plot)
    env_w = max(10.0, bx1 - bx0)
    env_h = max(12.0, by1 - by0)
    env_box = (bx0, by0, env_w, env_h)

    floors_n = int(req.get("floors", 1))
    style = str(req.get("style", "Modern"))
    floor_specs = _build_room_specs(req)

    mirror_u = (seed % 2 == 0) if rng.random() < 0.7 else (rng.random() < 0.5)
    zoned = _layout_zoned_canonical(req, env_box, pw, pd, facing, floor_specs, rng, mirror_u)

    floors_out = []
    if zoned is not None:
        floors_rooms, stair_box = zoned
        for lvl in range(floors_n):
            rooms = floors_rooms[lvl]
            height = 10.5 if lvl == 0 else 10.0
            walls, doors, windows, stairs_obj, furniture = _build_walls_doors_windows(
                rooms, facing, floors_n, lvl, height, stair_box
            )
            floors_out.append(
                {
                    "level": lvl,
                    "height": height,
                    "rooms": rooms,
                    "walls": walls,
                    "doors": doors,
                    "windows": windows,
                    "stairs": stairs_obj,
                    "furniture": furniture,
                }
            )
    else:
        # Compact constrained fallback for tiny/extreme custom plot sizes
        parking_n = int(req.get("parking", 1))
        parking_room = None
        house_box = env_box
        if parking_n > 0 and env_w >= 20.0 and env_h >= 24.0:
            bay_w = _q(min(env_w * 0.44, max(9.0, parking_n * 8.5)))
            bay_d = _q(min(env_h * 0.36, 15.5))
            if facing in ("N", "S"):
                py = by0 if facing == "N" else by1 - bay_d
                parking_room = {"id": "r_park", "type": "parking", "name": "Garage / Parking", "x": bx0, "y": py, "w": bay_w, "h": bay_d, "area": round(bay_w * bay_d, 1)}
                house_box = (bx0, by0 + bay_d if facing == "N" else by0, env_w, env_h - bay_d)
            else:
                px = bx1 - bay_d if facing == "E" else bx0
                parking_room = {"id": "r_park", "type": "parking", "name": "Garage / Parking", "x": px, "y": by0, "w": bay_d, "h": bay_w, "area": round(bay_d * bay_w, 1)}
                house_box = (bx0 if facing == "E" else bx0 + bay_d, by0, env_w - bay_d, env_h)

        hx, hy, hw, hh = house_box
        stair_box = None
        if floors_n > 1:
            sw_s = _q(min(6.5, max(3.5, hw * 0.28)))
            sh_s = _q(min(9.5, max(7.0, hh * 0.32)))
            stair_box = (hx, hy, sw_s, sh_s)
            adj_box = (round(hx + sw_s, 2), hy, round(hw - sw_s, 2), sh_s)
            main_box = (hx, round(hy + sh_s, 2), hw, round(hh - sh_s, 2))

        for lvl in range(floors_n):
            specs = floor_specs[lvl]
            if stair_box is not None:
                living_sp = next((s for s in specs if s["type"] == "living"), specs[0])
                other_sp = [s for s in specs if s is not living_sp]
                paired = _bsp_paired(main_box, other_sp, rng) if other_sp else []
                rooms = [
                    {"id": "r_living", "type": living_sp["type"], "name": living_sp["name"], "x": adj_box[0], "y": adj_box[1], "w": adj_box[2], "h": adj_box[3], "area": round(adj_box[2] * adj_box[3], 1)},
                    {"id": "r_stair", "type": "staircase", "name": "Staircase" if lvl < floors_n - 1 else "Stairwell", "x": stair_box[0], "y": stair_box[1], "w": stair_box[2], "h": stair_box[3], "area": round(stair_box[2] * stair_box[3], 1)},
                ]
                for idx, (sp, (rx, ry, rw, rh)) in enumerate(paired):
                    rooms.append({"id": f"r_{idx + 1}", "type": sp["type"], "name": sp["name"], "x": rx, "y": ry, "w": rw, "h": rh, "area": round(rw * rh, 1)})
            else:
                paired = _bsp_paired(house_box, specs, rng)
                rooms = [
                    {"id": f"r_{idx + 1}", "type": sp["type"], "name": sp["name"], "x": rx, "y": ry, "w": rw, "h": rh, "area": round(rw * rh, 1)}
                    for idx, (sp, (rx, ry, rw, rh)) in enumerate(paired)
                ]
            if lvl == 0 and parking_room:
                rooms.append(parking_room)
            height = 10.5 if lvl == 0 else 10.0
            walls, doors, windows, stairs_obj, furniture = _build_walls_doors_windows(
                rooms, facing, floors_n, lvl, height, stair_box
            )
            floors_out.append({"level": lvl, "height": height, "rooms": rooms, "walls": walls, "doors": doors, "windows": windows, "stairs": stairs_obj, "furniture": furniture})

    return {
        "plot": plot,
        "floors": floors_out,
        "style": style,
        "meta": {"score": 0.0, "vastu_score": 0.0, "cost": 0.0},
    }


def evaluate_plan_bundle(plan: dict[str, Any], region: str = "metro", currency: str = "INR") -> dict[str, Any]:
    comp = evaluate_compliance(plan)
    vastu = evaluate_vastu(plan)
    ml_score = score_candidate_ml(plan, comp["score"], vastu["score"])
    built_up = comp["metrics"]["total_built_up"]
    ml_rate = predict_cost_rate_sqft(region, plan.get("style", "Modern"), len(plan.get("floors", [])), built_up)
    cost = estimate_cost(plan, region=region, currency=currency, ml_rate_sqft=ml_rate)

    plan["meta"] = {
        "score": ml_score,
        "vastu_score": vastu["score"],
        "cost": cost["total_inr"],
    }
    return {
        "plan": plan,
        "score": ml_score,
        "compliance": comp,
        "vastu": vastu,
        "cost": cost,
    }


def generate_plans(req: dict[str, Any], n: int = 1, candidates_count: int = 210) -> list[dict[str, Any]]:
    scored: list[tuple[float, Any, dict[str, Any]]] = []
    vastu_on = bool(req.get("vastu", True))

    for seed in range(1, candidates_count + 1):
        cand = _generate_single_candidate(req, seed=seed * 17 + 3)
        comp = evaluate_compliance(cand)
        vastu = evaluate_vastu(cand)
        ml_score = score_candidate_ml(cand, comp["score"], vastu["score"])
        combined = ml_score * 0.5 + comp["score"] * 0.35 + (vastu["score"] * 0.15 if vastu_on else 0.0)
        feat = extract_layout_features(cand, comp["score"], vastu["score"])
        scored.append((combined, feat, cand))

    scored.sort(key=lambda item: item[0], reverse=True)
    selected_plans = pick_diverse_top(scored, n=max(1, min(n, 5)))
    return [evaluate_plan_bundle(copy.deepcopy(p)) for p in selected_plans]


def rebuild_floor_walls(floor: dict[str, Any], facing: str, floors_n: int) -> dict[str, Any]:
    rooms = floor.get("rooms", [])
    lvl = int(floor.get("level", 0))
    height = float(floor.get("height", 10.0))
    st = floor.get("stairs")
    stair_room = next((r for r in rooms if r.get("type") == "staircase"), None)
    if st:
        stair_box = (st["x"], st["y"], st["w"], st["h"])
    elif stair_room:
        stair_box = (stair_room["x"], stair_room["y"], stair_room["w"], stair_room["h"])
    else:
        stair_box = None
    walls, doors, windows, stairs_obj, furniture = _build_walls_doors_windows(
        rooms, facing, floors_n, lvl, height, stair_box
    )
    floor["walls"] = walls
    if not floor.get("doors"):
        floor["doors"] = doors
    else:
        floor["doors"] = [d for d in floor["doors"] if 0 <= int(d.get("wall", -1)) < len(walls)] or doors
    if not floor.get("windows"):
        floor["windows"] = windows
    else:
        floor["windows"] = [w for w in floor["windows"] if 0 <= int(w.get("wall", -1)) < len(walls)] or windows
    if stairs_obj and not st:
        floor["stairs"] = stairs_obj
    floor["furniture"] = furniture
    return floor
