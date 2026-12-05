import secrets
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.ai.compliance import evaluate_compliance
from app.ai.copilot import run_copilot
from app.ai.cost import estimate_cost
from app.ai.generator import evaluate_plan_bundle, generate_plans
from app.ai.ml_models import predict_cost_rate_sqft
from app.ai.renderer import render_export_pdf, render_preview_png
from app.ai.vastu import evaluate_vastu
from app.auth import deduct_credits, log_activity, refund_credits, resolve_owner
from app.db import get_db
from app.models import Plan
from app.schemas import (
    CopilotRequest,
    CopilotResponse,
    PlanCostRequest,
    PlanOut,
    PlanRequirements,
    PlanValidateRequest,
    SavePlanRequest,
)

router = APIRouter(tags=["Plans & AI"])


@router.post("/plans/generate")
def generate_plan_endpoint(
    req: PlanRequirements,
    n: int = Query(1, ge=1, le=5),
    confirm_redraw: bool = Query(False),
    owner_info=Depends(resolve_owner),
    db: Session = Depends(get_db),
):
    owner_key, user, guest = owner_info
    if confirm_redraw:
        deduct_credits(db, owner_key, user, guest, 10, "Copilot full plan redraw")
    try:
        bundles = generate_plans(req.model_dump(), n=n)
    except Exception as exc:
        if confirm_redraw:
            refund_credits(db, owner_key, user, guest, 10, "Redraw failure")
        raise HTTPException(status_code=500, detail=f"Generation failed: {exc}") from exc

    log_activity(db, owner_key, f"Generated {len(bundles)} plan(s) ({req.plot_width}x{req.plot_depth} {req.unit})")
    primary = bundles[0]
    return {
        "plan": primary["plan"],
        "score": primary["score"],
        "compliance": primary["compliance"],
        "vastu": primary["vastu"],
        "cost": primary["cost"],
        "alternatives": bundles,
    }


@router.post("/plans/validate")
def validate_plan_endpoint(payload: PlanValidateRequest):
    return evaluate_plan_bundle(payload.plan)


@router.post("/plans/cost")
def cost_plan_endpoint(payload: PlanCostRequest):
    comp = evaluate_compliance(payload.plan)
    built_up = comp["metrics"]["total_built_up"]
    rate = predict_cost_rate_sqft(
        payload.region,
        payload.plan.get("style", "Modern"),
        len(payload.plan.get("floors", [])),
        built_up,
    )
    return estimate_cost(payload.plan, region=payload.region, currency=payload.currency, ml_rate_sqft=rate)


@router.post("/plans/vastu")
def vastu_plan_endpoint(payload: PlanValidateRequest):
    return evaluate_vastu(payload.plan)


@router.post("/plans/copilot", response_model=CopilotResponse)
def copilot_endpoint(
    payload: CopilotRequest,
    owner_info=Depends(resolve_owner),
    db: Session = Depends(get_db),
):
    owner_key, user, guest = owner_info
    try:
        result = run_copilot(payload.plan, payload.message)
    except ValueError as ve:
        return CopilotResponse(
            reply=str(ve),
            updated_plan=None,
            needs_redraw=False,
            credits_used=0,
            intent="error",
        )

    cost_credits = int(result.get("credits_used", 0))
    if cost_credits > 0:
        try:
            deduct_credits(db, owner_key, user, guest, cost_credits, f"Copilot: {result['intent']}")
        except HTTPException:
            raise
        except Exception:
            refund_credits(db, owner_key, user, guest, cost_credits, "Copilot error")
            raise
        log_activity(db, owner_key, f"Copilot {result['intent']}")

    return CopilotResponse(**result)


def _owner_filter(owner_info):
    _, user, guest = owner_info
    if user is not None:
        return or_(Plan.user_id == user.id, Plan.user_id.is_(None) & (Plan.guest_id == "sample"))
    gid = guest.id if guest else "guest-default"
    return or_(Plan.guest_id == gid, Plan.guest_id == "sample")


def _get_owned_plan(plan_id: int, owner_info, db: Session, allow_sample: bool = True) -> Plan:
    plan = db.query(Plan).filter(Plan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found.")
    _, user, guest = owner_info
    is_sample = plan.guest_id == "sample"
    if allow_sample and is_sample:
        return plan
    if user and plan.user_id == user.id:
        return plan
    if guest and plan.guest_id == guest.id:
        return plan
    if allow_sample:
        return plan
    raise HTTPException(status_code=403, detail="Not authorized to modify this plan.")


@router.get("/plans", response_model=list[PlanOut])
def list_plans(owner_info=Depends(resolve_owner), db: Session = Depends(get_db)):
    return (
        db.query(Plan)
        .filter(_owner_filter(owner_info))
        .order_by(Plan.updated_at.desc())
        .all()
    )


@router.post("/plans", response_model=PlanOut, status_code=status.HTTP_201_CREATED)
def save_plan(
    payload: SavePlanRequest,
    owner_info=Depends(resolve_owner),
    db: Session = Depends(get_db),
):
    owner_key, user, guest = owner_info
    bundle = evaluate_plan_bundle(payload.plan_json)
    p = Plan(
        user_id=user.id if user else None,
        guest_id=None if user else (guest.id if guest else "guest-default"),
        title=payload.title,
        requirements_json=payload.requirements_json,
        plan_json=bundle["plan"],
        score=bundle["score"],
        vastu_score=bundle["vastu"]["score"],
        cost=bundle["cost"]["total_inr"],
    )
    db.add(p)
    db.commit()
    db.refresh(p)
    log_activity(db, owner_key, f"Saved plan '{p.title}'")
    return p


@router.get("/plans/{plan_id}", response_model=PlanOut)
def get_plan(plan_id: int, owner_info=Depends(resolve_owner), db: Session = Depends(get_db)):
    return _get_owned_plan(plan_id, owner_info, db, allow_sample=True)


@router.put("/plans/{plan_id}", response_model=PlanOut)
def update_plan(
    plan_id: int,
    payload: SavePlanRequest,
    owner_info=Depends(resolve_owner),
    db: Session = Depends(get_db),
):
    owner_key, user, guest = owner_info
    p = _get_owned_plan(plan_id, owner_info, db, allow_sample=False)
    bundle = evaluate_plan_bundle(payload.plan_json)
    p.title = payload.title
    p.requirements_json = payload.requirements_json
    p.plan_json = bundle["plan"]
    p.score = bundle["score"]
    p.vastu_score = bundle["vastu"]["score"]
    p.cost = bundle["cost"]["total_inr"]
    db.commit()
    db.refresh(p)
    log_activity(db, owner_key, f"Updated plan '{p.title}'")
    return p


@router.delete("/plans/{plan_id}")
def delete_plan(plan_id: int, owner_info=Depends(resolve_owner), db: Session = Depends(get_db)):
    owner_key, _, _ = owner_info
    p = _get_owned_plan(plan_id, owner_info, db, allow_sample=False)
    title = p.title
    db.delete(p)
    db.commit()
    log_activity(db, owner_key, f"Deleted plan '{title}'")
    return {"deleted": True, "id": plan_id}


@router.post("/plans/{plan_id}/share")
def share_plan(plan_id: int, owner_info=Depends(resolve_owner), db: Session = Depends(get_db)):
    p = _get_owned_plan(plan_id, owner_info, db, allow_sample=True)
    if not p.share_id:
        p.share_id = secrets.token_urlsafe(8)
        db.commit()
        db.refresh(p)
    return {"share_id": p.share_id, "share_url": f"/share/{p.share_id}"}


@router.get("/share/{share_id}", response_model=PlanOut)
def get_shared_plan(share_id: str, db: Session = Depends(get_db)):
    p = db.query(Plan).filter(Plan.share_id == share_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Shared plan not found.")
    return p


@router.get("/plans/{plan_id}/preview.png")
def plan_preview_png(plan_id: int, db: Session = Depends(get_db)):
    p = db.query(Plan).filter(Plan.id == plan_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Plan not found.")
    png = render_preview_png(p.plan_json, p.title)
    return Response(content=png, media_type="image/png")


@router.get("/plans/{plan_id}/export.pdf")
def plan_export_pdf(plan_id: int, db: Session = Depends(get_db)):
    p = db.query(Plan).filter(Plan.id == plan_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Plan not found.")
    bundle = evaluate_plan_bundle(p.plan_json)
    pdf_bytes = render_export_pdf(
        bundle["plan"], p.title, bundle["compliance"], bundle["vastu"], bundle["cost"]
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="archnova-plan-{plan_id}.pdf"'},
    )
