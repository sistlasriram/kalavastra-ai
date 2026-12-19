"""Role-specific onboarding and profile management for Weaver, Tailor, and Customer."""

import json
import uuid
from typing import Any, Dict

from auth import AuthError, _serialize_user, get_user_by_token, utc_now
from db import db_session


def require_user(token: str, expected_role: str = "") -> Dict[str, Any]:
    """Authenticate bearer token and optionally verify expected user role."""
    user = get_user_by_token(token)
    if not user:
        raise AuthError(
            401,
            "UNAUTHORIZED",
            "Please login to access your workspace.",
            "మీ వర్క్‌స్పేస్‌లోకి ప్రవేశించడానికి దయచేసి లాగిన్ చేయండి.",
        )
    if expected_role and user["role"] != expected_role:
        raise AuthError(
            403,
            "FORBIDDEN",
            f"Only {expected_role} accounts can access this action.",
            "ఈ చర్యకు మీ ఖాతాకు అనుమతి లేదు.",
        )
    return user


def _clean_csv(value: Any) -> str:
    if isinstance(value, list):
        items = [str(v).strip() for v in value if str(v).strip()]
        return ", ".join(items)
    return ", ".join(part.strip() for part in str(value or "").split(",") if part.strip())


def update_weaver_onboarding(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Save weaver onboarding details into weavers & weaving_resources tables."""
    user = require_user(token, expected_role="weaver")
    weaver_id = user["user_id"]

    skills = _clean_csv(payload.get("skills", ""))
    loom_type = str(payload.get("loom_type") or "").strip()
    materials = _clean_csv(payload.get("materials", ""))
    colours_available = _clean_csv(payload.get("colours_available", ""))
    location = str(payload.get("location") or "").strip()

    try:
        budget = float(payload.get("budget") or 0)
        production_capacity = int(payload.get("production_capacity") or 0)
    except (TypeError, ValueError):
        raise AuthError(
            400,
            "INVALID_NUMERIC",
            "Budget and production capacity must be valid numbers.",
            "బడ్జెట్ మరియు ఉత్పత్తి సామర్థ్యం సరైన సంఖ్యలలో ఉండాలి.",
        )

    if budget < 0 or production_capacity < 0:
        raise AuthError(
            400,
            "NEGATIVE_VALUE",
            "Budget and capacity cannot be negative.",
            "బడ్జెట్ మరియు సామర్థ్యం రుణాత్మకంగా ఉండకూడదు.",
        )

    now_iso = utc_now().isoformat()
    with db_session() as conn:
        conn.execute(
            """
            UPDATE weavers
            SET skills = ?, loom_type = ?, materials = ?, colours_available = ?,
                budget = ?, production_capacity = ?, location = ?
            WHERE weaver_id = ?
            """,
            (
                skills,
                loom_type,
                materials,
                colours_available,
                budget,
                production_capacity,
                location,
                weaver_id,
            ),
        )

        # Keep weaving_resources table synchronized per ER diagram
        existing_res = conn.execute(
            "SELECT resource_id FROM weaving_resources WHERE weaver_id = ? LIMIT 1",
            (weaver_id,),
        ).fetchone()
        if existing_res:
            conn.execute(
                """
                UPDATE weaving_resources
                SET material = ?, colour = ?, loom_type = ?, capacity = ?, budget = ?, updated_at = ?
                WHERE resource_id = ?
                """,
                (
                    materials,
                    colours_available,
                    loom_type,
                    production_capacity,
                    budget,
                    now_iso,
                    existing_res["resource_id"],
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO weaving_resources (
                    resource_id, weaver_id, material, colour, loom_type, capacity, budget, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"res_{uuid.uuid4().hex[:12]}",
                    weaver_id,
                    materials,
                    colours_available,
                    loom_type,
                    production_capacity,
                    budget,
                    now_iso,
                ),
            )

        user_row = conn.execute("SELECT * FROM users WHERE user_id = ?", (weaver_id,)).fetchone()
        return {
            "user": _serialize_user(conn, user_row),
            "message_en": "Weaver resource & loom profile saved successfully.",
            "message_te": "చేనేత వనరులు మరియు మగ్గం వివరాలు విజయవంతంగా సేవ్ చేయబడ్డాయి.",
        }


def update_tailor_onboarding(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Save tailor onboarding details into tailors table."""
    user = require_user(token, expected_role="tailor")
    tailor_id = user["user_id"]

    services = _clean_csv(payload.get("services", ""))
    location = str(payload.get("location") or "").strip()
    portfolio_url = str(payload.get("portfolio_url") or "").strip()

    try:
        experience_years = int(payload.get("experience_years") or 0)
    except (TypeError, ValueError):
        raise AuthError(
            400,
            "INVALID_NUMERIC",
            "Experience years must be a whole number.",
            "అనుభవం సంవత్సరాలు సంఖ్యలో ఉండాలి.",
        )

    if experience_years < 0:
        raise AuthError(
            400,
            "NEGATIVE_VALUE",
            "Experience years cannot be negative.",
            "అనుభవం సంవత్సరాలు రుణాత్మకంగా ఉండకూడదు.",
        )

    with db_session() as conn:
        conn.execute(
            """
            UPDATE tailors
            SET services = ?, experience_years = ?, location = ?, portfolio_url = ?
            WHERE tailor_id = ?
            """,
            (services, experience_years, location, portfolio_url, tailor_id),
        )
        user_row = conn.execute("SELECT * FROM users WHERE user_id = ?", (tailor_id,)).fetchone()
        return {
            "user": _serialize_user(conn, user_row),
            "message_en": "Tailor service profile saved successfully.",
            "message_te": "టైలర్ సేవలు మరియు పోర్ట్‌ఫోలియో వివరాలు విజయవంతంగా సేవ్ చేయబడ్డాయి.",
        }


def update_customer_profile(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Save customer style preferences & basic measurements."""
    user = require_user(token, expected_role="customer")
    customer_id = user["user_id"]

    preferences = _clean_csv(payload.get("preferences", ""))
    measurements_raw = payload.get("measurements") or {}
    if isinstance(measurements_raw, str):
        try:
            measurements_raw = json.loads(measurements_raw)
        except json.JSONDecodeError:
            measurements_raw = {}

    with db_session() as conn:
        conn.execute(
            """
            UPDATE customers
            SET preferences = ?, measurements = ?
            WHERE customer_id = ?
            """,
            (preferences, json.dumps(measurements_raw), customer_id),
        )
        user_row = conn.execute("SELECT * FROM users WHERE user_id = ?", (customer_id,)).fetchone()
        return {
            "user": _serialize_user(conn, user_row),
            "message_en": "Customer style preferences saved.",
            "message_te": "మీ అభిరుచులు మరియు కొలతల వివరాలు సేవ్ చేయబడ్డాయి.",
        }
