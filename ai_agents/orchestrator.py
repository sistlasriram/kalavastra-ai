"""Module 12: Multi-Agent Graph Orchestrator (Supervisor Workflow with Conditional Routing, Retries & Human Approval)."""

import json
import sys
import time
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ai_agents.agents import (  # noqa: E402
    DemandForecastingAgent,
    DesignGenerationAgent,
    MarketResearchAgent,
    PricingAgent,
    RecommendationAgent,
    VoiceAssistantAgent,
    WeaverResourceAgent,
)
from ai_agents.state import WorkflowState  # noqa: E402
from auth import AuthError  # noqa: E402
from onboarding import require_user  # noqa: E402
from voice_ai import _get_gemini_api_key  # noqa: E402

AGENT_REGISTRY = {
    "MarketResearchAgent": MarketResearchAgent(),
    "DemandForecastingAgent": DemandForecastingAgent(),
    "WeaverResourceAgent": WeaverResourceAgent(),
    "DesignGenerationAgent": DesignGenerationAgent(),
    "PricingAgent": PricingAgent(),
    "RecommendationAgent": RecommendationAgent(),
    "VoiceAssistantAgent": VoiceAssistantAgent(),
}


def _select_agents_for_goal() -> List[str]:
    """Coordinate Market, Demand, Weaver Feasibility, Design, Pricing, Recommendation & Voice agents."""
    return [
        "MarketResearchAgent",
        "DemandForecastingAgent",
        "WeaverResourceAgent",
        "DesignGenerationAgent",
        "PricingAgent",
        "RecommendationAgent",
        "VoiceAssistantAgent",
    ]


def _gemini_plan_weaver_goal(api_key: str, goal: str) -> Optional[Dict[str, str]]:
    """Use Google Gemini to infer category, yarn material, weave pattern & motif focus from weaver goal."""
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent?key={api_key}"
    prompt = (
        "Interpret this Handloom Weaver's production goal (Telugu or English) and return ONLY a JSON object with keys:\n"
        '- "category": one of ["Saree", "Kurta", "Dupatta", "Stole", "Fabric", ""]\n'
        '- "material": concise yarn type e.g. "Pure Silk", "Mulberry Silk", "Cotton-Silk Blend", "Tussar Silk", "Organic Cotton", "Mercerized Cotton", or "Linen-Cotton Blend"\n'
        '- "pattern": concise traditional weave pattern e.g. "Double Ikat Weave", "Korvai Temple Weave", "Fine Jamdani Weave", "Extra-Weft Motif Weave", "Nizam Border Weave", "Checkered Handloom Weave", or "Fine Khadi Weave"\n'
        '- "design_prompt": concise English visual description for a realistic handloom textile swatch matching the goal\n\n'
        f"Goal: {goal}"
    )
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json", "thinkingConfig": {"thinkingBudget": 0}},
    }
    try:
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
            start = raw_text.find("{")
            end = raw_text.rfind("}")
            if start >= 0 and end > start:
                parsed = json.loads(raw_text[start : end + 1])
                if parsed.get("category") not in ("Saree", "Kurta", "Dupatta", "Stole", "Fabric", ""):
                    parsed["category"] = ""
                return parsed
    except Exception:
        return None
    return None


def _local_plan_weaver_goal(goal: str) -> Dict[str, str]:
    """Deterministic fallback intent parser for handloom weaver goals."""
    low = (goal or "").lower()
    category = ""
    if any(k in low for k in ("saree", "sari", "patola", "ikat", "gadwal", "pochampally", "చీర", "పట్టు")):
        category = "Saree"
    elif any(k in low for k in ("dupatta", "చున్నీ", "దుపట్టా")):
        category = "Dupatta"
    elif any(k in low for k in ("stole", "shawl", "శాలువా", "స్టోల్")):
        category = "Stole"
    elif any(k in low for k in ("kurta", "shirt", "కుర్తా")):
        category = "Kurta"
    elif any(k in low for k in ("fabric", "yardage", "వస్త్రం")):
        category = "Fabric"

    material = "Pure Silk" if any(k in low for k in ("silk", "zari", "bridal", "పట్టు", "జరీ")) else "Cotton-Silk Blend"
    if any(k in low for k in ("cotton", "mangalagiri", "కాటన్", "నూలు")):
        material = "Organic Cotton"
    return {"category": category, "material": material, "design_prompt": goal}


def run_orchestrator_workflow(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Execute the Handloom Weaver Google Gemini + Multi-Agent Orchestrator workflow:
    1. Enforce Weaver-only authorization
    2. Interpret goal via Google Gemini (or deterministic fallback)
    3. Execute Market, Demand, Weaver Feasibility, Design & Pricing agents with retry handling
    4. Synthesize explainable Gemini-grounded recommendation with zero prompt storage
    """
    user = require_user(token, expected_role="weaver")
    goal = str(payload.get("goal") or "").strip()
    if len(goal) < 3:
        raise AuthError(
            400,
            "INVALID_GOAL",
            "Please enter a weaving goal or design question for the AI Orchestrator.",
            "దయచేసి చేనేత AI ఆర్కెస్ట్రేటర్ కోసం మీ లక్ష్యాన్ని నమోదు చేయండి.",
        )

    started = time.perf_counter()
    run_id = f"run_{uuid.uuid4().hex[:12]}"
    api_key = _get_gemini_api_key()
    plan = (_gemini_plan_weaver_goal(api_key, goal) if api_key else None) or _local_plan_weaver_goal(goal)
    selected = _select_agents_for_goal()

    state = WorkflowState(
        run_id=run_id,
        user_id=user["user_id"],
        user_role=user["role"],
        language=user.get("language", "te"),
        goal=goal,
        context={
            "token": token,
            "category": str(payload.get("category") or plan.get("category") or "").strip(),
            "prompt": str(payload.get("prompt") or plan.get("design_prompt") or goal).strip(),
            "material": str(payload.get("material") or plan.get("material") or "").strip(),
            "pattern": str(payload.get("pattern") or plan.get("pattern") or "").strip(),
            "colours": str(payload.get("colours") or "").strip(),
        },
        selected_agents=selected,
        requires_approval="DesignGenerationAgent" in selected,
    )

    for agent_name in selected:
        if agent_name == "VoiceAssistantAgent":
            rec = state.step_outputs.get("RecommendationAgent", {})
            state.final_response_en = rec.get("reason_en") or "Workflow completed."
            state.final_response_te = rec.get("reason_te") or "AI విశ్లేషణ పూర్తయింది."

        agent = AGENT_REGISTRY[agent_name]
        attempts = 0
        succeeded = False
        last_err = None
        while attempts < 2 and not succeeded:
            attempts += 1
            try:
                out = agent.run(state)
                state.step_outputs[agent_name] = out
                state.execution_trace.append(
                    {
                        "agent": agent_name,
                        "status": "completed",
                        "attempts": attempts,
                        "keys": list(out.keys()),
                    }
                )
                succeeded = True
            except Exception as exc:
                last_err = str(exc)

        if not succeeded:
            state.errors.append(f"{agent_name}: {last_err}")
            state.execution_trace.append(
                {
                    "agent": agent_name,
                    "status": "failed",
                    "attempts": attempts,
                    "error": last_err,
                }
            )

    state.recommendation = state.step_outputs.get("RecommendationAgent", {})
    duration_ms = int((time.perf_counter() - started) * 1000)
    status = "Completed" if not state.errors else "CompletedWithWarnings"
    rec_id = f"rec_{uuid.uuid4().hex[:12]}"
    ai_provider = state.recommendation.get("ai_provider") or (
        "Google Gemini (gemini-3.1-flash-lite)" if api_key else "KalaVastra Multi-Agent Engine"
    )

    # Ephemeral execution by design: user prompts & execution logs are NEVER stored in the database.
    return {
        "run_id": run_id,
        "recommendation_id": rec_id,
        "status": status,
        "duration_ms": duration_ms,
        "requires_approval": state.requires_approval,
        "prompt_stored": False,
        "gemini_configured": bool(api_key),
        "ai_provider": ai_provider,
        "selected_agents": selected,
        "execution_trace": state.execution_trace,
        "recommendation": state.recommendation,
        "outputs": state.step_outputs,
        "errors": state.errors,
    }


def approve_agent_run(token: str, run_id: str) -> Dict[str, Any]:
    """Stateless human-in-the-loop acknowledgement checkpoint for Weavers (no prompt history persisted)."""
    require_user(token, expected_role="weaver")
    return {
        "run_id": run_id,
        "approved": True,
        "ephemeral": True,
        "message_en": "Weaving AI recommendation acknowledged by Handloom Weaver.",
        "message_te": "చేనేత కళాకారుడి ద్వారా AI సిఫార్సు ఆమోదించబడింది.",
    }


def list_agent_runs(token: str) -> Dict[str, Any]:
    """Weaver-only orchestrator status endpoint (execution logs & prompts are never stored)."""
    require_user(token, expected_role="weaver")
    api_key = _get_gemini_api_key()
    return {
        "runs": [],
        "prompts_stored": False,
        "gemini_configured": bool(api_key),
        "model": "Google Gemini (gemini-3.1-flash-lite)" if api_key else "KalaVastra Multi-Agent Engine",
    }
