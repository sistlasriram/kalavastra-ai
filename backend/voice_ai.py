"""Google Gemini-Powered Bilingual (Telugu & English) Voice Assistant NLU & Action Router."""

import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from auth import get_user_by_token
from db import db_session

BASE_DIR = Path(__file__).resolve().parent.parent


def _get_gemini_api_key() -> str:
    """Resolve GEMINI_API_KEY from environment or optional repo-root .env file."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key
    env_file = BASE_DIR / ".env"
    if env_file.is_file():
        try:
            for line in env_file.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                if stripped.startswith("GEMINI_API_KEY="):
                    return stripped.split("=", 1)[1].strip().strip('"').strip("'")
        except OSError:
            return ""
    return ""


def get_voice_ai_status() -> Dict[str, Any]:
    """Report whether GEMINI_API_KEY is configured without leaking any key value."""
    configured = bool(_get_gemini_api_key())
    return {
        "gemini_configured": configured,
        "model": "gemini-3.1-flash-lite" if configured else "Local-Context-NLU",
        "tts_model": "gemini-3.8-flash-tts" if configured else "Google-Translate-TTS-Fallback",
        "languages": ["te", "en"],
    }


def _gather_live_app_context(
    token: str, current_view: str, current_tab: str
) -> Dict[str, Any]:
    """Collect real SQLite counts and recent records for the active user/guest."""
    user = get_user_by_token(token) if token else None
    role = user["role"] if user else "guest"
    uid = user["user_id"] if user else ""

    ctx: Dict[str, Any] = {
        "authenticated": bool(user),
        "role": role,
        "user_name": user["name"] if user else "",
        "current_view": current_view or ("dashboard" if user else "entry"),
        "current_tab": current_tab or "",
    }

    with db_session() as conn:
        ctx["catalog_count"] = int(
            conn.execute("SELECT COUNT(*) FROM products WHERE stock > 0").fetchone()[0]
        )
        ctx["tailors_count"] = int(conn.execute("SELECT COUNT(*) FROM tailors").fetchone()[0])
        sample_prods = conn.execute(
            "SELECT name, category, price, material FROM products WHERE stock > 0 ORDER BY created_at DESC LIMIT 5"
        ).fetchall()
        ctx["sample_products"] = [dict(r) for r in sample_prods]

        top_market = conn.execute(
            "SELECT name, name_te, category, avg_market_price, season, region FROM market_insights LIMIT 3"
        ).fetchall()
        ctx["top_market"] = [dict(r) for r in top_market]

        if not user:
            return ctx

        unread = int(
            conn.execute(
                "SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0",
                (uid,),
            ).fetchone()[0]
        )
        ctx["unread_notifications"] = unread

        if role == "customer":
            bag = conn.execute(
                """
                SELECT COALESCE(SUM(c.quantity), 0) AS item_count,
                       COALESCE(SUM(c.quantity * p.price), 0) AS subtotal
                FROM cart_items c JOIN products p ON c.product_id = p.product_id
                WHERE c.customer_id = ?
                """,
                (uid,),
            ).fetchone()
            wl = conn.execute(
                "SELECT COUNT(*) FROM wishlist_items WHERE customer_id = ?", (uid,)
            ).fetchone()[0]
            ord_cnt = conn.execute(
                "SELECT COUNT(*) FROM orders WHERE customer_id = ?", (uid,)
            ).fetchone()[0]
            ctx["bag_items"] = int(bag["item_count"] or 0)
            ctx["bag_subtotal"] = round(float(bag["subtotal"] or 0), 2)
            ctx["wishlist_count"] = int(wl)
            ctx["orders_count"] = int(ord_cnt)

        elif role == "tailor":
            t_orders = conn.execute(
                """
                SELECT o.order_id, o.status, o.total_amount, u.name AS customer_name
                FROM orders o JOIN users u ON o.customer_id = u.user_id
                WHERE (o.tailor_id = ? OR o.tailor_id IS NULL) AND o.status != 'Cancelled'
                ORDER BY o.order_date DESC LIMIT 5
                """,
                (uid,),
            ).fetchall()
            ctx["tailor_orders_count"] = len(t_orders)
            ctx["tailor_recent_orders"] = [dict(r) for r in t_orders]

        elif role == "weaver":
            wv_prods = conn.execute(
                "SELECT COUNT(*) FROM products WHERE weaver_id = ?", (uid,)
            ).fetchone()[0]
            wv_ords = conn.execute(
                "SELECT COUNT(*) FROM orders WHERE weaver_id = ?", (uid,)
            ).fetchone()[0]
            ctx["weaver_products_count"] = int(wv_prods)
            ctx["weaver_orders_count"] = int(wv_ords)

    return ctx


def _allowed_tabs_for_role(role: str) -> List[str]:
    if role == "customer":
        return ["marketplace", "customer_tailoring", "cart", "wishlist", "customer_support", "interact", "tracking", "orders", "onboarding"]
    if role == "tailor":
        return ["tailor_orders", "tailor", "fitting", "interact", "orders", "onboarding"]
    if role == "weaver":
        return ["onboarding", "market", "feasibility", "design", "loom", "orchestrator", "marketplace", "orders"]
    return []


def _call_gemini_nlu(
    api_key: str,
    transcript: str,
    lang: str,
    ctx: Dict[str, Any],
    audio_base64: str = "",
    audio_mime: str = "",
    history: Optional[List[Dict[str, str]]] = None,
) -> Optional[Dict[str, Any]]:
    """Invoke Google Gemini 2.0 Flash for structured voice assistant NLU & audio command understanding."""
    role = ctx.get("role", "guest")
    allowed_tabs = _allowed_tabs_for_role(role)
    lang_name = "pure natural Telugu (తెలుగు only, no English brackets)" if lang == "te" else "natural concise English"

    system_prompt = (
        "You are the KalaVastra AI Handloom & Tailoring Voice Assistant. "
        "When audio is attached, first transcribe the user's spoken Telugu or English speech accurately into \"transcript\" (ignoring background noise), then classify the intent. "
        "Understand the user's spoken request (in Telugu or English, from text or audio) and return ONLY a single valid JSON object with keys: "
        '"transcript", "action", "target", "search_query", "category", "max_price", "pattern", "cam", "field", "value", "color", "design_prompt", "text_value", "order_id", "spoken_reply".\n'
        f"User role: {role}. Current view: {ctx.get('current_view')}. Current tab: {ctx.get('current_tab')}.\n"
        f"Allowed workspace tabs for this role: {allowed_tabs}.\n"
        "Tab legend (use exact target ID from allowed_tabs):\n"
        '- Customer tabs: "marketplace" (Handloom Shop / చేనేత షాప్), "customer_tailoring" (Tailoring & Fit Studio / టైలరింగ్ & కొలతలు), "interact" (Tailor-Customer Chat / టైలర్-కస్టమర్ చాట్), "customer_support" (Customer Support / కస్టమర్ సపోర్ట్), "cart" (My Bag / నా బ్యాగ్), "wishlist" (Wishlist / విష్‌లిస్ట్), "tracking" (Tracking & SMS / ట్రాకింగ్ & SMS), "orders" (Orders & Alerts / ఆర్డర్లు & అలర్ట్‌లు), "onboarding" (My Profile / నా ప్రొఫైల్).\n'
        '- Tailor tabs: "tailor_orders" (Customer Orders / కస్టమర్ ఆర్డర్లు), "tailor" (Tailoring & Cutting / టైలరింగ్ & కటింగ్), "fitting" (Virtual Fitting / వర్చువల్ ఫిట్టింగ్), "interact" (Tailor-Customer Chat / టైలర్-కస్టమర్ చాట్), "orders" (Orders & Alerts / ఆర్డర్లు & అలర్ట్‌లు), "onboarding" (My Profile / నా ప్రొఫైల్).\n'
        '- Weaver tabs: "onboarding" (My Profile / నా ప్రొఫైల్), "market" (Market & Demand / మార్కెట్ & డిమాండ్), "feasibility" (Resource Feasibility / వనరుల సాధ్యత), "design" (AI Design & Pricing / AI డిజైన్ & ధర), "loom" (Smart Loom / స్మార్ట్ మగ్గం), "orchestrator" (AI Orchestrator / AI ఆర్కెస్ట్రేటర్), "marketplace" (My Products / నా ఉత్పత్తులు), "orders" (Orders & Alerts / ఆర్డర్లు & అలర్ట్‌లు).\n'
        "Possible values for action:\n"
        '- "navigate": go to one of allowed_tabs in "target" (ALWAYS use action="navigate" when asked to open, show, or view a tab such as "fitting", "orchestrator", "marketplace", etc., e.g. "3D వర్చువల్ ఫిట్టింగ్ చూపించు" -> action="navigate", target="fitting"; "open ai agent orchestrator" -> action="navigate", target="orchestrator"). Only use tailor_action/weaver_action when explicitly asked to run/execute/change a value.\n'
        '- "search": search handloom store products with "search_query", optional numeric "max_price", and target="marketplace".\n'
        '- "filter_category": filter store with "category" in ["Saree","Kurta","Dupatta","Stole","Fabric","all"], optional numeric "max_price", and target="marketplace".\n'
        '- "customer_action": (only if role=="customer") target in ["add_first_to_bag","add_first_to_wishlist","open_first_product","checkout","place_order","bag_summary","track_order","ask_support","book_tailor","send_chat"], with optional "order_id" or "text_value".\n'
        '- "tailor_action": target in ["next_order_cut","run_cutting","run_tailor_match","run_virtual_fit","send_chat","cam_front","cam_side","cam_back","cam_spin","set_pattern","set_measurement","set_color"], with optional "pattern","cam","field" in ["chest","waist","height"],"value" (number),"color" (hex or name), "text_value".\n'
        '- "weaver_action": target in ["run_feasibility","open_new_product","generate_design","run_pricing","run_loom_check","run_orchestrator"], with optional "design_prompt", "text_value".\n'
        '- "role_portal": (only if role=="guest") target in ["customer","tailor","weaver","login","register","forgot","entry"].\n'
        '- "ui_action": target in ["scroll_down","scroll_up","scroll_top","go_back","open_order_track","save_profile"].\n'
        '- "voice_control": target in ["mute","unmute","stop","te","en","logout","hands_free_on","hands_free_off"].\n'
        '- "answer": answer the user question directly using ONLY facts from Live Context below.\n'
        f"Write spoken_reply in {lang_name}, warm, conversational, and realistic (max 2 short natural sentences), referencing actual counts/prices from Live Context where relevant.\n"
        f"Recent conversation: {json.dumps((history or [])[-6:], ensure_ascii=False)}\n"
        f"Live Context JSON: {json.dumps(ctx, ensure_ascii=False)}"
    )

    parts: List[Dict[str, Any]] = [
        {"text": f"{system_prompt}\n\nUser said: {transcript or '(listen to attached Telugu/English audio)'}"}
    ]
    if audio_base64:
        parts.append({
            "inlineData": {
                "mimeType": audio_mime or "audio/webm",
                "data": audio_base64,
            }
        })

    for model in ("gemini-3.1-flash-lite", "gemini-3.8-flash"):
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = {
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
                "thinkingConfig": {"thinkingBudget": 0},
            },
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
                    if parsed.get("action") == "navigate" and parsed.get("target") not in allowed_tabs:
                        parsed["action"] = "answer"
                        parsed["target"] = ""
                    return parsed
        except Exception:
            continue
    return None


def _local_contextual_nlu(
    transcript: str,
    alt_candidates: List[str],
    lang: str,
    ctx: Dict[str, Any],
) -> Dict[str, Any]:
    """Context-aware bilingual SQL-grounded NLU fallback when GEMINI_API_KEY is unset."""
    pool = [transcript] + [c for c in (alt_candidates or []) if c]
    joined = " | ".join(re.sub(r"[\u200c\u200d]", "", p) for p in pool)
    low = joined.lower()
    role = ctx.get("role", "guest")
    is_te = lang == "te"

    def has_any(*words: str) -> bool:
        return any(w in low for w in words)

    # Voice control & hands-free mode
    if has_any("hands free on", "hands-free on", "continuous mode", "keep listening", "హాండ్స్ ఫ్రీ ఆన్", "నిరంతర"):
        return {
            "action": "voice_control",
            "target": "hands_free_on",
            "spoken_reply": "హాండ్స్-ఫ్రీ వాయిస్ మోడ్ ఆన్ చేయబడింది. మీరు నిరంతరంగా ఆదేశాలు ఇవ్వవచ్చు." if is_te else "Hands-free continuous voice mode enabled. Keep speaking your commands.",
        }
    if has_any("hands free off", "hands-free off", "stop listening", "హాండ్స్ ఫ్రీ ఆఫ్"):
        return {
            "action": "voice_control",
            "target": "hands_free_off",
            "spoken_reply": "హాండ్స్-ఫ్రీ మోడ్ ఆఫ్ చేయబడింది." if is_te else "Hands-free mode turned off.",
        }
    if has_any("unmute", "turn on voice", "అన్ మ్యూట్", "అన్‌మ్యూట్", "వాయిస్ ఆన్"):
        return {
            "action": "voice_control",
            "target": "unmute",
            "spoken_reply": "వాయిస్ సహాయకుడు ఆన్ చేయబడింది." if is_te else "Voice assistant unmuted.",
        }
    if has_any("mute", "silence", "మ్యూట్"):
        return {
            "action": "voice_control",
            "target": "mute",
            "spoken_reply": "వాయిస్ మ్యూట్ చేయబడింది." if is_te else "Voice muted.",
        }
    if has_any("stop", "ఆపు", "ఆపండి"):
        return {
            "action": "voice_control",
            "target": "stop",
            "spoken_reply": "వాయిస్ నిలిపివేయబడింది." if is_te else "Voice stopped.",
        }
    if has_any("english", "ఇంగ్లీష్", "ఆంగ్లం"):
        return {
            "action": "voice_control",
            "target": "en",
            "spoken_reply": "Switched to English voice assistant.",
        }
    if has_any("telugu", "తెలుగు"):
        return {
            "action": "voice_control",
            "target": "te",
            "spoken_reply": "తెలుగు వాయిస్ సహాయకుడికి మార్చబడింది.",
        }
    if role != "guest" and has_any("logout", "log out", "sign out", "లాగ్ అవుట్"):
        return {
            "action": "voice_control",
            "target": "logout",
            "spoken_reply": "లాగ్ అవుట్ చేస్తున్నాను." if is_te else "Logging you out.",
        }

    # Global UI navigation actions
    if has_any("scroll down", "page down", "క్రిందికి", "కిందకు"):
        return {
            "action": "ui_action",
            "target": "scroll_down",
            "spoken_reply": "పేజీని క్రిందికి స్క్రోల్ చేస్తున్నాను." if is_te else "Scrolling down.",
        }
    if has_any("scroll up", "page up", "పైకి"):
        return {
            "action": "ui_action",
            "target": "scroll_up",
            "spoken_reply": "పైకి స్క్రోల్ చేస్తున్నాను." if is_te else "Scrolling up.",
        }
    if has_any("go to top", "scroll top", "top of page", "మొదటికి"):
        return {
            "action": "ui_action",
            "target": "scroll_top",
            "spoken_reply": "పేజీ పైభాగానికి వెళ్తున్నాను." if is_te else "Back to the top of the page.",
        }
    if has_any("go back", "previous page", "వెనక్కి"):
        return {
            "action": "ui_action",
            "target": "go_back",
            "spoken_reply": "వెనక్కి వెళ్తున్నాను." if is_te else "Going back.",
        }
    if role == "guest" and has_any("track order", "order track", "ఆర్డర్ ట్రాక్"):
        return {
            "action": "ui_action",
            "target": "open_order_track",
            "spoken_reply": "ఆర్డర్ ట్రాకింగ్ విభాగం తెరిచాను." if is_te else "Opened Order Tracking.",
        }

    # Guest portal routing
    if role == "guest":
        if has_any("customer", "కస్టమర్"):
            return {
                "action": "role_portal",
                "target": "customer",
                "spoken_reply": "కస్టమర్ పోర్టల్ తెరిచాను." if is_te else "Opened Customer portal.",
            }
        if has_any("tailor", "టైలర్", "దర్జీ"):
            return {
                "action": "role_portal",
                "target": "tailor",
                "spoken_reply": "టైలర్ పోర్టల్ తెరిచాను." if is_te else "Opened Tailor portal.",
            }
        if has_any("weaver", "చేనేత", "మగ్గం"):
            return {
                "action": "role_portal",
                "target": "weaver",
                "spoken_reply": "చేనేత కళాకారుడి పోర్టల్ తెరిచాను." if is_te else "Opened Handloom Weaver portal.",
            }
        if has_any("register", "రిజిస్టర్", "నమోదు"):
            return {
                "action": "role_portal",
                "target": "register",
                "spoken_reply": "రిజిస్ట్రేషన్ పేజీ తెరిచాను." if is_te else "Switched to Registration.",
            }
        if has_any("forgot", "otp", "ఓటీపీ"):
            return {
                "action": "role_portal",
                "target": "forgot",
                "spoken_reply": "ఓటీపీ పాస్వర్డ్ రీసెట్ తెరిచాను." if is_te else "Opened Forgot Password OTP reset.",
            }
        if has_any("login", "లాగిన్"):
            return {
                "action": "role_portal",
                "target": "login",
                "spoken_reply": "లాగిన్ పేజీ తెరిచాను." if is_te else "Switched to Login.",
            }

    # Role-specific navigation & informational Q&A grounded in DB context
    if role == "customer":
        if has_any("add to bag", "add to cart", "add first", "buy first", "బ్యాగ్‌లో వేయి", "కార్ట్‌లో వేయి"):
            return {
                "action": "customer_action",
                "target": "add_first_to_bag",
                "spoken_reply": "మొదటి చేనేత వస్త్రాన్ని మీ బ్యాగ్‌లో చేర్చుతున్నాను." if is_te else "Adding the first handloom item to your shopping bag.",
            }
        if has_any("add to wish", "save first", "విష్‌లిస్ట్‌లో చేర్చు"):
            return {
                "action": "customer_action",
                "target": "add_first_to_wishlist",
                "spoken_reply": "మొదటి వస్త్రాన్ని మీ విష్‌లిస్ట్‌లో సేవ్ చేస్తున్నాను." if is_te else "Saving the first item to your wishlist.",
            }
        if has_any("open first", "first product", "show details", "మొదటి వస్త్రం"):
            return {
                "action": "customer_action",
                "target": "open_first_product",
                "spoken_reply": "మొదటి చేనేత వస్త్రం వివరాలను తెరుస్తున్నాను." if is_te else "Opening details for the first handloom item.",
            }
        if has_any("confirm order", "submit order", "complete checkout", "ఆర్డర్ నిర్ధారించు", "ఆర్డర్ పెట్టు"):
            return {
                "action": "customer_action",
                "target": "place_order",
                "spoken_reply": "మీ ఆర్డర్‌ను సమర్పిస్తున్నాను." if is_te else "Placing your order now.",
            }
        if has_any("checkout", "place order", "complete order", "ఆర్డర్ చెల్లించు", "చెకౌట్"):
            return {
                "action": "customer_action",
                "target": "checkout",
                "spoken_reply": "మీ బ్యాగ్ చెకౌట్‌కు వెళ్తున్నాను." if is_te else "Proceeding to checkout with your shopping bag.",
            }
        if has_any("ask support", "support question", "సహాయం అడుగు"):
            return {
                "action": "customer_action",
                "target": "ask_support",
                "text_value": transcript,
                "spoken_reply": "కస్టమర్ సపోర్ట్‌కు మీ ప్రశ్న పంపుతున్నాను." if is_te else "Sending your question to Customer Support.",
            }
        if has_any("what is in my bag", "bag summary", "bag total", "నా బ్యాగ్‌లో ఏముంది"):
            bc, sub = ctx.get("bag_items", 0), ctx.get("bag_subtotal", 0)
            return {
                "action": "customer_action",
                "target": "bag_summary",
                "spoken_reply": (
                    f"మీ బ్యాగ్‌లో {bc} వస్తువులు ఉన్నాయి, మొత్తం ₹{sub:.0f}."
                    if is_te
                    else f"You have {bc} items in your bag totaling ₹{sub:.0f}."
                ),
            }
        if has_any("support", "customer care", "chat", "return", "complaint", "సపోర్ట్", "కస్టమర్ కేర్", "చాట్"):
            return {
                "action": "navigate",
                "target": "customer_support",
                "spoken_reply": (
                    "కస్టమర్ సపోర్ట్ చాట్ తెరిచాను. మీ ఆర్డర్, చెల్లింపు లేదా టైలరింగ్ గురించి అడగండి."
                    if is_te
                    else "Opened Customer Support Chat. Ask about your orders, payments, sizing, or handloom care."
                ),
            }
        if has_any("wish", "saved", "fav", "విష్"):
            cnt = ctx.get("wishlist_count", 0)
            return {
                "action": "navigate",
                "target": "wishlist",
                "spoken_reply": (
                    f"మీ విష్‌లిస్ట్ తెరిచాను. ఇందులో {cnt} వస్త్రాలు సేవ్ చేయబడ్డాయి."
                    if is_te
                    else f"Opened your Wishlist. You currently have {cnt} saved handloom items."
                ),
            }
        if has_any("bag", "cart", "checkout", "బ్యాగ్", "కార్ట్"):
            bc, sub = ctx.get("bag_items", 0), ctx.get("bag_subtotal", 0)
            return {
                "action": "navigate",
                "target": "cart",
                "spoken_reply": (
                    f"మీ బ్యాగ్‌లో {bc} వస్తువులు ఉన్నాయి, మొత్తం విలువ ₹{sub:.0f}."
                    if is_te
                    else f"Opened your Shopping Bag with {bc} items totaling ₹{sub:.0f}."
                ),
            }
        if has_any("interact", "message tailor", "chat with tailor", "టైలర్‌తో చాట్", "ఇంటరాక్ట్"):
            return {
                "action": "navigate",
                "target": "interact",
                "spoken_reply": (
                    "కస్టమర్-టైలర్ డైరెక్ట్ చాట్ విభాగం తెరిచాను."
                    if is_te
                    else "Opened Tailor-Customer Direct Chat."
                ),
            }
        if has_any("tailor", "stitch", "alter", "measurement", "fit", "టైలర్", "కుట్టు", "కొలతలు", "ఫిట్"):
            tc = ctx.get("tailors_count", 0)
            return {
                "action": "navigate",
                "target": "customer_tailoring",
                "spoken_reply": (
                    f"టైలరింగ్ స్టూడియో తెరిచాను. {tc} మంది నిపుణులైన టైలర్లు అందుబాటులో ఉన్నారు."
                    if is_te
                    else f"Opened the Tailoring Studio with {tc} registered tailors available."
                ),
            }
        m_search = re.search(r"(?:search for|search|find|show me|వెతుకు)\s+(.+)", transcript, re.I)
        if m_search and m_search.group(1):
            q = m_search.group(1).strip()
            return {
                "action": "search",
                "target": "marketplace",
                "search_query": q,
                "spoken_reply": (
                    f"{q} కోసం చేనేత వస్త్రాలను వెతుకుతున్నాను."
                    if is_te
                    else f"Searching the handloom catalog for {q}."
                ),
            }
        for words, cat, te_n, en_n in [
            (("saree", "sarees", "చీర", "చీరలు"), "Saree", "చీరలు", "handloom sarees"),
            (("kurta", "kurtas", "కుర్తా", "కుర్తాలు"), "Kurta", "కుర్తాలు", "handloom kurtas"),
            (("dupatta", "dupattas", "దుపట్టా", "చున్నీ"), "Dupatta", "దుపట్టాలు", "handloom dupattas"),
            (("stole", "stoles", "స్టోల్"), "Stole", "స్టోల్స్", "handloom stoles"),
            (("fabric", "fabrics", "వస్త్రం"), "Fabric", "చేనేత వస్త్రాలు", "handloom fabrics"),
        ]:
            if has_any(*words):
                return {
                    "action": "filter_category",
                    "target": "marketplace",
                    "category": cat,
                    "spoken_reply": f"చేనేత {te_n} చూపిస్తున్నాను." if is_te else f"Showing {en_n} in the store.",
                }
        if has_any("tracking", "sms log", "delivery status", "track order", "ట్రాకింగ్", "ఎస్ఎంఎస్", "డెలివరీ స్థితి"):
            return {
                "action": "navigate",
                "target": "tracking",
                "spoken_reply": (
                    "ఆర్డర్ ట్రాకింగ్ మరియు SMS నోటిఫికేషన్ విభాగం తెరిచాను."
                    if is_te
                    else "Opened Order Tracking and Live SMS Notifications."
                ),
            }
        if has_any("order", "alert", "notif", "ఆర్డర్", "అలర్ట్"):
            oc = ctx.get("orders_count", 0)
            return {
                "action": "navigate",
                "target": "orders",
                "spoken_reply": (
                    f"మీ ఆర్డర్ల విభాగం తెరిచాను. మొత్తం {oc} ఆర్డర్లు ఉన్నాయి."
                    if is_te
                    else f"Opened your Orders and Alerts page. You have {oc} orders."
                ),
            }
        if has_any("recommend", "trend", "suggest", "సిఫార్సు", "ట్రెండ్", "ఏది మంచిది"):
            top = (ctx.get("top_market") or [{}])[0]
            nm = top.get("name_te") if is_te and top.get("name_te") else top.get("name", "Pochampally Silk Saree")
            pr = top.get("avg_market_price", 8500)
            return {
                "action": "navigate",
                "target": "marketplace",
                "spoken_reply": (
                    f"ప్రస్తుతం '{nm}' అధిక డిమాండ్‌లో ఉంది, సగటు ధర ₹{pr:.0f}."
                    if is_te
                    else f"Currently '{nm}' is trending strongly with an average market price of ₹{pr:.0f}."
                ),
            }

    elif role == "tailor":
        if has_any("next tailor", "first order", "తదుపరి టైలరింగ్", "మొదటి ఆర్డర్"):
            return {
                "action": "tailor_action",
                "target": "next_order_cut",
                "spoken_reply": "మొదటి కస్టమర్ ఆర్డర్ కొలతలను కటింగ్ లేఅవుట్‌లోకి లోడ్ చేస్తున్నాను." if is_te else "Loading the first customer order into Tailoring & 2D Cutting.",
            }
        if has_any("run cutting", "optimize cutting", "optimize fabric", "కటింగ్ ఆప్టిమైజ్", "కటింగ్ నడుపు"):
            return {
                "action": "tailor_action",
                "target": "run_cutting",
                "spoken_reply": "2D కటింగ్ ఆప్టిమైజేషన్ నడుపుతున్నాను." if is_te else "Running 2D cutting layout optimization now.",
            }
        m_meas = re.search(r"(?:set|change|make)?\s*(chest|waist|height)\s*(?:to|as|=)?\s*(\d{2,3})", low)
        if m_meas:
            fld = m_meas.group(1)
            val = int(m_meas.group(2))
            return {
                "action": "tailor_action",
                "target": "set_measurement",
                "field": fld,
                "value": val,
                "spoken_reply": f"3D అవతార్ {fld} కొలతను {val} సెంటీమీటర్లకు మార్చాను." if is_te else f"Updated 3D avatar {fld} to {val} cm.",
            }
        for col_name, col_hex in [
            ("maroon", "#7f1d1d"),
            ("red", "#b91c1c"),
            ("gold", "#ca8a04"),
            ("yellow", "#eab308"),
            ("blue", "#1d4ed8"),
            ("green", "#15803d"),
            ("pink", "#be185d"),
            ("purple", "#6d28d9"),
            ("black", "#1f2937"),
            ("ivory", "#f5f5dc"),
        ]:
            if f"colour {col_name}" in low or f"color {col_name}" in low or f"to {col_name}" in low or f"రంగు {col_name}" in low:
                return {
                    "action": "tailor_action",
                    "target": "set_color",
                    "color": col_hex,
                    "spoken_reply": f"3D అవతార్ వస్త్ర రంగును {col_name} కు మార్చాను." if is_te else f"Changed 3D garment colour to {col_name}.",
                }
        if has_any("customer order", "tailor order", "pending", "alert", "notif", "కస్టమర్ ఆర్డర్", "నోటిఫికేషన్"):
            tc = ctx.get("tailor_orders_count", 0)
            return {
                "action": "navigate",
                "target": "tailor_orders",
                "spoken_reply": (
                    f"కస్టమర్ ఆర్డర్ల విభాగం తెరిచాను. ప్రస్తుతం {tc} యాక్టివ్ ఆర్డర్లు ఉన్నాయి."
                    if is_te
                    else f"Opened Customer Orders. You have {tc} active orders in your queue."
                ),
            }
        if has_any("cut", "alteration", "fabric", "కటింగ్", "ఆల్టరేషన్", "టైలరింగ్"):
            return {
                "action": "navigate",
                "target": "tailor",
                "spoken_reply": "టైలరింగ్ మరియు 2D కటింగ్ ఆప్టిమైజర్ తెరిచాను." if is_te else "Opened Tailoring and 2D Cutting Optimization.",
            }
        if has_any("front view", "side view", "back view", "spin", "ముందు వైపు", "పక్క వైపు", "వెనుక వైపు"):
            cam = "front" if has_any("front", "ముందు") else ("side" if has_any("side", "పక్క") else ("back" if has_any("back", "వెనుక") else "spin"))
            return {
                "action": "tailor_action",
                "target": f"cam_{cam}",
                "cam": cam,
                "spoken_reply": f"3D అవతార్ {cam} కోణం చూపిస్తున్నాను." if is_te else f"Switched 3D avatar to {cam} view.",
            }
        for pat_key, pat_val in [
            ("ikat", "Pochampally Diamond Ikat"),
            ("temple", "Temple Zari Border"),
            ("lotus", "Lotus Floral Jaal"),
            ("floral", "Lotus Floral Jaal"),
            ("peacock", "Kanjeevaram Peacock Butti"),
            ("check", "Mangalagiri Checks & Stripes"),
            ("kalamkari", "Kalamkari Heritage Print"),
        ]:
            if pat_key in low:
                return {
                    "action": "tailor_action",
                    "target": "set_pattern",
                    "pattern": pat_val,
                    "spoken_reply": f"3D అవతార్‌పై {pat_val} నమూనా చూపిస్తున్నాను." if is_te else f"Applied {pat_val} pattern onto the 3D Virtual Fitting preview.",
                }
        if has_any("fit", "avatar", "3d", "virtual", "pattern", "ఫిట్", "అవతార్", "నమూనా"):
            return {
                "action": "navigate",
                "target": "fitting",
                "spoken_reply": "3D వర్చువల్ ఫిట్టింగ్ స్టూడియో తెరిచాను. కొలతలు మరియు నమూనాలు మార్చి చూడండి." if is_te else "Opened 3D Virtual Fitting Studio. Adjust sliders, colours, or patterns to preview live.",
            }

    elif role == "weaver":
        if has_any("run orchestrator", "run agent", "get recommendation", "ai recommendation", "ఏజెంట్ నడుపు", "సిఫార్సు తీసుకురా"):
            return {
                "action": "weaver_action",
                "target": "run_orchestrator",
                "spoken_reply": "AI ఏజెంట్ ఆర్కెస్ట్రేటర్‌ను నడుపుతున్నాను." if is_te else "Running the multi-agent AI orchestrator now.",
            }
        if has_any("orchestr", "workflow", "agent", "ఆర్కెస్ట్రేటర్", "ఏజెంట్"):
            return {
                "action": "navigate",
                "target": "orchestrator",
                "spoken_reply": "చేనేత Google Gemini AI ఏజెంట్ ఆర్కెస్ట్రేటర్ తెరిచాను. మీ నేయడం లక్ష్యాన్ని నమోదు చేసి సిఫార్సు పొందండి." if is_te else "Opened the Handloom Weaver Google Gemini AI Agent Orchestrator for multi-agent recommendations.",
            }
        if has_any("generate design", "create design", "new design", "డిజైన్ తయారు", "డిజైన్ రూపొందించు"):
            return {
                "action": "weaver_action",
                "target": "generate_design",
                "design_prompt": transcript,
                "spoken_reply": "AI చేనేత డిజైన్ రూపొందిస్తున్నాను." if is_te else "Generating a new AI handloom textile design now.",
            }
        if has_any("check feasibility", "run feasibility", "analyze feasibility", "సాధ్యత తనిఖీ"):
            return {
                "action": "weaver_action",
                "target": "run_feasibility",
                "spoken_reply": "మీ మగ్గం వనరుల సాధ్యత విశ్లేషణ చేస్తున్నాను." if is_te else "Running your weaver resource feasibility analysis.",
            }
        if has_any("market", "demand", "forecast", "trend", "మార్కెట్", "డిమాండ్"):
            return {
                "action": "navigate",
                "target": "market",
                "spoken_reply": "మార్కెట్ ఇంటెలిజెన్స్ మరియు డిమాండ్ అంచనా విభాగం తెరిచాను." if is_te else "Opened Market Intelligence and Demand Forecasting.",
            }
        if has_any("feasib", "resource", "సాధ్యత", "వనరు"):
            return {
                "action": "navigate",
                "target": "feasibility",
                "spoken_reply": "వనరుల సాధ్యత విభాగం తెరిచాను." if is_te else "Opened Weaver Resource Feasibility.",
            }
        if has_any("design", "price", "cost", "డిజైన్", "ధర"):
            return {
                "action": "navigate",
                "target": "design",
                "spoken_reply": "AI టెక్స్‌టైల్ డిజైన్ మరియు ధర గైడ్ తెరిచాను." if is_te else "Opened AI Textile Design and Pricing Guidance.",
            }
        if has_any("calculate price", "run pricing", "pricing guidance", "ధర లెక్కించు", "ధర అంచనా"):
            return {
                "action": "weaver_action",
                "target": "run_pricing",
                "spoken_reply": "ధర మరియు లాభ అంచనా లెక్కిస్తున్నాను." if is_te else "Calculating pricing and margin guidance now.",
            }
        if has_any("check loom", "run loom", "inspect loom", "మగ్గం తనిఖీ"):
            return {
                "action": "weaver_action",
                "target": "run_loom_check",
                "spoken_reply": "స్మార్ట్ మగ్గం తనిఖీని నడుపుతున్నాను." if is_te else "Running Smart Loom inspection now.",
            }
        if has_any("loom", "audio", "camera", "మగ్గం"):
            return {
                "action": "navigate",
                "target": "loom",
                "spoken_reply": "స్మార్ట్ మగ్గం పర్యవేక్షణ విభాగం తెరిచాను." if is_te else "Opened Smart Loom Audio and Camera Assistance.",
            }
        if has_any("add product", "new product", "publish", "కొత్త ఉత్పత్తి"):
            return {
                "action": "weaver_action",
                "target": "open_new_product",
                "spoken_reply": "కొత్త చేనేత ఉత్పత్తిని జోడించే ఫారం తెరిచాను." if is_te else "Opened the New Handloom Product form.",
            }

    # General dashboard navigation
    if role != "guest":
        if has_any("save profile", "update profile", "save onboarding", "ప్రొఫైల్ సేవ్"):
            return {
                "action": "ui_action",
                "target": "save_profile",
                "spoken_reply": "మీ ప్రొఫైల్ వివరాలను సేవ్ చేస్తున్నాను." if is_te else "Saving your profile details now.",
            }
        if role == "customer" and has_any("track", "tracking", "sms log", "delivery status", "ట్రాక్", "ఎస్ఎంఎస్", "డెలివరీ స్థితి"):
            return {
                "action": "navigate",
                "target": "tracking",
                "spoken_reply": (
                    "ఆర్డర్ ట్రాకింగ్ మరియు SMS నోటిఫికేషన్ విభాగం తెరిచాను."
                    if is_te
                    else "Opened Order Tracking and Live SMS Notifications."
                ),
            }
        if role in ("customer", "tailor") and has_any("interact", "message tailor", "message customer", "chat with tailor", "chat with customer", "టైలర్‌తో చాట్", "కస్టమర్‌తో చాట్", "ఇంటరాక్ట్"):
            return {
                "action": "navigate",
                "target": "interact",
                "spoken_reply": (
                    "కస్టమర్-టైలర్ డైరెక్ట్ చాట్ విభాగం తెరిచాను. మొబైల్ నంబర్ ద్వారా నేరుగా మాట్లాడవచ్చు."
                    if is_te
                    else "Opened the Interact section. Enter a 10-digit mobile number or select a contact to chat directly."
                ),
            }
        if has_any("profile", "account", "ప్రొఫైల్", "ఖాతా"):
            return {
                "action": "navigate",
                "target": "onboarding",
                "spoken_reply": "మీ ప్రొఫైల్ విభాగం తెరిచాను." if is_te else "Opened your Profile section.",
            }
        if has_any("order", "alert", "notif", "ఆర్డర్", "అలర్ట్"):
            return {
                "action": "navigate",
                "target": "orders",
                "spoken_reply": "ఆర్డర్లు మరియు అలర్ట్‌ల విభాగం తెరిచాను." if is_te else "Opened Orders and Alerts.",
            }
        if role in ("customer", "weaver") and has_any("shop", "store", "marketplace", "home", "షాప్", "షాపింగ్", "మార్కెట్‌ప్లేస్"):
            return {
                "action": "filter_category",
                "target": "marketplace",
                "category": "all",
                "spoken_reply": (
                    f"చేనేత షాప్ తెరిచాను. ప్రస్తుతం {ctx.get('catalog_count', 0)} చేనేత వస్త్రాలు అందుబాటులో ఉన్నాయి."
                    if is_te
                    else f"Opened the Handloom Store with {ctx.get('catalog_count', 0)} authentic items in stock."
                ),
            }

    # Friendly capability summary
    return {
        "action": "answer",
        "target": "",
        "spoken_reply": (
            "దయచేసి విష్‌లిస్ట్, నా బ్యాగ్, టైలరింగ్, కస్టమర్ ఆర్డర్లు, 3D ఫిట్టింగ్ లేదా సహాయం వంటి ఆదేశం ఇవ్వండి."
            if is_te
            else "I heard your request. Ask me to open your Wishlist, Shopping Bag, Customer Orders, Cutting, 3D Fitting, or ask about orders and handloom trends."
        ),
    }


def process_voice_assistant_request(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Process a spoken or typed voice assistant request using Google Gemini when configured, or local contextual NLU."""
    transcript = str(payload.get("transcript") or "").strip()
    audio_base64 = str(payload.get("audio_base64") or "").strip()
    audio_mime = str(payload.get("audio_mime") or "audio/webm").strip()
    alt_candidates = payload.get("alternatives") or []
    lang = "te" if str(payload.get("language") or "te").lower().startswith("te") else "en"
    current_view = str(payload.get("current_view") or "entry")
    current_tab = str(payload.get("current_tab") or "")
    history = payload.get("history") or []

    ctx = _gather_live_app_context(token, current_view, current_tab)
    api_key = _get_gemini_api_key()

    gemini_result = (
        _call_gemini_nlu(
            api_key,
            transcript,
            lang,
            ctx,
            audio_base64=audio_base64,
            audio_mime=audio_mime,
            history=history if isinstance(history, list) else [],
        )
        if api_key
        else None
    )
    if gemini_result:
        return {
            "provider": "Google Gemini (gemini-3.1-flash-lite)",
            "tts_model": "gemini-3.8-flash-tts",
            "gemini_configured": True,
            "transcript": gemini_result.get("transcript") or transcript,
            "action": gemini_result.get("action", "answer"),
            "target": gemini_result.get("target", ""),
            "search_query": gemini_result.get("search_query", ""),
            "category": gemini_result.get("category", ""),
            "max_price": gemini_result.get("max_price"),
            "pattern": gemini_result.get("pattern", ""),
            "cam": gemini_result.get("cam", ""),
            "field": gemini_result.get("field", ""),
            "value": gemini_result.get("value"),
            "color": gemini_result.get("color", ""),
            "design_prompt": gemini_result.get("design_prompt", ""),
            "text_value": gemini_result.get("text_value", ""),
            "order_id": gemini_result.get("order_id", ""),
            "spoken_reply": gemini_result.get("spoken_reply") or "",
        }

    local_result = _local_contextual_nlu(transcript, alt_candidates, lang, ctx)
    return {
        "provider": "Local-Context-NLU" if not api_key else "Local-Context-NLU (Gemini fallback)",
        "tts_model": "Google-Translate-TTS-Fallback",
        "gemini_configured": bool(api_key),
        "transcript": transcript,
        "action": local_result.get("action", "answer"),
        "target": local_result.get("target", ""),
        "search_query": local_result.get("search_query", ""),
        "category": local_result.get("category", ""),
        "max_price": local_result.get("max_price"),
        "pattern": local_result.get("pattern", ""),
        "cam": local_result.get("cam", ""),
        "field": local_result.get("field", ""),
        "value": local_result.get("value"),
        "color": local_result.get("color", ""),
        "design_prompt": local_result.get("design_prompt", ""),
        "text_value": local_result.get("text_value", ""),
        "order_id": local_result.get("order_id", ""),
        "spoken_reply": local_result.get("spoken_reply", ""),
    }


def process_auth_field_dictation(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Use Google Gemini (or local fallback) to extract clean auth field values from spoken Telugu/English and return a realistic spoken confirmation."""
    field_type = str(payload.get("field_type") or "text").strip().lower()
    transcript = str(payload.get("transcript") or "").strip()
    audio_base64 = str(payload.get("audio_base64") or "").strip()
    audio_mime = str(payload.get("audio_mime") or "audio/webm").strip()
    lang = "te" if str(payload.get("language") or "te").lower().startswith("te") else "en"
    is_te = lang == "te"

    api_key = _get_gemini_api_key()
    if api_key and (transcript or audio_base64):
        lang_name = "pure natural Telugu (తెలుగు only, no English brackets)" if is_te else "natural concise English"
        sys_prompt = (
            "You are the KalaVastra AI voice input assistant for Login, Registration, and OTP Password Reset.\n"
            f"Target input field_type: '{field_type}' (one of: name, phone, location, otp, password, text).\n"
            "Extract ONLY the clean value the user meant to enter into that field from their Telugu or English speech/audio:\n"
            "- For 'phone': extract digits only (up to 10 digits, strip +91 or leading 0 if 11+ digits).\n"
            "- For 'otp': extract 6 digits only.\n"
            "- For 'name': extract only the person's name (strip phrases like 'my name is', 'నా పేరు').\n"
            "- For 'location': extract only the village/city name (strip 'I am from', 'మా ఊరు').\n"
            "- For 'password': extract the password text/digits without spaces if spoken as characters/words.\n"
            "- If the user instead gave a form command ('send otp', 'submit', 'login', 'register'), set command_action to 'send_otp' or 'submit_form'.\n"
            "Return ONLY a single valid JSON object with keys: "
            '"transcript", "extracted_value", "command_action", "spoken_reply".\n'
            f"Write spoken_reply in {lang_name} (1 short realistic confirmation sentence; for password, do NOT read the password aloud, just confirm it was entered)."
        )
        parts: List[Dict[str, Any]] = [
            {"text": f"{sys_prompt}\n\nUser input: {transcript or '(listen to attached Telugu/English audio)'}"}
        ]
        if audio_base64:
            parts.append({"inlineData": {"mimeType": audio_mime or "audio/webm", "data": audio_base64}})

        for model in ("gemini-3.1-flash-lite", "gemini-3.8-flash"):
            endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
            body = {
                "contents": [{"role": "user", "parts": parts}],
                "generationConfig": {
                    "temperature": 0.1,
                    "responseMimeType": "application/json",
                    "thinkingConfig": {"thinkingBudget": 0},
                },
            }
            try:
                req = urllib.request.Request(
                    endpoint,
                    data=json.dumps(body).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=10) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
                s, e = raw_text.find("{"), raw_text.rfind("}")
                if s >= 0 and e > s:
                    parsed = json.loads(raw_text[s : e + 1])
                    val = str(parsed.get("extracted_value") or "").strip()
                    if field_type == "phone":
                        val = re.sub(r"\D", "", val)[-10:]
                    elif field_type == "otp":
                        val = re.sub(r"\D", "", val)[:6]
                    return {
                        "provider": f"Google Gemini ({model})",
                        "transcript": parsed.get("transcript") or transcript,
                        "extracted_value": val,
                        "command_action": parsed.get("command_action") or "",
                        "spoken_reply": parsed.get("spoken_reply") or "",
                    }
            except Exception:
                continue

    # Local fallback extraction
    val = transcript
    cmd = ""
    low = transcript.lower()
    if any(w in low for w in ("send otp", "get otp", "ఓటీపీ పంప", "otp పంప")):
        cmd = "send_otp"
        val = ""
    elif any(w in low for w in ("submit", "login now", "register now", "లాగిన్ చేయ", "రిజిస్టర్ చేయ")):
        cmd = "submit_form"
        val = ""
    elif field_type == "phone":
        val = re.sub(r"\D", "", transcript)[-10:]
    elif field_type == "otp":
        val = re.sub(r"\D", "", transcript)[:6]
    elif field_type == "name":
        val = re.sub(r"^(?:my name is|name is|i am|నా పేరు)\s+", "", transcript, flags=re.I).strip()
    elif field_type == "location":
        val = re.sub(r"^(?:i am from|from|location|village|city|మా ఊరు|నగరం)\s+", "", transcript, flags=re.I).strip()
    elif field_type == "password":
        val = re.sub(r"^(?:password is|my password is|పాస్‌వర్డ్)\s+", "", transcript, flags=re.I).replace(" ", "")

    if cmd == "send_otp":
        reply = "ఓటీపీ పంపుతున్నాను." if is_te else "Sending OTP to your phone number."
    elif cmd == "submit_form":
        reply = "ఫారం సమర్పిస్తున్నాను." if is_te else "Submitting the form now."
    elif field_type == "password" and val:
        reply = "పాస్‌వర్డ్ నమోదు చేయబడింది." if is_te else "Password entered securely."
    elif val:
        reply = f"{val} నమోదు చేయబడింది." if is_te else f"Entered {val}."
    else:
        reply = "దయచేసి మళ్లీ స్పష్టంగా చెప్పండి." if is_te else "Could not catch that clearly. Please speak again."

    return {
        "provider": "Local-Context-NLU",
        "transcript": transcript,
        "extracted_value": val,
        "command_action": cmd,
        "spoken_reply": reply,
    }
