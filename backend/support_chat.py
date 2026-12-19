"""Customer Support Chat powered by Google Gemini (with SQLite-grounded local fallback)."""

import json
import urllib.request
import uuid
from typing import Any, Dict, List, Optional

from auth import AuthError, utc_now
from db import db_session
from onboarding import require_user
from voice_ai import _get_gemini_api_key


def _gather_customer_support_context(customer_id: str, customer_name: str) -> Dict[str, Any]:
    """Gather live orders, cart, wishlist, saved measurements, tailors, and store catalog for realistic support."""
    with db_session() as conn:
        c_row = conn.execute(
            "SELECT preferences, measurements FROM customers WHERE customer_id = ?",
            (customer_id,),
        ).fetchone()

        orders = conn.execute(
            """
            SELECT o.order_id, o.status, o.total_amount, o.payment_method, o.shipping_address, o.order_date,
                   tu.name AS tailor_name
            FROM orders o
            LEFT JOIN users tu ON o.tailor_id = tu.user_id
            WHERE o.customer_id = ?
            ORDER BY o.order_date DESC LIMIT 5
            """,
            (customer_id,),
        ).fetchall()

        order_list = []
        for r in orders:
            od = dict(r)
            items = conn.execute(
                """
                SELECT p.name, oi.quantity, oi.unit_price
                FROM order_items oi JOIN products p ON oi.product_id = p.product_id
                WHERE oi.order_id = ?
                """,
                (od["order_id"],),
            ).fetchall()
            od["items"] = [dict(i) for i in items]
            order_list.append(od)

        bag = conn.execute(
            """
            SELECT p.name, c.quantity, p.price
            FROM cart_items c JOIN products p ON c.product_id = p.product_id
            WHERE c.customer_id = ?
            """,
            (customer_id,),
        ).fetchall()

        wl_count = conn.execute(
            "SELECT COUNT(*) FROM wishlist_items WHERE customer_id = ?",
            (customer_id,),
        ).fetchone()[0]

        tailors = conn.execute(
            """
            SELECT u.name, t.experience_years, t.services, t.location
            FROM tailors t JOIN users u ON t.tailor_id = u.user_id
            ORDER BY t.experience_years DESC LIMIT 5
            """
        ).fetchall()

        catalog = conn.execute(
            """
            SELECT name, category, material, price, stock, pattern
            FROM products WHERE stock > 0
            ORDER BY price DESC LIMIT 8
            """
        ).fetchall()

    return {
        "customer_name": customer_name,
        "preferences": (c_row["preferences"] if c_row else "") or "",
        "recent_orders": order_list,
        "bag_items": [dict(b) for b in bag],
        "wishlist_count": int(wl_count),
        "available_tailors": [dict(t) for t in tailors],
        "featured_handlooms": [dict(p) for p in catalog],
        "store_policies": {
            "delivery": "Free handloom delivery across India; standard dispatch within 2-4 business days (5-7 days for custom tailoring).",
            "cod": "Cash on Delivery supports open-box weave inspection at doorstep with ₹0 extra COD fee.",
            "payments": "Supports COD, UPI (PhonePe / Google Pay / Paytm / BHIM), and Debit/Credit Cards.",
            "returns": "7-day quality guarantee and exchange for unwashed, unused handlooms with GI handloom tag intact.",
        },
    }


def _call_gemini_support(
    api_key: str,
    user_message: str,
    history: List[Dict[str, str]],
    lang: str,
    ctx: Dict[str, Any],
) -> Optional[str]:
    """Query Google Gemini 2.0 Flash with multi-turn chat history and live SQLite context."""
    lang_instruction = (
        "Reply strictly in natural, polite Telugu (తెలుగు మాత్రమే, ఇంగ్లీష్ బ్రాకెట్లు లేకుండా)."
        if lang == "te"
        else "Reply in warm, concise, realistic customer-support English."
    )

    system_text = (
        "You are Maya, the dedicated 24x7 Customer Support Assistant for KalaVastra AI Handloom Store & Tailoring Platform. "
        f"{lang_instruction} "
        "Use ONLY verified facts from the Customer Context JSON below (do not invent order IDs, tracking numbers, or prices). "
        "Keep answers practical, structured, and under 4 sentences unless listing steps.\n"
        f"Customer Live Context JSON:\n{json.dumps(ctx, ensure_ascii=False)}"
    )

    contents: List[Dict[str, Any]] = [
        {"role": "user", "parts": [{"text": system_text}]},
        {"role": "model", "parts": [{"text": "Understood. Ready to assist the customer accurately using verified context."}]},
    ]
    for h in history[-8:]:
        role_g = "user" if h["sender"] == "customer" else "model"
        contents.append({"role": role_g, "parts": [{"text": h["message"]}]})
    contents.append({"role": "user", "parts": [{"text": user_message}]})

    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
    payload = {
        "contents": contents,
        "generationConfig": {"temperature": 0.35, "maxOutputTokens": 420},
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
            reply_text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            return reply_text or None
    except Exception:
        return None


def _local_support_responder(user_message: str, lang: str, ctx: Dict[str, Any]) -> str:
    """Realistic SQL-grounded Customer Support fallback when GEMINI_API_KEY is not configured."""
    low = (user_message or "").lower()
    is_te = lang == "te"
    name = ctx.get("customer_name") or ("కస్టమర్" if is_te else "there")
    orders = ctx.get("recent_orders") or []
    bag = ctx.get("bag_items") or []
    tailors = ctx.get("available_tailors") or []
    catalog = ctx.get("featured_handlooms") or []

    if any(k in low for k in ("order", "track", "status", "delivery", "where", "ఆర్డర్", "డెలివరీ", "ఎక్కడ", "స్థితి")):
        if not orders:
            return (
                f"నమస్కారం {name}! మీ ఖాతాలో ఇంకా ఆర్డర్లు నమోదు కాలేదు. చేనేత షాప్ నుండి మీకు నచ్చిన చీర లేదా వస్త్రాన్ని ఎంచుకుని ఆర్డర్ చేయవచ్చు. ఉచిత డెలివరీ మరియు 7 రోజుల నాణ్యత హామీ ఉంది."
                if is_te
                else f"Hello {name}! You haven't placed an order yet. Browse the Handloom Shop to order sarees or fabrics — all orders include free shipping and our 7-day quality guarantee."
            )
        latest = orders[0]
        items_str = ", ".join(f"{it['name']} ×{it['quantity']}" for it in latest.get("items", [])) or "Custom Tailoring Booking"
        return (
            f"నమస్కారం {name}! మీ తాజా ఆర్డర్ {latest['order_id']} ({items_str}) ప్రస్తుతం '{latest['status']}' స్థితిలో ఉంది. మొత్తం విలువ ₹{float(latest['total_amount']):,.0f}, చెల్లింపు విధానం: {latest.get('payment_method', 'COD')}. సాధారణంగా 2-4 రోజుల్లో డెలివరీ అవుతుంది."
            if is_te
            else f"Hi {name}! Your latest order {latest['order_id']} ({items_str}) is currently '{latest['status']}' for ₹{float(latest['total_amount']):,.0f} ({latest.get('payment_method', 'COD')}). Standard handloom delivery arrives within 2–4 business days."
        )

    if any(k in low for k in ("tailor", "stitch", "blouse", "measurement", "size", "fit", "టైలర్", "కొలత", "బ్లౌజ్", "కుట్టు")):
        top_t = tailors[0] if tailors else None
        t_info = (
            f"{top_t['name']} ({top_t['experience_years']} yrs, {top_t['location']})"
            if top_t
            else "Registered Master Tailors"
        )
        return (
            f"మీరు 'టైలరింగ్ & కొలతలు' ట్యాబ్‌లో {len(tailors)} మంది నమోదిత టైలర్లను (ఉదా: {t_info}) ఎంచుకోవచ్చు. అక్కడ మీ ఎత్తు, ఛాతీ, నడుము, తుంటి, భుజం కొలతలు ఇచ్చి వర్చువల్ ఫిట్ ప్రివ్యూ చూసిన తర్వాత టైలర్‌కు ఆర్డర్ పంపవచ్చు."
            if is_te
            else f"Open the 'Tailoring & Fit' tab to choose from {len(tailors)} registered tailors (like {t_info}). Enter your Height, Chest, Waist, Hip, and Shoulder measurements, preview your virtual fit, and submit your stitching order directly."
        )

    if any(k in low for k in ("pay", "cod", "upi", "card", "phonepe", "gpay", "debit", "credit", "చెల్లింపు", "పేమెంట్", "కార్డ్")):
        return (
            "మేము మూడు సురక్షిత చెల్లింపు విధానాలను అందిస్తున్నాము: 1) క్యాష్ ఆన్ డెలివరీ (డెలివరీ వద్ద నాణ్యత తనిఖీ సౌకర్యం, ₹0 అదనపు చార్జీ), 2) యూపీఐ (PhonePe, Google Pay, Paytm), 3) డెబిట్/క్రెడిట్ కార్డ్ (సురక్షిత ట్రాన్సాక్షన్ రిఫరెన్స్‌తో)."
            if is_te
            else "We support 3 payment methods at Checkout: 1) Cash on Delivery (includes open-box handloom inspection with ₹0 COD fee), 2) UPI (PhonePe / GPay / Paytm / BHIM with handle verification), and 3) Debit/Credit Card (Visa, Mastercard, RuPay with masked last-4 reference security)."
        )

    if any(k in low for k in ("return", "refund", "exchange", "wash", "care", "silk", "cotton", "రిటర్న్", "సంరక్షణ", "పట్టు")):
        return (
            "ప్రతి చేనేత వస్త్రానికి 7 రోజుల నాణ్యత మరియు ఎక్స్ఛేంజ్ హామీ ఉంది (వాడని వస్త్రం మరియు GI ట్యాగ్‌తో). పట్టు చీరలకు మొదటిసారి డ్రై క్లీనింగ్ మరియు నీడలో ఆరబెట్టడం ఉత్తమం; కాటన్ చీరలను చల్లని నీటిలో సున్నితంగా ఉతకండి."
            if is_te
            else "Every handloom comes with a 7-day quality guarantee and easy exchange while unwashed with the GI tag intact. For Pure Silk sarees, we recommend dry cleaning and shade drying; wash organic cotton weaves gently in cold water."
        )

    if any(k in low for k in ("bag", "cart", "wishlist", "బ్యాగ్", "విష్")):
        sub = sum(float(b["price"]) * int(b["quantity"]) for b in bag)
        return (
            f"ప్రస్తుతం మీ బ్యాగ్‌లో {len(bag)} రకాల వస్త్రాలు (మొత్తం ₹{sub:,.0f}) మరియు విష్‌లిస్ట్‌లో {ctx.get('wishlist_count', 0)} వస్త్రాలు ఉన్నాయి. 'నా బ్యాగ్' ట్యాబ్ నుండి ఆర్డర్ పూర్తి చేయవచ్చు."
            if is_te
            else f"You currently have {len(bag)} product line(s) in your bag (subtotal ₹{sub:,.0f}) and {ctx.get('wishlist_count', 0)} saved items in your Wishlist. Open 'My Bag' to complete checkout anytime."
        )

    if any(k in low for k in ("saree", "recommend", "suggest", "pochampally", "gadwal", "siddipet", "mangalagiri", "చీర", "సిఫార్సు", "పండుగ")):
        picks = ", ".join(f"{p['name']} (₹{float(p['price']):,.0f})" for p in catalog[:3])
        return (
            f"పండుగ మరియు పెళ్లిళ్ల కోసం మా బెస్ట్ సెల్లర్లు: {picks}. వీటిని చేనేత షాప్‌లో చూసి వర్చువల్ ట్రై-ఆన్ లేదా టైలరింగ్ జతచేయవచ్చు."
            if is_te
            else f"Popular artisan handlooms in stock right now include: {picks}. Browse them in the Handloom Shop or tap View Details to check weaver reviews and try them on!"
        )

    return (
        f"నమస్కారం {name}! నేను కళావస్త్ర AI కస్టమర్ సపోర్ట్ సహాయకుడిని. మీ ఆర్డర్ స్థితి, టైలర్ బుకింగ్ & కొలతలు, COD/UPI/కార్డ్ చెల్లింపులు, పట్టు చీరల సంరక్షణ లేదా చేనేత సిఫార్సుల గురించి నన్ను ఏదైనా అడగండి!"
        if is_te
        else f"Hello {name}! I'm your KalaVastra AI Customer Support Assistant. Ask me about your order tracking, tailor sizing & bookings, COD/UPI/Card payments, 7-day returns, silk care, or saree recommendations!"
    )


def list_support_messages(token: str) -> Dict[str, Any]:
    user = require_user(token, expected_role="customer")
    api_key = _get_gemini_api_key()
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT message_id, sender, message, provider, created_at
            FROM support_messages
            WHERE customer_id = ?
            ORDER BY created_at ASC
            LIMIT 60
            """,
            (user["user_id"],),
        ).fetchall()
    return {
        "messages": [dict(r) for r in rows],
        "gemini_configured": bool(api_key),
        "model": "Google Gemini (gemini-2.0-flash)" if api_key else "Local-Support-Responder",
    }


def clear_support_messages(token: str) -> Dict[str, Any]:
    user = require_user(token, expected_role="customer")
    with db_session() as conn:
        conn.execute("DELETE FROM support_messages WHERE customer_id = ?", (user["user_id"],))
    return {
        "cleared": True,
        "message_en": "Support conversation cleared.",
        "message_te": "కస్టమర్ సపోర్ట్ చాట్ క్లియర్ చేయబడింది.",
    }


def send_support_message(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    user = require_user(token, expected_role="customer")
    msg_text = str(payload.get("message") or "").strip()
    lang = "te" if str(payload.get("language") or user.get("language") or "te").lower().startswith("te") else "en"

    if len(msg_text) < 2:
        raise AuthError(
            400,
            "EMPTY_SUPPORT_MESSAGE",
            "Please enter your question for Customer Support.",
            "దయచేసి కస్టమర్ సపోర్ట్ కోసం మీ ప్రశ్నను నమోదు చేయండి.",
        )

    ctx = _gather_customer_support_context(user["user_id"], user["name"])
    api_key = _get_gemini_api_key()

    with db_session() as conn:
        hist_rows = conn.execute(
            """
            SELECT sender, message FROM support_messages
            WHERE customer_id = ?
            ORDER BY created_at DESC LIMIT 8
            """,
            (user["user_id"],),
        ).fetchall()
    history = list(reversed([dict(r) for r in hist_rows]))

    gemini_reply = _call_gemini_support(api_key, msg_text, history, lang, ctx) if api_key else None
    if gemini_reply:
        reply_text = gemini_reply
        provider = "Google Gemini (gemini-2.0-flash)"
    else:
        reply_text = _local_support_responder(msg_text, lang, ctx)
        provider = "Local-Support-Responder" if not api_key else "Local-Support-Responder (Gemini fallback)"

    now_user = utc_now().isoformat()
    user_mid = f"sup_{uuid.uuid4().hex[:12]}"
    bot_mid = f"sup_{uuid.uuid4().hex[:12]}"
    now_bot = utc_now().isoformat()

    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO support_messages (message_id, customer_id, sender, message, provider, created_at)
            VALUES (?, ?, 'customer', ?, 'Customer', ?)
            """,
            (user_mid, user["user_id"], msg_text, now_user),
        )
        conn.execute(
            """
            INSERT INTO support_messages (message_id, customer_id, sender, message, provider, created_at)
            VALUES (?, ?, 'assistant', ?, ?, ?)
            """,
            (bot_mid, user["user_id"], reply_text, provider, now_bot),
        )

    return {
        "user_message": {
            "message_id": user_mid,
            "sender": "customer",
            "message": msg_text,
            "provider": "Customer",
            "created_at": now_user,
        },
        "assistant_message": {
            "message_id": bot_mid,
            "sender": "assistant",
            "message": reply_text,
            "provider": provider,
            "created_at": now_bot,
        },
        "gemini_configured": bool(api_key),
    }
