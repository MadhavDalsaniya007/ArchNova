from collections import defaultdict
from fastapi import APIRouter, Depends
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.ai.compliance import evaluate_compliance
from app.ai.cost import estimate_cost
from app.auth import resolve_owner
from app.db import get_db
from app.models import Activity, Plan

router = APIRouter(tags=["Dashboard"])


@router.get("/dashboard/stats")
def dashboard_stats(owner_info=Depends(resolve_owner), db: Session = Depends(get_db)):
    owner_key, user, guest = owner_info
    credits = user.credits if user else (guest.credits if guest else 20)

    if user is not None:
        plans = (
            db.query(Plan)
            .filter(or_(Plan.user_id == user.id, Plan.guest_id == "sample"))
            .order_by(Plan.updated_at.desc())
            .all()
        )
    else:
        gid = guest.id if guest else "guest-default"
        plans = (
            db.query(Plan)
            .filter(or_(Plan.guest_id == gid, Plan.guest_id == "sample"))
            .order_by(Plan.updated_at.desc())
            .all()
        )

    total_plans = len(plans)
    avg_score = round(sum(p.score for p in plans) / max(total_plans, 1), 1)
    avg_vastu = round(sum(p.vastu_score for p in plans) / max(total_plans, 1), 1)

    room_areas: dict[str, float] = defaultdict(float)
    floor_areas: dict[str, float] = defaultdict(float)
    cost_sqft_vals = []
    coverage_vals = []
    far_vals = []

    latest_cost_breakdown = []
    latest_radar = []

    for idx, p in enumerate(plans):
        pj = p.plan_json or {}
        comp = evaluate_compliance(pj)
        built_up = max(comp["metrics"]["total_built_up"], 1.0)
        cost_sqft_vals.append(p.cost / built_up)
        coverage_vals.append(comp["metrics"]["ground_coverage_pct"])
        far_vals.append(comp["metrics"]["far"])

        for fl in pj.get("floors", []):
            fl_key = f"Floor {fl.get('level', 0)}"
            for r in fl.get("rooms", []):
                area = float(r.get("area", r.get("w", 0) * r.get("h", 0)))
                room_areas[r.get("type", "other")] += area
                floor_areas[fl_key] += area

        if idx == 0:
            c = estimate_cost(pj)
            latest_cost_breakdown = c["breakdown"]
            checks = comp["checks"]
            status_pts = {"pass": 100, "warn": 65, "fail": 25}
            latest_radar = [
                {"metric": ck["code"], "score": status_pts.get(ck["status"], 50)}
                for ck in checks[:6]
            ]

    avg_cost_sqft = round(sum(cost_sqft_vals) / max(len(cost_sqft_vals), 1), 0)
    avg_coverage = round(sum(coverage_vals) / max(len(coverage_vals), 1), 1)
    avg_far = round(sum(far_vals) / max(len(far_vals), 1), 2)

    acts = (
        db.query(Activity)
        .filter(Activity.owner == owner_key)
        .order_by(Activity.created_at.asc())
        .limit(30)
        .all()
    )
    daily_counts: dict[str, int] = defaultdict(int)
    for a in acts:
        day = a.created_at.strftime("%b %d")
        daily_counts[day] += 1
    activity_series = [{"day": d, "actions": c} for d, c in daily_counts.items()]
    if not activity_series:
        activity_series = [{"day": "Today", "actions": total_plans}]

    return {
        "kpis": {
            "total_plans": total_plans,
            "avg_score": avg_score,
            "avg_vastu": avg_vastu,
            "avg_cost_sqft": avg_cost_sqft,
            "avg_coverage_pct": avg_coverage,
            "avg_far": avg_far,
            "credits": credits,
        },
        "area_by_room": [
            {"name": k.replace("_", " ").title(), "value": round(v, 1)}
            for k, v in room_areas.items()
        ],
        "floor_wise_area": [
            {"floor": k, "area": round(v, 1)}
            for k, v in sorted(floor_areas.items())
        ],
        "cost_breakdown": latest_cost_breakdown,
        "compliance_radar": latest_radar,
        "activity_series": activity_series,
    }
