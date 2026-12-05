from typing import Any

# Compass North is top (y=0), South is bottom (y=d), West is left (x=0), East is right (x=w)
VASTU_IDEAL_ZONES: dict[str, list[str]] = {
    "pooja": ["NE", "N", "E"],
    "kitchen": ["SE", "NW"],
    "master_bedroom": ["SW", "S", "W"],
    "bedroom": ["NW", "W", "S", "NE"],
    "bathroom": ["NW", "W", "S"],
    "living": ["NE", "N", "E", "C"],
    "dining": ["W", "E", "S", "NW"],
    "study": ["NE", "N", "E", "W"],
    "parking": ["NW", "SE", "N", "E"],
    "balcony": ["N", "E", "NE"],
    "utility": ["NW", "SE", "W"],
    "staircase": ["SW", "S", "W", "NW", "SE"],
}

VASTU_AVOID_ZONES: dict[str, list[str]] = {
    "kitchen": ["NE", "SW"],
    "bathroom": ["NE", "SW", "C"],
    "master_bedroom": ["NE", "SE"],
    "pooja": ["S", "SW", "SE"],
    "staircase": ["NE", "C"],
}

ENTRANCE_PREF: dict[str, list[str]] = {
    "N": ["N", "NE"],
    "E": ["E", "NE"],
    "S": ["S", "SE"],
    "W": ["W", "NW"],
}


def point_to_zone(cx: float, cy: float, plot_w: float, plot_d: float) -> str:
    nx = cx / max(plot_w, 1e-6)
    ny = cy / max(plot_d, 1e-6)
    col = "W" if nx < 0.36 else ("E" if nx > 0.64 else "C")
    row = "N" if ny < 0.36 else ("S" if ny > 0.64 else "C")
    if row == "C" and col == "C":
        return "C"
    if row == "C":
        return col
    if col == "C":
        return row
    return f"{row}{col}"


def evaluate_vastu(plan: dict[str, Any]) -> dict[str, Any]:
    plot = plan.get("plot", {})
    pw = float(plot.get("w", 30))
    pd = float(plot.get("d", 50))
    facing = str(plot.get("facing", "E")).upper()

    room_checks = []
    total_pts = 0.0
    max_pts = 0.0
    suggestions = []

    for floor in plan.get("floors", []):
        lvl = floor.get("level", 0)
        for room in floor.get("rooms", []):
            rtype = room.get("type", "bedroom")
            if rtype in ("corridor", "terrace"):
                continue
            cx = float(room.get("x", 0)) + float(room.get("w", 0)) / 2.0
            cy = float(room.get("y", 0)) + float(room.get("h", 0)) / 2.0
            zone = point_to_zone(cx, cy, pw, pd)
            ideal = VASTU_IDEAL_ZONES.get(rtype, ["N", "E", "W", "S", "C"])
            avoid = VASTU_AVOID_ZONES.get(rtype, [])

            weight = 2.0 if rtype in ("kitchen", "master_bedroom", "pooja", "living") else 1.0
            max_pts += weight * 100.0

            if zone in ideal:
                status = "ideal"
                pts = 100.0
            elif zone in avoid:
                status = "violation"
                pts = 25.0
                suggestions.append(
                    f"Floor {lvl}: Move {room.get('name', rtype)} from {zone} toward {', '.join(ideal[:2])}."
                )
            else:
                status = "acceptable"
                pts = 72.0

            total_pts += pts * weight
            room_checks.append(
                {
                    "floor": lvl,
                    "room_id": room.get("id"),
                    "name": room.get("name", rtype),
                    "type": rtype,
                    "zone": zone,
                    "ideal_zones": ideal,
                    "status": status,
                    "cx": round(cx, 2),
                    "cy": round(cy, 2),
                }
            )

    # Facing bonus
    facing_ok = facing in ("N", "E", "NE")
    max_pts += 100.0
    total_pts += 100.0 if facing_ok else 78.0
    if not facing_ok:
        suggestions.append(
            f"{facing}-facing plot: Place main entrance door in {ENTRANCE_PREF.get(facing, [facing])[0]} quadrant."
        )

    score = round(min(100.0, max(0.0, (total_pts / max(max_pts, 1.0)) * 100.0)), 1)
    if not suggestions:
        suggestions.append("Excellent directional alignment across all primary Vastu zones.")

    return {
        "score": score,
        "facing": facing,
        "rooms": room_checks,
        "suggestions": suggestions[:6],
        "zones": ["NW", "N", "NE", "W", "C", "E", "SW", "S", "SE"],
    }
