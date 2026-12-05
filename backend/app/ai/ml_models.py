from pathlib import Path
from typing import Any
import joblib
import numpy as np
from sklearn.cluster import KMeans
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from app.config import settings

CACHE_PATH = Path(settings.cache_dir)
CACHE_PATH.mkdir(parents=True, exist_ok=True)
MODELS_FILE = CACHE_PATH / "archnova_ml_v1.joblib"

_MODELS: dict[str, Any] | None = None


def extract_layout_features(plan: dict[str, Any], compliance_score: float, vastu_score: float) -> np.ndarray:
    plot = plan.get("plot", {})
    pw = float(plot.get("w", 30))
    pd = float(plot.get("d", 50))
    plot_area = max(pw * pd, 1.0)
    floors = plan.get("floors", [])

    aspects = []
    areas = []
    adj_hits = 0
    adj_checks = 0
    ext_light_rooms = 0
    total_hab = 0
    ground_area = 0.0

    for fl in floors:
        rooms = fl.get("rooms", [])
        if fl.get("level", 0) == 0:
            ground_area = sum(r["w"] * r["h"] for r in rooms)
        by_type = {r.get("type"): r for r in rooms}

        for r in rooms:
            w, h = max(float(r["w"]), 0.5), max(float(r["h"]), 0.5)
            aspects.append(max(w / h, h / w))
            areas.append(w * h)
            if r.get("type") in ("living", "bedroom", "master_bedroom", "kitchen", "study"):
                total_hab += 1
                # Near envelope edge proxy for natural light
                if r["x"] <= 8.0 or r["y"] <= 8.0 or (r["x"] + w) >= pw - 8.0 or (r["y"] + h) >= pd - 8.0:
                    ext_light_rooms += 1

        # Adjacency checks (kitchen<->dining/living, bath<->bedroom)
        for a_t, b_t in [("kitchen", "dining"), ("kitchen", "living"), ("bathroom", "master_bedroom")]:
            if a_t in by_type and b_t in by_type:
                adj_checks += 1
                a, b = by_type[a_t], by_type[b_t]
                dx = max(0.0, max(a["x"], b["x"]) - min(a["x"] + a["w"], b["x"] + b["w"]))
                dy = max(0.0, max(a["y"], b["y"]) - min(a["y"] + a["h"], b["y"] + b["h"]))
                if dx <= 1.0 and dy <= 1.0:
                    adj_hits += 1

    mean_aspect = float(np.mean(aspects)) if aspects else 1.5
    aspect_penalty = float(np.mean([max(0.0, a - 1.8) for a in aspects])) if aspects else 0.0
    adj_ratio = adj_hits / max(adj_checks, 1)
    light_ratio = ext_light_rooms / max(total_hab, 1)
    utilization = min(1.0, ground_area / plot_area)
    compactness = 1.0 / max(mean_aspect, 1.0)
    circulation_ratio = 0.12 if len(floors) == 1 else 0.16

    return np.array(
        [
            mean_aspect,
            aspect_penalty,
            adj_ratio,
            light_ratio,
            utilization,
            vastu_score / 100.0,
            compactness,
            circulation_ratio,
            compliance_score / 100.0,
        ],
        dtype=np.float64,
    )


def _train_models() -> dict[str, Any]:
    rng = np.random.default_rng(42)
    n_samples = 900
    X = np.column_stack(
        [
            rng.uniform(1.0, 2.8, n_samples),   # mean_aspect
            rng.uniform(0.0, 1.0, n_samples),   # aspect_penalty
            rng.uniform(0.2, 1.0, n_samples),   # adj_ratio
            rng.uniform(0.4, 1.0, n_samples),   # light_ratio
            rng.uniform(0.30, 0.72, n_samples), # utilization
            rng.uniform(0.45, 1.0, n_samples),  # vastu
            rng.uniform(0.4, 0.95, n_samples),  # compactness
            rng.uniform(0.08, 0.24, n_samples), # circulation
            rng.uniform(0.55, 1.0, n_samples),  # compliance
        ]
    )
    y_quality = (
        42.0
        + 18.0 * X[:, 2]
        + 15.0 * X[:, 3]
        + 14.0 * X[:, 5]
        + 16.0 * X[:, 8]
        + 8.0 * X[:, 6]
        - 12.0 * X[:, 1]
        - 18.0 * np.abs(X[:, 4] - 0.55)
        + rng.normal(0, 1.8, n_samples)
    )
    y_quality = np.clip(y_quality, 35.0, 99.0)

    quality_reg = GradientBoostingRegressor(n_estimators=80, max_depth=3, random_state=42)
    quality_reg.fit(X, y_quality)

    # Cost/sq ft regressor: [region_idx(0..3), style_idx(0..3), floors(1..3), area_sqft]
    Xc = np.column_stack(
        [
            rng.integers(0, 4, n_samples),
            rng.integers(0, 4, n_samples),
            rng.integers(1, 4, n_samples),
            rng.uniform(700, 5000, n_samples),
        ]
    )
    reg_base = np.array([2150, 1850, 1620, 1480])[Xc[:, 0].astype(int)]
    sty_adj = np.array([150, 80, -70, 260])[Xc[:, 1].astype(int)]
    yc = reg_base + sty_adj + (Xc[:, 2] - 1) * 95 - (Xc[:, 3] / 5000.0) * 110 + rng.normal(0, 35, n_samples)
    cost_reg = GradientBoostingRegressor(n_estimators=60, max_depth=3, random_state=42)
    cost_reg.fit(Xc, yc)

    # Copilot intent classifier (English + Hindi/Hinglish phrases)
    train_texts = [
        ("make kitchen 2 ft wider", "resize_room"),
        ("increase master bedroom size by 3 feet", "resize_room"),
        ("kitchen ko 2 ft bada karo", "resize_room"),
        ("living room ko chota karo 1 ft", "resize_room"),
        ("widen bedroom 1", "resize_room"),
        ("rename study to home office", "rename_room"),
        ("change bedroom 2 name to guest room", "rename_room"),
        ("pooja room ka naam mandir rakho", "rename_room"),
        ("swap kitchen and bedroom", "swap_rooms"),
        ("exchange dining and study", "swap_rooms"),
        ("kitchen aur dining swap karo", "swap_rooms"),
        ("add window in kitchen", "add_window"),
        ("put a window in master bedroom", "add_window"),
        ("bedroom me ek window lagao", "add_window"),
        ("add door to study", "add_door"),
        ("remove window from bathroom", "remove_window"),
        ("remove door in balcony", "remove_door"),
        ("merge living and dining", "merge_rooms"),
        ("combine kitchen and dining room", "merge_rooms"),
        ("living aur dining ko merge karo", "merge_rooms"),
        ("split living room into two", "split_room"),
        ("divide master bedroom", "split_room"),
        ("move pooja to north east", "move_room"),
        ("shift kitchen to south east", "move_room"),
        ("kitchen ko SE me shift karo", "move_room"),
        ("add a floor on top", "add_floor"),
        ("add second floor", "add_floor"),
        ("ek aur floor add karo", "add_floor"),
        ("how big is master bedroom", "ask_info"),
        ("what is the total area and cost", "ask_info"),
        ("vastu score kitna hai", "ask_info"),
        ("kitchen size kya hai", "ask_info"),
        ("make it 3 bhk", "redraw_major"),
        ("make vastu compliant", "redraw_major"),
        ("redesign for 4 bedrooms and garage", "redraw_major"),
        ("vastu ke hisab se naya plan banao", "redraw_major"),
    ]
    texts, labels = zip(*train_texts)
    intent_clf = Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True)),
            ("clf", LogisticRegression(max_iter=500)),
        ]
    )
    intent_clf.fit(texts, labels)

    return {
        "quality_reg": quality_reg,
        "cost_reg": cost_reg,
        "intent_clf": intent_clf,
    }


def get_models() -> dict[str, Any]:
    global _MODELS
    if _MODELS is not None:
        return _MODELS
    if MODELS_FILE.exists():
        try:
            _MODELS = joblib.load(MODELS_FILE)
            return _MODELS
        except Exception:
            pass
    _MODELS = _train_models()
    joblib.dump(_MODELS, MODELS_FILE)
    return _MODELS


def score_candidate_ml(plan: dict[str, Any], compliance_score: float, vastu_score: float) -> float:
    models = get_models()
    feat = extract_layout_features(plan, compliance_score, vastu_score).reshape(1, -1)
    pred = float(models["quality_reg"].predict(feat)[0])
    return round(float(np.clip(pred, 30.0, 99.5)), 1)


def predict_cost_rate_sqft(region: str, style: str, floors: int, area_sqft: float) -> float:
    models = get_models()
    reg_map = {"metro": 0, "tier2": 1, "town": 2, "rural": 3}
    sty_map = {"Modern": 0, "Traditional": 1, "Minimalist": 2, "Colonial": 3}
    x = np.array([[reg_map.get(region, 0), sty_map.get(style, 0), min(max(floors, 1), 3), area_sqft]])
    return float(np.clip(models["cost_reg"].predict(x)[0], 1100.0, 3500.0))


def pick_diverse_top(scored: list[tuple[float, np.ndarray, dict[str, Any]]], n: int) -> list[dict[str, Any]]:
    if n <= 1 or len(scored) <= 1:
        return [scored[0][2]] if scored else []
    top_pool = scored[: min(45, len(scored))]
    X = np.vstack([item[1] for item in top_pool])
    k = min(n, len(top_pool))
    km = KMeans(n_clusters=k, n_init=5, random_state=42)
    labels = km.fit_predict(X)
    chosen: list[tuple[float, dict[str, Any]]] = []
    chosen_ids: set[int] = set()
    for cid in range(k):
        members = [(i, top_pool[i]) for i in range(len(top_pool)) if labels[i] == cid]
        if members:
            best_i, best = max(members, key=lambda m: m[1][0])
            chosen.append((best[0], best[2]))
            chosen_ids.add(best_i)
    if len(chosen) < n:
        for i, item in enumerate(top_pool):
            if i not in chosen_ids:
                chosen.append((item[0], item[2]))
                chosen_ids.add(i)
                if len(chosen) >= n:
                    break
    chosen.sort(key=lambda c: c[0], reverse=True)
    return [c[1] for c in chosen[:n]]
