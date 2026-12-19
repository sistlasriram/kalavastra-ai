"""Modules 7 & 9: Tailor Design & Customization + Cutting Optimization & Waste Reduction."""

import json
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from auth import AuthError, utc_now  # noqa: E402
from db import db_session  # noqa: E402
from ml_models.cutting_optimizer import GARMENT_TEMPLATES, optimize_cutting_layout  # noqa: E402
from onboarding import require_user  # noqa: E402

FABRIC_GARMENT_RULES = {
    "pure silk": {
        "recommended": ["Bridal Blouse", "Festive Anarkali", "Silk Kurta", "Pleated Lehenga"],
        "lining": "Use soft Mulberry/Cotton Habotai lining to protect delicate silk seams.",
        "needle": "Fine sharp needle #70/10 with short 2.2mm stitch length.",
    },
    "cotton-silk blend": {
        "recommended": ["A-Line Kurta", "Tailored Blouse", "Nehru Jacket", "Dupatta Trim"],
        "lining": "Lightweight cotton voile lining recommended for blouses.",
        "needle": "Universal #80/12 needle; press seams with low steam.",
    },
    "mercerized cotton": {
        "recommended": ["Office Kurta", "Mandarin Shirt", "Palazzo Set", "Everyday Blouse"],
        "lining": "Pre-shrink fabric in lukewarm water for 30 mins before cutting.",
        "needle": "Universal #80/12 needle; French or flat-felled seams recommended.",
    },
    "organic cotton": {
        "recommended": ["Relaxed Kurta", "Tiered Dress", "Summer Shirt", "Wrap Skirt"],
        "lining": "Unlined breathable finish; add 2.5 cm seam allowance for shrinkage.",
        "needle": "Universal #80/12 needle.",
    },
    "linen-cotton blend": {
        "recommended": ["Mandarin Collar Shirt", "Tailored Trousers", "Long Kurta", "Blazer"],
        "lining": "Overlock raw edges immediately to prevent slub-weave fraying.",
        "needle": "Sharp #90/14 needle for crisp topstitching.",
    },
}


def match_fabric_and_interpret_alterations(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Match handloom fabric properties to garment styles and parse alteration requests."""
    require_user(token)
    material = str(payload.get("material") or "Cotton-Silk Blend").strip()
    fabric_length_cm = float(payload.get("fabric_length_cm") or 250.0)
    alteration_text = str(payload.get("alteration_request") or "").strip()

    rule = FABRIC_GARMENT_RULES.get(
        material.lower(),
        FABRIC_GARMENT_RULES["cotton-silk blend"],
    )

    suitable = list(rule["recommended"])
    if fabric_length_cm < 150:
        suitable = [g for g in suitable if "Blouse" in g or "Jacket" in g or "Shirt" in g] or ["Tailored Blouse", "Waistcoat"]

    # Interpret alteration request into structured tailoring steps
    lower_alt = alteration_text.lower()
    instructions: List[str] = []
    if any(w in lower_alt for w in ("sleeve", "hand", "చేతులు")):
        instructions.append("Adjust sleeve cap and length per customer measurement; finish cuff with border trim.")
    if any(w in lower_alt for w in ("waist", "loose", "tight", "నడుము")):
        instructions.append("Modify side-seam darts and waist ease allowance (+1.5 cm comfort margin).")
    if any(w in lower_alt for w in ("short", "length", "hem", "పొడవు")):
        instructions.append("Preserve woven temple/zari border when shortening hem by folding above border join.")
    if any(w in lower_alt for w in ("neck", "collar", "మెడ")):
        instructions.append("Reinforce neckline facing with lightweight fusible interfacing before binding.")
    if any(w in lower_alt for w in ("zari", "border", "పల్లు", "బార్డర్")):
        instructions.append("Align contrasting zari border symmetrically along placket and sleeve cuffs.")
    if not instructions:
        instructions.append(
            f"Standard handloom preparation: {rule['lining']} Stitch using {rule['needle']}"
        )

    return {
        "material": material,
        "fabric_length_cm": fabric_length_cm,
        "recommended_garments": suitable,
        "lining_advice": rule["lining"],
        "needle_spec": rule["needle"],
        "alteration_request": alteration_text,
        "structured_instructions": instructions,
        "available_templates": list(GARMENT_TEMPLATES.keys()),
    }


def run_cutting_optimization(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Run 2D cutting optimization, validate dimensions, and persist layout in SQL."""
    user = require_user(token)
    garment_type = str(payload.get("garment_type") or "Kurta").strip()

    try:
        fabric_width_cm = float(payload.get("fabric_width_cm") or 112.0)
        fabric_length_cm = float(payload.get("fabric_length_cm") or 250.0)
    except (TypeError, ValueError):
        raise AuthError(400, "INVALID_DIMENSIONS", "Fabric dimensions must be valid numbers.", "వస్త్రం కొలతలు సంఖ్యలలో ఉండాలి.")

    allow_rotation = bool(payload.get("allow_rotation", True))
    custom_pieces = payload.get("custom_pieces")
    measurements = payload.get("measurements") or None
    colour_hex = str(payload.get("colour_hex") or "#0f766e").strip()
    border_hex = str(payload.get("border_hex") or "#d97706").strip()

    try:
        result = optimize_cutting_layout(
            fabric_width_cm=fabric_width_cm,
            fabric_length_cm=fabric_length_cm,
            garment_type=garment_type,
            custom_pieces=custom_pieces,
            allow_rotation=allow_rotation,
            measurements=measurements,
            colour_hex=colour_hex,
            border_hex=border_hex,
        )
    except ValueError as exc:
        raise AuthError(400, "INVALID_CUTTING_INPUT", str(exc), "సరైన వస్త్రం మరియు నమూనా కొలతలు నమోదు చేయండి.")

    layout_id = f"cut_{uuid.uuid4().hex[:12]}"
    now_iso = utc_now().isoformat()
    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO cutting_layouts (
                layout_id, user_id, garment_type, fabric_width_cm, fabric_length_cm,
                utilization_pct, waste_pct, pieces_json, placements_json, svg_preview, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                layout_id,
                user["user_id"],
                garment_type,
                fabric_width_cm,
                fabric_length_cm,
                result["utilization_pct"],
                result["waste_pct"],
                json.dumps(result["pieces_used"]),
                json.dumps(result["placements"]),
                result["svg_preview"],
                now_iso,
            ),
        )

    return {
        "layout_id": layout_id,
        **result,
    }


def list_cutting_layouts(token: str) -> Dict[str, Any]:
    user = require_user(token)
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT layout_id, garment_type, fabric_width_cm, fabric_length_cm,
                   utilization_pct, waste_pct, svg_preview, created_at
            FROM cutting_layouts
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT 10
            """,
            (user["user_id"],),
        ).fetchall()
        return {"layouts": [dict(r) for r in rows]}
