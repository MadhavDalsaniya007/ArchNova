import time
from app.ai.compliance import buildable_box, evaluate_compliance
from app.ai.copilot import run_copilot
from app.ai.generator import generate_plans


def test_generator_validity_and_speed():
    req = {
        "plot_width": 30,
        "plot_depth": 50,
        "unit": "ft",
        "facing": "E",
        "floors": 2,
        "bedrooms": 3,
        "bathrooms": 3,
        "kitchen_type": "closed",
        "living_dining": "separate",
        "pooja": True,
        "study": False,
        "balcony": True,
        "parking": 1,
        "garden": True,
        "style": "Modern",
        "vastu": True,
    }
    t0 = time.perf_counter()
    bundles = generate_plans(req, n=3, candidates_count=205)
    elapsed = time.perf_counter() - t0
    assert elapsed < 3.0, f"Generation took {elapsed:.2f}s (>3s)"
    assert len(bundles) == 3

    for b in bundles:
        plan = b["plan"]
        bx0, by0, bx1, by1 = buildable_box(plan["plot"])
        for fl in plan["floors"]:
            rooms = fl["rooms"]
            assert len(rooms) > 0
            for r in rooms:
                assert r["x"] >= bx0 - 0.2
                assert r["y"] >= by0 - 0.2
                assert r["x"] + r["w"] <= bx1 + 0.2
                assert r["y"] + r["h"] <= by1 + 0.2
            for i in range(len(rooms)):
                for j in range(i + 1, len(rooms)):
                    a, c = rooms[i], rooms[j]
                    ox = min(a["x"] + a["w"], c["x"] + c["w"]) - max(a["x"], c["x"])
                    oy = min(a["y"] + a["h"], c["y"] + c["h"]) - max(a["y"], c["y"])
                    assert not (ox > 0.25 and oy > 0.25), f"Overlap {a['name']} & {c['name']}"


def test_compliance_rules_and_copilot():
    req = {"plot_width": 40, "plot_depth": 60, "unit": "ft", "facing": "N", "floors": 1, "bedrooms": 2, "bathrooms": 2}
    bundle = generate_plans(req, n=1, candidates_count=40)[0]
    comp = evaluate_compliance(bundle["plan"])
    assert comp["score"] > 50
    codes = {c["code"] for c in comp["checks"]}
    assert {"SETBACK", "OVERLAP", "COVERAGE", "FAR", "VENTILATION"}.issubset(codes)

    res = run_copilot(bundle["plan"], "make kitchen 2 ft wider")
    assert res["credits_used"] == 1
    assert res["updated_plan"] is not None

    res_redraw = run_copilot(bundle["plan"], "make it 3 bhk")
    assert res_redraw["needs_redraw"] is True


def test_multifloor_staircase_alignment_and_isolation():
    for facing in ("N", "E", "S", "W"):
        for floors in (2, 3):
            req = {
                "plot_width": 35,
                "plot_depth": 50,
                "unit": "ft",
                "facing": facing,
                "floors": floors,
                "bedrooms": 4,
                "bathrooms": 3,
                "parking": 1,
                "vastu": True,
            }
            bundle = generate_plans(req, n=1, candidates_count=60)[0]
            plan = bundle["plan"]
            assert len(plan["floors"]) == floors

            stair_boxes = []
            for idx, fl in enumerate(plan["floors"]):
                stair_rooms = [r for r in fl["rooms"] if r["type"] == "staircase"]
                assert len(stair_rooms) == 1, f"Expected 1 staircase room on floor {idx}"
                sr = stair_rooms[0]
                stair_boxes.append((sr["x"], sr["y"], sr["w"], sr["h"]))

                if idx < floors - 1:
                    st = fl["stairs"]
                    assert st is not None
                    assert (st["x"], st["y"], st["w"], st["h"]) == (sr["x"], sr["y"], sr["w"], sr["h"])
                else:
                    assert fl["stairs"] is None

                # Ensure staircase connects to living/dining via at least one door
                walls = fl["walls"]
                stair_connected_to_living = False
                for d in fl["doors"]:
                    w = walls[d["wall"]]
                    mx = (w["x1"] + w["x2"]) / 2.0
                    my = (w["y1"] + w["y2"]) / 2.0
                    touches_stair = (
                        sr["x"] - 0.15 <= mx <= sr["x"] + sr["w"] + 0.15
                        and sr["y"] - 0.15 <= my <= sr["y"] + sr["h"] + 0.15
                    )
                    if touches_stair:
                        for lr in fl["rooms"]:
                            if lr["type"] in ("living", "dining", "corridor"):
                                if (
                                    lr["x"] - 0.15 <= mx <= lr["x"] + lr["w"] + 0.15
                                    and lr["y"] - 0.15 <= my <= lr["y"] + lr["h"] + 0.15
                                ):
                                    stair_connected_to_living = True
                assert stair_connected_to_living, f"Staircase not connected to living/hallway on floor {idx} facing {facing}"

                # Ensure no non-staircase room overlaps the staircase room
                for r in fl["rooms"]:
                    if r["id"] == sr["id"]:
                        continue
                    ox = min(r["x"] + r["w"], sr["x"] + sr["w"]) - max(r["x"], sr["x"])
                    oy = min(r["y"] + r["h"], sr["y"] + sr["h"]) - max(r["y"], sr["y"])
                    assert not (ox > 0.2 and oy > 0.2), f"Room {r['name']} overlaps staircase"

            # Stairwell must be vertically aligned across all floors
            assert len(set(stair_boxes)) == 1, f"Stairwell shifted across floors: {stair_boxes}"


def test_50x50_2d_zoning_proportions_and_vastu():
    req = {
        "plot_width": 50,
        "plot_depth": 50,
        "unit": "ft",
        "facing": "E",
        "floors": 2,
        "bedrooms": 3,
        "bathrooms": 3,
        "kitchen_type": "closed",
        "living_dining": "combined",
        "parking": 1,
        "style": "Traditional",
        "pooja": True,
        "study": False,
        "balcony": True,
        "garden": True,
        "vastu": True,
        "setbacks": {"f": 5, "r": 4, "l": 4, "rt": 4},
    }
    bundle = generate_plans(req, n=1, candidates_count=80)[0]
    assert bundle["vastu"]["score"] >= 70.0
    assert bundle["compliance"]["score"] >= 90.0
    for fl in bundle["plan"]["floors"]:
        for r in fl["rooms"]:
            if r["type"] == "bathroom":
                assert r["area"] <= 75.0, f"Bathroom too large: {r}"
            if r["type"] == "kitchen":
                assert r["area"] <= 180.0, f"Kitchen too large: {r}"
