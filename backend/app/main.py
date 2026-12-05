from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.ai.generator import generate_plans
from app.ai.ml_models import get_models
from app.auth import hash_password
from app.config import settings
from app.db import Base, SessionLocal, engine, ensure_database_exists
from app.models import Plan, User
from app.routers import auth, dashboard, plans


def _seed_initial_data(db: Session) -> None:
    demo = db.query(User).filter(User.email == "demo@archnova.com").first()
    if not demo:
        demo = User(
            name="ArchNova Demo Architect",
            email="demo@archnova.com",
            password_hash=hash_password("demo123"),
            credits=20,
        )
        db.add(demo)
        db.commit()
        db.refresh(demo)

    existing_samples = {p.share_id: p for p in db.query(Plan).filter(Plan.guest_id == "sample").all()}
    samples = [
        {
            "title": "Terracotta Courtyard 2BHK (30×50 E)",
            "share_id": "sample3050",
            "req": {
                "plot_width": 30,
                "plot_depth": 50,
                "unit": "ft",
                "facing": "E",
                "floors": 1,
                "bedrooms": 2,
                "bathrooms": 2,
                "kitchen_type": "closed",
                "living_dining": "combined",
                "pooja": True,
                "study": False,
                "balcony": False,
                "parking": 1,
                "garden": True,
                "style": "Modern",
                "vastu": True,
            },
        },
        {
            "title": "Sovereign Villa 3BHK Duplex (40×60 N)",
            "share_id": "sample4060",
            "req": {
                "plot_width": 40,
                "plot_depth": 60,
                "unit": "ft",
                "facing": "N",
                "floors": 2,
                "bedrooms": 3,
                "bathrooms": 3,
                "kitchen_type": "island",
                "living_dining": "separate",
                "pooja": True,
                "study": True,
                "balcony": True,
                "parking": 2,
                "garden": True,
                "style": "Traditional",
                "vastu": True,
            },
        },
        {
            "title": "Atelier Grand 4BHK Residence (50×80 W)",
            "share_id": "sample5080",
            "req": {
                "plot_width": 50,
                "plot_depth": 80,
                "unit": "ft",
                "facing": "W",
                "floors": 2,
                "bedrooms": 4,
                "bathrooms": 4,
                "kitchen_type": "open",
                "living_dining": "separate",
                "pooja": True,
                "study": True,
                "balcony": True,
                "parking": 2,
                "garden": True,
                "style": "Colonial",
                "vastu": True,
            },
        },
    ]
    changed = False
    for sp in samples:
        old = existing_samples.get(sp["share_id"])
        needs_refresh = False
        if old is None:
            needs_refresh = True
        else:
            old_floors = (old.plan_json or {}).get("floors", [])
            if len(old_floors) > 1:
                has_stair_room = any(r.get("type") == "staircase" for r in old_floors[0].get("rooms", []))
                if not has_stair_room:
                    needs_refresh = True
            elif old_floors:
                has_corridor = any(r.get("type") == "corridor" for r in old_floors[0].get("rooms", []))
                if not has_corridor:
                    needs_refresh = True
        if not needs_refresh:
            continue
        bundle = generate_plans(sp["req"], n=1, candidates_count=45)[0]
        if old is None:
            db.add(
                Plan(
                    user_id=demo.id,
                    guest_id="sample",
                    title=sp["title"],
                    requirements_json=sp["req"],
                    plan_json=bundle["plan"],
                    score=bundle["score"],
                    vastu_score=bundle["vastu"]["score"],
                    cost=bundle["cost"]["total_inr"],
                    share_id=sp["share_id"],
                )
            )
        else:
            old.title = sp["title"]
            old.requirements_json = sp["req"]
            old.plan_json = bundle["plan"]
            old.score = bundle["score"]
            old.vastu_score = bundle["vastu"]["score"]
            old.cost = bundle["cost"]["total_inr"]
        changed = True
    if changed:
        db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    ensure_database_exists()
    Base.metadata.create_all(bind=engine)
    get_models()
    db = SessionLocal()
    try:
        _seed_initial_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="ArchNova API",
    description="AI Smart House Structure Builder — Generative Layouts, Vastu, Compliance & Cost",
    version="1.0.0",
    lifespan=lifespan,
)

origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api")
app.include_router(plans.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "ArchNova"}
