"""HTTP server serving the complete REST API across all 14 modules, storage media, and static frontend."""

import json
import mimetypes
import os
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
for p in (str(BACKEND_DIR), str(ROOT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from ai_agents.orchestrator import approve_agent_run, list_agent_runs, run_orchestrator_workflow
from auth import (
    AuthError,
    get_user_by_token,
    login_user,
    logout_token,
    register_user,
    reset_password_with_otp,
    send_forgot_password_otp,
    update_user_language,
)
from db import init_db
from direct_chat import get_interact_messages, list_interact_contacts, send_interact_message
from generative_design import approve_design, generate_textile_design, list_user_designs
from intelligence import analyze_weaver_feasibility, get_market_intelligence
from loom_monitor import analyze_loom_audio, analyze_loom_camera_image, list_loom_history
from market_seed import seed_market_data, seed_marketplace_catalog
from marketplace import (
    add_to_cart,
    book_tailoring_service,
    checkout_cart,
    create_enquiry,
    create_order,
    create_product,
    delete_product,
    get_cart,
    get_product_detail,
    get_wishlist,
    list_artisans,
    list_enquiries,
    list_marketplace_products,
    list_notifications_and_analytics,
    list_orders,
    mark_notifications_read,
    remove_cart_item,
    reply_enquiry,
    request_return_or_exchange,
    submit_review,
    toggle_wishlist,
    update_cart_item,
    update_order_status,
    update_product,
    update_return_exchange_status,
)
from onboarding import (
    update_customer_profile,
    update_tailor_onboarding,
    update_weaver_onboarding,
)
from pricing import calculate_pricing_guidance
from sms_tracking import (
    confirm_customer_verification_otp,
    get_sms_gateway_status,
    list_sms_notification_history,
    send_customer_verification_otp,
    send_tracking_lookup_otp,
    track_order_details,
    update_sms_consent,
)
from support_chat import clear_support_messages, list_support_messages, send_support_message
from tailoring import (
    list_cutting_layouts,
    match_fabric_and_interpret_alterations,
    run_cutting_optimization,
)
from tts import synthesize_tts_audio
from virtual_fitting import approve_avatar_preview, generate_virtual_fitting
from voice_ai import get_voice_ai_status, process_auth_field_dictation, process_voice_assistant_request

FRONTEND_DIR = ROOT_DIR / "frontend"
STORAGE_DIR = ROOT_DIR / "storage"
MAX_BODY_BYTES = int(os.environ.get("MAX_BODY_BYTES", str(15 * 1024 * 1024)))
CORS_ALLOWED_ORIGINS = [
    o.strip().rstrip("/")
    for o in os.environ.get("CORS_ALLOWED_ORIGINS", "*").split(",")
    if o.strip()
]


class HandloomRequestHandler(BaseHTTPRequestHandler):
    """Handles REST JSON API requests and serves static frontend & media assets."""

    server_version = "HandloomPlatform/2.0"

    def log_message(self, format: str, *args) -> None:
        print(f"[HTTP] {self.address_string()} - {format % args}", flush=True)

    def _send_cors_headers(self) -> None:
        origin = (self.headers.get("Origin") or "").rstrip("/")
        if "*" in CORS_ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin or "*")
        elif origin and origin in CORS_ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        self.send_header("Access-Control-Max-Age", "86400")

    def do_OPTIONS(self) -> None:
        self.send_response(HTTPStatus.NO_CONTENT)
        self._send_cors_headers()
        self.end_headers()

    def _send_json(self, status: int, data: dict) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self._send_cors_headers()
        self.end_headers()
        self.wfile.write(body)

    def _send_error_obj(self, err: AuthError) -> None:
        self._send_json(
            err.status,
            {
                "code": err.code,
                "message_en": err.message_en,
                "message_te": err.message_te,
            },
        )

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or "0")
        if length > MAX_BODY_BYTES:
            raise AuthError(413, "PAYLOAD_TOO_LARGE", "Request payload exceeds upload limit.", "అప్‌లోడ్ పరిమితి మించిపోయింది.")
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            raise AuthError(400, "INVALID_JSON", "Invalid JSON payload.", "చెల్లని డేటా పంపబడింది.")

    def _bearer_token(self) -> str:
        header = self.headers.get("Authorization", "")
        if header.lower().startswith("bearer "):
            return header[7:].strip()
        return ""

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)
        token = self._bearer_token()

        try:
            if path == "/api/health":
                self._send_json(HTTPStatus.OK, {"status": "ok", "service": "handloom-platform", "modules": 14})
                return

            if path == "/api/voice/status":
                self._send_json(HTTPStatus.OK, get_voice_ai_status())
                return

            if path == "/api/tts":
                text = (params.get("text") or [""])[0]
                lang = (params.get("lang") or ["te"])[0]
                try:
                    audio_bytes, mime_type = synthesize_tts_audio(text, lang)
                    total = len(audio_bytes)
                    range_hdr = self.headers.get("Range", "")
                    if range_hdr.startswith("bytes="):
                        spec = range_hdr.split("=", 1)[1].split(",")[0].strip()
                        start_s, end_s = (spec.split("-", 1) + [""])[:2]
                        start = int(start_s) if start_s else 0
                        end = int(end_s) if end_s else total - 1
                        start = max(0, min(start, total - 1))
                        end = max(start, min(end, total - 1))
                        slice_bytes = audio_bytes[start : end + 1]
                        self.send_response(HTTPStatus.PARTIAL_CONTENT)
                        self.send_header("Content-Type", mime_type)
                        self.send_header("Accept-Ranges", "bytes")
                        self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
                        self.send_header("Content-Length", str(len(slice_bytes)))
                        self.send_header("Cache-Control", "public, max-age=86400")
                        self.end_headers()
                        self.wfile.write(slice_bytes)
                    else:
                        self.send_response(HTTPStatus.OK)
                        self.send_header("Content-Type", mime_type)
                        self.send_header("Accept-Ranges", "bytes")
                        self.send_header("Content-Length", str(total))
                        self.send_header("Cache-Control", "public, max-age=86400")
                        self.end_headers()
                        self.wfile.write(audio_bytes)
                except Exception as exc:
                    print(f"[TTS-WARN] {exc}")
                    self._send_json(HTTPStatus.BAD_GATEWAY, {"code": "TTS_UNAVAILABLE", "message_en": "TTS audio unavailable."})
                return

            if path == "/api/auth/me":
                user = get_user_by_token(token)
                if not user:
                    self._send_json(HTTPStatus.UNAUTHORIZED, {"code": "UNAUTHORIZED", "message_en": "Not authenticated.", "message_te": "లాగిన్ అవ్వలేదు."})
                    return
                self._send_json(HTTPStatus.OK, {"user": user})
                return

            if path == "/api/market/intelligence":
                category = (params.get("category") or [""])[0]
                season = (params.get("season") or [""])[0]
                self._send_json(HTTPStatus.OK, get_market_intelligence(category=category, season=season))
                return

            if path == "/api/designs":
                self._send_json(HTTPStatus.OK, list_user_designs(token))
                return

            if path == "/api/loom/history":
                self._send_json(HTTPStatus.OK, list_loom_history(token))
                return

            if path == "/api/cutting/layouts":
                self._send_json(HTTPStatus.OK, list_cutting_layouts(token))
                return

            if path == "/api/marketplace/products":
                search = (params.get("search") or [""])[0]
                category = (params.get("category") or [""])[0]
                min_p = float((params.get("min_price") or ["0"])[0] or 0)
                max_p = float((params.get("max_price") or ["0"])[0] or 0)
                sort_by = (params.get("sort_by") or ["newest"])[0]
                weaver_id = (params.get("weaver_id") or [""])[0]
                req_user = get_user_by_token(token) if token else None
                if req_user and req_user["role"] == "weaver":
                    # Individual weaver dashboards display only products woven by that specific weaver
                    weaver_id = req_user["user_id"]
                self._send_json(
                    HTTPStatus.OK,
                    list_marketplace_products(search, category, min_p, max_p, sort_by, weaver_id=weaver_id),
                )
                return

            if path.startswith("/api/marketplace/products/"):
                product_id = path.split("/")[4]
                self._send_json(HTTPStatus.OK, get_product_detail(product_id))
                return

            if path == "/api/cart":
                self._send_json(HTTPStatus.OK, get_cart(token))
                return

            if path == "/api/wishlist":
                self._send_json(HTTPStatus.OK, get_wishlist(token))
                return

            if path == "/api/support/messages":
                self._send_json(HTTPStatus.OK, list_support_messages(token))
                return

            if path == "/api/interact/contacts":
                self._send_json(HTTPStatus.OK, list_interact_contacts(token))
                return

            if path == "/api/interact/messages":
                peer_phone = (params.get("peer_phone") or [""])[0]
                peer_id = (params.get("peer_id") or [""])[0]
                self._send_json(HTTPStatus.OK, get_interact_messages(token, peer_phone=peer_phone, peer_id=peer_id))
                return

            if path == "/api/marketplace/artisans":
                role_f = (params.get("role") or [""])[0]
                req_user = get_user_by_token(token) if token else None
                is_weaver_requester = bool(req_user and req_user["role"] == "weaver")
                self._send_json(HTTPStatus.OK, list_artisans(role_f, exclude_weavers_for_weaver=is_weaver_requester))
                return

            if path == "/api/orders":
                self._send_json(HTTPStatus.OK, list_orders(token))
                return

            if path == "/api/orders/track":
                order_ref = (params.get("order_ref") or params.get("order_id") or params.get("tracking_id") or [""])[0]
                self._send_json(HTTPStatus.OK, track_order_details(token, {"order_ref": order_ref}))
                return

            if path == "/api/sms/status":
                self._send_json(HTTPStatus.OK, get_sms_gateway_status())
                return

            if path == "/api/sms/history":
                order_id = (params.get("order_id") or [""])[0]
                self._send_json(HTTPStatus.OK, list_sms_notification_history(token, order_id=order_id))
                return

            if path == "/api/enquiries":
                self._send_json(HTTPStatus.OK, list_enquiries(token))
                return

            if path == "/api/agents/runs":
                self._send_json(HTTPStatus.OK, list_agent_runs(token))
                return

            if path == "/api/notifications":
                self._send_json(HTTPStatus.OK, list_notifications_and_analytics(token))
                return

            if path.startswith("/storage/"):
                self._serve_storage(path)
                return

            self._serve_static(path)
        except AuthError as err:
            self._send_error_obj(err)
        except Exception as exc:
            print(f"[GET-ERROR] {exc}")
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"code": "SERVER_ERROR", "message_en": "Internal server error."})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        token = self._bearer_token()

        try:
            payload = self._read_json_body()
            if path == "/api/auth/register":
                self._send_json(HTTPStatus.CREATED, register_user(payload))
            elif path == "/api/auth/login":
                self._send_json(HTTPStatus.OK, login_user(payload))
            elif path == "/api/auth/forgot-password/send-otp":
                self._send_json(HTTPStatus.OK, send_forgot_password_otp(payload))
            elif path == "/api/auth/forgot-password/reset":
                self._send_json(HTTPStatus.OK, reset_password_with_otp(payload))
            elif path == "/api/auth/logout":
                logout_token(token)
                self._send_json(HTTPStatus.OK, {"ok": True})
            elif path == "/api/weaver/onboarding":
                self._send_json(HTTPStatus.OK, update_weaver_onboarding(token, payload))
            elif path == "/api/weaver/feasibility":
                self._send_json(HTTPStatus.OK, analyze_weaver_feasibility(token))
            elif path == "/api/tailor/onboarding":
                self._send_json(HTTPStatus.OK, update_tailor_onboarding(token, payload))
            elif path == "/api/customer/onboarding":
                self._send_json(HTTPStatus.OK, update_customer_profile(token, payload))
            elif path == "/api/designs/generate":
                self._send_json(HTTPStatus.CREATED, generate_textile_design(token, payload))
            elif path.startswith("/api/designs/") and path.endswith("/approve"):
                design_id = path.split("/")[3]
                self._send_json(HTTPStatus.OK, approve_design(token, design_id))
            elif path == "/api/pricing/guidance":
                self._send_json(HTTPStatus.OK, calculate_pricing_guidance(token, payload))
            elif path == "/api/loom/audio":
                self._send_json(HTTPStatus.OK, analyze_loom_audio(token, payload))
            elif path == "/api/loom/camera":
                self._send_json(HTTPStatus.OK, analyze_loom_camera_image(token, payload))
            elif path == "/api/tailor/match":
                self._send_json(HTTPStatus.OK, match_fabric_and_interpret_alterations(token, payload))
            elif path == "/api/tailor/cutting-optimize":
                self._send_json(HTTPStatus.OK, run_cutting_optimization(token, payload))
            elif path == "/api/virtual-fitting/preview":
                self._send_json(HTTPStatus.CREATED, generate_virtual_fitting(token, payload))
            elif path.startswith("/api/virtual-fitting/") and path.endswith("/approve"):
                avatar_id = path.split("/")[3]
                self._send_json(HTTPStatus.OK, approve_avatar_preview(token, avatar_id))
            elif path == "/api/marketplace/products":
                self._send_json(HTTPStatus.CREATED, create_product(token, payload))
            elif path == "/api/cart":
                self._send_json(HTTPStatus.CREATED, add_to_cart(token, payload))
            elif path == "/api/cart/checkout":
                self._send_json(HTTPStatus.CREATED, checkout_cart(token, payload))
            elif path == "/api/wishlist/toggle":
                self._send_json(HTTPStatus.OK, toggle_wishlist(token, payload.get("product_id", "")))
            elif path == "/api/tailoring/book":
                self._send_json(HTTPStatus.CREATED, book_tailoring_service(token, payload))
            elif path.startswith("/api/orders/") and path.endswith("/return-exchange"):
                order_id = path.split("/")[3]
                self._send_json(HTTPStatus.CREATED, request_return_or_exchange(token, order_id, payload))
            elif path == "/api/orders":
                self._send_json(HTTPStatus.CREATED, create_order(token, payload))
            elif path == "/api/reviews":
                self._send_json(HTTPStatus.CREATED, submit_review(token, payload))
            elif path == "/api/enquiries":
                self._send_json(HTTPStatus.CREATED, create_enquiry(token, payload))
            elif path.startswith("/api/enquiries/") and path.endswith("/reply"):
                enq_id = path.split("/")[3]
                self._send_json(HTTPStatus.OK, reply_enquiry(token, enq_id, payload.get("reply", "")))
            elif path == "/api/agents/orchestrate":
                self._send_json(HTTPStatus.OK, run_orchestrator_workflow(token, payload))
            elif path.startswith("/api/agents/runs/") and path.endswith("/approve"):
                run_id = path.split("/")[4]
                self._send_json(HTTPStatus.OK, approve_agent_run(token, run_id))
            elif path == "/api/voice/assist":
                self._send_json(HTTPStatus.OK, process_voice_assistant_request(token, payload))
            elif path == "/api/voice/dictate":
                self._send_json(HTTPStatus.OK, process_auth_field_dictation(payload))
            elif path == "/api/support/chat":
                self._send_json(HTTPStatus.CREATED, send_support_message(token, payload))
            elif path == "/api/support/clear":
                self._send_json(HTTPStatus.OK, clear_support_messages(token))
            elif path == "/api/interact/send":
                self._send_json(HTTPStatus.CREATED, send_interact_message(token, payload))
            elif path == "/api/notifications/read-all":
                self._send_json(HTTPStatus.OK, mark_notifications_read(token))
            elif path == "/api/sms/send-verify-otp":
                self._send_json(HTTPStatus.OK, send_customer_verification_otp(token))
            elif path == "/api/sms/confirm-verify-otp":
                self._send_json(HTTPStatus.OK, confirm_customer_verification_otp(token, payload))
            elif path == "/api/orders/track/send-otp":
                self._send_json(HTTPStatus.OK, send_tracking_lookup_otp(payload))
            elif path == "/api/orders/track":
                self._send_json(HTTPStatus.OK, track_order_details(token, payload))
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"code": "NOT_FOUND", "message_en": "Endpoint not found."})
        except AuthError as err:
            self._send_error_obj(err)
        except Exception as exc:
            print(f"[POST-ERROR] {exc}")
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"code": "SERVER_ERROR", "message_en": "Internal server error.", "message_te": "సర్వర్‌లో లోపం ఏర్పడింది."})

    def do_PATCH(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        token = self._bearer_token()

        try:
            payload = self._read_json_body()
            if path == "/api/profile/language":
                user = update_user_language(token, payload.get("language", "te"))
                self._send_json(HTTPStatus.OK, {"user": user})
            elif path.startswith("/api/marketplace/products/"):
                product_id = path.split("/")[4]
                self._send_json(HTTPStatus.OK, update_product(token, product_id, payload))
            elif path.startswith("/api/cart/"):
                cart_item_id = path.split("/")[3]
                self._send_json(HTTPStatus.OK, update_cart_item(token, cart_item_id, payload))
            elif path.startswith("/api/orders/") and path.endswith("/status"):
                order_id = path.split("/")[3]
                self._send_json(HTTPStatus.OK, update_order_status(token, order_id, payload))
            elif path.startswith("/api/returns/") and path.endswith("/status"):
                req_id = path.split("/")[3]
                self._send_json(HTTPStatus.OK, update_return_exchange_status(token, req_id, payload))
            elif path == "/api/sms/consent":
                self._send_json(HTTPStatus.OK, update_sms_consent(token, bool(payload.get("sms_consent", True))))
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"code": "NOT_FOUND"})
        except AuthError as err:
            self._send_error_obj(err)
        except Exception as exc:
            print(f"[PATCH-ERROR] {exc}")
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"code": "SERVER_ERROR", "message_en": "Internal server error."})

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path
        token = self._bearer_token()

        try:
            if path.startswith("/api/marketplace/products/"):
                product_id = path.split("/")[4]
                self._send_json(HTTPStatus.OK, delete_product(token, product_id))
            elif path.startswith("/api/cart/"):
                cart_item_id = path.split("/")[3]
                self._send_json(HTTPStatus.OK, remove_cart_item(token, cart_item_id))
            else:
                self._send_json(HTTPStatus.NOT_FOUND, {"code": "NOT_FOUND"})
        except AuthError as err:
            self._send_error_obj(err)
        except Exception as exc:
            print(f"[DELETE-ERROR] {exc}")
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"code": "SERVER_ERROR", "message_en": "Internal server error."})

    def _serve_storage(self, req_path: str) -> None:
        rel = req_path[len("/storage/") :].lstrip("/")
        target = (STORAGE_DIR / rel).resolve()
        if not str(target).startswith(str(STORAGE_DIR.resolve())) or not target.is_file():
            self._send_json(HTTPStatus.NOT_FOUND, {"code": "MEDIA_NOT_FOUND"})
            return
        mime_type, _ = mimetypes.guess_type(str(target))
        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime_type or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=3600")
        self.end_headers()
        self.wfile.write(data)

    def _serve_static(self, req_path: str) -> None:
        clean_path = req_path.lstrip("/") or "index.html"
        target = (FRONTEND_DIR / clean_path).resolve()
        if not str(target).startswith(str(FRONTEND_DIR.resolve())) or not target.is_file():
            target = FRONTEND_DIR / "index.html"

        mime_type, _ = mimetypes.guess_type(str(target))
        content = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{mime_type or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def run_server(host: str = "0.0.0.0", port: int = 8000) -> None:
    init_db()
    seed_market_data()
    seed_marketplace_catalog()
    server = ThreadingHTTPServer((host, port), HandloomRequestHandler)
    print(f"Handloom AI Platform running at http://{host}:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...", flush=True)
        server.server_close()


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    run_server(host=host, port=port)
