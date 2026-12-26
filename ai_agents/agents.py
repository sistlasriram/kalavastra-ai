"""Specialized Domain Agents coordinated by the AI Agent Orchestrator."""

import json
import sys
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ai_agents.state import WorkflowState  # noqa: E402
from auth import AuthError  # noqa: E402
from generative_design import generate_textile_design  # noqa: E402
from intelligence import analyze_weaver_feasibility, get_market_intelligence  # noqa: E402
from pricing import calculate_pricing_guidance  # noqa: E402
from voice_ai import _get_gemini_api_key  # noqa: E402


class MarketResearchAgent:
    name = "MarketResearchAgent"

    def run(self, state: WorkflowState) -> Dict[str, Any]:
        category = state.context.get("category", "")
        market = get_market_intelligence(category=category)
        top = market["opportunities"][:3]
        return {
            "top_opportunities": [
                {
                    "insight_id": o["insight_id"],
                    "name": o["name"],
                    "name_te": o["name_te"],
                    "category": o["category"],
                    "material": o["material"],
                    "growth_pct": o["growth_pct"],
                    "avg_market_price": o["avg_market_price"],
                    "season": o["season"],
                }
                for o in top
            ],
            "top_colours": market["top_colours"][:3],
            "top_regions": market["top_regions"][:3],
        }


class DemandForecastingAgent:
    name = "DemandForecastingAgent"

    def run(self, state: WorkflowState) -> Dict[str, Any]:
        market = get_market_intelligence(category=state.context.get("category", ""))
        forecasts = []
        for opp in market["opportunities"][:3]:
            forecasts.append(
                {
                    "name": opp["name"],
                    "next_quarter_demand": opp["next_quarter_demand"],
                    "confidence_pct": opp["confidence_pct"],
                    "growth_pct": opp["growth_pct"],
                    "eval_rmse": opp["evaluation"]["rmse"],
                }
            )
        return {"forecasts": forecasts}


CATEGORY_DESIGN_PRESETS: Dict[str, List[Dict[str, str]]] = {
    "Saree": [
        {
            "label": "Pochampally Double Ikat",
            "pattern": "Double Ikat Weave",
            "motif": "Geometric Diamond Ikat",
            "border_style": "Zari Temple Border",
            "pallu_style": "Grand Ikat Diamond Pallu",
            "colour_palette": "Crimson, Turmeric Gold, Peacock Teal",
            "material": "Pure Silk",
        },
        {
            "label": "Gadwal Korvai Zari",
            "pattern": "Korvai Temple Weave",
            "motif": "Temple Spire Motif",
            "border_style": "Kumbham Gold Zari Border",
            "pallu_style": "Contrast Tissue Zari Pallu",
            "colour_palette": "Emerald, Turmeric Gold, Maroon",
            "material": "Cotton-Silk Blend",
        },
        {
            "label": "Venkatagiri Floral Jamdani",
            "pattern": "Fine Jamdani Weave",
            "motif": "Floral Lotus Jaal",
            "border_style": "Delicate Gold Piping Border",
            "pallu_style": "Inlaid Floral Jamdani Pallu",
            "colour_palette": "Peach, Gold, Crimson",
            "material": "Mulberry Silk",
        },
    ],
    "Dupatta": [
        {
            "label": "Gadwal Floral Brocade",
            "pattern": "Handloom Jacquard Weave",
            "motif": "Floral Lotus Jaal",
            "border_style": "Antique Gold Zari Border",
            "pallu_style": "Rich Brocade Tassel Ends",
            "colour_palette": "Emerald, Turmeric Gold, Maroon",
            "material": "Cotton-Silk Blend",
        },
        {
            "label": "Mangalagiri Zari Stripe",
            "pattern": "Nizam Border Weave",
            "motif": "Minimalist Woven Stripes",
            "border_style": "Nizam Fine Zari Border",
            "pallu_style": "Striped Contrast End Panel",
            "colour_palette": "Terracotta, Ivory, Copper",
            "material": "Mercerized Cotton",
        },
        {
            "label": "Pochampally Diamond Ikat",
            "pattern": "Double Ikat Weave",
            "motif": "Geometric Diamond Ikat",
            "border_style": "Self-Woven Zari Selvedge",
            "pallu_style": "Geometric Tassel Pallu",
            "colour_palette": "Crimson, Indigo, Gold",
            "material": "Pure Silk",
        },
    ],
    "Stole": [
        {
            "label": "Tussar Heritage Geometric",
            "pattern": "Extra-Weft Motif Weave",
            "motif": "Geometric Diamond Ikat",
            "border_style": "Subtle Copper Zari Border",
            "pallu_style": "Raw Silk Knotted Tassels",
            "colour_palette": "Terracotta, Gold, Charcoal",
            "material": "Tussar Silk",
        },
        {
            "label": "Ponduru Khadi Minimalist",
            "pattern": "Fine Khadi Weave",
            "motif": "Minimalist Woven Stripes",
            "border_style": "Clean Woven Selvedge",
            "pallu_style": "Hand-Twisted Fringe Ends",
            "colour_palette": "Ecru, Copper, Charcoal",
            "material": "Organic Cotton",
        },
        {
            "label": "Royal Ikat Evening Wrap",
            "pattern": "Double Ikat Weave",
            "motif": "Peacock Feather Butti",
            "border_style": "Narrow Metallic Zari Border",
            "pallu_style": "Shimmer Evening Zari Ends",
            "colour_palette": "Royal Blue, Silver, Indigo",
            "material": "Mulberry Silk",
        },
    ],
    "Kurta": [
        {
            "label": "Mangalagiri Nizam Cotton",
            "pattern": "Nizam Border Weave",
            "motif": "Minimalist Woven Stripes",
            "border_style": "Fine Antique Zari Selvedge",
            "pallu_style": "Tailored Cut Yardage",
            "colour_palette": "Indigo, Ivory, Gold",
            "material": "Mercerized Cotton",
        },
        {
            "label": "Siddipet Organic Checks",
            "pattern": "Checkered Handloom Weave",
            "motif": "Traditional Handloom Checks",
            "border_style": "Contrast Dobby Border",
            "pallu_style": "Uniform Running Yardage",
            "colour_palette": "Olive, Ecru, Mustard",
            "material": "Organic Cotton",
        },
        {
            "label": "Pochampally Ikat Kurti",
            "pattern": "Double Ikat Weave",
            "motif": "Geometric Diamond Ikat",
            "border_style": "Woven Geometric Trim",
            "pallu_style": "Artisan Yardage Cut",
            "colour_palette": "Mustard, Maroon, Indigo",
            "material": "Cotton-Silk Blend",
        },
    ],
    "Fabric": [
        {
            "label": "Handspun Linen-Cotton",
            "pattern": "Fine Khadi Weave",
            "motif": "Minimalist Woven Stripes",
            "border_style": "Natural Slub Selvedge",
            "pallu_style": "Shirting Yardage (2.5m)",
            "colour_palette": "Ivory, Slate, Copper",
            "material": "Linen-Cotton Blend",
        },
        {
            "label": "Gadwal Zari Brocade Yardage",
            "pattern": "Handloom Jacquard Weave",
            "motif": "Floral Lotus Jaal",
            "border_style": "Temple Zari Selvedge",
            "pallu_style": "Blouse & Gown Yardage",
            "colour_palette": "Emerald, Turmeric Gold, Crimson",
            "material": "Cotton-Silk Blend",
        },
        {
            "label": "Narayanpet Temple Checks",
            "pattern": "Checkered Handloom Weave",
            "motif": "Traditional Handloom Checks",
            "border_style": "Temple Spire Selvedge",
            "pallu_style": "Dress Material (3m)",
            "colour_palette": "Maroon, Mustard, Emerald",
            "material": "Mercerized Cotton",
        },
    ],
}

PATTERN_HOURS_MULTIPLIER: Dict[str, float] = {
    "Double Ikat Weave": 1.25,
    "Korvai Temple Weave": 1.2,
    "Fine Jamdani Weave": 1.28,
    "Handloom Jacquard Weave": 1.15,
    "Extra-Weft Motif Weave": 1.12,
    "Nizam Border Weave": 1.0,
    "Checkered Handloom Weave": 0.95,
    "Fine Khadi Weave": 0.92,
}


class WeaverResourceAgent:
    name = "WeaverResourceAgent"

    def run(self, state: WorkflowState) -> Dict[str, Any]:
        token = state.context.get("token", "")
        preferred_cat = (state.context.get("category") or "").strip().lower()
        try:
            fea = analyze_weaver_feasibility(token)
            results = fea.get("results") or []
            matched_cat = [r for r in results if preferred_cat and (r.get("category") or "").lower() == preferred_cat]
            best = matched_cat[0] if matched_cat else (results[0] if results else None)
            return {
                "onboarding_required": False,
                "feasible_count": fea["feasible_count"],
                "top_match": best,
                "category_matches": len(matched_cat),
                "weaver_summary": fea.get("weaver_summary", {}),
                "mode": "weaver_loom_feasibility",
            }
        except AuthError as err:
            if err.code == "ONBOARDING_INCOMPLETE":
                return {
                    "onboarding_required": True,
                    "feasible_count": 0,
                    "top_match": None,
                    "category_matches": 0,
                    "weaver_summary": {},
                    "mode": "profile_incomplete",
                    "note_en": err.message_en,
                    "note_te": err.message_te,
                }
            raise


class DesignGenerationAgent:
    name = "DesignGenerationAgent"

    def run(self, state: WorkflowState) -> Dict[str, Any]:
        token = state.context.get("token", "")
        top_opp = (
            (state.step_outputs.get("WeaverResourceAgent") or {}).get("top_match")
            or ((state.step_outputs.get("MarketResearchAgent") or {}).get("top_opportunities") or [None])[0]
        )
        req_cat = (state.context.get("category") or "").strip()
        target_cat = req_cat or (top_opp or {}).get("category") or "Saree"
        presets = CATEGORY_DESIGN_PRESETS.get(target_cat) or CATEGORY_DESIGN_PRESETS["Saree"]
        req_pattern = (state.context.get("pattern") or "").strip()
        req_colours = (state.context.get("colours") or "").strip()
        base_prompt = state.context.get("prompt") or state.goal

        concepts: List[Dict[str, Any]] = []
        for idx, preset in enumerate(presets):
            use_pattern = req_pattern if (idx == 0 and req_pattern) else preset["pattern"]
            use_colours = req_colours if (idx == 0 and req_colours) else preset["colour_palette"]
            concept_prompt = (
                f"{base_prompt} — {preset['label']} {target_cat}, "
                f"{use_pattern}, {preset['motif']}, {preset['border_style']}, colours: {use_colours}"
            )
            res = generate_textile_design(
                token,
                {
                    "prompt": concept_prompt,
                    "category": target_cat,
                    "pattern": use_pattern,
                    "motif": preset["motif"],
                    "border_style": preset["border_style"],
                    "pallu_style": preset["pallu_style"],
                    "colour_palette": use_colours,
                },
                persist=False,
            )
            d = dict(res["design"])
            d["concept_label"] = preset["label"]
            d["recommended_material"] = preset["material"]
            d["pattern"] = use_pattern
            d["motif"] = preset["motif"]
            d["border_style"] = preset["border_style"]
            d["pallu_style"] = preset["pallu_style"]
            d["colour_palette"] = use_colours
            concepts.append(d)

        return {"design": concepts[0], "design_concepts": concepts}


class PricingAgent:
    name = "PricingAgent"

    def run(self, state: WorkflowState) -> Dict[str, Any]:
        token = state.context.get("token", "")
        top_opp = (
            (state.step_outputs.get("WeaverResourceAgent") or {}).get("top_match")
            or ((state.step_outputs.get("MarketResearchAgent") or {}).get("top_opportunities") or [None])[0]
        )
        primary_design = (state.step_outputs.get("DesignGenerationAgent") or {}).get("design") or {}
        category = (state.context.get("category") or primary_design.get("category") or (top_opp or {}).get("category") or "Saree")
        material = (
            state.context.get("material")
            or primary_design.get("recommended_material")
            or (top_opp or {}).get("material")
            or "Pure Silk"
        )
        pattern = primary_design.get("pattern") or state.context.get("pattern") or ""
        base_hours = {"Saree": 28.0, "Dupatta": 14.0, "Stole": 10.0, "Kurta": 12.0, "Fabric": 8.0}.get(category, 16.0)
        mult = PATTERN_HOURS_MULTIPLIER.get(pattern, 1.0)
        payload = {
            "category": category,
            "material": material,
            "weaving_hours": round(base_hours * mult, 1),
        }
        res = calculate_pricing_guidance(token, payload)
        res["pattern_complexity_factor"] = mult
        return res


class TailorAssistanceAgent:
    name = "TailorAssistanceAgent"

    def run(self, state: WorkflowState) -> Dict[str, Any]:
        goal_lower = (state.goal or "").lower()
        fabric = state.context.get("material", "Cotton-Silk Blend")
        if "silk" in goal_lower or "saree" in goal_lower or "bridal" in goal_lower:
            fabric = "Pure Silk"
        elif "cotton" in goal_lower or "kurta" in goal_lower or "shirt" in goal_lower:
            fabric = "Organic Cotton"
        elif "linen" in goal_lower:
            fabric = "Linen-Cotton Blend"

        return {
            "fabric_matched": fabric,
            "recommended_garments": ["A-Line Kurta", "Tailored Ethnic Shirt", "Cotton Jacket"]
            if "cotton" in fabric.lower() or "linen" in fabric.lower()
            else ["Zari Designer Blouse", "Anarkali Gown", "Festive Kurta Set"],
            "alteration_tip": "Leave 2.5 cm side seam allowance for handloom pre-wash shrinkage and align zari border cleanly on cuffs/hem.",
            "alteration_tip_te": "చేనేత వస్త్రం కుదింపు కోసం పక్కల 2.5 సెం.మీ సీమ్ ఖాళీ ఉంచి జరీ బార్డర్‌ను అంచున అమర్చండి.",
        }


class VirtualFittingAgent:
    name = "VirtualFittingAgent"

    def run(self, state: WorkflowState) -> Dict[str, Any]:
        return {
            "ready": True,
            "note": "Avatar preview uses supplied body measurements for visual garment drape approximation.",
        }


class VoiceAssistantAgent:
    name = "VoiceAssistantAgent"

    def run(self, state: WorkflowState) -> Dict[str, Any]:
        return {
            "language": state.language,
            "voice_summary_en": state.final_response_en,
            "voice_summary_te": state.final_response_te,
        }


def _call_gemini_weaver_recommendation(
    api_key: str,
    goal: str,
    lang: str,
    grounded_facts: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    """Use Google Gemini to synthesize explainable Handloom Weaver recommendations."""
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent?key={api_key}"
    prompt = (
        "You are an expert Handloom Weaving Advisor in the KalaVastra Multi-Agent Orchestrator for Handloom Weavers.\n"
        "Using ONLY the verified Market, Demand, Weaver Loom Feasibility, Textile Design, and Cost/Pricing JSON below, "
        "return ONLY a valid JSON object with keys:\n"
        '- "title": short realistic product/weaving title\n'
        '- "reason_en": 2-3 clear sentences explaining why this weave matches demand, weaver loom capacity, and target pricing (cite only numbers from the JSON)\n'
        '- "reason_te": natural pure Telugu (తెలుగు మాత్రమే, ఇంగ్లీష్ బ్రాకెట్లు లేకుండా) 2-3 sentences explaining the exact recommendation\n'
        '- "production_plan_en": array of 3 concise actionable weaving steps (yarn/loom prep, colour/motif execution, batch quantity/pricing)\n'
        '- "production_plan_te": array of 3 concise actionable steps in pure natural Telugu\n\n'
        f"Weaver Goal: {goal}\n"
        f"Verified Agent Data JSON: {json.dumps(grounded_facts, ensure_ascii=False)}"
    )
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.25, "responseMimeType": "application/json", "thinkingConfig": {"thinkingBudget": 0}},
    }
    try:
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
            start = raw_text.find("{")
            end = raw_text.rfind("}")
            if start >= 0 and end > start:
                parsed = json.loads(raw_text[start : end + 1])
                if parsed.get("reason_en") and parsed.get("reason_te"):
                    return parsed
    except Exception:
        return None
    return None


class RecommendationAgent:
    name = "RecommendationAgent"

    def run(self, state: WorkflowState) -> Dict[str, Any]:
        market_out = state.step_outputs.get("MarketResearchAgent", {})
        demand_out = state.step_outputs.get("DemandForecastingAgent", {})
        fea_out = state.step_outputs.get("WeaverResourceAgent", {})
        pricing_out = state.step_outputs.get("PricingAgent", {})
        design_out = state.step_outputs.get("DesignGenerationAgent", {})

        top_match = fea_out.get("top_match")
        top_market = (market_out.get("top_opportunities") or [None])[0]
        top_fc = (demand_out.get("forecasts") or [None])[0]
        chosen = top_match or top_market
        pg = pricing_out.get("pricing_guidance", {})
        cb = pricing_out.get("cost_breakdown", {})
        design = design_out.get("design", {})

        factors: List[str] = []
        if top_market:
            factors.append(f"Market Growth: +{top_market['growth_pct']}% ({top_market['season']})")
        if top_match:
            factors.append(
                f"Weaver Feasibility: {top_match['feasibility_status']} ({top_match['score']}%)"
            )
        elif fea_out.get("onboarding_required"):
            factors.append("Weaver Feasibility: Save Loom Profile for exact score")
        if pricing_out:
            factors.append(
                f"Estimated Selling Price: ₹{pg.get('suggested_selling_price', 0):,.0f} (Target margin {pg.get('target_margin_pct', 28)}%)"
            )
        if design:
            factors.append(f"AI Design Ready: {design.get('motif', 'Traditional Motif')}")

        if chosen:
            title = f"Recommended: {chosen['name']}"
            fea_note_en = (
                f" Matches your loom readiness ({top_match['feasibility_status']} at {top_match['score']}%)."
                if top_match
                else " Save your loom and yarn details in My Profile for an exact feasibility match."
            )
            reason_en = (
                f"Based on handloom market demand and your weaving capacity, '{chosen['name']}' is prioritized.{fea_note_en} "
                + " | ".join(factors)
            )
            reason_te = (
                f"మార్కెట్ డిమాండ్ మరియు మీ మగ్గం వనరుల ఆధారంగా '{chosen.get('name_te', chosen['name'])}' నేయడం ఉత్తమ ఎంపిక. "
                + (
                    f"అంచనా అమ్మకపు ధర ₹{pg['suggested_selling_price']:,.0f}."
                    if pricing_out and pg.get("suggested_selling_price") is not None
                    else ""
                )
            )
            plan_en = [
                f"Prepare {chosen.get('material', 'Handloom Yarn')} warp/weft yarns with colours: {design.get('colour_palette', 'Crimson, Turmeric Gold')}.",
                f"Execute {design.get('motif', 'Traditional Motif')} and {design.get('border_style', 'Zari Border')} pattern on your loom.",
                f"Target estimated cost ₹{cb.get('total_production_cost', 0):,.0f} per piece and list around ₹{pg.get('suggested_selling_price', 0):,.0f}.",
            ]
            plan_te = [
                f"{design.get('colour_palette', 'క్రిమ్సన్, పసుపు బంగారు')} రంగులతో నూలు మరియు వార్ప్ సిద్ధం చేయండి.",
                f"మీ మగ్గంపై {design.get('motif', 'సాంప్రదాయ నమూనా')} మరియు {design.get('border_style', 'జరీ బార్డర్')} డిజైన్ నేయండి.",
                f"ఒక్కో వస్త్రానికి అంచనా తయారీ ఖర్చు ₹{cb.get('total_production_cost', 0):,.0f}గా ఉంచి ₹{pg.get('suggested_selling_price', 0):,.0f} వద్ద లిస్ట్ చేయండి.",
            ]
        else:
            title = "Handloom Weaver Recommendation"
            reason_en = "Analyzed your handloom production goal across market, design, and pricing agents."
            reason_te = "మీ చేనేత లక్ష్యాన్ని మార్కెట్, డిజైన్ మరియు ధర ఏజెంట్ల ద్వారా విశ్లేషించాము."
            plan_en = [
                "Complete your Weaver Loom & Resource Profile in My Profile.",
                "Review seasonal demand forecasts before buying raw silk or cotton yarn.",
                "Publish approved woven pieces directly to the Handloom Shop.",
            ]
            plan_te = [
                "మీ ప్రొఫైల్‌లో మగ్గం మరియు నూలు వనరుల వివరాలు సేవ్ చేయండి.",
                "నూలు కొనుగోలు ముందు సీజనల్ డిమాండ్ అంచనాలను పరిశీలించండి.",
                "తయారైన చేనేత వస్త్రాలను నేరుగా చేనేత షాప్‌లో ప్రచురించండి.",
            ]

        api_key = _get_gemini_api_key()
        ai_provider = "KalaVastra Multi-Agent Engine"
        if api_key:
            grounded_facts = {
                "top_market_opportunity": top_market,
                "demand_forecast": top_fc,
                "weaver_feasibility": {
                    "onboarding_required": fea_out.get("onboarding_required", False),
                    "feasible_count": fea_out.get("feasible_count", 0),
                    "top_match": {
                        "name": top_match.get("name"),
                        "feasibility_status": top_match.get("feasibility_status"),
                        "score": top_match.get("score"),
                        "matched_factors": top_match.get("matched_factors"),
                        "missing_factors": top_match.get("missing_factors"),
                    }
                    if top_match
                    else None,
                },
                "design": {
                    "category": design.get("category"),
                    "motif": design.get("motif"),
                    "colour_palette": design.get("colour_palette"),
                    "border_style": design.get("border_style"),
                },
                "pricing": {
                    "total_production_cost": cb.get("total_production_cost"),
                    "suggested_selling_price": pg.get("suggested_selling_price"),
                    "estimated_profit_per_unit": pg.get("estimated_profit_per_unit"),
                    "target_margin_pct": pg.get("target_margin_pct"),
                },
            }
            gem = _call_gemini_weaver_recommendation(api_key, state.goal, state.language, grounded_facts)
            if gem:
                ai_provider = "Google Gemini (gemini-3.1-flash-lite)"
                title = str(gem.get("title") or title)
                reason_en = str(gem.get("reason_en") or reason_en)
                reason_te = str(gem.get("reason_te") or reason_te)
                if isinstance(gem.get("production_plan_en"), list) and gem["production_plan_en"]:
                    plan_en = [str(s) for s in gem["production_plan_en"][:4]]
                if isinstance(gem.get("production_plan_te"), list) and gem["production_plan_te"]:
                    plan_te = [str(s) for s in gem["production_plan_te"][:4]]
            else:
                ai_provider = "KalaVastra Local Engine (Gemini fallback)"

        return {
            "title": title,
            "insight_id": (chosen or {}).get("insight_id"),
            "factors": factors,
            "reason_en": reason_en,
            "reason_te": reason_te,
            "production_plan_en": plan_en,
            "production_plan_te": plan_te,
            "ai_provider": ai_provider,
            "gemini_configured": bool(api_key),
        }
