"""Module 5: Pricing & Production Guidance Engine."""

from typing import Any, Dict

from auth import AuthError
from db import db_session
from onboarding import require_user

DEFAULT_MATERIAL_COST_PER_UNIT = {
    "Pure Silk": 2800.0,
    "Mulberry Silk": 2400.0,
    "Cotton-Silk Blend": 1450.0,
    "Tussar Silk": 1200.0,
    "Organic Cotton": 750.0,
    "Mercerized Cotton": 520.0,
    "Linen-Cotton Blend": 680.0,
}

CATEGORY_HOURS = {
    "Saree": 28.0,
    "Dupatta": 14.0,
    "Stole": 10.0,
    "Fabric": 8.0,
}


def calculate_pricing_guidance(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Compute transparent production-cost breakdown, suggested selling price range,
    profit margin, and quantity recommendation based on weaver inputs & market benchmarks.
    """
    user = require_user(token)
    category = str(payload.get("category") or "Saree").strip()
    material = str(payload.get("material") or "Pure Silk").strip()

    try:
        raw_material_cost = float(
            payload.get("raw_material_cost")
            if payload.get("raw_material_cost") not in (None, "")
            else DEFAULT_MATERIAL_COST_PER_UNIT.get(material, 1200.0)
        )
        dye_cost = float(payload.get("dye_cost") if payload.get("dye_cost") not in (None, "") else 320.0)
        weaving_hours = float(
            payload.get("weaving_hours")
            if payload.get("weaving_hours") not in (None, "")
            else CATEGORY_HOURS.get(category, 16.0)
        )
        hourly_labour_rate = float(payload.get("hourly_labour_rate") or 75.0)
        loom_overhead = float(payload.get("loom_overhead") if payload.get("loom_overhead") not in (None, "") else 250.0)
        target_margin_pct = float(payload.get("target_margin_pct") or 28.0)
    except (TypeError, ValueError):
        raise AuthError(400, "INVALID_NUMERIC", "All cost parameters must be valid numbers.", "ఖర్చు విలువలు సంఖ్యలలో ఉండాలి.")

    if raw_material_cost < 0 or dye_cost < 0 or weaving_hours <= 0 or hourly_labour_rate < 0:
        raise AuthError(400, "INVALID_COST", "Cost values cannot be negative.", "ఖర్చు విలువలు రుణాత్మకంగా ఉండకూడదు.")

    labour_cost = round(weaving_hours * hourly_labour_rate, 2)
    total_production_cost = round(raw_material_cost + dye_cost + labour_cost + loom_overhead, 2)

    suggested_price = round(total_production_cost * (1.0 + target_margin_pct / 100.0), 2)
    conservative_price = round(total_production_cost * 1.18, 2)
    premium_price = round(total_production_cost * 1.45, 2)
    net_profit = round(suggested_price - total_production_cost, 2)

    # Check comparable market prices from database
    with db_session() as conn:
        bench = conn.execute(
            """
            SELECT AVG(avg_market_price) AS avg_p, MIN(min_market_price) AS min_p, MAX(max_market_price) AS max_p
            FROM market_insights
            WHERE LOWER(category) = LOWER(?)
            """,
            (category,),
        ).fetchone()

    market_avg = round(float(bench["avg_p"]), 2) if bench and bench["avg_p"] else suggested_price
    market_min = round(float(bench["min_p"]), 2) if bench and bench["min_p"] else conservative_price
    market_max = round(float(bench["max_p"]), 2) if bench and bench["max_p"] else premium_price

    # Quantity recommendation based on weaver profile budget & capacity if available
    profile = user.get("profile") or {}
    budget = float(profile.get("budget") or 15000.0)
    capacity = int(profile.get("production_capacity") or 8)
    affordable_units = max(1, int(budget // max(total_production_cost, 1.0)))
    recommended_qty = max(1, min(capacity if capacity > 0 else affordable_units, affordable_units))
    budget_utilization_pct = round(min(100.0, (recommended_qty * total_production_cost / max(budget, 1.0)) * 100.0), 1)

    return {
        "pricing_type": "ESTIMATED_GUIDANCE_NOT_COMMERCIAL_QUOTE",
        "category": category,
        "material": material,
        "cost_breakdown": {
            "raw_material_cost": round(raw_material_cost, 2),
            "dye_cost": round(dye_cost, 2),
            "labour_cost": labour_cost,
            "loom_overhead": round(loom_overhead, 2),
            "total_production_cost": total_production_cost,
        },
        "pricing_guidance": {
            "conservative_price": conservative_price,
            "suggested_selling_price": suggested_price,
            "premium_price": premium_price,
            "target_margin_pct": target_margin_pct,
            "estimated_profit_per_unit": net_profit,
        },
        "market_benchmark": {
            "market_min_price": market_min,
            "market_avg_price": market_avg,
            "market_max_price": market_max,
        },
        "production_guidance": {
            "recommended_quantity": recommended_qty,
            "estimated_batch_cost": round(recommended_qty * total_production_cost, 2),
            "budget_utilization_pct": budget_utilization_pct,
            "estimated_total_hours": round(recommended_qty * weaving_hours, 1),
        },
        "disclaimer_en": "Estimated guidance derived from your cost inputs and sample market benchmarks; final commercial price may vary.",
        "disclaimer_te": "ఇది మీ ఖర్చు మరియు మార్కెట్ అంచనాల ఆధారిత మార్గదర్శనం మాత్రమే; తుది వ్యాపార ధర మారవచ్చు.",
    }
