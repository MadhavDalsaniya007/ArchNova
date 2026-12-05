from typing import Any

REGION_MULTIPLIERS = {
    "metro": ("Metro City (Tier 1)", 1.18),
    "tier2": ("Tier 2 City", 1.00),
    "town": ("Town / Suburban", 0.86),
    "rural": ("Semi-Urban / Rural", 0.78),
}

STYLE_MULTIPLIERS = {
    "Modern": 1.08,
    "Traditional": 1.04,
    "Minimalist": 0.95,
    "Colonial": 1.15,
}

CURRENCY_RATES = {
    "INR": ("₹", 1.0),
    "USD": ("$", 1 / 84.0),
    "EUR": ("€", 1 / 91.0),
}

TRADE_SHARES = [
    ("excavation", "Excavation & Earthwork", 0.04),
    ("foundation", "Foundation & Footings", 0.11),
    ("structure", "RCC Structure & Slabs", 0.22),
    ("masonry", "Brickwork & Masonry", 0.13),
    ("plastering", "Internal & External Plastering", 0.07),
    ("flooring", "Flooring & Tiling", 0.10),
    ("electrical", "Electrical & Conduits", 0.07),
    ("plumbing", "Plumbing & Sanitary", 0.08),
    ("painting", "Putty & Painting", 0.05),
    ("doors_windows", "Doors, Windows & Joinery", 0.07),
    ("finishing", "Fixtures & Elevation Finishing", 0.06),
]


def estimate_cost(
    plan: dict[str, Any],
    region: str = "metro",
    currency: str = "INR",
    ml_rate_sqft: float | None = None,
) -> dict[str, Any]:
    floors = plan.get("floors", [])
    built_up_sqft = 0.0
    door_count = 0
    window_count = 0
    bath_count = 0
    for fl in floors:
        door_count += len(fl.get("doors", []))
        window_count += len(fl.get("windows", []))
        for r in fl.get("rooms", []):
            area = float(r.get("w", 0)) * float(r.get("h", 0))
            if r.get("type") == "parking":
                built_up_sqft += area * 0.65
            elif r.get("type") == "balcony":
                built_up_sqft += area * 0.55
            else:
                built_up_sqft += area
            if r.get("type") == "bathroom":
                bath_count += 1

    built_up_sqft = max(built_up_sqft, 200.0)
    style = str(plan.get("style", "Modern"))
    _, reg_mult = REGION_MULTIPLIERS.get(region, REGION_MULTIPLIERS["metro"])
    style_mult = STYLE_MULTIPLIERS.get(style, 1.0)
    floor_mult = 1.0 + 0.04 * max(0, len(floors) - 1)

    base_inr_per_sqft = ml_rate_sqft if ml_rate_sqft else 1850.0
    rate_inr = base_inr_per_sqft * reg_mult * style_mult * floor_mult

    # Extra adjustments for wet zones & openings
    plumbing_extra = bath_count * 22000 * reg_mult
    joinery_extra = (door_count * 9500 + window_count * 7200) * reg_mult
    total_inr = built_up_sqft * rate_inr + plumbing_extra + joinery_extra

    symbol, fx = CURRENCY_RATES.get(currency, ("₹", 1.0))
    total_conv = total_inr * fx

    breakdown = []
    for key, label, share in TRADE_SHARES:
        amt = total_conv * share
        if key == "plumbing":
            amt = total_conv * share + plumbing_extra * fx * 0.25
        elif key == "doors_windows":
            amt = total_conv * share + joinery_extra * fx * 0.2
        breakdown.append(
            {
                "key": key,
                "trade": label,
                "share_pct": round(share * 100, 1),
                "amount": round(amt, 2),
            }
        )

    # Normalize sum to total_conv
    b_sum = sum(b["amount"] for b in breakdown) or 1.0
    scale = total_conv / b_sum
    for b in breakdown:
        b["amount"] = round(b["amount"] * scale, 2)

    return {
        "currency": currency,
        "symbol": symbol,
        "region": region,
        "regions": {k: v[0] for k, v in REGION_MULTIPLIERS.items()},
        "built_up_sqft": round(built_up_sqft, 1),
        "rate_per_sqft": round((total_conv / built_up_sqft), 2),
        "total_cost": round(total_conv, 2),
        "total_inr": round(total_inr, 2),
        "breakdown": breakdown,
    }
