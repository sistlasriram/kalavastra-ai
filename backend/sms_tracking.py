"""Automated Transactional SMS Notification (MSG91 / Twilio / Indian DLT) & Real-Time Order Tracking."""

import base64
import hmac
import json
import os
import queue
import re
import secrets
import threading
import time
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from auth import AuthError, OTP_MAX_ATTEMPTS, OTP_TTL_MINUTES, hash_otp, normalize_phone, utc_now
from db import db_session
from onboarding import require_user

ROOT_DIR = Path(__file__).resolve().parent.parent

# Canonical 9-stage customer tracking pipeline + backward-compatible aliases
ORDER_STATUS_PIPELINE = [
    "Order Placed",
    "Order Confirmed",
    "Order Processing",
    "Production Started",
    "Tailoring Started",
    "Shipped",
    "Out for Delivery",
    "Delivered",
]

POST_DELIVERY_RETURN_STATUSES = [
    "Return Requested",
    "Exchange Requested",
    "Return Approved",
    "Exchange Approved",
    "Pickup Scheduled",
    "Returned & Refunded",
    "Exchanged",
    "Return Rejected",
]

ALL_ORDER_STATUSES = [
    "Pending",
    "Order Placed",
    "Confirmed",
    "Order Confirmed",
    "Order Processing",
    "In Production",
    "Production Started",
    "Tailoring",
    "Tailoring Started",
    "Shipped",
    "Out for Delivery",
    "Delivered",
    "Cancelled",
] + POST_DELIVERY_RETURN_STATUSES

STATUS_CANONICAL_MAP = {
    "Pending": "Order Placed",
    "Order Placed": "Order Placed",
    "Confirmed": "Order Confirmed",
    "Order Confirmed": "Order Confirmed",
    "Order Processing": "Order Processing",
    "In Production": "Production Started",
    "Production Started": "Production Started",
    "Tailoring": "Tailoring Started",
    "Tailoring Started": "Tailoring Started",
    "Shipped": "Shipped",
    "Out for Delivery": "Out for Delivery",
    "Delivered": "Delivered",
    "Cancelled": "Cancelled",
    "Return Requested": "Return Requested",
    "Exchange Requested": "Exchange Requested",
    "Return Approved": "Return Approved",
    "Exchange Approved": "Exchange Approved",
    "Pickup Scheduled": "Pickup Scheduled",
    "Returned & Refunded": "Returned & Refunded",
    "Exchanged": "Exchanged",
    "Return Rejected": "Return Rejected",
}

STATUS_DESCRIPTIONS_EN = {
    "Order Placed": "Order successfully received.",
    "Order Confirmed": "Seller / artisan has accepted the order.",
    "Order Processing": "Product preparation and quality check have started.",
    "Production Started": "Handloom weaver has started manufacturing on the loom.",
    "Tailoring Started": "Tailor has started cutting and stitching customization.",
    "Shipped": "Order has been dispatched from the workshop.",
    "Out for Delivery": "Order is out for delivery and arriving soon.",
    "Delivered": "Order successfully delivered.",
    "Cancelled": "Order cancellation confirmed.",
    "Return Requested": "Customer requested a post-delivery return.",
    "Exchange Requested": "Customer requested a post-delivery item exchange.",
    "Return Approved": "Seller / artisan approved the return request.",
    "Exchange Approved": "Seller / artisan approved the item exchange.",
    "Pickup Scheduled": "Reverse pickup scheduled at your delivery address.",
    "Returned & Refunded": "Returned item picked up and refund processed.",
    "Exchanged": "Replacement handloom item dispatched for exchange.",
    "Return Rejected": "Return / exchange request was reviewed and declined.",
}

STATUS_DESCRIPTIONS_TE = {
    "Order Placed": "ఆర్డర్ విజయవంతంగా స్వీకరించబడింది.",
    "Order Confirmed": "విక్రేత / కళాకారుడు ఆర్డర్‌ను అంగీకరించారు.",
    "Order Processing": "వస్త్రం తనిఖీ మరియు ప్యాకింగ్ తయారీ మొదలైంది.",
    "Production Started": "చేనేత కళాకారుడు మగ్గంపై నేయడం ప్రారంభించారు.",
    "Tailoring Started": "టైలర్ కటింగ్ మరియు కుట్టు పని ప్రారంభించారు.",
    "Shipped": "ఆర్డర్ పంపబడింది.",
    "Out for Delivery": "ఆర్డర్ డెలివరీకి బయలుదేరింది, త్వరలో చేరుతుంది.",
    "Delivered": "ఆర్డర్ విజయవంతంగా డెలివరీ చేయబడింది.",
    "Cancelled": "ఆర్డర్ రద్దు నిర్ధారించబడింది.",
    "Return Requested": "డెలివరీ తర్వాత రిటర్న్ అభ్యర్థన నమోదైంది.",
    "Exchange Requested": "డెలివరీ తర్వాత మార్పిడి (Exchange) అభ్యర్థన నమోదైంది.",
    "Return Approved": "రిటర్న్ అభ్యర్థన ఆమోదించబడింది.",
    "Exchange Approved": "మార్పిడి (Exchange) అభ్యర్థన ఆమోదించబడింది.",
    "Pickup Scheduled": "రిటర్న్ / ఎక్స్చేంజ్ పికప్ షెడ్యూల్ చేయబడింది.",
    "Returned & Refunded": "వస్తువు తిరిగి పొంది డబ్బు వాపసు (Refund) ప్రాసెస్ చేయబడింది.",
    "Exchanged": "మార్పిడి వస్త్రం విజయవంతంగా పంపబడింది.",
    "Return Rejected": "రిటర్న్ / ఎక్స్చేంజ్ అభ్యర్థన తిరస్కరించబడింది.",
}

DLT_TEMPLATES = {
    "Order Placed": "11071700000101",
    "Order Confirmed": "11071700000102",
    "Order Processing": "11071700000103",
    "Production Started": "11071700000104",
    "Tailoring Started": "11071700000105",
    "Shipped": "11071700000106",
    "Out for Delivery": "11071700000107",
    "Delivered": "11071700000108",
    "Cancelled": "11071700000109",
    "Return Requested": "11071700000110",
    "Exchange Requested": "11071700000111",
    "Return Approved": "11071700000112",
    "Exchange Approved": "11071700000113",
    "Pickup Scheduled": "11071700000114",
    "Returned & Refunded": "11071700000115",
    "Exchanged": "11071700000116",
    "Return Rejected": "11071700000117",
}

MAX_SMS_RETRIES = 3

_SMS_QUEUE: "queue.Queue[Dict[str, Any]]" = queue.Queue()
_WORKER_LOCK = threading.Lock()
_WORKER_STARTED = False


def _read_env_value(key: str, default: str = "") -> str:
    val = os.environ.get(key, "").strip()
    if val:
        return val
    env_file = ROOT_DIR / ".env"
    if env_file.is_file():
        try:
            for line in env_file.read_text(encoding="utf-8").splitlines():
                s = line.strip()
                if s.startswith(f"{key}="):
                    return s.split("=", 1)[1].strip().strip('"').strip("'")
        except Exception:
            pass
    return default


def mask_mobile(phone: str) -> str:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) >= 10:
        last4 = digits[-4:]
        return f"+91-XXXXXX{last4}"
    return "+91-XXXXXXXXXX"


def canonicalize_status(status: str) -> str:
    return STATUS_CANONICAL_MAP.get((status or "").strip(), (status or "Order Placed").strip())


def generate_tracking_id(order_id: str = "") -> str:
    suffix = uuid.uuid4().hex[:8].upper()
    if order_id:
        clean = re.sub(r"[^A-Za-z0-9]", "", order_id.split("_")[-1]).upper()
        if len(clean) >= 6:
            suffix = clean[:6] + secrets.token_hex(1).upper()
    return f"KLVTRK-{suffix}"


def _build_tracking_url(tracking_id: str) -> str:
    base = _read_env_value("APP_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
    return f"{base}/?track={urllib.parse.quote(tracking_id)}"


def get_sms_gateway_status() -> Dict[str, Any]:
    """Return safe, credential-free SMS & Indian DLT gateway status."""
    provider = _read_env_value("SMS_PROVIDER", "").lower()
    has_msg91 = bool(_read_env_value("MSG91_AUTH_KEY"))
    has_twilio = bool(_read_env_value("TWILIO_ACCOUNT_SID") and _read_env_value("TWILIO_AUTH_TOKEN"))

    if not provider:
        if has_msg91:
            provider = "msg91"
        elif has_twilio:
            provider = "twilio"
        else:
            provider = "dev"

    return {
        "provider": provider,
        "live_gateway_configured": (provider == "msg91" and has_msg91) or (provider == "twilio" and has_twilio),
        "dlt_sender_id": _read_env_value("MSG91_SENDER_ID", "KLVSTR"),
        "dlt_entity_registered": bool(_read_env_value("DLT_ENTITY_ID")) or provider == "dev",
        "supports_providers": ["msg91", "twilio", "dev"],
    }


def _format_order_sms_text(
    message_type: str,
    order_id: str,
    tracking_id: str,
    product_name: str,
    quantity: int,
    total_amount: float,
    order_date: str,
    note: str = "",
) -> str:
    tracking_url = _build_tracking_url(tracking_id)
    short_date = (order_date or "")[:10] or utc_now().strftime("%Y-%m-%d")
    pname = (product_name or "Handloom Item")[:42]

    if message_type == "Order Placed":
        return (
            f"KalaVastra: Order CONFIRMED ({message_type}). "
            f"ID: {order_id} | Item: {pname} x{quantity} | Total: Rs.{total_amount:,.0f} | Date: {short_date}. "
            f"Track Ref {tracking_id}: {tracking_url}"
        )

    status_phrases = {
        "Order Confirmed": f"Seller accepted your Order {order_id} ({pname} x{quantity}).",
        "Order Processing": f"Preparation & quality check started for Order {order_id} ({pname}).",
        "Production Started": f"Handloom weaver started weaving Order {order_id} ({pname}).",
        "Tailoring Started": f"Tailor started custom cutting/stitching for Order {order_id}.",
        "Shipped": f"Order {order_id} ({pname}) has been dispatched.",
        "Out for Delivery": f"Order {order_id} is OUT FOR DELIVERY today. Keep phone reachable.",
        "Delivered": f"Order {order_id} ({pname}) DELIVERED. Thank you for supporting Indian weavers!",
        "Cancelled": f"Order {order_id} cancellation confirmed. Stock/refund processed as applicable.",
        "Return Requested": f"Return request received for delivered Order {order_id} ({pname}). Review in progress.",
        "Exchange Requested": f"Exchange request received for delivered Order {order_id} ({pname}). Replacement review started.",
        "Return Approved": f"Return APPROVED for Order {order_id}. Reverse pickup will be scheduled shortly.",
        "Exchange Approved": f"Exchange APPROVED for Order {order_id}. Pickup & replacement dispatch underway.",
        "Pickup Scheduled": f"Reverse pickup SCHEDULED for Order {order_id}. Keep handloom tags intact.",
        "Returned & Refunded": f"Return completed for Order {order_id}. Refund Rs.{total_amount:,.0f} processed.",
        "Exchanged": f"Replacement item for Order {order_id} ({pname}) DISPATCHED via exchange.",
        "Return Rejected": f"Return/Exchange request for Order {order_id} was declined after inspection.",
    }
    summary = status_phrases.get(message_type, f"Order {order_id} status updated to {message_type}.")
    extra = f" Note: {note[:40]}." if note else ""
    return f"KalaVastra: {summary}{extra} Track {tracking_id}: {tracking_url}"


def _send_via_msg91(mobile_10: str, text: str, dlt_template_id: str) -> Tuple[bool, str]:
    authkey = _read_env_value("MSG91_AUTH_KEY")
    sender_id = _read_env_value("MSG91_SENDER_ID", "KLVSTR")
    template_id = _read_env_value("MSG91_TEMPLATE_ID", dlt_template_id)
    if not authkey:
        return False, "MSG91_AUTH_KEY missing"

    body = {
        "template_id": template_id,
        "sender": sender_id,
        "short_url": "0",
        "mobiles": f"91{mobile_10}",
        "VAR1": text[:160],
    }
    req = urllib.request.Request(
        "https://control.msg91.com/api/v5/flow/",
        data=json.dumps(body).encode("utf-8"),
        headers={"authkey": authkey, "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=8) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return 200 <= resp.status < 300, raw


def _send_via_twilio(mobile_10: str, text: str) -> Tuple[bool, str]:
    sid = _read_env_value("TWILIO_ACCOUNT_SID")
    token = _read_env_value("TWILIO_AUTH_TOKEN")
    from_num = _read_env_value("TWILIO_FROM_NUMBER")
    if not (sid and token and from_num):
        return False, "Twilio credentials missing"

    auth_b64 = base64.b64encode(f"{sid}:{token}".encode("utf-8")).decode("ascii")
    form = urllib.parse.urlencode({"To": f"+91{mobile_10}", "From": from_num, "Body": text}).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
        data=form,
        headers={
            "Authorization": f"Basic {auth_b64}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=8) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return 200 <= resp.status < 300, raw


def _deliver_with_retries(job: Dict[str, Any]) -> None:
    """Deliver a queued SMS via MSG91/Twilio or Local Indian DLT Sandbox with bounded retries."""
    notif_id = job["notification_id"]
    mobile = job["mobile_number"]
    text = job["message_content"]
    dlt_tpl = job["dlt_template_id"]
    db_path_snapshot = job["db_path"]
    fail_before_success = int(job.get("simulate_transient_failures") or 0)

    gw = get_sms_gateway_status()
    provider = gw["provider"]
    attempts = 0
    delivered = False
    delivery_status = "Failed"
    provider_resp = ""
    provider_name = "Local-DLT-Gateway"

    while attempts < MAX_SMS_RETRIES and not delivered:
        attempts += 1
        try:
            if attempts <= fail_before_success:
                raise RuntimeError(f"Simulated transient SMS carrier timeout on attempt {attempts}")

            if provider == "msg91" and gw["live_gateway_configured"]:
                provider_name = "MSG91-DLT"
                ok, raw = _send_via_msg91(mobile, text, dlt_tpl)
                if not ok:
                    raise RuntimeError(f"MSG91 HTTP error: {raw[:180]}")
                delivered = True
                delivery_status = "Sent"
                provider_resp = json.dumps({"gateway": "MSG91", "status": "accepted", "detail": raw[:180]})
            elif provider == "twilio" and gw["live_gateway_configured"]:
                provider_name = "Twilio-SMS"
                ok, raw = _send_via_twilio(mobile, text)
                if not ok:
                    raise RuntimeError(f"Twilio HTTP error: {raw[:180]}")
                delivered = True
                delivery_status = "Sent"
                provider_resp = json.dumps({"gateway": "Twilio", "status": "queued", "detail": raw[:180]})
            else:
                provider_name = "Local-DLT-Gateway"
                sim_id = f"DLT-{uuid.uuid4().hex[:10].upper()}"
                print(
                    f"[ORDER-SMS] To +91-{mobile} | Sender={gw['dlt_sender_id']} | "
                    f"DLT={dlt_tpl} | Attempt={attempts} | {text}"
                )
                delivered = True
                delivery_status = "Delivered (Simulated)"
                provider_resp = json.dumps(
                    {
                        "gateway": "Local-DLT-Gateway",
                        "sender_id": gw["dlt_sender_id"],
                        "dlt_template_id": dlt_tpl,
                        "message_id": sim_id,
                        "attempts": attempts,
                    }
                )
        except Exception as exc:
            provider_resp = json.dumps({"error": str(exc)[:200], "attempt": attempts})
            if attempts < MAX_SMS_RETRIES:
                time.sleep(0.02 if fail_before_success else 0.25 * attempts)

    # Ensure updates go to the exact SQLite DB used when this notification was queued
    import db as db_mod

    orig_path = db_mod.DB_PATH
    try:
        if db_path_snapshot:
            db_mod.DB_PATH = Path(db_path_snapshot)
        with db_session() as conn:
            conn.execute(
                """
                UPDATE sms_notification_history
                SET delivery_status = ?, provider_response = ?, provider_name = ?,
                    retry_count = ?, sent_timestamp = ?
                WHERE notification_id = ?
                """,
                (
                    delivery_status,
                    provider_resp,
                    provider_name,
                    max(0, attempts - 1),
                    utc_now().isoformat(),
                    notif_id,
                ),
            )
    finally:
        db_mod.DB_PATH = orig_path


def _sms_worker_loop() -> None:
    while True:
        job = _SMS_QUEUE.get()
        try:
            _deliver_with_retries(job)
        except Exception as exc:
            print(f"[SMS-WORKER-ERROR] {exc}")
        finally:
            _SMS_QUEUE.task_done()


def _ensure_worker_started() -> None:
    global _WORKER_STARTED
    with _WORKER_LOCK:
        if not _WORKER_STARTED:
            t = threading.Thread(target=_sms_worker_loop, name="KalaVastra-SMS-Worker", daemon=True)
            t.start()
            _WORKER_STARTED = True


def flush_sms_queue(timeout: float = 3.0) -> None:
    """Wait until all currently queued background SMS notifications finish delivery."""
    deadline = time.monotonic() + max(0.2, timeout)
    while not _SMS_QUEUE.empty() and time.monotonic() < deadline:
        time.sleep(0.02)
    _SMS_QUEUE.join()


def record_tracking_event(
    conn,
    order_id: str,
    tracking_id: str,
    status: str,
    actor_role: str = "system",
    actor_name: str = "",
    note: str = "",
    location: str = "",
) -> str:
    canon = canonicalize_status(status)
    ev_id = f"ev_{uuid.uuid4().hex[:12]}"
    conn.execute(
        """
        INSERT INTO order_tracking_events (
            event_id, order_id, tracking_id, status, actor_role, actor_name, note, location, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            ev_id,
            order_id,
            tracking_id,
            canon,
            actor_role,
            actor_name,
            note or STATUS_DESCRIPTIONS_EN.get(canon, ""),
            location,
            utc_now().isoformat(),
        ),
    )
    return ev_id


def queue_order_status_sms(
    conn,
    order_id: str,
    tracking_id: str,
    customer_id: str,
    status: str,
    product_name: str,
    quantity: int,
    total_amount: float,
    order_date: str,
    note: str = "",
    simulate_transient_failures: int = 0,
) -> Dict[str, Any]:
    """
    Create SMS history record with duplicate prevention and enqueue async delivery.
    Respects customer sms_consent and order sms_consent flags.
    """
    message_type = canonicalize_status(status)

    # Duplicate prevention for same order + status update
    existing = conn.execute(
        "SELECT notification_id, delivery_status FROM sms_notification_history WHERE order_id = ? AND message_type = ?",
        (order_id, message_type),
    ).fetchone()
    if existing:
        return {
            "notification_id": existing["notification_id"],
            "message_type": message_type,
            "delivery_status": existing["delivery_status"],
            "duplicate_prevented": True,
        }

    cust_row = conn.execute(
        "SELECT u.phone, COALESCE(u.sms_consent, 1) AS user_consent, COALESCE(u.phone_verified, 0) AS phone_verified "
        "FROM users u WHERE u.user_id = ?",
        (customer_id,),
    ).fetchone()
    ord_row = conn.execute(
        "SELECT COALESCE(sms_consent, 1) AS ord_consent FROM orders WHERE order_id = ?",
        (order_id,),
    ).fetchone()

    mobile = cust_row["phone"] if cust_row else ""
    consent_ok = bool(
        (cust_row and int(cust_row["user_consent"]) == 1)
        and (not ord_row or int(ord_row["ord_consent"]) == 1)
    )

    msg_text = _format_order_sms_text(
        message_type=message_type,
        order_id=order_id,
        tracking_id=tracking_id,
        product_name=product_name,
        quantity=quantity,
        total_amount=float(total_amount or 0),
        order_date=order_date,
        note=note,
    )
    dlt_tpl = DLT_TEMPLATES.get(message_type, "11071700000100")
    notif_id = f"sms_{uuid.uuid4().hex[:12]}"
    now_iso = utc_now().isoformat()

    if not mobile:
        conn.execute(
            """
            INSERT INTO sms_notification_history (
                notification_id, customer_id, order_id, mobile_number, message_type,
                message_content, sent_timestamp, delivery_status, provider_response,
                provider_name, dlt_template_id, retry_count
            ) VALUES (?, ?, ?, '', ?, ?, ?, 'Failed', ?, 'None', ?, 0)
            """,
            (
                notif_id,
                customer_id,
                order_id,
                message_type,
                msg_text,
                now_iso,
                json.dumps({"reason": "Customer mobile missing"}),
                dlt_tpl,
            ),
        )
        return {"notification_id": notif_id, "message_type": message_type, "delivery_status": "Failed", "duplicate_prevented": False}

    if not consent_ok:
        conn.execute(
            """
            INSERT INTO sms_notification_history (
                notification_id, customer_id, order_id, mobile_number, message_type,
                message_content, sent_timestamp, delivery_status, provider_response,
                provider_name, dlt_template_id, retry_count
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Skipped (No Consent)', ?, 'Policy-Guard', ?, 0)
            """,
            (
                notif_id,
                customer_id,
                order_id,
                mobile,
                message_type,
                msg_text,
                now_iso,
                json.dumps({"reason": "Customer opted out of transactional SMS"}),
                dlt_tpl,
            ),
        )
        return {
            "notification_id": notif_id,
            "message_type": message_type,
            "delivery_status": "Skipped (No Consent)",
            "duplicate_prevented": False,
        }

    conn.execute(
        """
        INSERT INTO sms_notification_history (
            notification_id, customer_id, order_id, mobile_number, message_type,
            message_content, sent_timestamp, delivery_status, provider_response,
            provider_name, dlt_template_id, retry_count
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Queued', ?, ?, ?, 0)
        """,
        (
            notif_id,
            customer_id,
            order_id,
            mobile,
            message_type,
            msg_text,
            now_iso,
            json.dumps({"status": "Queued for background dispatch"}),
            get_sms_gateway_status()["provider"].upper(),
            dlt_tpl,
        ),
    )

    import db as db_mod

    _ensure_worker_started()
    _SMS_QUEUE.put(
        {
            "notification_id": notif_id,
            "mobile_number": mobile,
            "message_content": msg_text,
            "dlt_template_id": dlt_tpl,
            "db_path": str(db_mod.DB_PATH),
            "simulate_transient_failures": simulate_transient_failures,
        }
    )

    return {
        "notification_id": notif_id,
        "message_type": message_type,
        "delivery_status": "Queued",
        "masked_mobile": mask_mobile(mobile),
        "tracking_id": tracking_id,
        "tracking_url": _build_tracking_url(tracking_id),
        "preview": msg_text,
        "duplicate_prevented": False,
    }


def _dispatch_otp_sms(phone: str, otp_code: str, purpose_label: str) -> bool:
    gw = get_sms_gateway_status()
    provider = gw["provider"]
    text = f"KalaVastra: Your OTP for {purpose_label} is {otp_code}. Valid for {OTP_TTL_MINUTES} minutes. Do not share."
    if provider == "msg91" and gw["live_gateway_configured"]:
        _send_via_msg91(phone, text, "11071700000100")
        return False
    if provider == "twilio" and gw["live_gateway_configured"]:
        _send_via_twilio(phone, text)
        return False
    print(f"[SMS-OTP-DEV] To +91-{phone} ({purpose_label}): OTP {otp_code}")
    return True


def send_customer_verification_otp(token: str) -> Dict[str, Any]:
    """Send 6-digit OTP to the logged-in customer's registered mobile for SMS notification verification."""
    user = require_user(token)
    phone = user["phone"]
    role_id = user.get("role_id") or "role_customer"
    otp_code = f"{secrets.randbelow(900000) + 100000}"
    otp_id = f"otp_{uuid.uuid4().hex[:12]}"
    now = utc_now()
    expires = now + timedelta(minutes=OTP_TTL_MINUTES)

    with db_session() as conn:
        conn.execute(
            "UPDATE otp_codes SET used = 1 WHERE phone = ? AND purpose = 'sms_verify' AND used = 0",
            (phone,),
        )
        conn.execute(
            """
            INSERT INTO otp_codes (otp_id, phone, role_id, otp_hash, purpose, expires_at, used, attempts, created_at)
            VALUES (?, ?, ?, ?, 'sms_verify', ?, 0, 0, ?)
            """,
            (otp_id, phone, role_id, hash_otp(otp_code, otp_id), expires.isoformat(), now.isoformat()),
        )

    is_dev = _dispatch_otp_sms(phone, otp_code, "Order SMS Verification")
    res: Dict[str, Any] = {
        "masked_mobile": mask_mobile(phone),
        "expires_in_seconds": OTP_TTL_MINUTES * 60,
        "message_en": f"6-digit verification OTP sent to {mask_mobile(phone)}.",
        "message_te": f"{mask_mobile(phone)} నంబర్‌కు 6 అంకెల ధృవీకరణ OTP పంపబడింది.",
    }
    if is_dev:
        res["dev_otp"] = otp_code
    return res


def confirm_customer_verification_otp(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Verify the 6-digit OTP and save customer's mobile verification & SMS consent status."""
    user = require_user(token)
    phone = user["phone"]
    otp_input = re.sub(r"\D", "", str(payload.get("otp") or ""))
    consent = 1 if payload.get("sms_consent", True) else 0
    if not re.fullmatch(r"\d{6}", otp_input):
        raise AuthError(400, "INVALID_OTP", "Enter the 6-digit OTP.", "దయచేసి 6 అంకెల OTP నమోదు చేయండి.")

    with db_session() as conn:
        _verify_otp_row(conn, phone, "sms_verify", otp_input)
        conn.execute(
            "UPDATE users SET phone_verified = 1, sms_consent = ? WHERE user_id = ?",
            (consent, user["user_id"]),
        )
    return {
        "phone_verified": True,
        "sms_consent": bool(consent),
        "masked_mobile": mask_mobile(phone),
        "message_en": "Mobile number verified for live Order SMS updates.",
        "message_te": "ఆర్డర్ SMS అప్‌డేట్ల కోసం మీ మొబైల్ నంబర్ ధృవీకరించబడింది.",
    }


def update_sms_consent(token: str, sms_consent: bool) -> Dict[str, Any]:
    user = require_user(token)
    val = 1 if sms_consent else 0
    with db_session() as conn:
        conn.execute("UPDATE users SET sms_consent = ? WHERE user_id = ?", (val, user["user_id"]))
    return {
        "sms_consent": bool(val),
        "message_en": "Transactional SMS alerts enabled." if val else "Transactional SMS alerts paused.",
        "message_te": "ఆర్డర్ SMS అలర్ట్‌లు ఆన్ చేయబడ్డాయి." if val else "ఆర్డర్ SMS అలర్ట్‌లు ఆపబడ్డాయి.",
    }


def _verify_otp_row(conn, phone: str, purpose: str, otp_input: str) -> None:
    row = conn.execute(
        """
        SELECT * FROM otp_codes
        WHERE phone = ? AND purpose = ? AND used = 0
        ORDER BY created_at DESC LIMIT 1
        """,
        (phone, purpose),
    ).fetchone()
    if not row:
        raise AuthError(404, "OTP_NOT_FOUND", "No active OTP found. Request a new OTP.", "చెల్లుబాటు అయ్యే OTP లేదు. కొత్త OTP పొందండి.")
    if row["attempts"] >= OTP_MAX_ATTEMPTS:
        conn.execute("UPDATE otp_codes SET used = 1 WHERE otp_id = ?", (row["otp_id"],))
        raise AuthError(429, "OTP_LOCKED", "Too many wrong OTP attempts.", "చాలాసార్లు తప్పు OTP నమోదు చేశారు.")
    if utc_now() > datetime.fromisoformat(row["expires_at"]):
        conn.execute("UPDATE otp_codes SET used = 1 WHERE otp_id = ?", (row["otp_id"],))
        raise AuthError(400, "OTP_EXPIRED", "OTP expired. Request a new OTP.", "OTP గడువు ముగిసింది.")
    if not hmac.compare_digest(hash_otp(otp_input, row["otp_id"]), row["otp_hash"]):
        conn.execute("UPDATE otp_codes SET attempts = attempts + 1 WHERE otp_id = ?", (row["otp_id"],))
        raise AuthError(400, "OTP_MISMATCH", "Invalid OTP.", "తప్పు OTP.")
    conn.execute("UPDATE otp_codes SET used = 1 WHERE otp_id = ?", (row["otp_id"],))


def send_tracking_lookup_otp(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Send 6-digit OTP to customer's registered mobile number so they can track an order securely."""
    ref = str(payload.get("order_ref") or payload.get("order_id") or payload.get("tracking_id") or "").strip()
    phone = normalize_phone(str(payload.get("phone") or ""))
    if not ref:
        raise AuthError(400, "ORDER_REF_REQUIRED", "Enter an Order ID or Tracking ID.", "ఆర్డర్ ఐడి లేదా ట్రాకింగ్ ఐడి నమోదు చేయండి.")

    with db_session() as conn:
        row = conn.execute(
            """
            SELECT o.order_id, o.tracking_id, u.user_id, u.phone, u.role_id
            FROM orders o
            JOIN users u ON o.customer_id = u.user_id
            WHERE (UPPER(o.order_id) = UPPER(?) OR UPPER(o.tracking_id) = UPPER(?))
              AND u.phone = ?
            """,
            (ref, ref, phone),
        ).fetchone()
        if not row:
            raise AuthError(
                404,
                "TRACKING_NOT_FOUND",
                "No matching order found for this Order/Tracking ID and mobile number.",
                "ఈ ఆర్డర్/ట్రాకింగ్ ఐడి మరియు మొబైల్ నంబర్‌తో ఆర్డర్ కనుగొనబడలేదు.",
            )

        otp_code = f"{secrets.randbelow(900000) + 100000}"
        otp_id = f"otp_{uuid.uuid4().hex[:12]}"
        now = utc_now()
        expires = now + timedelta(minutes=OTP_TTL_MINUTES)
        conn.execute("UPDATE otp_codes SET used = 1 WHERE phone = ? AND purpose = 'order_track' AND used = 0", (phone,))
        conn.execute(
            """
            INSERT INTO otp_codes (otp_id, phone, role_id, otp_hash, purpose, expires_at, used, attempts, created_at)
            VALUES (?, ?, ?, ?, 'order_track', ?, 0, 0, ?)
            """,
            (otp_id, phone, row["role_id"], hash_otp(otp_code, otp_id), expires.isoformat(), now.isoformat()),
        )

    is_dev = _dispatch_otp_sms(phone, otp_code, f"Order Tracking ({row['tracking_id']})")
    res: Dict[str, Any] = {
        "order_id": row["order_id"],
        "tracking_id": row["tracking_id"],
        "masked_mobile": mask_mobile(phone),
        "expires_in_seconds": OTP_TTL_MINUTES * 60,
        "message_en": f"Tracking OTP sent to {mask_mobile(phone)}.",
        "message_te": f"{mask_mobile(phone)} నంబర్‌కు ట్రాకింగ్ OTP పంపబడింది.",
    }
    if is_dev:
        res["dev_otp"] = otp_code
    return res


def _serialize_tracking_bundle(conn, order_row) -> Dict[str, Any]:
    oid = order_row["order_id"]
    tid = order_row["tracking_id"] or f"KLVTRK-{oid.split('_')[-1][:8].upper()}"
    canon_status = canonicalize_status(order_row["status"])

    items = [
        dict(r)
        for r in conn.execute(
            """
            SELECT oi.quantity, oi.unit_price, p.name, p.name_te, p.image_url, p.category
            FROM order_items oi
            JOIN products p ON oi.product_id = p.product_id
            WHERE oi.order_id = ?
            """,
            (oid,),
        ).fetchall()
    ]
    events = [
        dict(r)
        for r in conn.execute(
            """
            SELECT event_id, status, actor_role, actor_name, note, location, created_at
            FROM order_tracking_events
            WHERE order_id = ?
            ORDER BY created_at ASC
            """,
            (oid,),
        ).fetchall()
    ]
    sms_rows = conn.execute(
        """
        SELECT notification_id, order_id, mobile_number, message_type, message_content,
               sent_timestamp, delivery_status, provider_response, provider_name, dlt_template_id, retry_count
        FROM sms_notification_history
        WHERE order_id = ?
        ORDER BY sent_timestamp DESC
        """,
        (oid,),
    ).fetchall()
    sms_history = []
    for sr in sms_rows:
        d = dict(sr)
        d["masked_mobile"] = mask_mobile(d.pop("mobile_number", ""))
        sms_history.append(d)

    is_post_delivery_return = canon_status in POST_DELIVERY_RETURN_STATUSES
    current_idx = (
        len(ORDER_STATUS_PIPELINE) - 1
        if is_post_delivery_return
        else (ORDER_STATUS_PIPELINE.index(canon_status) if canon_status in ORDER_STATUS_PIPELINE else -1)
    )
    timeline = []
    ev_by_status = {}
    for ev in events:
        ev_by_status[ev["status"]] = ev
    for idx, step_name in enumerate(ORDER_STATUS_PIPELINE):
        ev = ev_by_status.get(step_name)
        done = canon_status != "Cancelled" and current_idx >= idx
        timeline.append(
            {
                "step": step_name,
                "description_en": STATUS_DESCRIPTIONS_EN.get(step_name, ""),
                "description_te": STATUS_DESCRIPTIONS_TE.get(step_name, ""),
                "completed": done,
                "is_current": canon_status == step_name,
                "timestamp": ev["created_at"] if ev else None,
                "actor_role": ev["actor_role"] if ev else None,
                "note": ev["note"] if ev else None,
            }
        )
    if is_post_delivery_return:
        seen_post = set()
        for ev in events:
            st_n = ev["status"]
            if st_n in POST_DELIVERY_RETURN_STATUSES and st_n not in seen_post:
                seen_post.add(st_n)
                timeline.append(
                    {
                        "step": st_n,
                        "description_en": STATUS_DESCRIPTIONS_EN.get(st_n, ""),
                        "description_te": STATUS_DESCRIPTIONS_TE.get(st_n, ""),
                        "completed": True,
                        "is_current": canon_status == st_n,
                        "timestamp": ev["created_at"],
                        "actor_role": ev["actor_role"],
                        "note": ev["note"],
                    }
                )
    if canon_status == "Cancelled":
        ev_c = ev_by_status.get("Cancelled")
        timeline.append(
            {
                "step": "Cancelled",
                "description_en": STATUS_DESCRIPTIONS_EN["Cancelled"],
                "description_te": STATUS_DESCRIPTIONS_TE["Cancelled"],
                "completed": True,
                "is_current": True,
                "timestamp": ev_c["created_at"] if ev_c else order_row["updated_at"],
                "actor_role": ev_c["actor_role"] if ev_c else "system",
                "note": ev_c["note"] if ev_c else "Order cancelled.",
            }
        )

    cust = conn.execute("SELECT name, phone, COALESCE(phone_verified, 0) AS phone_verified, COALESCE(sms_consent, 1) AS sms_consent FROM users WHERE user_id = ?", (order_row["customer_id"],)).fetchone()
    weaver = conn.execute("SELECT name FROM users WHERE user_id = ?", (order_row["weaver_id"],)).fetchone() if order_row["weaver_id"] else None
    tailor = conn.execute("SELECT name FROM users WHERE user_id = ?", (order_row["tailor_id"],)).fetchone() if order_row["tailor_id"] else None
    ret_row = conn.execute(
        "SELECT * FROM return_exchange_requests WHERE order_id = ? ORDER BY created_at DESC LIMIT 1",
        (oid,),
    ).fetchone()

    return {
        "order_id": oid,
        "tracking_id": tid,
        "tracking_url": _build_tracking_url(tid),
        "status": order_row["status"],
        "canonical_status": canon_status,
        "status_description_en": STATUS_DESCRIPTIONS_EN.get(canon_status, ""),
        "status_description_te": STATUS_DESCRIPTIONS_TE.get(canon_status, ""),
        "total_amount": float(order_row["total_amount"]),
        "payment_method": order_row["payment_method"] if "payment_method" in order_row.keys() else "COD",
        "shipping_address": order_row["shipping_address"],
        "order_date": order_row["order_date"],
        "updated_at": order_row["updated_at"],
        "customer_name": cust["name"] if cust else "",
        "masked_mobile": mask_mobile(cust["phone"] if cust else ""),
        "phone_verified": bool(cust["phone_verified"]) if cust else False,
        "sms_consent": bool(cust["sms_consent"]) if cust else True,
        "weaver_name": weaver["name"] if weaver else None,
        "tailor_name": tailor["name"] if tailor else None,
        "items": items,
        "timeline": timeline,
        "events": events,
        "sms_history": sms_history,
        "return_exchange": dict(ret_row) if ret_row else None,
        "gateway_status": get_sms_gateway_status(),
    }


def track_order_details(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Track a single order with full 9-stage timeline & SMS delivery log.
    Requires either authenticated order participant token OR (order_ref + phone + verified OTP).
    """
    ref = str(payload.get("order_ref") or payload.get("order_id") or payload.get("tracking_id") or "").strip()
    if not ref:
        raise AuthError(400, "ORDER_REF_REQUIRED", "Please enter an Order ID or Tracking ID.", "దయచేసి ఆర్డర్ ఐడి లేదా ట్రాకింగ్ ఐడి నమోదు చేయండి.")

    user = None
    if token:
        try:
            user = require_user(token)
        except AuthError:
            user = None

    with db_session() as conn:
        order_row = conn.execute(
            "SELECT * FROM orders WHERE UPPER(order_id) = UPPER(?) OR UPPER(tracking_id) = UPPER(?)",
            (ref, ref),
        ).fetchone()
        if not order_row:
            raise AuthError(404, "ORDER_NOT_FOUND", "Order not found.", "ఆర్డర్ కనుగొనబడలేదు.")

        # Path A: Authenticated user authorized on this order
        if user and (
            user["user_id"] in (order_row["customer_id"], order_row["weaver_id"], order_row["tailor_id"])
            or (user["role"] == "tailor" and order_row["tailor_id"] is None)
        ):
            return _serialize_tracking_bundle(conn, order_row)

        # Path B: OTP-verified mobile lookup
        raw_phone = str(payload.get("phone") or "").strip()
        otp_input = re.sub(r"\D", "", str(payload.get("otp") or ""))
        if not raw_phone:
            raise AuthError(
                401,
                "MOBILE_VERIFICATION_REQUIRED",
                "Enter your registered mobile number and verify with OTP to track this order.",
                "ఈ ఆర్డర్‌ను ట్రాక్ చేయడానికి మీ నమోదైన మొబైల్ నంబర్ మరియు OTP నమోదు చేయండి.",
            )
        phone = normalize_phone(raw_phone)
        cust = conn.execute("SELECT user_id, phone FROM users WHERE user_id = ?", (order_row["customer_id"],)).fetchone()
        if not cust or cust["phone"] != phone:
            raise AuthError(
                403,
                "PHONE_MISMATCH",
                "This mobile number does not match the registered customer for this order.",
                "ఈ మొబైల్ నంబర్ ఈ ఆర్డర్ కస్టమర్ నంబర్‌తో సరిపోలడం లేదు.",
            )
        if not re.fullmatch(r"\d{6}", otp_input):
            raise AuthError(
                401,
                "OTP_REQUIRED",
                "Please enter the 6-digit tracking OTP sent to your mobile.",
                "మీ మొబైల్‌కు పంపబడిన 6 అంకెల ట్రాకింగ్ OTP నమోదు చేయండి.",
            )
        _verify_otp_row(conn, phone, "order_track", otp_input)
        conn.execute("UPDATE users SET phone_verified = 1 WHERE user_id = ?", (cust["user_id"],))
        return _serialize_tracking_bundle(conn, order_row)


def list_sms_notification_history(token: str, order_id: str = "") -> Dict[str, Any]:
    """List SMS notification history for the authenticated customer (or weaver/tailor order items), masking mobile numbers."""
    user = require_user(token)
    uid = user["user_id"]
    role = user["role"]

    with db_session() as conn:
        if role == "customer":
            where = "s.customer_id = ?"
            params: Tuple[Any, ...] = (uid,)
        elif role == "weaver":
            where = "o.weaver_id = ?"
            params = (uid,)
        else:
            where = "(o.tailor_id = ? OR o.tailor_id IS NULL)"
            params = (uid,)

        if order_id:
            where += " AND s.order_id = ?"
            params = params + (order_id,)

        rows = conn.execute(
            f"""
            SELECT s.*, o.tracking_id, o.status AS current_order_status
            FROM sms_notification_history s
            JOIN orders o ON s.order_id = o.order_id
            WHERE {where}
            ORDER BY s.sent_timestamp DESC
            LIMIT 60
            """,
            params,
        ).fetchall()

        history = []
        for r in rows:
            d = dict(r)
            d["masked_mobile"] = mask_mobile(d.pop("mobile_number", ""))
            history.append(d)

        u_row = conn.execute(
            "SELECT phone, COALESCE(phone_verified, 0) AS phone_verified, COALESCE(sms_consent, 1) AS sms_consent "
            "FROM users WHERE user_id = ?",
            (uid,),
        ).fetchone()

        return {
            "history": history,
            "masked_mobile": mask_mobile(u_row["phone"] if u_row else user["phone"]),
            "phone_verified": bool(u_row["phone_verified"]) if u_row else False,
            "sms_consent": bool(u_row["sms_consent"]) if u_row else True,
            "gateway": get_sms_gateway_status(),
        }
