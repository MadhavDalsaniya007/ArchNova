import json
from pathlib import Path
from typing import Any

RULES_PATH = Path(__file__).resolve().parent / "rules.json"
with open(RULES_PATH, "r", encoding="utf-8") as f:
    RULES: dict[str, Any] = json.load(f)


def buildable_box(plot: dict[str, Any]) -> tuple[float, float, float, float]:
    pw = float(plot.get("w", 30))
    pd = float(plot.get("d", 50))
    sb = plot.get("setbacks", {})
    f_sb = float(sb.get("f", 5))
    r_sb = float(sb.get("r", 4))
    l_sb = float(sb.get("l", 3))
    rt_sb = float(sb.get("rt", 3))
    facing = str(plot.get("facing", "E")).upper()

    # Map facing to top(N), bottom(S), left(W), right(E)
    if facing == "N":
        top, bottom, left, right = f_sb, r_sb, l_sb, rt_sb
    elif facing == "S":
        top, bottom, left, right = r_sb, f_sb, l_sb, rt_sb
    elif facing == "W":
        top, bottom, left, right = l_sb, rt_sb, f_sb, r_sb
    else:  # E default
        top, bottom, left, right = l_sb, rt_sb, r_sb, f_sb

    return left, top, max(left + 4.0, pw - right), max(top + 4.0, pd - bottom)


def evaluate_compliance(plan: dict[str, Any], rules: dict[str, Any] = RULES) -> dict[str, Any]:
    plot = plan.get("plot", {})
    pw = float(plot.get("w", 30))
    pd = float(plot.get("d", 50))
    plot_area = max(pw * pd, 1.0)
    bx0, by0, bx1, by1 = buildable_box(plot)
    floors = plan.get("floors", [])

    checks: list[dict[str, str]] = []

    def add_check(code: str, title: str, status: str, detail: str, fix: str = "") -> None:
        checks.append({"code": code, "title": title, "status": status, "detail": detail, "fix": fix})

    # 1. Setbacks & envelope
    out_of_bounds = []
    overlaps = []
    total_built_up = 0.0
    ground_footprint = 0.0
    min_height = 99.0
    vent_failures = []
    size_failures = []
    bath_vent_fail = []
    parking_ok = True

    min_sizes = rules["min_room_sizes"]

    for fl in floors:
        lvl = int(fl.get("level", 0))
        h_ceil = float(fl.get("height", 10.0))
        min_height = min(min_height, h_ceil)
        rooms = fl.get("rooms", [])
        walls = fl.get("walls", [])
        windows = fl.get("windows", [])

        floor_area = 0.0
        for r in rooms:
            rx, ry, rw, rh = float(r["x"]), float(r["y"]), float(r["w"]), float(r["h"])
            area = rw * rh
            floor_area += area
            if rx < bx0 - 0.15 or ry < by0 - 0.15 or rx + rw > bx1 + 0.15 or ry + rh > by1 + 0.15:
                out_of_bounds.append(f"F{lvl}:{r.get('name', r.get('type'))}")

            rtype = r.get("type", "bedroom")
            if rtype in min_sizes:
                req = min_sizes[rtype]
                if area < req["min_area"] * 0.96 or min(rw, rh) < req["min_dim"] * 0.96:
                    size_failures.append(
                        f"F{lvl} {r.get('name', rtype)} ({rw:.1f}x{rh:.1f}ft)"
                    )
            if rtype == "parking":
                pmin = rules["min_parking_ft"]
                if min(rw, rh) < pmin["w"] * 0.95 or max(rw, rh) < pmin["d"] * 0.95:
                    parking_ok = False

            # Natural ventilation via windows on boundary walls of room
            if rtype in ("living", "dining", "kitchen", "master_bedroom", "bedroom", "study", "bathroom"):
                win_area = 0.0
                for win in windows:
                    wi = int(win.get("wall", -1))
                    if 0 <= wi < len(walls):
                        wall = walls[wi]
                        wx = wall["x1"] + (wall["x2"] - wall["x1"]) * float(win.get("pos", 0.5))
                        wy = wall["y1"] + (wall["y2"] - wall["y1"]) * float(win.get("pos", 0.5))
                        if rx - 0.8 <= wx <= rx + rw + 0.8 and ry - 0.8 <= wy <= ry + rh + 0.8:
                            win_area += float(win.get("w", 3.0)) * float(win.get("h", 4.0))
                if rtype == "bathroom":
                    if win_area < 2.0:
                        bath_vent_fail.append(f"F{lvl}:{r.get('name', 'Bath')}")
                else:
                    if win_area < area * rules["min_ventilation_ratio"] * 0.65:
                        vent_failures.append(f"F{lvl}:{r.get('name', rtype)}")

        # Overlap check within floor
        for i in range(len(rooms)):
            a = rooms[i]
            for j in range(i + 1, len(rooms)):
                b = rooms[j]
                ox = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
                oy = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
                if ox > 0.2 and oy > 0.2:
                    overlaps.append(f"F{lvl}:{a.get('name')}&{b.get('name')}")

        total_built_up += floor_area
        if lvl == 0:
            ground_footprint = floor_area

    if not out_of_bounds:
        add_check("SETBACK", "Setbacks & Buildable Envelope", "pass", "All rooms sit inside setback margins.")
    else:
        add_check(
            "SETBACK",
            "Setbacks & Buildable Envelope",
            "fail",
            f"Envelope breach: {', '.join(out_of_bounds[:3])}",
            "Move or shrink rooms back inside dashed setback boundary.",
        )

    if not overlaps:
        add_check("OVERLAP", "Non-Overlapping Geometry", "pass", "Zero room geometry intersections detected.")
    else:
        add_check(
            "OVERLAP",
            "Non-Overlapping Geometry",
            "fail",
            f"Overlaps: {', '.join(overlaps[:3])}",
            "Separate overlapping rooms in 2D editor.",
        )

    coverage = ground_footprint / plot_area
    max_cov = rules["ground_coverage_max"]
    add_check(
        "COVERAGE",
        "Ground Coverage Ratio",
        "pass" if coverage <= max_cov else ("warn" if coverage <= max_cov + 0.08 else "fail"),
        f"{coverage * 100:.1f}% (limit {max_cov * 100:.0f}%)",
        "" if coverage <= max_cov else "Increase setbacks or move rooms to upper floor.",
    )

    far = total_built_up / plot_area
    max_far = rules["far_max"]
    add_check(
        "FAR",
        "Floor Area Ratio (FAR)",
        "pass" if far <= max_far else ("warn" if far <= max_far + 0.25 else "fail"),
        f"{far:.2f} (limit {max_far:.2f})",
        "" if far <= max_far else "Reduce upper floor footprint to meet local FAR.",
    )

    add_check(
        "ROOM_SIZE",
        "Minimum Room Dimensions",
        "pass" if not size_failures else ("warn" if len(size_failures) <= 2 else "fail"),
        "All habitable rooms meet min width & area." if not size_failures else f"Undersized: {', '.join(size_failures[:3])}",
        "" if not size_failures else "Expand flagged rooms or use Copilot to resize.",
    )

    add_check(
        "CEILING",
        "Minimum Ceiling Height",
        "pass" if min_height >= rules["min_ceiling_height_ft"] else "fail",
        f"{min_height:.1f} ft (min {rules['min_ceiling_height_ft']} ft)",
        "" if min_height >= rules["min_ceiling_height_ft"] else "Raise floor-to-floor height to >= 9.5 ft.",
    )

    add_check(
        "VENTILATION",
        "Daylight & Natural Ventilation",
        "pass" if not vent_failures else ("warn" if len(vent_failures) <= 2 else "fail"),
        "Adequate window-to-floor ratio." if not vent_failures else f"Low glazing: {', '.join(vent_failures[:3])}",
        "" if not vent_failures else "Add exterior windows to flagged rooms.",
    )

    add_check(
        "BATH_VENT",
        "Bathroom Exhaust / Ventilation",
        "pass" if not bath_vent_fail else "warn",
        "All bathrooms have exterior windows/shafts." if not bath_vent_fail else f"Add vent window: {', '.join(bath_vent_fail[:2])}",
        "" if not bath_vent_fail else "Place a ventilator window on an exterior bathroom wall.",
    )

    # Stairs & door widths
    stair_ok = True
    stair_detail = "Single-storey (no stair required)"
    for fl in floors:
        st = fl.get("stairs")
        if st:
            risers = max(int(st.get("risers", 16)), 1)
            riser_in = (float(fl.get("height", 10.0)) * 12.0) / risers
            tread_in = float(st.get("tread", 10.5))
            if riser_in > rules["max_stair_riser_in"] or tread_in < rules["min_stair_tread_in"]:
                stair_ok = False
            stair_detail = f"Riser {riser_in:.1f}\" (<=7.5\"), Tread {tread_in:.1f}\" (>=10\")"
            break
    add_check(
        "STAIRS",
        "Staircase Ergonomics",
        "pass" if stair_ok else "fail",
        stair_detail,
        "" if stair_ok else "Increase stair risers or tread depth.",
    )

    door_ok = True
    for fl in floors:
        for d in fl.get("doors", []):
            if float(d.get("w", 3.0)) < rules["min_door_width_ft"]["bath"]:
                door_ok = False
    add_check(
        "DOORS",
        "Door Clearances",
        "pass" if door_ok else "warn",
        "Door widths satisfy egress minimums." if door_ok else "One or more doors narrower than 2.25 ft.",
        "" if door_ok else "Widen narrow doors to >= 2.5 ft.",
    )

    add_check(
        "PARKING",
        "Parking Bay Dimensions",
        "pass" if parking_ok else "warn",
        "Parking bay fits standard vehicle (>=8.5x15 ft)." if parking_ok else "Parking bay tight for full-size car.",
        "" if parking_ok else "Widen garage/parking bay to at least 9x16 ft.",
    )

    if len(floors) >= rules["fire_egress_floors"]:
        has_balc_or_stair = any(fl.get("stairs") for fl in floors[:-1])
        add_check(
            "EGRESS",
            "Multi-Storey Fire Egress",
            "pass" if has_balc_or_stair else "fail",
            "Continuous vertical stair egress across 3 floors." if has_balc_or_stair else "Missing continuous stair egress.",
            "" if has_balc_or_stair else "Add stairs on all lower levels.",
        )

    weights = {"pass": 1.0, "warn": 0.65, "fail": 0.1}
    score = round(100.0 * sum(weights[c["status"]] for c in checks) / max(len(checks), 1), 1)

    return {
        "score": score,
        "checks": checks,
        "metrics": {
            "plot_area": round(plot_area, 1),
            "ground_footprint": round(ground_footprint, 1),
            "total_built_up": round(total_built_up, 1),
            "ground_coverage_pct": round(coverage * 100, 1),
            "far": round(far, 2),
        },
    }
