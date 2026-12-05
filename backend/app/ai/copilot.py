import copy
import json
import re
from typing import Any
import httpx

from app.ai.generator import evaluate_plan_bundle, rebuild_floor_walls
from app.ai.ml_models import get_models
from app.config import settings

ROOM_ALIASES = {
    "master": "master_bedroom",
    "master bedroom": "master_bedroom",
    "kitchen": "kitchen",
    "rasoi": "kitchen",
    "living": "living",
    "hall": "living",
    "dining": "dining",
    "bedroom": "bedroom",
    "bed": "bedroom",
    "kamra": "bedroom",
    "bath": "bathroom",
    "bathroom": "bathroom",
    "toilet": "bathroom",
    "washroom": "bathroom",
    "pooja": "pooja",
    "mandir": "pooja",
    "study": "study",
    "office": "study",
    "parking": "parking",
    "garage": "parking",
    "balcony": "balcony",
}


def _find_room(plan: dict[str, Any], text: str) -> tuple[dict[str, Any], dict[str, Any]] | None:
    low = text.lower()
    # Direct room name match first
    for fl in plan.get("floors", []):
        for r in fl.get("rooms", []):
            if r["name"].lower() in low:
                return fl, r
    # Alias match
    for alias, rtype in sorted(ROOM_ALIASES.items(), key=lambda x: len(x[0]), reverse=True):
        if alias in low:
            for fl in plan.get("floors", []):
                for r in fl.get("rooms", []):
                    if r["type"] == rtype:
                        return fl, r
    return None


def _find_two_rooms(plan: dict[str, Any], text: str) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]] | None:
    low = text.lower()
    hits: list[tuple[int, dict[str, Any], dict[str, Any]]] = []
    for fl in plan.get("floors", []):
        for r in fl.get("rooms", []):
            idx = low.find(r["name"].lower())
            if idx != -1:
                hits.append((idx, fl, r))
    if len(hits) < 2:
        seen_ids = {h[2]["id"] + str(h[1]["level"]) for h in hits}
        for alias, rtype in sorted(ROOM_ALIASES.items(), key=lambda x: len(x[0]), reverse=True):
            idx = low.find(alias)
            if idx != -1:
                for fl in plan.get("floors", []):
                    for r in fl.get("rooms", []):
                        key = r["id"] + str(fl["level"])
                        if r["type"] == rtype and key not in seen_ids:
                            hits.append((idx, fl, r))
                            seen_ids.add(key)
                            break
    hits.sort(key=lambda x: x[0])
    if len(hits) >= 2 and hits[0][1]["level"] == hits[1][1]["level"]:
        return hits[0][1], hits[0][2], hits[1][2]
    return None


def _classify_intent(message: str) -> str:
    low = message.lower()
    if any(k in low for k in ("bhk", "vastu compliant", "redesign", "naya plan", "regenerate", "start over")):
        return "redraw_major"
    if any(k in low for k in ("how big", "size", "area", "cost", "kitna", "kya hai", "score", "what is")):
        return "ask_info"
    if any(k in low for k in ("swap", "exchange", "badlo")):
        return "swap_rooms"
    if any(k in low for k in ("rename", "naam", "call it")):
        return "rename_room"
    if any(k in low for k in ("merge", "combine", "jodo")):
        return "merge_rooms"
    if any(k in low for k in ("split", "divide", "banto")):
        return "split_room"
    if any(k in low for k in ("add floor", "second floor", "third floor", "aur floor")):
        return "add_floor"
    if "window" in low or "khidki" in low:
        return "remove_window" if any(x in low for x in ("remove", "delete", "hatao")) else "add_window"
    if "door" in low or "darwaza" in low:
        return "remove_door" if any(x in low for x in ("remove", "delete", "hatao")) else "add_door"
    if any(k in low for k in ("move", "shift", "le jao")):
        return "move_room"
    if any(k in low for k in ("wider", "bada", "chota", "bigger", "smaller", "resize", "increase", "decrease", "ft", "feet")):
        return "resize_room"
    models = get_models()
    return str(models["intent_clf"].predict([message])[0])


def _try_llm_parse(message: str, plan: dict[str, Any]) -> dict[str, Any] | None:
    if not settings.anthropic_api_key:
        return None
    rooms_summary = [
        {"floor": fl["level"], "name": r["name"], "type": r["type"], "w": r["w"], "h": r["h"]}
        for fl in plan.get("floors", [])
        for r in fl.get("rooms", [])
    ]
    prompt = (
        "Extract a structured floorplan edit JSON from user message. "
        f"Current rooms: {json.dumps(rooms_summary)}. "
        f"User message: {message!r}. "
        "Return ONLY valid JSON with keys: intent (one of resize_room, rename_room, swap_rooms, "
        "add_window, remove_window, add_door, remove_door, merge_rooms, split_room, move_room, "
        "add_floor, ask_info, redraw_major), target_room, secondary_room, delta_ft, new_name, zone."
    )
    try:
        resp = httpx.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": settings.anthropic_api_key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": "claude-3-5-haiku-latest",
                "max_tokens": 220,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=6.0,
        )
        if resp.status_code == 200:
            txt = resp.json()["content"][0]["text"]
            match = re.search(r"\{.*\}", txt, re.DOTALL)
            if match:
                return json.loads(match.group(0))
    except Exception:
        return None
    return None


def run_copilot(plan: dict[str, Any], message: str) -> dict[str, Any]:
    llm_hint = _try_llm_parse(message, plan)
    intent = (llm_hint or {}).get("intent") or _classify_intent(message)
    updated = copy.deepcopy(plan)
    low = message.lower()
    facing = str(updated.get("plot", {}).get("facing", "E"))
    floors_n = len(updated.get("floors", []))

    if intent == "redraw_major":
        return {
            "reply": "That change requires regenerating the whole layout (10 credits). Click 'Confirm Redraw' or use Generate Plan to rebuild.",
            "updated_plan": None,
            "needs_redraw": True,
            "credits_used": 0,
            "intent": intent,
        }

    if intent == "ask_info":
        bundle = evaluate_plan_bundle(updated)
        found = _find_room(updated, message)
        if found:
            fl, r = found
            reply = (
                f"{r['name']} (Floor {fl['level']}) is {r['w']} × {r['h']} ft "
                f"({r['area']} sq ft)."
            )
        else:
            m = bundle["compliance"]["metrics"]
            reply = (
                f"Built-up area: {m['total_built_up']} sq ft, Ground coverage: {m['ground_coverage_pct']}%, "
                f"Score: {bundle['score']}/100, Vastu: {bundle['vastu']['score']}/100, "
                f"Est. Cost: ₹{bundle['cost']['total_inr']:,.0f}."
            )
        return {
            "reply": reply,
            "updated_plan": None,
            "needs_redraw": False,
            "credits_used": 0,
            "intent": intent,
            "compliance": bundle["compliance"],
            "vastu": bundle["vastu"],
            "cost": bundle["cost"],
        }

    # Mutating intents (cost = 1 credit)
    if intent == "resize_room":
        found = _find_room(updated, message)
        if not found:
            raise ValueError("Could not identify which room to resize.")
        fl, r = found
        nums = re.findall(r"[-+]?\d*\.?\d+", low)
        delta = float(nums[0]) if nums else 2.0
        if any(k in low for k in ("smaller", "shrink", "chota", "reduce", "decrease")):
            delta = -abs(delta)
        if any(k in low for k in ("deep", "longer", "length", "height", "lamba")):
            r["h"] = round(max(4.0, r["h"] + delta), 2)
        else:
            r["w"] = round(max(4.0, r["w"] + delta), 2)
        r["area"] = round(r["w"] * r["h"], 1)
        rebuild_floor_walls(fl, facing, floors_n)
        bundle = evaluate_plan_bundle(updated)
        return {
            "reply": f"Resized {r['name']} to {r['w']} × {r['h']} ft ({r['area']} sq ft).",
            "updated_plan": bundle["plan"],
            "needs_redraw": False,
            "credits_used": 1,
            "intent": intent,
            "compliance": bundle["compliance"],
            "vastu": bundle["vastu"],
            "cost": bundle["cost"],
        }

    if intent == "rename_room":
        found = _find_room(updated, message)
        if not found:
            raise ValueError("Specify which room you want to rename.")
        fl, r = found
        m = re.search(r"(?:to|as|naam)\s+([a-zA-Z0-9\s]{2,28})$", message.strip(), re.IGNORECASE)
        new_name = (llm_hint or {}).get("new_name") or (m.group(1).strip().title() if m else "Studio Room")
        old_name = r["name"]
        r["name"] = new_name
        bundle = evaluate_plan_bundle(updated)
        return {
            "reply": f"Renamed '{old_name}' to '{new_name}'.",
            "updated_plan": bundle["plan"],
            "needs_redraw": False,
            "credits_used": 1,
            "intent": intent,
            "compliance": bundle["compliance"],
            "vastu": bundle["vastu"],
            "cost": bundle["cost"],
        }

    if intent == "swap_rooms":
        pair = _find_two_rooms(updated, message)
        if not pair:
            raise ValueError("Please name two rooms on the same floor to swap.")
        fl, r1, r2 = pair
        for k in ("x", "y", "w", "h", "area"):
            r1[k], r2[k] = r2[k], r1[k]
        rebuild_floor_walls(fl, facing, floors_n)
        bundle = evaluate_plan_bundle(updated)
        return {
            "reply": f"Swapped {r1['name']} and {r2['name']} positions.",
            "updated_plan": bundle["plan"],
            "needs_redraw": False,
            "credits_used": 1,
            "intent": intent,
            "compliance": bundle["compliance"],
            "vastu": bundle["vastu"],
            "cost": bundle["cost"],
        }

    if intent in ("add_window", "remove_window"):
        found = _find_room(updated, message)
        fl, r = found if found else (updated["floors"][0], updated["floors"][0]["rooms"][0])
        walls = fl.get("walls", [])
        if intent == "add_window":
            # Find wall bordering room
            target_wi = 0
            for wi, w in enumerate(walls):
                mx, my = (w["x1"] + w["x2"]) / 2.0, (w["y1"] + w["y2"]) / 2.0
                if r["x"] - 0.5 <= mx <= r["x"] + r["w"] + 0.5 and r["y"] - 0.5 <= my <= r["y"] + r["h"] + 0.5:
                    target_wi = wi
                    if w["external"]:
                        break
            idx = len(fl["windows"]) + 1
            fl["windows"].append(
                {"id": f"w{idx}", "mark": f"W{idx}", "wall": target_wi, "pos": 0.5, "w": 4.0, "h": 4.5, "sill": 3.0}
            )
            msg = f"Added window W{idx} to {r['name']}."
        else:
            if not fl.get("windows"):
                raise ValueError("No windows to remove on this floor.")
            removed = fl["windows"].pop()
            msg = f"Removed window {removed.get('mark', '')}."
        bundle = evaluate_plan_bundle(updated)
        return {
            "reply": msg,
            "updated_plan": bundle["plan"],
            "needs_redraw": False,
            "credits_used": 1,
            "intent": intent,
            "compliance": bundle["compliance"],
            "vastu": bundle["vastu"],
            "cost": bundle["cost"],
        }

    if intent in ("add_door", "remove_door"):
        found = _find_room(updated, message)
        fl, r = found if found else (updated["floors"][0], updated["floors"][0]["rooms"][0])
        walls = fl.get("walls", [])
        if intent == "add_door":
            target_wi = 0
            for wi, w in enumerate(walls):
                mx, my = (w["x1"] + w["x2"]) / 2.0, (w["y1"] + w["y2"]) / 2.0
                if r["x"] - 0.5 <= mx <= r["x"] + r["w"] + 0.5 and r["y"] - 0.5 <= my <= r["y"] + r["h"] + 0.5:
                    target_wi = wi
                    break
            idx = len(fl["doors"]) + 1
            fl["doors"].append(
                {"id": f"d{idx}", "mark": f"D{idx}", "wall": target_wi, "pos": 0.5, "w": 3.0, "h": 7.0, "swing": "in-left"}
            )
            msg = f"Added door D{idx} to {r['name']}."
        else:
            if len(fl.get("doors", [])) <= 1:
                raise ValueError("Cannot remove the last remaining door.")
            removed = fl["doors"].pop()
            msg = f"Removed door {removed.get('mark', '')}."
        bundle = evaluate_plan_bundle(updated)
        return {
            "reply": msg,
            "updated_plan": bundle["plan"],
            "needs_redraw": False,
            "credits_used": 1,
            "intent": intent,
            "compliance": bundle["compliance"],
            "vastu": bundle["vastu"],
            "cost": bundle["cost"],
        }

    if intent == "merge_rooms":
        pair = _find_two_rooms(updated, message)
        if not pair:
            raise ValueError("Name two rooms on the same floor to merge.")
        fl, r1, r2 = pair
        nx = min(r1["x"], r2["x"])
        ny = min(r1["y"], r2["y"])
        nx2 = max(r1["x"] + r1["w"], r2["x"] + r2["w"])
        ny2 = max(r1["y"] + r1["h"], r2["y"] + r2["h"])
        r1["x"], r1["y"], r1["w"], r1["h"] = round(nx, 2), round(ny, 2), round(nx2 - nx, 2), round(ny2 - ny, 2)
        r1["area"] = round(r1["w"] * r1["h"], 1)
        r1["name"] = f"{r1['name']} & {r2['name']}"
        fl["rooms"] = [r for r in fl["rooms"] if r["id"] != r2["id"]]
        rebuild_floor_walls(fl, facing, floors_n)
        bundle = evaluate_plan_bundle(updated)
        return {
            "reply": f"Merged into '{r1['name']}' ({r1['area']} sq ft).",
            "updated_plan": bundle["plan"],
            "needs_redraw": False,
            "credits_used": 1,
            "intent": intent,
            "compliance": bundle["compliance"],
            "vastu": bundle["vastu"],
            "cost": bundle["cost"],
        }

    if intent == "split_room":
        found = _find_room(updated, message)
        if not found:
            raise ValueError("Specify which room to split.")
        fl, r = found
        new_id = f"r_{len(fl['rooms']) + 10}"
        if r["w"] >= r["h"]:
            half = round(r["w"] / 2.0, 2)
            r["w"] = half
            r["area"] = round(half * r["h"], 1)
            new_room = {
                "id": new_id,
                "type": "study",
                "name": f"{r['name']} Annex",
                "x": round(r["x"] + half, 2),
                "y": r["y"],
                "w": half,
                "h": r["h"],
                "area": r["area"],
            }
        else:
            half = round(r["h"] / 2.0, 2)
            r["h"] = half
            r["area"] = round(r["w"] * half, 1)
            new_room = {
                "id": new_id,
                "type": "study",
                "name": f"{r['name']} Annex",
                "x": r["x"],
                "y": round(r["y"] + half, 2),
                "w": r["w"],
                "h": half,
                "area": r["area"],
            }
        fl["rooms"].append(new_room)
        rebuild_floor_walls(fl, facing, floors_n)
        bundle = evaluate_plan_bundle(updated)
        return {
            "reply": f"Split {r['name']} into two zones ({r['w']}×{r['h']} ft each).",
            "updated_plan": bundle["plan"],
            "needs_redraw": False,
            "credits_used": 1,
            "intent": intent,
            "compliance": bundle["compliance"],
            "vastu": bundle["vastu"],
            "cost": bundle["cost"],
        }

    if intent == "move_room":
        found = _find_room(updated, message)
        if not found:
            raise ValueError("Specify which room to move.")
        fl, r = found
        pw = float(updated["plot"]["w"])
        pd = float(updated["plot"]["d"])
        # Find nearest room in target compass quadrant and swap if available, else nudge
        target_x, target_y = pw / 2.0, pd / 2.0
        if "north" in low or "ne" in low or "nw" in low:
            target_y = pd * 0.2
        if "south" in low or "se" in low or "sw" in low:
            target_y = pd * 0.8
        if "east" in low or "ne" in low or "se" in low:
            target_x = pw * 0.8
        if "west" in low or "nw" in low or "sw" in low:
            target_x = pw * 0.2
        other = min(
            [rm for rm in fl["rooms"] if rm["id"] != r["id"]],
            key=lambda rm: ((rm["x"] + rm["w"] / 2.0) - target_x) ** 2 + ((rm["y"] + rm["h"] / 2.0) - target_y) ** 2,
            default=None,
        )
        if other:
            for k in ("x", "y", "w", "h", "area"):
                r[k], other[k] = other[k], r[k]
            rebuild_floor_walls(fl, facing, floors_n)
        bundle = evaluate_plan_bundle(updated)
        return {
            "reply": f"Moved {r['name']} toward the requested zone.",
            "updated_plan": bundle["plan"],
            "needs_redraw": False,
            "credits_used": 1,
            "intent": intent,
            "compliance": bundle["compliance"],
            "vastu": bundle["vastu"],
            "cost": bundle["cost"],
        }

    if intent == "add_floor":
        if len(updated["floors"]) >= 3:
            raise ValueError("Maximum 3 floors supported.")
        base = copy.deepcopy(updated["floors"][-1])
        new_lvl = len(updated["floors"])
        base["level"] = new_lvl
        for r in base["rooms"]:
            if not r["name"].endswith(f"F{new_lvl}"):
                r["name"] = f"{r['name']} F{new_lvl}"
        updated["floors"].append(base)
        if not updated["floors"][-2].get("stairs"):
            stair_room = next((rm for rm in updated["floors"][-2]["rooms"] if rm.get("type") == "staircase"), None)
            if stair_room:
                updated["floors"][-2]["stairs"] = {
                    "type": "L",
                    "x": stair_room["x"],
                    "y": stair_room["y"],
                    "w": stair_room["w"],
                    "h": stair_room["h"],
                    "risers": 17,
                    "tread": 10.5,
                }
            else:
                r0 = next((rm for rm in updated["floors"][-2]["rooms"] if rm.get("type") == "living"), updated["floors"][-2]["rooms"][0])
                updated["floors"][-2]["stairs"] = {
                    "type": "L",
                    "x": round(r0["x"], 2),
                    "y": round(r0["y"], 2),
                    "w": min(6.5, round(r0["w"] * 0.45, 2)),
                    "h": min(9.0, round(r0["h"] * 0.65, 2)),
                    "risers": 17,
                    "tread": 10.5,
                }
        bundle = evaluate_plan_bundle(updated)
        return {
            "reply": f"Added Floor {new_lvl} and staircase access.",
            "updated_plan": bundle["plan"],
            "needs_redraw": False,
            "credits_used": 1,
            "intent": intent,
            "compliance": bundle["compliance"],
            "vastu": bundle["vastu"],
            "cost": bundle["cost"],
        }

    raise ValueError("Try commands like: 'make kitchen 2 ft wider', 'swap kitchen and dining', 'rename study to office', or 'how big is master bedroom'.")
