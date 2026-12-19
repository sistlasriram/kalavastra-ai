"""Consumer & Market Intelligence, Time-Series Demand Forecasting, and Weaver Feasibility Analyzer."""

import json
import sys
import uuid
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from auth import AuthError, utc_now
from db import db_session
from market_seed import seed_market_data
from ml_models.forecasting_eval import evaluate_and_forecast
from onboarding import require_user

FORECAST_MONTHS = ["Jan (Pred)", "Feb (Pred)", "Mar (Pred)"]


def _split_tokens(raw: str) -> List[str]:
    return [part.strip().lower() for part in (raw or "").split(",") if part.strip()]


def _forecast_series(history_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Compute 3-month demand forecast using linear trend + seasonal momentum
    with explicit separation between actual historical data and predicted data.
    """
    df = pd.DataFrame(history_rows)
    y = df["actual_units"].to_numpy(dtype=float)
    x = np.arange(len(y), dtype=float)

    # Linear trend fit via numpy
    slope, intercept = np.polyfit(x, y, 1)
    fitted = slope * x + intercept
    residuals = y - fitted
    std_err = float(np.std(residuals)) if len(y) > 2 else float(np.mean(y) * 0.1)

    # Seasonal momentum: compare Q4 avg vs Q3 avg
    recent_avg = float(np.mean(y[-3:]))
    prior_avg = float(np.mean(y[-6:-3])) if len(y) >= 6 else recent_avg
    growth_pct = round(((recent_avg - prior_avg) / max(prior_avg, 1.0)) * 100.0, 1)

    # Forecast next 3 months blending linear projection with recent seasonal average
    preds: List[Dict[str, Any]] = []
    mean_level = max(float(np.mean(y)), 1.0)
    cv = min(std_err / mean_level, 0.45)
    base_confidence = max(62, min(94, int(round((1.0 - cv) * 100))))

    for step_idx, label in enumerate(FORECAST_MONTHS, start=1):
        trend_val = slope * (len(y) - 1 + step_idx) + intercept
        seasonal_anchor = float(y[(step_idx - 1) % len(y)])
        blended = max(25, int(round(0.65 * trend_val + 0.35 * seasonal_anchor)))
        step_conf = max(58, base_confidence - (step_idx - 1) * 4)
        margin = int(round(max(12.0, std_err * (1.0 + 0.15 * step_idx))))
        preds.append(
            {
                "month_label": label,
                "predicted_units": blended,
                "lower_bound": max(10, blended - margin),
                "upper_bound": blended + margin,
                "confidence_pct": step_conf,
                "is_predicted": True,
            }
        )

    actual_points = [
        {
            "month_label": row["month_label"],
            "actual_units": int(row["actual_units"]),
            "is_predicted": False,
        }
        for row in history_rows
    ]

    next_quarter_total = sum(p["predicted_units"] for p in preds)
    emerging_badge = "Rising Fast" if growth_pct >= 12.0 else ("Steady Growth" if growth_pct >= 3.0 else "Stable Demand")
    emerging_badge_te = (
        "వేగంగా పెరుగుతోంది" if growth_pct >= 12.0 else ("స్థిరమైన పెరుగుదల" if growth_pct >= 3.0 else "స్థిర డిమాండ్")
    )

    eval_res = evaluate_and_forecast(y.tolist(), horizon=len(FORECAST_MONTHS))

    return {
        "actual_history": actual_points,
        "forecast": preds,
        "growth_pct": growth_pct,
        "confidence_pct": base_confidence,
        "next_quarter_demand": next_quarter_total,
        "emerging_label": emerging_badge,
        "emerging_label_te": emerging_badge_te,
        "evaluation": {
            "mae": eval_res["mae"],
            "rmse": eval_res["rmse"],
            "mape_pct": eval_res["mape_pct"],
            "model_type": eval_res["model_type"],
            "limitation": "Based on 12-month sample regional demand history; festival spikes may vary.",
        },
    }


def get_market_intelligence(category: str = "", season: str = "") -> Dict[str, Any]:
    """Return market trends, colour/motif breakdown, regional hotspots, and forecasts."""
    seed_market_data()

    with db_session() as conn:
        query = "SELECT * FROM market_insights"
        params: List[Any] = []
        clauses: List[str] = []
        if category and category.lower() != "all":
            clauses.append("LOWER(category) = ?")
            params.append(category.lower())
        if season and season.lower() != "all":
            clauses.append("LOWER(season) LIKE ?")
            params.append(f"%{season.lower()}%")
        if clauses:
            query += " WHERE " + " AND ".join(clauses)

        insights = [dict(r) for r in conn.execute(query, params).fetchall()]
        opportunities: List[Dict[str, Any]] = []
        colour_counter: Counter = Counter()
        region_demand: Counter = Counter()

        for ins in insights:
            hist_rows = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT month_label, month_index, actual_units, avg_price
                    FROM market_demand_history
                    WHERE insight_id = ?
                    ORDER BY month_index ASC
                    """,
                    (ins["insight_id"],),
                ).fetchall()
            ]
            fc = _forecast_series(hist_rows)
            merged = {**ins, **fc}
            opportunities.append(merged)

            for col in ins["recommended_colours"].split(","):
                c = col.strip()
                if c:
                    colour_counter[c] += fc["next_quarter_demand"]
            for reg in ins["region"].split(","):
                r_name = reg.strip()
                if r_name:
                    region_demand[r_name] += fc["next_quarter_demand"]

        opportunities.sort(key=lambda item: item["growth_pct"], reverse=True)

        return {
            "opportunities": opportunities,
            "top_colours": [
                {"colour": name, "demand_score": score}
                for name, score in colour_counter.most_common(6)
            ],
            "top_regions": [
                {"region": name, "demand_units": score}
                for name, score in region_demand.most_common(6)
            ],
            "data_notice_en": "Solid series represent verified historical market data; dashed series represent AI time-series forecasts.",
            "data_notice_te": "గత మార్కెట్ డేటా వాస్తవ విక్రయాలను చూపుతుంది; అంచనా డేటా (Predicted) భవిష్యత్తు డిమాండ్‌ను చూపుతుంది.",
        }


def _evaluate_opportunity_for_weaver(
    weaver: Dict[str, Any], opp: Dict[str, Any]
) -> Tuple[str, int, List[str], List[str], str, str]:
    """
    Compare a single forecasted opportunity against a weaver's materials,
    colours, loom_type, skills, budget, and production_capacity.
    """
    matched: List[str] = []
    missing: List[str] = []
    score = 0

    w_materials = _split_tokens(weaver.get("materials", ""))
    w_colours = _split_tokens(weaver.get("colours_available", ""))
    w_skills = _split_tokens(weaver.get("skills", ""))
    w_loom = (weaver.get("loom_type") or "").strip().lower()
    w_budget = float(weaver.get("budget") or 0)
    w_capacity = int(weaver.get("production_capacity") or 0)

    req_material = opp["material"].lower()
    req_loom = opp["required_loom"].lower()
    req_skill = opp["required_skill"].lower()
    req_colours = _split_tokens(opp["recommended_colours"])
    unit_cost = float(opp["est_unit_cost"])

    # 1. Material match (25 pts)
    mat_hit = any(m in req_material or req_material in m or (m.split()[0] in req_material) for m in w_materials)
    if mat_hit:
        score += 25
        matched.append(f"Material: {opp['material']}")
    else:
        missing.append(f"Material needed: {opp['material']}")

    # 2. Loom match (20 pts)
    loom_hit = bool(w_loom) and (
        w_loom == req_loom
        or w_loom in req_loom
        or req_loom in w_loom
        or ("pit" in w_loom and "pit" in req_loom)
        or ("frame" in w_loom and "frame" in req_loom)
        or ("jacquard" in w_loom)
    )
    if loom_hit:
        score += 20
        matched.append(f"Loom: {opp['required_loom']}")
    else:
        missing.append(f"Loom needed: {opp['required_loom']}")

    # 3. Colour/Dye match (15 pts)
    colour_overlap = [c for c in req_colours if any(c in wc or wc in c for wc in w_colours)]
    if colour_overlap:
        score += 15
        matched.append(f"Colours: {', '.join(c.title() for c in colour_overlap[:2])}")
    else:
        missing.append(f"Trending dyes needed: {opp['recommended_colours']}")

    # 4. Skill match (15 pts)
    req_skill_words = [w for w in req_skill.split() if len(w) > 3]
    skill_hit = any(
        any(word in s for word in req_skill_words) or s in req_skill
        for s in w_skills
    )
    if skill_hit:
        score += 15
        matched.append(f"Skill: {opp['required_skill']}")
    else:
        missing.append(f"Skill gap: {opp['required_skill']}")

    # 5. Budget feasibility for at least a starter batch (15 pts)
    min_batch_budget = unit_cost * 2
    if w_budget >= min_batch_budget:
        score += 15
        matched.append(f"Budget covers batch (₹{int(w_budget):,})")
    elif w_budget >= unit_cost:
        score += 8
        missing.append(f"Tight budget (₹{int(min_batch_budget - w_budget):,} more recommended)")
    else:
        missing.append(f"Need ₹{int(unit_cost - w_budget):,} more budget per unit")

    # 6. Production capacity check (10 pts)
    if w_capacity >= 5:
        score += 10
        matched.append(f"Capacity: {w_capacity} units/cycle")
    elif w_capacity >= 1:
        score += 5
        matched.append(f"Small capacity: {w_capacity} units/cycle")
    else:
        missing.append("Set monthly production capacity")

    if score >= 70:
        status = "Feasible"
        notes_en = f"Strong match ({score}%): You have {', '.join(matched[:3])}."
        notes_te = f"మీ వనరులకు అనుకూలం ({score}%): {', '.join(matched[:2])} అందుబాటులో ఉన్నాయి."
    elif score >= 45:
        status = "Partially Feasible"
        notes_en = f"Partial match ({score}%): Ready on {len(matched)} factors; address: {'; '.join(missing[:2])}."
        notes_te = f"పాక్షికంగా అనుకూలం ({score}%): {', '.join(missing[:2])} సరిచూసుకోవాలి."
    else:
        status = "Not Feasible"
        notes_en = f"Low resource match ({score}%): Missing {'; '.join(missing[:2])}."
        notes_te = f"ప్రస్తుత వనరులతో కష్టం ({score}%): {', '.join(missing[:2])} అవసరం."

    return status, score, matched, missing, notes_en, notes_te


def analyze_weaver_feasibility(token: str) -> Dict[str, Any]:
    """Run resource feasibility analysis for the authenticated weaver and persist results."""
    user = require_user(token, expected_role="weaver")
    weaver = user.get("profile") or {}

    if not (weaver.get("materials") or weaver.get("loom_type") or weaver.get("budget")):
        raise AuthError(
            400,
            "ONBOARDING_INCOMPLETE",
            "Please complete your Loom & Resource Profile first before running feasibility analysis.",
            "సాధ్యత విశ్లేషణ చేయడానికి ముందుగా మీ మగ్గం మరియు వనరుల వివరాలు సేవ్ చేయండి.",
        )

    market = get_market_intelligence()
    opportunities = market["opportunities"]

    results: List[Dict[str, Any]] = []
    for opp in opportunities:
        status, score, matched, missing, notes_en, notes_te = _evaluate_opportunity_for_weaver(
            weaver, opp
        )
        results.append(
            {
                "insight_id": opp["insight_id"],
                "name": opp["name"],
                "name_te": opp["name_te"],
                "category": opp["category"],
                "material": opp["material"],
                "required_loom": opp["required_loom"],
                "est_unit_cost": opp["est_unit_cost"],
                "avg_market_price": opp["avg_market_price"],
                "growth_pct": opp["growth_pct"],
                "confidence_pct": opp["confidence_pct"],
                "next_quarter_demand": opp["next_quarter_demand"],
                "feasibility_status": status,
                "score": score,
                "matched_factors": matched,
                "missing_factors": missing,
                "notes_en": notes_en,
                "notes_te": notes_te,
                "recommended_colours": opp["recommended_colours"],
                "season": opp["season"],
            }
        )

    results.sort(key=lambda r: (r["score"], r["growth_pct"]), reverse=True)

    # Recommend top feasible alternative for any Not Feasible items
    best_feasible: Optional[Dict[str, Any]] = next(
        (r for r in results if r["feasibility_status"] == "Feasible"),
        results[0] if results else None,
    )

    now_iso = utc_now().isoformat()
    with db_session() as conn:
        conn.execute("DELETE FROM feasibility_analysis WHERE weaver_id = ?", (user["user_id"],))
        for r in results:
            alt_id = None
            if r["feasibility_status"] == "Not Feasible" and best_feasible and best_feasible["insight_id"] != r["insight_id"]:
                alt_id = best_feasible["insight_id"]
                r["alternative_name"] = best_feasible["name"]
                r["alternative_name_te"] = best_feasible["name_te"]
            conn.execute(
                """
                INSERT INTO feasibility_analysis (
                    analysis_id, weaver_id, insight_id, feasibility_status, score,
                    matched_factors, missing_factors, notes, notes_te, alternative_insight_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"fea_{uuid.uuid4().hex[:12]}",
                    user["user_id"],
                    r["insight_id"],
                    r["feasibility_status"],
                    r["score"],
                    json.dumps(r["matched_factors"]),
                    json.dumps(r["missing_factors"]),
                    r["notes_en"],
                    r["notes_te"],
                    alt_id,
                    now_iso,
                ),
            )

    feasible_count = sum(1 for r in results if r["feasibility_status"] == "Feasible")
    return {
        "weaver_summary": {
            "name": user["name"],
            "loom_type": weaver.get("loom_type", ""),
            "materials": weaver.get("materials", ""),
            "colours_available": weaver.get("colours_available", ""),
            "budget": weaver.get("budget", 0),
            "production_capacity": weaver.get("production_capacity", 0),
        },
        "feasible_count": feasible_count,
        "total_analyzed": len(results),
        "results": results,
    }
