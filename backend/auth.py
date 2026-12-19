"""Authentication, password hashing, session, and OTP logic."""

import hashlib
import hmac
import os
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple

from db import db_session

ROLE_MAP = {
    "customer": "role_customer",
    "tailor": "role_tailor",
    "weaver": "role_weaver",
}

OTP_TTL_MINUTES = 5
OTP_MAX_ATTEMPTS = 5
SESSION_TTL_HOURS = 24 * 7


class AuthError(Exception):
    """Domain error carrying HTTP status, machine code, and bilingual messages."""

    def __init__(self, status: int, code: str, message_en: str, message_te: str):
        super().__init__(message_en)
        self.status = status
        self.code = code
        self.message_en = message_en
        self.message_te = message_te


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def normalize_phone(raw_phone: str) -> str:
    """Normalize an Indian 10-digit mobile number (stripping spaces/+91/dashes)."""
    digits = re.sub(r"\D", "", raw_phone or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if not re.fullmatch(r"\d{10}", digits):
        raise AuthError(
            400,
            "INVALID_PHONE",
            "Please enter a valid 10-digit phone number.",
            "దయచేసి సరైన 10 అంకెల ఫోన్ నంబర్‌ను నమోదు చేయండి.",
        )
    return digits


def validate_password(password: str) -> None:
    if not password or len(password) < 6:
        raise AuthError(
            400,
            "WEAK_PASSWORD",
            "Password must be at least 6 characters long.",
            "పాస్‌వర్డ్ కనీసం 6 అక్షరాలు ఉండాలి.",
        )


def resolve_role_id(role: str) -> str:
    role_key = (role or "").strip().lower()
    if role_key not in ROLE_MAP:
        raise AuthError(
            400,
            "INVALID_ROLE",
            "Invalid role selected. Choose customer, tailor, or weaver.",
            "తప్పు పాత్ర ఎంచుకోబడింది. కస్టమర్, టైలర్ లేదా చేనేత కళాకారుడిని ఎంచుకోండి.",
        )
    return ROLE_MAP[role_key]


def hash_password(password: str, salt: Optional[str] = None) -> Tuple[str, str]:
    salt_hex = salt or secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 120_000
    )
    return derived.hex(), salt_hex


def verify_password(password: str, stored_hash: str, salt_hex: str) -> bool:
    computed_hash, _ = hash_password(password, salt_hex)
    return hmac.compare_digest(computed_hash, stored_hash)


def hash_otp(otp: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{otp}".encode("utf-8")).hexdigest()


def dispatch_sms_otp(phone: str, otp: str, role: str) -> bool:
    """
    Hook for SMS gateway integration (e.g. Twilio / Fast2SMS).
    In local development mode, logs the OTP cleanly to server stdout.
    """
    sms_provider = os.environ.get("SMS_PROVIDER", "dev").lower()
    print(f"[SMS-{sms_provider.upper()}] To +91-{phone} ({role}): Your OTP is {otp} (valid {OTP_TTL_MINUTES} mins)")
    return sms_provider == "dev"


def _create_session(conn, user_id: str, role_id: str) -> str:
    token = secrets.token_urlsafe(32)
    now = utc_now()
    expires = now + timedelta(hours=SESSION_TTL_HOURS)
    conn.execute(
        """
        INSERT INTO sessions (token, user_id, role_id, expires_at, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (token, user_id, role_id, expires.isoformat(), now.isoformat()),
    )
    return token


def _serialize_user(conn, user_row) -> Dict[str, Any]:
    role_row = conn.execute(
        "SELECT role_name FROM roles WHERE role_id = ?", (user_row["role_id"],)
    ).fetchone()
    role_name = role_row["role_name"] if role_row else "customer"

    profile: Dict[str, Any] = {}
    if role_name == "weaver":
        row = conn.execute(
            "SELECT * FROM weavers WHERE weaver_id = ?", (user_row["user_id"],)
        ).fetchone()
        if row:
            profile = dict(row)
    elif role_name == "tailor":
        row = conn.execute(
            "SELECT * FROM tailors WHERE tailor_id = ?", (user_row["user_id"],)
        ).fetchone()
        if row:
            profile = dict(row)
    elif role_name == "customer":
        row = conn.execute(
            "SELECT * FROM customers WHERE customer_id = ?", (user_row["user_id"],)
        ).fetchone()
        if row:
            profile = dict(row)

    u_keys = user_row.keys()
    return {
        "user_id": user_row["user_id"],
        "name": user_row["name"],
        "phone": user_row["phone"],
        "email": user_row["email"],
        "language": user_row["language"],
        "role": role_name,
        "role_id": user_row["role_id"],
        "phone_verified": bool(user_row["phone_verified"]) if "phone_verified" in u_keys else False,
        "sms_consent": bool(user_row["sms_consent"]) if "sms_consent" in u_keys else True,
        "created_at": user_row["created_at"],
        "profile": profile,
    }


def register_user(payload: Dict[str, Any]) -> Dict[str, Any]:
    role = (payload.get("role") or "").strip().lower()
    role_id = resolve_role_id(role)
    name = (payload.get("name") or "").strip()
    if len(name) < 2:
        raise AuthError(
            400,
            "INVALID_NAME",
            "Please enter your full name (at least 2 characters).",
            "దయచేసి మీ పూర్తి పేరు నమోదు చేయండి (కనీసం 2 అక్షరాలు).",
        )

    phone = normalize_phone(payload.get("phone", ""))
    password = payload.get("password") or ""
    validate_password(password)

    language = (payload.get("language") or "te").strip().lower()
    if language not in ("te", "en"):
        language = "te"

    location = (payload.get("location") or "").strip()

    with db_session() as conn:
        existing = conn.execute(
            "SELECT user_id FROM users WHERE phone = ? AND role_id = ?",
            (phone, role_id),
        ).fetchone()
        if existing:
            raise AuthError(
                409,
                "ALREADY_REGISTERED",
                "This phone number is already registered for this role. Please login instead.",
                "ఈ ఫోన్ నంబర్ ఇప్పటికే ఈ పాత్ర కోసం నమోదు చేయబడింది. దయచేసి లాగిన్ చేయండి.",
            )

        user_id = f"usr_{uuid.uuid4().hex[:12]}"
        pw_hash, pw_salt = hash_password(password)
        now_iso = utc_now().isoformat()

        conn.execute(
            """
            INSERT INTO users (user_id, name, phone, email, password_hash, password_salt, language, role_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, name, phone, None, pw_hash, pw_salt, language, role_id, now_iso),
        )

        if role == "weaver":
            conn.execute(
                "INSERT INTO weavers (weaver_id, location) VALUES (?, ?)",
                (user_id, location),
            )
        elif role == "tailor":
            conn.execute(
                "INSERT INTO tailors (tailor_id, location) VALUES (?, ?)",
                (user_id, location),
            )
        else:
            conn.execute(
                "INSERT INTO customers (customer_id) VALUES (?)",
                (user_id,),
            )

        token = _create_session(conn, user_id, role_id)
        user_row = conn.execute(
            "SELECT * FROM users WHERE user_id = ?", (user_id,)
        ).fetchone()
        return {"token": token, "user": _serialize_user(conn, user_row)}


def login_user(payload: Dict[str, Any]) -> Dict[str, Any]:
    role = (payload.get("role") or "").strip().lower()
    role_id = resolve_role_id(role)
    phone = normalize_phone(payload.get("phone", ""))
    password = payload.get("password") or ""
    if not password:
        raise AuthError(
            400,
            "MISSING_PASSWORD",
            "Please enter your password.",
            "దయచేసి మీ పాస్‌వర్డ్ నమోదు చేయండి.",
        )

    with db_session() as conn:
        user_row = conn.execute(
            "SELECT * FROM users WHERE phone = ? AND role_id = ?",
            (phone, role_id),
        ).fetchone()
        if not user_row:
            raise AuthError(
                404,
                "USER_NOT_FOUND",
                "Phone number is not registered for this role. Please register first.",
                "ఈ ఫోన్ నంబర్ ఈ పాత్రలో నమోదు కాలేదు. ముందుగా రిజిస్టర్ చేసుకోండి.",
            )

        if not verify_password(password, user_row["password_hash"], user_row["password_salt"]):
            raise AuthError(
                401,
                "INVALID_CREDENTIALS",
                "Incorrect password. Try again or use Forgot Password.",
                "పాస్‌వర్డ్ తప్పుగా ఉంది. మళ్లీ ప్రయత్నించండి లేదా పాస్‌వర్డ్ మర్చిపోయారా ఉపయోగించండి.",
            )

        token = _create_session(conn, user_row["user_id"], role_id)
        return {"token": token, "user": _serialize_user(conn, user_row)}


def send_forgot_password_otp(payload: Dict[str, Any]) -> Dict[str, Any]:
    role = (payload.get("role") or "").strip().lower()
    role_id = resolve_role_id(role)
    phone = normalize_phone(payload.get("phone", ""))

    with db_session() as conn:
        user_row = conn.execute(
            "SELECT user_id, name FROM users WHERE phone = ? AND role_id = ?",
            (phone, role_id),
        ).fetchone()
        if not user_row:
            raise AuthError(
                404,
                "USER_NOT_FOUND",
                "No account found with this phone number for the selected role.",
                "ఎంచుకున్న పాత్రకు ఈ ఫోన్ నంబర్‌తో ఖాతా కనుగొనబడలేదు.",
            )

        # Invalidate previous unused reset OTPs for this phone & role
        conn.execute(
            """
            UPDATE otp_codes SET used = 1
            WHERE phone = ? AND role_id = ? AND purpose = 'password_reset' AND used = 0
            """,
            (phone, role_id),
        )

        otp_code = f"{secrets.randbelow(900000) + 100000}"
        otp_id = f"otp_{uuid.uuid4().hex[:12]}"
        now = utc_now()
        expires = now + timedelta(minutes=OTP_TTL_MINUTES)

        conn.execute(
            """
            INSERT INTO otp_codes (otp_id, phone, role_id, otp_hash, purpose, expires_at, used, attempts, created_at)
            VALUES (?, ?, ?, ?, 'password_reset', ?, 0, 0, ?)
            """,
            (
                otp_id,
                phone,
                role_id,
                hash_otp(otp_code, otp_id),
                expires.isoformat(),
                now.isoformat(),
            ),
        )

        is_dev = dispatch_sms_otp(phone, otp_code, role)
        response: Dict[str, Any] = {
            "message_en": f"OTP sent to +91-{phone}. Valid for {OTP_TTL_MINUTES} minutes.",
            "message_te": f"+91-{phone} నంబర్‌కు OTP పంపబడింది. ఇది {OTP_TTL_MINUTES} నిమిషాలు చెల్లుబాటు అవుతుంది.",
            "expires_in_seconds": OTP_TTL_MINUTES * 60,
        }
        if is_dev:
            response["dev_otp"] = otp_code
        return response


def reset_password_with_otp(payload: Dict[str, Any]) -> Dict[str, Any]:
    role = (payload.get("role") or "").strip().lower()
    role_id = resolve_role_id(role)
    phone = normalize_phone(payload.get("phone", ""))
    otp_input = re.sub(r"\D", "", payload.get("otp") or "")
    new_password = payload.get("new_password") or ""

    if not re.fullmatch(r"\d{6}", otp_input):
        raise AuthError(
            400,
            "INVALID_OTP_FORMAT",
            "Please enter the 6-digit OTP.",
            "దయచేసి 6 అంకెల OTP ని నమోదు చేయండి.",
        )

    validate_password(new_password)

    with db_session() as conn:
        otp_row = conn.execute(
            """
            SELECT * FROM otp_codes
            WHERE phone = ? AND role_id = ? AND purpose = 'password_reset' AND used = 0
            ORDER BY created_at DESC LIMIT 1
            """,
            (phone, role_id),
        ).fetchone()

        if not otp_row:
            raise AuthError(
                400,
                "OTP_NOT_FOUND",
                "No active OTP found. Please request a new OTP.",
                "చెల్లుబాటు అయ్యే OTP లేదు. దయచేసి కొత్త OTP పొందండి.",
            )

        if otp_row["attempts"] >= OTP_MAX_ATTEMPTS:
            conn.execute(
                "UPDATE otp_codes SET used = 1 WHERE otp_id = ?", (otp_row["otp_id"],)
            )
            raise AuthError(
                429,
                "OTP_LOCKED",
                "Too many incorrect OTP attempts. Please request a new OTP.",
                "చాలాసార్లు తప్పు OTP నమోదు చేశారు. దయచేసి కొత్త OTP పొందండి.",
            )

        if utc_now() > datetime.fromisoformat(otp_row["expires_at"]):
            conn.execute(
                "UPDATE otp_codes SET used = 1 WHERE otp_id = ?", (otp_row["otp_id"],)
            )
            raise AuthError(
                400,
                "OTP_EXPIRED",
                "OTP has expired. Please request a new OTP.",
                "OTP గడువు ముగిసింది. దయచేసి కొత్త OTP పొందండి.",
            )

        expected_hash = hash_otp(otp_input, otp_row["otp_id"])
        if not hmac.compare_digest(expected_hash, otp_row["otp_hash"]):
            conn.execute(
                "UPDATE otp_codes SET attempts = attempts + 1 WHERE otp_id = ?",
                (otp_row["otp_id"],),
            )
            raise AuthError(
                400,
                "OTP_MISMATCH",
                "Invalid OTP. Please check and try again.",
                "తప్పు OTP. దయచేసి సరిచూసి మళ్లీ ప్రయత్నించండి.",
            )

        pw_hash, pw_salt = hash_password(new_password)
        conn.execute(
            """
            UPDATE users SET password_hash = ?, password_salt = ?, phone_verified = 1
            WHERE phone = ? AND role_id = ?
            """,
            (pw_hash, pw_salt, phone, role_id),
        )
        conn.execute(
            "UPDATE otp_codes SET used = 1 WHERE otp_id = ?", (otp_row["otp_id"],)
        )

        return {
            "message_en": "Password reset successful. You can now login with your new password.",
            "message_te": "పాస్‌వర్డ్ విజయవంతంగా మార్చబడింది. ఇప్పుడు కొత్త పాస్‌వర్డ్‌తో లాగిన్ అవ్వండి.",
        }


def get_user_by_token(token: str) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    with db_session() as conn:
        session_row = conn.execute(
            "SELECT * FROM sessions WHERE token = ?", (token,)
        ).fetchone()
        if not session_row:
            return None
        if utc_now() > datetime.fromisoformat(session_row["expires_at"]):
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            return None
        user_row = conn.execute(
            "SELECT * FROM users WHERE user_id = ?", (session_row["user_id"],)
        ).fetchone()
        if not user_row:
            return None
        return _serialize_user(conn, user_row)


def logout_token(token: str) -> None:
    if not token:
        return
    with db_session() as conn:
        conn.execute("DELETE FROM sessions WHERE token = ?", (token,))


def update_user_language(token: str, language: str) -> Dict[str, Any]:
    lang = "te" if language == "te" else "en"
    with db_session() as conn:
        session_row = conn.execute(
            "SELECT user_id FROM sessions WHERE token = ?", (token,)
        ).fetchone()
        if not session_row:
            raise AuthError(401, "UNAUTHORIZED", "Session expired.", "సెషన్ గడువు ముగిసింది.")
        conn.execute(
            "UPDATE users SET language = ? WHERE user_id = ?",
            (lang, session_row["user_id"]),
        )
        user_row = conn.execute(
            "SELECT * FROM users WHERE user_id = ?", (session_row["user_id"],)
        ).fetchone()
        return _serialize_user(conn, user_row)
