"""Direct Customer <-> Tailor Chat Interaction via Mobile Number (Interact Section)."""

import uuid
from typing import Any, Dict, List

from auth import AuthError, normalize_phone, utc_now
from db import db_session
from onboarding import require_user


def _require_customer_or_tailor(token: str) -> Dict[str, Any]:
    user = require_user(token)
    if user["role"] not in ("customer", "tailor"):
        raise AuthError(
            403,
            "FORBIDDEN",
            "Customer-Tailor Interact chat is available for Customer and Tailor accounts only.",
            "కస్టమర్-టైలర్ చాట్ కేవలం కస్టమర్ మరియు టైలర్ ఖాతాలకు మాత్రమే అందుబాటులో ఉంటుంది.",
        )
    return user


def _resolve_peer(conn, current_user: Dict[str, Any], raw_phone: str = "", raw_id: str = "") -> Dict[str, Any]:
    """Find the opposite-role user (Customer <-> Tailor) by 10-digit mobile number or user_id."""
    target_role = "role_tailor" if current_user["role"] == "customer" else "role_customer"
    target_label_en = "Tailor" if current_user["role"] == "customer" else "Customer"
    target_label_te = "టైలర్" if current_user["role"] == "customer" else "కస్టమర్"

    if raw_phone:
        phone = normalize_phone(raw_phone)
        row = conn.execute(
            """
            SELECT u.user_id, u.name, u.phone, r.role_name AS role
            FROM users u
            JOIN roles r ON u.role_id = r.role_id
            WHERE u.phone = ? AND u.role_id = ?
            """,
            (phone, target_role),
        ).fetchone()
    elif raw_id:
        row = conn.execute(
            """
            SELECT u.user_id, u.name, u.phone, r.role_name AS role
            FROM users u
            JOIN roles r ON u.role_id = r.role_id
            WHERE u.user_id = ? AND u.role_id = ?
            """,
            (raw_id, target_role),
        ).fetchone()
    else:
        raise AuthError(
            400,
            "MISSING_PEER",
            f"Please enter the {target_label_en}'s 10-digit mobile number.",
            f"దయచేసి {target_label_te} 10 అంకెల మొబైల్ నంబర్ నమోదు చేయండి.",
        )

    if not row:
        raise AuthError(
            404,
            "PEER_NOT_FOUND",
            f"No registered {target_label_en} found with that mobile number.",
            f"ఈ మొబైల్ నంబర్‌తో నమోదైన {target_label_te} కనుగొనబడలేదు.",
        )

    peer = dict(row)
    if peer["role"] == "tailor":
        t = conn.execute(
            "SELECT services, experience_years, location FROM tailors WHERE tailor_id = ?",
            (peer["user_id"],),
        ).fetchone()
        if t:
            peer.update(dict(t))
    else:
        c = conn.execute(
            "SELECT preferences FROM customers WHERE customer_id = ?",
            (peer["user_id"],),
        ).fetchone()
        if c:
            peer.update(dict(c))
    return peer


def list_interact_contacts(token: str) -> Dict[str, Any]:
    """List opposite-role contacts with mobile numbers, unread message counts, and last chat preview."""
    user = _require_customer_or_tailor(token)
    uid = user["user_id"]
    is_customer = user["role"] == "customer"

    with db_session() as conn:
        if is_customer:
            rows = conn.execute(
                """
                SELECT u.user_id, u.name, u.phone, 'tailor' AS role,
                       t.services, t.experience_years, t.location
                FROM tailors t
                JOIN users u ON t.tailor_id = u.user_id
                ORDER BY t.experience_years DESC, u.created_at DESC
                """
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT u.user_id, u.name, u.phone, 'customer' AS role,
                       c.preferences
                FROM customers c
                JOIN users u ON c.customer_id = u.user_id
                ORDER BY u.created_at DESC
                """
            ).fetchall()

        contacts: List[Dict[str, Any]] = []
        total_unread = 0
        for r in rows:
            d = dict(r)
            cust_id = uid if is_customer else d["user_id"]
            tailor_id = d["user_id"] if is_customer else uid

            last_msg = conn.execute(
                """
                SELECT message, sender_role, created_at
                FROM direct_chats
                WHERE customer_id = ? AND tailor_id = ?
                ORDER BY created_at DESC LIMIT 1
                """,
                (cust_id, tailor_id),
            ).fetchone()

            unread = conn.execute(
                """
                SELECT COUNT(*) FROM direct_chats
                WHERE customer_id = ? AND tailor_id = ? AND sender_id != ? AND is_read = 0
                """,
                (cust_id, tailor_id, uid),
            ).fetchone()[0]

            d["last_message"] = last_msg["message"] if last_msg else ""
            d["last_at"] = last_msg["created_at"] if last_msg else ""
            d["unread_count"] = int(unread)
            total_unread += int(unread)
            contacts.append(d)

        # Float contacts with existing conversations / unread messages to the top
        contacts.sort(key=lambda c: (c["unread_count"] > 0, bool(c["last_at"]), c["last_at"]), reverse=True)
        return {"contacts": contacts, "total_unread": total_unread}


def get_interact_messages(token: str, peer_phone: str = "", peer_id: str = "") -> Dict[str, Any]:
    """Fetch full Customer <-> Tailor thread by peer mobile number or ID and mark incoming as read."""
    user = _require_customer_or_tailor(token)
    uid = user["user_id"]
    is_customer = user["role"] == "customer"

    with db_session() as conn:
        peer = _resolve_peer(conn, user, raw_phone=peer_phone, raw_id=peer_id)
        cust_id = uid if is_customer else peer["user_id"]
        tailor_id = peer["user_id"] if is_customer else uid

        conn.execute(
            """
            UPDATE direct_chats
            SET is_read = 1
            WHERE customer_id = ? AND tailor_id = ? AND sender_id != ? AND is_read = 0
            """,
            (cust_id, tailor_id, uid),
        )

        rows = conn.execute(
            """
            SELECT chat_msg_id, customer_id, tailor_id, sender_role, sender_id,
                   sender_phone, recipient_phone, message, is_read, created_at
            FROM direct_chats
            WHERE customer_id = ? AND tailor_id = ?
            ORDER BY created_at ASC
            LIMIT 100
            """,
            (cust_id, tailor_id),
        ).fetchall()

        return {"peer": peer, "messages": [dict(r) for r in rows]}


def send_interact_message(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Send a Customer <-> Tailor direct message resolved via recipient's mobile number."""
    user = _require_customer_or_tailor(token)
    uid = user["user_id"]
    is_customer = user["role"] == "customer"

    recipient_phone = str(payload.get("recipient_phone") or payload.get("phone") or "").strip()
    recipient_id = str(payload.get("recipient_id") or "").strip()
    msg_text = str(payload.get("message") or "").strip()

    if not msg_text:
        raise AuthError(
            400,
            "EMPTY_MESSAGE",
            "Please type or speak a message to send.",
            "దయచేసి పంపడానికి సందేశాన్ని నమోదు చేయండి.",
        )

    with db_session() as conn:
        peer = _resolve_peer(conn, user, raw_phone=recipient_phone, raw_id=recipient_id)
        cust_id = uid if is_customer else peer["user_id"]
        tailor_id = peer["user_id"] if is_customer else uid

        msg_id = f"dc_{uuid.uuid4().hex[:12]}"
        now_iso = utc_now().isoformat()

        conn.execute(
            """
            INSERT INTO direct_chats (
                chat_msg_id, customer_id, tailor_id, sender_role, sender_id,
                sender_phone, recipient_phone, message, is_read, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                msg_id,
                cust_id,
                tailor_id,
                user["role"],
                uid,
                user["phone"],
                peer["phone"],
                msg_text,
                now_iso,
            ),
        )

        # Create live alert notification for the recipient
        conn.execute(
            """
            INSERT INTO notifications (notification_id, user_id, title, message, category, is_read, created_at)
            VALUES (?, ?, ?, ?, 'tailoring', 0, ?)
            """,
            (
                f"ntf_{uuid.uuid4().hex[:12]}",
                peer["user_id"],
                f"Direct Chat from {user['name']}",
                f"📱 +91-{user['phone']}: {msg_text[:100]}",
                now_iso,
            ),
        )

        row = conn.execute("SELECT * FROM direct_chats WHERE chat_msg_id = ?", (msg_id,)).fetchone()
        return {
            "message_obj": dict(row),
            "peer": peer,
            "message_en": f"Message sent to {peer['name']} (+91-{peer['phone']}).",
            "message_te": f"{peer['name']} (+91-{peer['phone']}) కు సందేశం పంపబడింది.",
        }
