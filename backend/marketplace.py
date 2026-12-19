"""Modules 10, 13 & 14: Marketplace CRUD, Artisan Discovery, Enquiries, Order Lifecycle, Reviews, Notifications & Audit Logs."""

import json
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from auth import AuthError, utc_now
from db import db_session
from onboarding import require_user
from sms_tracking import (
    ALL_ORDER_STATUSES,
    canonicalize_status,
    generate_tracking_id,
    queue_order_status_sms,
    record_tracking_event,
)

VALID_ORDER_STATUSES = ALL_ORDER_STATUSES


def _palette_to_hex_pair(palette_text: str) -> Tuple[str, str]:
    low = (palette_text or "").lower()
    primary = "#0f766e"
    border = "#d97706"
    if "crimson" in low or "red" in low:
        primary = "#9f1239"
    elif "maroon" in low:
        primary = "#7f1d1d"
    elif "emerald" in low or "green" in low:
        primary = "#047857"
    elif "indigo" in low or "royal blue" in low or "blue" in low:
        primary = "#312e81"
    elif "terracotta" in low:
        primary = "#9a3412"
    elif "mustard" in low or "gold" in low:
        primary = "#b45309"

    if "silver" in low:
        border = "#94a3b8"
    elif "ivory" in low:
        border = "#e7e0c9"
    elif "peacock" in low or "teal" in low:
        border = "#0f766e" if primary != "#0f766e" else "#d97706"
    return primary, border


def _resolve_customer_order_specs(
    conn,
    customer_id: str,
    payload: Dict[str, Any],
    product_rows: List[Any],
) -> Dict[str, Any]:
    """Attach customer body measurements & product garment/colour specs onto an order."""
    raw_m = payload.get("measurements") or {}
    saved_m: Dict[str, Any] = {}
    c_row = conn.execute("SELECT measurements FROM customers WHERE customer_id = ?", (customer_id,)).fetchone()
    if c_row and c_row["measurements"]:
        try:
            saved_m = json.loads(c_row["measurements"])
        except json.JSONDecodeError:
            saved_m = {}

    first_prod = dict(product_rows[0]) if product_rows else {}
    cat = (first_prod.get("category") or "Saree").strip()
    inferred_garment = "Silk Saree & Blouse" if cat.lower() == "saree" else (
        f"Handloom {cat}" if cat else "Custom Tailoring"
    )
    garment_type = str(payload.get("garment_type") or inferred_garment).strip()
    fabric_source = ", ".join(
        f"{p['name']} ({p['material']})" for p in product_rows if p and "name" in dict(p)
    ) or str(payload.get("fabric_source") or "Handloom Fabric")
    p_hex, b_hex = _palette_to_hex_pair(first_prod.get("colour_palette") or "")

    return {
        "height_cm": float(raw_m.get("height_cm") or saved_m.get("height_cm") or 165),
        "chest_cm": float(raw_m.get("chest_cm") or saved_m.get("chest_cm") or 92),
        "waist_cm": float(raw_m.get("waist_cm") or saved_m.get("waist_cm") or 76),
        "hip_cm": float(raw_m.get("hip_cm") or saved_m.get("hip_cm") or 98),
        "shoulder_cm": float(raw_m.get("shoulder_cm") or saved_m.get("shoulder_cm") or 40),
        "garment_type": garment_type,
        "fabric_source": fabric_source,
        "colour_hex": str(payload.get("colour_hex") or p_hex),
        "border_hex": str(payload.get("border_hex") or b_hex),
    }


def _notify_tailors_for_order(
    conn,
    tailor_id: Optional[str],
    customer_name: str,
    order_id: str,
    summary_text: str,
    total_amount: float,
) -> None:
    if tailor_id:
        _create_notification(
            conn,
            tailor_id,
            "New Customer Order",
            f"{customer_name} ordered {summary_text} (₹{total_amount:,.0f}). View measurements & details in Customer Orders ({order_id}).",
            "order",
        )
        return

    # Broadcast marketplace product orders to registered tailors so Customer Orders & alerts connect seamlessly
    tailor_rows = conn.execute("SELECT tailor_id FROM tailors").fetchall()
    for tr in tailor_rows:
        _create_notification(
            conn,
            tr["tailor_id"],
            "New Customer Product Order",
            f"{customer_name} ordered {summary_text} (₹{total_amount:,.0f}). Order details synced to Customer Orders ({order_id}).",
            "order",
        )


def _create_notification(conn, user_id: str, title: str, message: str, category: str = "system") -> None:
    conn.execute(
        """
        INSERT INTO notifications (notification_id, user_id, title, message, category, is_read, created_at)
        VALUES (?, ?, ?, ?, ?, 0, ?)
        """,
        (f"ntf_{uuid.uuid4().hex[:12]}", user_id, title, message, category, utc_now().isoformat()),
    )


def _write_audit(conn, user_id: str, action: str, entity: str, entity_id: str = "", details: dict | None = None) -> None:
    conn.execute(
        """
        INSERT INTO audit_logs (log_id, user_id, action, entity, entity_id, details_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            f"aud_{uuid.uuid4().hex[:12]}",
            user_id,
            action,
            entity,
            entity_id,
            json.dumps(details or {}),
            utc_now().isoformat(),
        ),
    )


def list_marketplace_products(
    search: str = "",
    category: str = "",
    min_price: float = 0.0,
    max_price: float = 0.0,
    sort_by: str = "newest",
    weaver_id: str = "",
) -> Dict[str, Any]:
    """Browse/search products with weaver info, average ratings, optional weaver filter, and sorting."""
    query = """
        SELECT p.*, u.name AS weaver_name, w.location AS weaver_location, w.loom_type AS weaver_loom,
               COALESCE((SELECT ROUND(AVG(r.rating), 1) FROM reviews r WHERE r.product_id = p.product_id), 0) AS avg_rating,
               COALESCE((SELECT COUNT(*) FROM reviews r WHERE r.product_id = p.product_id), 0) AS review_count
        FROM products p
        JOIN weavers w ON p.weaver_id = w.weaver_id
        JOIN users u ON w.weaver_id = u.user_id
        WHERE 1=1
    """
    params: List[Any] = []
    if weaver_id:
        query += " AND p.weaver_id = ?"
        params.append(weaver_id.strip())
    if search:
        like = f"%{search.strip().lower()}%"
        query += " AND (LOWER(p.name) LIKE ? OR LOWER(p.name_te) LIKE ? OR LOWER(p.material) LIKE ? OR LOWER(p.motif) LIKE ? OR LOWER(p.colour_palette) LIKE ? OR LOWER(u.name) LIKE ?)"
        params.extend([like, like, like, like, like, like])
    if category and category.lower() != "all":
        query += " AND LOWER(p.category) = ?"
        params.append(category.strip().lower())
    if min_price > 0:
        query += " AND p.price >= ?"
        params.append(min_price)
    if max_price > 0:
        query += " AND p.price <= ?"
        params.append(max_price)

    order_clause = {
        "price_asc": "p.price ASC",
        "price_desc": "p.price DESC",
        "rating": "avg_rating DESC, review_count DESC",
    }.get((sort_by or "").lower(), "p.created_at DESC")

    query += f" ORDER BY {order_clause}"
    with db_session() as conn:
        rows = conn.execute(query, params).fetchall()
        return {"products": [dict(r) for r in rows]}


def get_product_detail(product_id: str) -> Dict[str, Any]:
    """Return complete product details, weaver info, and verified customer reviews."""
    with db_session() as conn:
        row = conn.execute(
            """
            SELECT p.*, u.name AS weaver_name, w.location AS weaver_location, w.loom_type AS weaver_loom,
                   w.skills AS weaver_skills,
                   COALESCE((SELECT ROUND(AVG(r.rating), 1) FROM reviews r WHERE r.product_id = p.product_id), 0) AS avg_rating,
                   COALESCE((SELECT COUNT(*) FROM reviews r WHERE r.product_id = p.product_id), 0) AS review_count
            FROM products p
            JOIN weavers w ON p.weaver_id = w.weaver_id
            JOIN users u ON w.weaver_id = u.user_id
            WHERE p.product_id = ?
            """,
            (product_id,),
        ).fetchone()
        if not row:
            raise AuthError(404, "PRODUCT_NOT_FOUND", "Product not found.", "ఉత్పత్తి కనుగొనబడలేదు.")

        reviews = [
            dict(r)
            for r in conn.execute(
                """
                SELECT r.*, u.name AS customer_name
                FROM reviews r
                JOIN users u ON r.customer_id = u.user_id
                WHERE r.product_id = ?
                ORDER BY r.created_at DESC
                """,
                (product_id,),
            ).fetchall()
        ]
        return {"product": dict(row), "reviews": reviews}


def list_artisans(role_filter: str = "", exclude_weavers_for_weaver: bool = False) -> Dict[str, Any]:
    """Discover registered handloom weavers and tailors."""
    with db_session() as conn:
        weavers = []
        tailors = []
        if role_filter in ("", "all", "weaver") and not exclude_weavers_for_weaver:
            rows = conn.execute(
                """
                SELECT u.user_id, u.name, u.phone, w.skills, w.loom_type, w.materials, w.location, w.production_capacity
                FROM weavers w
                JOIN users u ON w.weaver_id = u.user_id
                ORDER BY u.created_at DESC
                """
            ).fetchall()
            weavers = [dict(r) for r in rows]
        if role_filter in ("", "all", "tailor"):
            rows = conn.execute(
                """
                SELECT u.user_id, u.name, u.phone, t.services, t.experience_years, t.location, t.portfolio_url,
                       (SELECT COUNT(*) FROM orders o WHERE o.tailor_id = t.tailor_id) AS completed_orders
                FROM tailors t
                JOIN users u ON t.tailor_id = u.user_id
                ORDER BY t.experience_years DESC, u.created_at DESC
                """
            ).fetchall()
            for r in rows:
                d = dict(r)
                raw_services = [s.strip() for s in (d.get("services") or "").split(",") if s.strip()]
                d["specialty_garments"] = raw_services or ["Blouse Stitching", "Custom Alterations"]
                tailors.append(d)
        return {"weavers": weavers, "tailors": tailors}


def create_product(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Allow an authenticated weaver to publish a new handloom product."""
    user = require_user(token, expected_role="weaver")
    name = str(payload.get("name") or "").strip()
    description = str(payload.get("description") or "").strip()
    category = str(payload.get("category") or "Saree").strip()
    material = str(payload.get("material") or "Pure Silk").strip()

    if len(name) < 3:
        raise AuthError(400, "INVALID_PRODUCT_NAME", "Product name must be at least 3 characters.", "ఉత్పత్తి పేరు కనీసం 3 అక్షరాలు ఉండాలి.")

    try:
        price = float(payload.get("price") or 0)
        stock = int(payload.get("stock") or 1)
    except (TypeError, ValueError):
        raise AuthError(400, "INVALID_NUMERIC", "Price and stock must be valid numbers.", "ధర మరియు స్టాక్ సంఖ్యలలో ఉండాలి.")

    if price <= 0 or stock < 0:
        raise AuthError(400, "INVALID_PRICE_STOCK", "Price must be > 0 and stock >= 0.", "ధర 0 కంటే ఎక్కువగా ఉండాలి.")

    product_id = f"prd_{uuid.uuid4().hex[:12]}"
    now_iso = utc_now().isoformat()

    with db_session() as conn:
        conn.execute(
            """
            INSERT INTO products (
                product_id, weaver_id, name, name_te, description, category, material,
                price, stock, status, pattern, colour_palette, motif, image_url, generated_by, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                product_id,
                user["user_id"],
                name,
                str(payload.get("name_te") or name),
                description or f"Handwoven {material} {category} crafted by {user['name']}.",
                category,
                material,
                price,
                stock,
                "Available" if stock > 0 else "In Production",
                str(payload.get("pattern") or "Handloom Weave"),
                str(payload.get("colour_palette") or "Crimson, Gold"),
                str(payload.get("motif") or "Traditional Ikat"),
                str(payload.get("image_url") or ""),
                str(payload.get("generated_by") or "Manual"),
                now_iso,
            ),
        )
        _write_audit(conn, user["user_id"], "CREATE_PRODUCT", "products", product_id, {"name": name, "price": price})
        row = conn.execute("SELECT * FROM products WHERE product_id = ?", (product_id,)).fetchone()
        return {
            "product": dict(row),
            "message_en": "Product published to the marketplace.",
            "message_te": "ఉత్పత్తి మార్కెట్‌ప్లేస్‌లో ప్రచురించబడింది.",
        }


def update_product(token: str, product_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Allow the owning weaver to edit product price, stock, or status."""
    user = require_user(token, expected_role="weaver")
    with db_session() as conn:
        row = conn.execute("SELECT * FROM products WHERE product_id = ?", (product_id,)).fetchone()
        if not row:
            raise AuthError(404, "PRODUCT_NOT_FOUND", "Product not found.", "ఉత్పత్తి కనుగొనబడలేదు.")
        if row["weaver_id"] != user["user_id"]:
            raise AuthError(403, "FORBIDDEN", "You can only edit your own products.", "మీ స్వంత ఉత్పత్తులను మాత్రమే సవరించగలరు.")

        price = float(payload.get("price") if payload.get("price") is not None else row["price"])
        stock = int(payload.get("stock") if payload.get("stock") is not None else row["stock"])
        status = str(payload.get("status") or row["status"])
        name = str(payload.get("name") or row["name"]).strip()
        description = str(payload.get("description") or row["description"]).strip()

        conn.execute(
            """
            UPDATE products
            SET name = ?, description = ?, price = ?, stock = ?, status = ?
            WHERE product_id = ?
            """,
            (name, description, price, stock, status, product_id),
        )
        _write_audit(conn, user["user_id"], "UPDATE_PRODUCT", "products", product_id)
        updated = conn.execute("SELECT * FROM products WHERE product_id = ?", (product_id,)).fetchone()
        return {"product": dict(updated), "message_en": "Product updated.", "message_te": "ఉత్పత్తి వివరాలు నవీకరించబడ్డాయి."}


def delete_product(token: str, product_id: str) -> Dict[str, Any]:
    """Delete a product owned by the authenticated weaver."""
    user = require_user(token, expected_role="weaver")
    with db_session() as conn:
        row = conn.execute("SELECT * FROM products WHERE product_id = ?", (product_id,)).fetchone()
        if not row:
            raise AuthError(404, "PRODUCT_NOT_FOUND", "Product not found.", "ఉత్పత్తి కనుగొనబడలేదు.")
        if row["weaver_id"] != user["user_id"]:
            raise AuthError(403, "FORBIDDEN", "You can only delete your own products.", "మీ స్వంత ఉత్పత్తులను మాత్రమే తొలగించగలరు.")
        conn.execute("DELETE FROM products WHERE product_id = ?", (product_id,))
        _write_audit(conn, user["user_id"], "DELETE_PRODUCT", "products", product_id)
        return {"deleted": True, "message_en": "Product removed.", "message_te": "ఉత్పత్తి తొలగించబడింది."}


def create_order(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Module 13: Create a customer order, verify stock, optionally assign tailor, and notify artisans."""
    user = require_user(token, expected_role="customer")
    product_id = str(payload.get("product_id") or "").strip()
    tailor_id = str(payload.get("tailor_id") or "").strip() or None
    customization_notes = str(payload.get("customization_notes") or "").strip()
    shipping_address = str(payload.get("shipping_address") or "").strip()
    measurements = payload.get("measurements") or {}

    try:
        quantity = int(payload.get("quantity") or 1)
    except (TypeError, ValueError):
        raise AuthError(400, "INVALID_QUANTITY", "Quantity must be a positive integer.", "పరిమాణం సరైన సంఖ్యలో ఉండాలి.")
    if quantity <= 0:
        raise AuthError(400, "INVALID_QUANTITY", "Quantity must be at least 1.", "కనీసం 1 యూనిట్ ఆర్డర్ చేయాలి.")

    with db_session() as conn:
        prod = conn.execute("SELECT * FROM products WHERE product_id = ?", (product_id,)).fetchone()
        if not prod:
            raise AuthError(404, "PRODUCT_NOT_FOUND", "Selected product not found.", "ఎంచుకున్న ఉత్పత్తి కనుగొనబడలేదు.")
        if prod["stock"] < quantity:
            raise AuthError(
                400,
                "INSUFFICIENT_STOCK",
                f"Only {prod['stock']} units currently available.",
                f"ప్రస్తుతం {prod['stock']} యూనిట్లు మాత్రమే అందుబాటులో ఉన్నాయి.",
            )

        if tailor_id:
            t_row = conn.execute("SELECT tailor_id FROM tailors WHERE tailor_id = ?", (tailor_id,)).fetchone()
            if not t_row:
                raise AuthError(404, "TAILOR_NOT_FOUND", "Selected tailor not found.", "ఎంచుకున్న టైలర్ కనుగొనబడలేదు.")

        tailoring_fee = 650.0 if tailor_id else 0.0
        total_amount = round(float(prod["price"]) * quantity + tailoring_fee, 2)
        order_id = f"ord_{uuid.uuid4().hex[:12]}"
        tracking_id = generate_tracking_id(order_id)
        sms_consent = 1 if payload.get("sms_consent", True) else 0
        now_iso = utc_now().isoformat()
        spec_payload = _resolve_customer_order_specs(conn, user["user_id"], payload, [prod])

        conn.execute(
            """
            INSERT INTO orders (
                order_id, customer_id, weaver_id, tailor_id, total_amount, status,
                customization_notes, tailoring_instructions, measurements_json,
                shipping_address, tracking_id, sms_consent, order_date, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'Pending', ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order_id,
                user["user_id"],
                prod["weaver_id"],
                tailor_id,
                total_amount,
                customization_notes,
                "Custom handloom tailoring requested." if tailor_id else f"Customer product order: {prod['name']} ({prod['material']})",
                json.dumps(spec_payload),
                shipping_address,
                tracking_id,
                sms_consent,
                now_iso,
                now_iso,
            ),
        )
        conn.execute(
            """
            INSERT INTO order_items (order_item_id, order_id, product_id, quantity, unit_price)
            VALUES (?, ?, ?, ?, ?)
            """,
            (f"itm_{uuid.uuid4().hex[:12]}", order_id, product_id, quantity, float(prod["price"])),
        )

        new_stock = prod["stock"] - quantity
        new_status = "Sold" if new_stock == 0 else "Available"
        conn.execute(
            "UPDATE products SET stock = ?, status = ? WHERE product_id = ?",
            (new_stock, new_status, product_id),
        )

        _create_notification(
            conn,
            prod["weaver_id"],
            "New Handloom Order",
            f"Customer {user['name']} ordered {quantity} × {prod['name']} (₹{total_amount:,.0f}).",
            "order",
        )
        _notify_tailors_for_order(
            conn,
            tailor_id,
            user["name"],
            order_id,
            f"{quantity} × {prod['name']}",
            total_amount,
        )
        _create_notification(
            conn,
            user["user_id"],
            "Order Placed",
            f"Order {order_id} ({tracking_id}) for {prod['name']} is received.",
            "order",
        )
        record_tracking_event(
            conn,
            order_id,
            tracking_id,
            "Order Placed",
            "customer",
            user["name"],
            f"Order placed for {quantity} × {prod['name']}.",
        )
        sms_res = queue_order_status_sms(
            conn,
            order_id=order_id,
            tracking_id=tracking_id,
            customer_id=user["user_id"],
            status="Order Placed",
            product_name=prod["name"],
            quantity=quantity,
            total_amount=total_amount,
            order_date=now_iso,
        )
        _write_audit(conn, user["user_id"], "CREATE_ORDER", "orders", order_id, {"total_amount": total_amount, "tracking_id": tracking_id})

        order_row = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
        return {
            "order": dict(order_row),
            "tracking_id": tracking_id,
            "sms_notification": sms_res,
            "message_en": f"Order placed successfully! Tracking ID: {tracking_id} (Total ₹{total_amount:,.0f}).",
            "message_te": f"ఆర్డర్ విజయవంతంగా నమోదైంది! ట్రాకింగ్ ఐడి: {tracking_id} (మొత్తం ₹{total_amount:,.0f}).",
        }


def list_orders(token: str) -> Dict[str, Any]:
    """List orders visible to the authenticated user based on their role."""
    user = require_user(token)
    role = user["role"]
    uid = user["user_id"]

    if role == "customer":
        where = "o.customer_id = ?"
    elif role == "weaver":
        where = "o.weaver_id = ?"
    else:
        # Tailors see both directly assigned tailoring orders AND open customer product orders needing stitching/fit review
        where = "(o.tailor_id = ? OR o.tailor_id IS NULL)"
    with db_session() as conn:
        rows = conn.execute(
            f"""
            SELECT o.*,
                   cu.name AS customer_name,
                   cu.phone AS customer_phone,
                   wu.name AS weaver_name,
                   tu.name AS tailor_name,
                   (SELECT p.name FROM order_items oi JOIN products p ON oi.product_id = p.product_id WHERE oi.order_id = o.order_id LIMIT 1) AS product_name,
                   (SELECT oi.quantity FROM order_items oi WHERE oi.order_id = o.order_id LIMIT 1) AS quantity
            FROM orders o
            JOIN users cu ON o.customer_id = cu.user_id
            LEFT JOIN users wu ON o.weaver_id = wu.user_id
            LEFT JOIN users tu ON o.tailor_id = tu.user_id
            WHERE {where}
            ORDER BY o.order_date DESC
            """,
            (uid,),
        ).fetchall()
        orders = []
        for r in rows:
            d = dict(r)
            items = [
                dict(ir)
                for ir in conn.execute(
                    """
                    SELECT oi.*, p.name, p.name_te, p.image_url, p.category
                    FROM order_items oi
                    JOIN products p ON oi.product_id = p.product_id
                    WHERE oi.order_id = ?
                    """,
                    (d["order_id"],),
                ).fetchall()
            ]
            d["items"] = items
            d["canonical_status"] = canonicalize_status(d.get("status", "Order Placed"))
            if not d.get("tracking_id"):
                d["tracking_id"] = f"KLVTRK-{d['order_id'].split('_')[-1][:8].upper()}"
            d["product_image_url"] = items[0]["image_url"] if items else ""
            d["is_store_order"] = d.get("tailor_id") is None
            try:
                spec = json.loads(d.get("measurements_json") or "{}")
            except json.JSONDecodeError:
                spec = {}
            d["measurements"] = {
                k: spec[k]
                for k in ("height_cm", "chest_cm", "waist_cm", "hip_cm", "shoulder_cm")
                if k in spec
            }
            d["garment_type"] = spec.get("garment_type") or d.get("product_name") or "Custom Tailoring"
            d["fabric_source"] = spec.get("fabric_source") or ""
            d["colour_hex"] = spec.get("colour_hex") or "#0f766e"
            d["border_hex"] = spec.get("border_hex") or "#d97706"
            d["avatar_id"] = spec.get("avatar_id") or ""
            d["avatar_preview_url"] = ""
            if d["avatar_id"]:
                av = conn.execute("SELECT preview_url FROM avatars WHERE avatar_id = ?", (d["avatar_id"],)).fetchone()
                if av:
                    d["avatar_preview_url"] = av["preview_url"]
            ret_row = conn.execute(
                "SELECT * FROM return_exchange_requests WHERE order_id = ? ORDER BY created_at DESC LIMIT 1",
                (d["order_id"],),
            ).fetchone()
            d["return_exchange"] = dict(ret_row) if ret_row else None
            orders.append(d)
        return {"orders": orders}


def update_order_status(token: str, order_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Update order status/tailoring instructions with role-aware checks and stock restoration on cancel."""
    user = require_user(token)
    new_status = str(payload.get("status") or "").strip()
    if new_status not in VALID_ORDER_STATUSES:
        raise AuthError(400, "INVALID_STATUS", f"Invalid status. Choose from {', '.join(VALID_ORDER_STATUSES)}.", "చెల్లని ఆర్డర్ స్థితి.")

    with db_session() as conn:
        order = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
        if not order:
            raise AuthError(404, "ORDER_NOT_FOUND", "Order not found.", "ఆర్డర్ కనుగొనబడలేదు.")

        uid = user["user_id"]
        is_unclaimed_tailor_order = (
            user["role"] == "tailor" and order["tailor_id"] is None and new_status != "Cancelled"
        )
        if uid not in (order["customer_id"], order["weaver_id"], order["tailor_id"]) and not is_unclaimed_tailor_order:
            raise AuthError(403, "FORBIDDEN", "Not authorized to update this order.", "ఈ ఆర్డర్‌ను మార్చడానికి మీకు అనుమతి లేదు.")

        if user["role"] == "customer" and new_status != "Cancelled":
            raise AuthError(403, "FORBIDDEN", "Customers can only cancel pending orders.", "కస్టమర్లు పెండింగ్ ఆర్డర్లను మాత్రమే రద్దు చేయగలరు.")
        if new_status == "Cancelled" and order["status"] in ("Delivered", "Cancelled"):
            raise AuthError(400, "CANNOT_CANCEL", "Delivered or already cancelled orders cannot be cancelled.", "డెలివరీ అయిన ఆర్డర్ రద్దు చేయబడదు.")

        tailoring_inst = payload.get("tailoring_instructions")
        tracking_note = str(payload.get("tracking_note") or "").strip()
        tracking_loc = str(payload.get("location") or "").strip()
        tracking_id = order["tracking_id"] if "tracking_id" in order.keys() and order["tracking_id"] else generate_tracking_id(order_id)
        now_iso = utc_now().isoformat()

        if new_status == "Cancelled" and order["status"] != "Cancelled":
            # Restore product inventory
            items = conn.execute("SELECT product_id, quantity FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
            for it in items:
                conn.execute(
                    "UPDATE products SET stock = stock + ?, status = 'Available' WHERE product_id = ?",
                    (it["quantity"], it["product_id"]),
                )

        if is_unclaimed_tailor_order:
            conn.execute(
                """
                UPDATE orders
                SET status = ?, tailor_id = ?, tracking_id = ?, tailoring_instructions = COALESCE(?, tailoring_instructions), updated_at = ?
                WHERE order_id = ?
                """,
                (new_status, uid, tracking_id, tailoring_inst, now_iso, order_id),
            )
        else:
            conn.execute(
                """
                UPDATE orders
                SET status = ?, tracking_id = ?, tailoring_instructions = COALESCE(?, tailoring_instructions), updated_at = ?
                WHERE order_id = ?
                """,
                (new_status, tracking_id, tailoring_inst, now_iso, order_id),
            )

        canon = canonicalize_status(new_status)
        _create_notification(
            conn,
            order["customer_id"],
            f"Order {canon}",
            f"Your order {order_id} ({tracking_id}) status is now '{canon}'.",
            "order",
        )
        record_tracking_event(
            conn,
            order_id,
            tracking_id,
            new_status,
            user["role"],
            user["name"],
            tracking_note,
            tracking_loc,
        )

        item_row = conn.execute(
            """
            SELECT p.name, oi.quantity
            FROM order_items oi
            JOIN products p ON oi.product_id = p.product_id
            WHERE oi.order_id = ?
            LIMIT 1
            """,
            (order_id,),
        ).fetchone()
        qty_sum_row = conn.execute(
            "SELECT COALESCE(SUM(quantity), 1) AS total_qty FROM order_items WHERE order_id = ?",
            (order_id,),
        ).fetchone()
        prod_label = (item_row["name"] if item_row else None) or order["customization_notes"] or "Handloom Custom Garment"
        total_qty = int(qty_sum_row["total_qty"]) if qty_sum_row and qty_sum_row["total_qty"] else 1

        sms_res = queue_order_status_sms(
            conn,
            order_id=order_id,
            tracking_id=tracking_id,
            customer_id=order["customer_id"],
            status=new_status,
            product_name=prod_label,
            quantity=total_qty,
            total_amount=float(order["total_amount"]),
            order_date=order["order_date"],
            note=tracking_note,
            simulate_transient_failures=int(payload.get("_simulate_sms_failures") or 0),
        )
        _write_audit(conn, uid, "UPDATE_ORDER_STATUS", "orders", order_id, {"status": new_status, "tracking_id": tracking_id})
        updated = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
        return {
            "order": dict(updated),
            "tracking_id": tracking_id,
            "sms_notification": sms_res,
            "message_en": f"Order status updated to {new_status}.",
            "message_te": f"ఆర్డర్ స్థితి '{new_status}' గా నవీకరించబడింది.",
        }


def submit_review(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    user = require_user(token, expected_role="customer")
    product_id = str(payload.get("product_id") or "").strip()
    comment = str(payload.get("comment") or "").strip()
    try:
        rating = int(payload.get("rating") or 5)
    except (TypeError, ValueError):
        rating = 5
    if not (1 <= rating <= 5):
        raise AuthError(400, "INVALID_RATING", "Rating must be between 1 and 5.", "రేటింగ్ 1 నుండి 5 మధ్య ఉండాలి.")

    with db_session() as conn:
        prod = conn.execute("SELECT product_id FROM products WHERE product_id = ?", (product_id,)).fetchone()
        if not prod:
            raise AuthError(404, "PRODUCT_NOT_FOUND", "Product not found.", "ఉత్పత్తి కనుగొనబడలేదు.")
        review_id = f"rev_{uuid.uuid4().hex[:12]}"
        conn.execute(
            """
            INSERT INTO reviews (review_id, product_id, customer_id, rating, comment, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (review_id, product_id, user["user_id"], rating, comment, utc_now().isoformat()),
        )
        return {"review_id": review_id, "message_en": "Thank you for your review!", "message_te": "మీ అభిప్రాయానికి ధన్యవాదాలు!"}


def create_enquiry(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    user = require_user(token)
    artisan_id = str(payload.get("artisan_id") or "").strip()
    subject = str(payload.get("subject") or "Handloom Custom Enquiry").strip()
    message = str(payload.get("message") or "").strip()
    product_id = payload.get("product_id")

    if len(message) < 3:
        raise AuthError(400, "EMPTY_MESSAGE", "Please enter an enquiry message.", "దయచేసి మీ సందేశాన్ని నమోదు చేయండి.")

    with db_session() as conn:
        art = conn.execute("SELECT user_id, name FROM users WHERE user_id = ?", (artisan_id,)).fetchone()
        if not art:
            raise AuthError(404, "ARTISAN_NOT_FOUND", "Artisan not found.", "కళాకారుడు కనుగొనబడలేదు.")
        enq_id = f"enq_{uuid.uuid4().hex[:12]}"
        conn.execute(
            """
            INSERT INTO enquiries (enquiry_id, customer_id, artisan_id, product_id, subject, message, reply, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, '', 'Open', ?)
            """,
            (enq_id, user["user_id"], artisan_id, product_id, subject, message, utc_now().isoformat()),
        )
        _create_notification(
            conn,
            artisan_id,
            "New Customer Enquiry",
            f"{user['name']} asked: {message[:80]}",
            "enquiry",
        )
        return {"enquiry_id": enq_id, "message_en": "Enquiry sent to artisan.", "message_te": "మీ విచారణ కళాకారుడికి పంపబడింది."}


def list_enquiries(token: str) -> Dict[str, Any]:
    user = require_user(token)
    uid = user["user_id"]
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT e.*, cu.name AS customer_name, au.name AS artisan_name
            FROM enquiries e
            JOIN users cu ON e.customer_id = cu.user_id
            JOIN users au ON e.artisan_id = au.user_id
            WHERE e.customer_id = ? OR e.artisan_id = ?
            ORDER BY e.created_at DESC
            """,
            (uid, uid),
        ).fetchall()
        return {"enquiries": [dict(r) for r in rows]}


def reply_enquiry(token: str, enquiry_id: str, reply_text: str) -> Dict[str, Any]:
    user = require_user(token)
    if not reply_text.strip():
        raise AuthError(400, "EMPTY_REPLY", "Reply cannot be empty.", "సమాధానం ఖాళీగా ఉండకూడదు.")
    with db_session() as conn:
        row = conn.execute("SELECT * FROM enquiries WHERE enquiry_id = ?", (enquiry_id,)).fetchone()
        if not row:
            raise AuthError(404, "ENQUIRY_NOT_FOUND", "Enquiry not found.", "విచారణ కనుగొనబడలేదు.")
        if row["artisan_id"] != user["user_id"]:
            raise AuthError(403, "FORBIDDEN", "Only the target artisan can reply.", "లక్ష్య కళాకారుడు మాత్రమే సమాధానం ఇవ్వగలరు.")
        conn.execute(
            "UPDATE enquiries SET reply = ?, status = 'Replied' WHERE enquiry_id = ?",
            (reply_text.strip(), enquiry_id),
        )
        _create_notification(
            conn,
            row["customer_id"],
            "Artisan Replied",
            f"{user['name']} replied to '{row['subject']}': {reply_text.strip()[:80]}",
            "enquiry",
        )
        return {"message_en": "Reply sent.", "message_te": "సమాధానం పంపబడింది."}


def list_notifications_and_analytics(token: str) -> Dict[str, Any]:
    """Module 14: Notifications, system analytics & recent audit/agent runs."""
    user = require_user(token)
    uid = user["user_id"]
    with db_session() as conn:
        notifs = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 25",
                (uid,),
            ).fetchall()
        ]
        unread_count = sum(1 for n in notifs if not n["is_read"])

        analytics = {
            "total_products": conn.execute("SELECT COUNT(*) FROM products").fetchone()[0],
            "total_weavers": conn.execute("SELECT COUNT(*) FROM weavers").fetchone()[0],
            "total_tailors": conn.execute("SELECT COUNT(*) FROM tailors").fetchone()[0],
            "total_orders": conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0],
            "total_ai_designs": conn.execute("SELECT COUNT(*) FROM ai_generated_designs").fetchone()[0],
            "total_agent_runs": conn.execute("SELECT COUNT(*) FROM agent_runs").fetchone()[0],
        }

        audits = [
            dict(r)
            for r in conn.execute(
                "SELECT action, entity, entity_id, created_at FROM audit_logs WHERE user_id = ? ORDER BY created_at DESC LIMIT 12",
                (uid,),
            ).fetchall()
        ]

        return {
            "notifications": notifs,
            "unread_count": unread_count,
            "analytics": analytics,
            "recent_audit_logs": audits,
        }


def mark_notifications_read(token: str) -> Dict[str, Any]:
    user = require_user(token)
    with db_session() as conn:
        conn.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user["user_id"],))
        return {"ok": True}


# ==================== REAL CUSTOMER SHOPPING CART, WISHLIST & CHECKOUT ====================

def get_cart(token: str) -> Dict[str, Any]:
    user = require_user(token, expected_role="customer")
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT c.*, p.name, p.name_te, p.category, p.material, p.price, p.stock, p.image_url,
                   p.colour_palette, p.weaver_id, u.name AS weaver_name
            FROM cart_items c
            JOIN products p ON c.product_id = p.product_id
            JOIN users u ON p.weaver_id = u.user_id
            WHERE c.customer_id = ?
            ORDER BY c.created_at DESC
            """,
            (user["user_id"],),
        ).fetchall()
        items = []
        subtotal = 0.0
        total_qty = 0
        for r in rows:
            d = dict(r)
            line_total = round(float(d["price"]) * int(d["quantity"]), 2)
            d["line_total"] = line_total
            subtotal += line_total
            total_qty += int(d["quantity"])
            items.append(d)
        return {
            "items": items,
            "subtotal": round(subtotal, 2),
            "item_count": total_qty,
        }


def add_to_cart(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    user = require_user(token, expected_role="customer")
    product_id = str(payload.get("product_id") or "").strip()
    qty = int(payload.get("quantity") or 1)
    if qty <= 0:
        raise AuthError(400, "INVALID_QUANTITY", "Quantity must be at least 1.", "పరిమాణం కనీసం 1 ఉండాలి.")

    with db_session() as conn:
        prod = conn.execute("SELECT * FROM products WHERE product_id = ?", (product_id,)).fetchone()
        if not prod:
            raise AuthError(404, "PRODUCT_NOT_FOUND", "Product not found.", "ఉత్పత్తి కనుగొనబడలేదు.")
        if prod["stock"] < 1:
            raise AuthError(400, "OUT_OF_STOCK", "This item is currently out of stock.", "ఈ వస్త్రం ప్రస్తుతం స్టాక్‌లో లేదు.")

        existing = conn.execute(
            "SELECT * FROM cart_items WHERE customer_id = ? AND product_id = ?",
            (user["user_id"], product_id),
        ).fetchone()
        if existing:
            new_qty = min(int(prod["stock"]), int(existing["quantity"]) + qty)
            conn.execute(
                "UPDATE cart_items SET quantity = ? WHERE cart_item_id = ?",
                (new_qty, existing["cart_item_id"]),
            )
        else:
            new_qty = min(int(prod["stock"]), qty)
            conn.execute(
                """
                INSERT INTO cart_items (
                    cart_item_id, customer_id, product_id, quantity, customization_notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    f"crt_{uuid.uuid4().hex[:12]}",
                    user["user_id"],
                    product_id,
                    new_qty,
                    str(payload.get("customization_notes") or ""),
                    utc_now().isoformat(),
                ),
            )
    cart = get_cart(token)
    cart["message_en"] = "Added to your shopping bag."
    cart["message_te"] = "మీ షాపింగ్ కార్ట్‌లో చేర్చబడింది."
    return cart


def update_cart_item(token: str, cart_item_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    user = require_user(token, expected_role="customer")
    qty = int(payload.get("quantity") or 1)
    with db_session() as conn:
        item = conn.execute(
            "SELECT * FROM cart_items WHERE cart_item_id = ? AND customer_id = ?",
            (cart_item_id, user["user_id"]),
        ).fetchone()
        if not item:
            raise AuthError(404, "CART_ITEM_NOT_FOUND", "Cart item not found.", "కార్ట్ ఐటెమ్ కనుగొనబడలేదు.")
        if qty <= 0:
            conn.execute("DELETE FROM cart_items WHERE cart_item_id = ?", (cart_item_id,))
        else:
            prod = conn.execute("SELECT stock FROM products WHERE product_id = ?", (item["product_id"],)).fetchone()
            max_stock = int(prod["stock"]) if prod else qty
            if qty > max_stock:
                raise AuthError(
                    400,
                    "INSUFFICIENT_STOCK",
                    f"Only {max_stock} units available in stock.",
                    f"ప్రస్తుతం {max_stock} యూనిట్లు మాత్రమే అందుబాటులో ఉన్నాయి.",
                )
            conn.execute("UPDATE cart_items SET quantity = ? WHERE cart_item_id = ?", (qty, cart_item_id))
    return get_cart(token)


def remove_cart_item(token: str, cart_item_id: str) -> Dict[str, Any]:
    user = require_user(token, expected_role="customer")
    with db_session() as conn:
        conn.execute(
            "DELETE FROM cart_items WHERE cart_item_id = ? AND customer_id = ?",
            (cart_item_id, user["user_id"]),
        )
    return get_cart(token)


def get_wishlist(token: str) -> Dict[str, Any]:
    user = require_user(token, expected_role="customer")
    with db_session() as conn:
        rows = conn.execute(
            """
            SELECT w.wishlist_id, w.created_at AS saved_at, p.*, u.name AS weaver_name,
                   wv.location AS weaver_location,
                   COALESCE((SELECT ROUND(AVG(r.rating), 1) FROM reviews r WHERE r.product_id = p.product_id), 0) AS avg_rating,
                   COALESCE((SELECT COUNT(*) FROM reviews r WHERE r.product_id = p.product_id), 0) AS review_count
            FROM wishlist_items w
            JOIN products p ON w.product_id = p.product_id
            JOIN weavers wv ON p.weaver_id = wv.weaver_id
            JOIN users u ON wv.weaver_id = u.user_id
            WHERE w.customer_id = ?
            ORDER BY w.created_at DESC
            """,
            (user["user_id"],),
        ).fetchall()
        items = [dict(r) for r in rows]
        return {"items": items, "product_ids": [i["product_id"] for i in items]}


def toggle_wishlist(token: str, product_id: str) -> Dict[str, Any]:
    user = require_user(token, expected_role="customer")
    with db_session() as conn:
        prod = conn.execute("SELECT product_id FROM products WHERE product_id = ?", (product_id,)).fetchone()
        if not prod:
            raise AuthError(404, "PRODUCT_NOT_FOUND", "Product not found.", "ఉత్పత్తి కనుగొనబడలేదు.")
        existing = conn.execute(
            "SELECT wishlist_id FROM wishlist_items WHERE customer_id = ? AND product_id = ?",
            (user["user_id"], product_id),
        ).fetchone()
        if existing:
            conn.execute("DELETE FROM wishlist_items WHERE wishlist_id = ?", (existing["wishlist_id"],))
            saved = False
        else:
            conn.execute(
                "INSERT INTO wishlist_items (wishlist_id, customer_id, product_id, created_at) VALUES (?, ?, ?, ?)",
                (f"wsh_{uuid.uuid4().hex[:12]}", user["user_id"], product_id, utc_now().isoformat()),
            )
            saved = True
    wl = get_wishlist(token)
    wl["saved"] = saved
    wl["message_en"] = "Added to Wishlist." if saved else "Removed from Wishlist."
    wl["message_te"] = "విష్‌లిస్ట్‌లో సేవ్ చేయబడింది." if saved else "విష్‌లిస్ట్ నుండి తొలగించబడింది."
    return wl


def _validate_and_format_payment(
    payment_method: str, payment_details: Optional[Dict[str, Any]]
) -> str:
    """Validate structured COD / UPI / Card payment details safely (never storing full PAN or CVV)."""
    method = (payment_method or "COD").strip()
    if not isinstance(payment_details, dict) or not payment_details:
        return method

    low = method.lower()
    if "upi" in low:
        upi_id = str(payment_details.get("upi_id") or "").strip()
        upi_app = str(payment_details.get("upi_app") or "PhonePe").strip()
        if not re.match(r"^[A-Za-z0-9._-]{2,}@[A-Za-z]{2,}$", upi_id):
            raise AuthError(
                400,
                "INVALID_UPI_ID",
                "Please enter a valid UPI ID (e.g., name@ybl or mobile@okicici).",
                "దయచేసి సరైన యూపీఐ ఐడి (ఉదా: name@ybl) నమోదు చేయండి.",
            )
        txn_ref = f"UPI-{uuid.uuid4().hex[:6].upper()}"
        return f"UPI • {upi_app} ({upi_id}) • Ref #{txn_ref}"

    if "card" in low:
        card_type = str(payment_details.get("card_type") or "Debit Card").strip()
        network = str(payment_details.get("network") or "Card").strip()
        last4 = re.sub(r"\D", "", str(payment_details.get("last4") or ""))
        expiry = str(payment_details.get("expiry") or "").strip()
        holder = str(payment_details.get("card_holder") or "").strip()
        if len(holder) < 2 or len(last4) != 4 or not re.match(r"^(0[1-9]|1[0-2])/\d{2}$", expiry):
            raise AuthError(
                400,
                "INVALID_CARD_DETAILS",
                "Please enter cardholder name, valid 16-digit card number, and expiry (MM/YY).",
                "దయచేసి కార్డ్‌పై ఉన్న పేరు, 16 అంకెల కార్డ్ నంబర్ మరియు గడువు (MM/YY) సరిగ్గా నమోదు చేయండి.",
            )
        auth_ref = f"CARD-{uuid.uuid4().hex[:6].upper()}"
        return f"{card_type} • {network} ****{last4} (Exp {expiry}) • Ref #{auth_ref}"

    # COD
    phone = re.sub(r"\D", "", str(payment_details.get("phone") or ""))
    slot = str(payment_details.get("slot") or "Morning (9 AM - 1 PM)").strip()
    door_mode = str(payment_details.get("door_mode") or "Cash at Doorstep").strip()
    if phone and len(phone) != 10:
        raise AuthError(
            400,
            "INVALID_COD_PHONE",
            "Please enter a valid 10-digit receiver contact phone for COD.",
            "క్యాష్ ఆన్ డెలివరీ కోసం దయచేసి 10 అంకెల ఫోన్ నంబర్ నమోదు చేయండి.",
        )
    return f"COD • {door_mode} ({slot})" + (f" • Ph {phone}" if phone else "")


def checkout_cart(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Place an atomic multi-item order from the customer's persistent shopping cart."""
    user = require_user(token, expected_role="customer")
    shipping_address = str(payload.get("shipping_address") or "").strip()
    if len(shipping_address) < 8:
        raise AuthError(
            400,
            "INVALID_ADDRESS",
            "Please enter a complete delivery address (street, city, pincode).",
            "దయచేసి పూర్తి డెలివరీ చిరునామా (వీధి, నగరం, పిన్‌కోడ్) నమోదు చేయండి.",
        )

    tailor_id = str(payload.get("tailor_id") or "").strip() or None
    customization_notes = str(payload.get("customization_notes") or "").strip()
    raw_payment_method = str(payload.get("payment_method") or "COD").strip()
    payment_method = _validate_and_format_payment(raw_payment_method, payload.get("payment_details"))

    with db_session() as conn:
        cart_rows = conn.execute(
            """
            SELECT c.*, p.name, p.price, p.stock, p.weaver_id, p.category, p.material, p.colour_palette
            FROM cart_items c
            JOIN products p ON c.product_id = p.product_id
            WHERE c.customer_id = ?
            """,
            (user["user_id"],),
        ).fetchall()
        if not cart_rows:
            raise AuthError(400, "EMPTY_CART", "Your shopping cart is empty.", "మీ షాపింగ్ కార్ట్ ఖాళీగా ఉంది.")

        if tailor_id:
            t_row = conn.execute("SELECT tailor_id FROM tailors WHERE tailor_id = ?", (tailor_id,)).fetchone()
            if not t_row:
                raise AuthError(404, "TAILOR_NOT_FOUND", "Selected tailor not found.", "ఎంచుకున్న టైలర్ కనుగొనబడలేదు.")

        # Verify stock before committing any updates
        subtotal = 0.0
        for row in cart_rows:
            if int(row["stock"]) < int(row["quantity"]):
                raise AuthError(
                    400,
                    "INSUFFICIENT_STOCK",
                    f"Only {row['stock']} left for {row['name']}.",
                    f"{row['name']} లో ప్రస్తుతం {row['stock']} మాత్రమే అందుబాటులో ఉన్నాయి.",
                )
            subtotal += float(row["price"]) * int(row["quantity"])

        tailoring_fee = 650.0 if tailor_id else 0.0
        total_amount = round(subtotal + tailoring_fee, 2)
        order_id = f"ord_{uuid.uuid4().hex[:12]}"
        tracking_id = generate_tracking_id(order_id)
        sms_consent = 1 if payload.get("sms_consent", True) else 0
        now_iso = utc_now().isoformat()
        primary_weaver_id = cart_rows[0]["weaver_id"]
        spec_payload = _resolve_customer_order_specs(conn, user["user_id"], payload, cart_rows)
        items_summary = ", ".join(f"{r['quantity']}× {r['name']}" for r in cart_rows[:3])
        total_qty = sum(int(r["quantity"]) for r in cart_rows)

        conn.execute(
            """
            INSERT INTO orders (
                order_id, customer_id, weaver_id, tailor_id, total_amount, status,
                customization_notes, tailoring_instructions, measurements_json,
                shipping_address, payment_method, tracking_id, sms_consent, order_date, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'Order Placed', ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                order_id,
                user["user_id"],
                primary_weaver_id,
                tailor_id,
                total_amount,
                customization_notes,
                "Custom handloom tailoring requested." if tailor_id else f"Customer product order: {items_summary}",
                json.dumps(spec_payload),
                shipping_address,
                payment_method,
                tracking_id,
                sms_consent,
                now_iso,
                now_iso,
            ),
        )

        notified_weavers = set()
        for row in cart_rows:
            conn.execute(
                """
                INSERT INTO order_items (order_item_id, order_id, product_id, quantity, unit_price)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    f"itm_{uuid.uuid4().hex[:12]}",
                    order_id,
                    row["product_id"],
                    int(row["quantity"]),
                    float(row["price"]),
                ),
            )
            new_stock = int(row["stock"]) - int(row["quantity"])
            conn.execute(
                "UPDATE products SET stock = ?, status = ? WHERE product_id = ?",
                (new_stock, "Sold" if new_stock == 0 else "Available", row["product_id"]),
            )
            if row["weaver_id"] not in notified_weavers:
                _create_notification(
                    conn,
                    row["weaver_id"],
                    "New Customer Order",
                    f"{user['name']} placed order {order_id} including {row['name']} (₹{total_amount:,.0f}).",
                    "order",
                )
                notified_weavers.add(row["weaver_id"])

        _notify_tailors_for_order(
            conn,
            tailor_id,
            user["name"],
            order_id,
            items_summary,
            total_amount,
        )

        _create_notification(
            conn,
            user["user_id"],
            "Order Placed",
            f"Order {order_id} ({tracking_id} • ₹{total_amount:,.0f} via {payment_method}) has been placed!",
            "order",
        )
        record_tracking_event(
            conn,
            order_id,
            tracking_id,
            "Order Placed",
            "customer",
            user["name"],
            f"Order placed ({items_summary}) via {payment_method}.",
        )
        items_names = ", ".join(r["name"] for r in cart_rows[:3])
        sms_res = queue_order_status_sms(
            conn,
            order_id=order_id,
            tracking_id=tracking_id,
            customer_id=user["user_id"],
            status="Order Placed",
            product_name=items_names,
            quantity=total_qty,
            total_amount=total_amount,
            order_date=now_iso,
        )
        conn.execute("DELETE FROM cart_items WHERE customer_id = ?", (user["user_id"],))
        _write_audit(conn, user["user_id"], "CHECKOUT_CART", "orders", order_id, {"total_amount": total_amount, "items": len(cart_rows), "tracking_id": tracking_id})

        order_row = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
        return {
            "order": dict(order_row),
            "tracking_id": tracking_id,
            "sms_notification": sms_res,
            "message_en": f"Order {order_id} placed! Tracking ID: {tracking_id} • SMS dispatched to registered mobile.",
            "message_te": f"ఆర్డర్ {order_id} నమోదైంది! ట్రాకింగ్ ఐడి: {tracking_id} • మీ మొబైల్‌కు SMS పంపబడింది.",
        }


TAILORING_GARMENT_RATES = {
    "Bridal / Designer Blouse": 950.0,
    "Blouse Stitching": 650.0,
    "Handloom Kurta": 850.0,
    "Saree Fall & Pico": 350.0,
    "Lehenga / Gown": 1800.0,
    "Mandarin Shirt": 750.0,
    "Custom Alterations": 400.0,
}


def book_tailoring_service(token: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Create a dedicated Customer-to-Tailor stitching & measurement booking (separate from handloom shopping)."""
    user = require_user(token, expected_role="customer")
    tailor_id = str(payload.get("tailor_id") or "").strip()
    garment_type = str(payload.get("garment_type") or "Blouse Stitching").strip()
    fabric_source = str(payload.get("fabric_source") or "").strip()
    customization_notes = str(payload.get("customization_notes") or "").strip()
    shipping_address = str(payload.get("shipping_address") or "").strip()
    avatar_id = str(payload.get("avatar_id") or "").strip()
    colour_hex = str(payload.get("colour_hex") or "#9f1239").strip()
    border_hex = str(payload.get("border_hex") or "#d97706").strip()
    raw_measurements = payload.get("measurements") or {}
    spec_payload = {
        **raw_measurements,
        "garment_type": garment_type,
        "fabric_source": fabric_source,
        "colour_hex": colour_hex,
        "border_hex": border_hex,
        "avatar_id": avatar_id,
    }

    if not tailor_id:
        raise AuthError(400, "TAILOR_REQUIRED", "Please select a tailor.", "దయచేసి ఒక టైలర్‌ను ఎంచుకోండి.")
    if len(shipping_address) < 6:
        raise AuthError(
            400,
            "INVALID_ADDRESS",
            "Please enter your pickup/delivery address.",
            "దయచేసి మీ చిరునామాను నమోదు చేయండి.",
        )

    with db_session() as conn:
        t_row = conn.execute(
            """
            SELECT t.tailor_id, u.name AS tailor_name
            FROM tailors t
            JOIN users u ON t.tailor_id = u.user_id
            WHERE t.tailor_id = ?
            """,
            (tailor_id,),
        ).fetchone()
        if not t_row:
            raise AuthError(404, "TAILOR_NOT_FOUND", "Selected tailor not found.", "ఎంచుకున్న టైలర్ కనుగొనబడలేదు.")

        # Update customer measurements record
        if raw_measurements:
            conn.execute(
                "UPDATE customers SET measurements = ? WHERE customer_id = ?",
                (json.dumps(raw_measurements), user["user_id"]),
            )

        fee = TAILORING_GARMENT_RATES.get(garment_type, 750.0)
        order_id = f"tlr_{uuid.uuid4().hex[:12]}"
        tracking_id = generate_tracking_id(order_id)
        sms_consent = 1 if payload.get("sms_consent", True) else 0
        now_iso = utc_now().isoformat()
        instructions = f"Garment: {garment_type}"
        if fabric_source:
            instructions += f" | Fabric: {fabric_source}"
        if avatar_id:
            instructions += f" | Virtual Fit ID: {avatar_id}"

        conn.execute(
            """
            INSERT INTO orders (
                order_id, customer_id, weaver_id, tailor_id, total_amount, status,
                customization_notes, tailoring_instructions, measurements_json,
                shipping_address, payment_method, tracking_id, sms_consent, order_date, updated_at
            ) VALUES (?, ?, NULL, ?, ?, 'Order Placed', ?, ?, ?, ?, 'Tailoring Booking', ?, ?, ?, ?)
            """,
            (
                order_id,
                user["user_id"],
                tailor_id,
                fee,
                customization_notes or garment_type,
                instructions,
                json.dumps(spec_payload),
                shipping_address,
                tracking_id,
                sms_consent,
                now_iso,
                now_iso,
            ),
        )
        _create_notification(
            conn,
            tailor_id,
            "New Tailoring Booking",
            f"{user['name']} booked '{garment_type}' with measurements (₹{fee:,.0f}) — Order {order_id}.",
            "tailoring",
        )
        _create_notification(
            conn,
            user["user_id"],
            "Tailor Booked",
            f"Your {garment_type} request ({order_id} • {tracking_id}) has been sent to {t_row['tailor_name']}.",
            "tailoring",
        )
        record_tracking_event(
            conn,
            order_id,
            tracking_id,
            "Order Placed",
            "customer",
            user["name"],
            f"Custom tailoring request sent to {t_row['tailor_name']} ({garment_type}).",
        )
        sms_res = queue_order_status_sms(
            conn,
            order_id=order_id,
            tracking_id=tracking_id,
            customer_id=user["user_id"],
            status="Order Placed",
            product_name=garment_type,
            quantity=1,
            total_amount=fee,
            order_date=now_iso,
        )
        _write_audit(conn, user["user_id"], "BOOK_TAILORING", "orders", order_id, {"tailor_id": tailor_id, "garment_type": garment_type, "tracking_id": tracking_id})

        order_row = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
        return {
            "order": dict(order_row),
            "tracking_id": tracking_id,
            "sms_notification": sms_res,
            "tailor_name": t_row["tailor_name"],
            "fee": fee,
            "message_en": f"Tailoring request sent to {t_row['tailor_name']} (Tracking ID: {tracking_id}, Fee ₹{fee:,.0f}).",
            "message_te": f"మీ {garment_type} టైలరింగ్ బుకింగ్ {t_row['tailor_name']} కు పంపబడింది (ట్రాకింగ్: {tracking_id}, ఫీజు ₹{fee:,.0f}).",
        }


VALID_RETURN_DECISIONS = {
    "Approved",
    "Pickup Scheduled",
    "Refunded",
    "Exchanged",
    "Rejected",
}


def request_return_or_exchange(token: str, order_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Allow an unsatisfied customer to request a post-delivery Return or Exchange within 7 days."""
    user = require_user(token, expected_role="customer")
    req_type_raw = str(payload.get("request_type") or "Return").strip().title()
    if req_type_raw not in ("Return", "Exchange"):
        raise AuthError(
            400,
            "INVALID_REQUEST_TYPE",
            "Request type must be either Return or Exchange.",
            "అభ్యర్థన రకం రిటర్న్ లేదా ఎక్స్చేంజ్ అయి ఉండాలి.",
        )

    reason = str(payload.get("reason") or "").strip()
    if len(reason) < 3:
        raise AuthError(
            400,
            "REASON_REQUIRED",
            "Please select or enter a reason for return or exchange.",
            "దయచేసి రిటర్న్ లేదా మార్పిడికి కారణాన్ని నమోదు చేయండి.",
        )

    details = str(payload.get("details") or "").strip()
    exchange_product_id = str(payload.get("exchange_product_id") or "").strip()
    exchange_preference = str(payload.get("exchange_preference") or "").strip()
    refund_method = str(payload.get("refund_method") or "Original Payment Mode / UPI").strip()

    with db_session() as conn:
        order = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
        if not order:
            raise AuthError(404, "ORDER_NOT_FOUND", "Order not found.", "ఆర్డర్ కనుగొనబడలేదు.")
        if order["customer_id"] != user["user_id"]:
            raise AuthError(403, "FORBIDDEN", "Not authorized for this order.", "ఈ ఆర్డర్‌కు మీకు అనుమతి లేదు.")

        existing = conn.execute(
            "SELECT request_id FROM return_exchange_requests WHERE order_id = ? AND status != 'Rejected'",
            (order_id,),
        ).fetchone()
        if existing:
            raise AuthError(
                409,
                "RETURN_ALREADY_EXISTS",
                "A return or exchange request is already active for this order.",
                "ఈ ఆర్డర్ కోసం ఇప్పటికే రిటర్న్/ఎక్స్చేంజ్ అభ్యర్థన ఉంది.",
            )

        if order["status"] != "Delivered":
            raise AuthError(
                400,
                "ORDER_NOT_DELIVERED",
                "Return or exchange can only be requested after the order is Delivered.",
                "ఆర్డర్ డెలివరీ అయిన తర్వాత మాత్రమే రిటర్న్ లేదా మార్పిడి అభ్యర్థించవచ్చు.",
            )

        try:
            delivered_at = datetime.fromisoformat(order["updated_at"])
            if (utc_now() - delivered_at).days > 7:
                raise AuthError(
                    400,
                    "RETURN_WINDOW_EXPIRED",
                    "The 7-day post-delivery return/exchange window has expired.",
                    "డెలివరీ తర్వాత 7 రోజుల రిటర్న్/ఎక్స్చేంజ్ గడువు ముగిసింది.",
                )
        except ValueError:
            pass

        exch_prod_name = ""
        if req_type_raw == "Exchange" and exchange_product_id:
            ex_row = conn.execute(
                "SELECT product_id, name, stock FROM products WHERE product_id = ?",
                (exchange_product_id,),
            ).fetchone()
            if not ex_row:
                raise AuthError(404, "EXCHANGE_PRODUCT_NOT_FOUND", "Selected replacement product not found.", "ఎంచుకున్న మార్పిడి వస్త్రం కనుగొనబడలేదు.")
            if int(ex_row["stock"]) < 1:
                raise AuthError(400, "EXCHANGE_OUT_OF_STOCK", "Selected replacement item is out of stock.", "ఎంచుకున్న మార్పిడి వస్త్రం స్టాక్‌లో లేదు.")
            exch_prod_name = ex_row["name"]

        req_id = f"ret_{uuid.uuid4().hex[:12]}"
        now_iso = utc_now().isoformat()
        refund_amt = float(order["total_amount"]) if req_type_raw == "Return" else 0.0
        new_order_status = "Return Requested" if req_type_raw == "Return" else "Exchange Requested"
        tracking_id = order["tracking_id"] if "tracking_id" in order.keys() and order["tracking_id"] else generate_tracking_id(order_id)

        conn.execute(
            """
            INSERT INTO return_exchange_requests (
                request_id, order_id, customer_id, request_type, reason, details,
                exchange_product_id, exchange_preference, refund_method, refund_amount,
                status, resolution_note, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Requested', '', ?, ?)
            """,
            (
                req_id,
                order_id,
                user["user_id"],
                req_type_raw,
                reason,
                details,
                exchange_product_id,
                exchange_preference or exch_prod_name,
                refund_method if req_type_raw == "Return" else "",
                refund_amt,
                now_iso,
                now_iso,
            ),
        )
        conn.execute(
            "UPDATE orders SET status = ?, updated_at = ? WHERE order_id = ?",
            (new_order_status, now_iso, order_id),
        )

        note_text = f"{req_type_raw}: {reason}" + (f" ({exchange_preference or exch_prod_name})" if req_type_raw == "Exchange" and (exchange_preference or exch_prod_name) else "")
        record_tracking_event(
            conn,
            order_id,
            tracking_id,
            new_order_status,
            "customer",
            user["name"],
            note_text,
        )

        if order["weaver_id"]:
            _create_notification(
                conn,
                order["weaver_id"],
                f"Customer {req_type_raw} Request",
                f"{user['name']} requested {req_type_raw} for Order {order_id}: {reason}.",
                "order",
            )
        if order["tailor_id"]:
            _create_notification(
                conn,
                order["tailor_id"],
                f"Customer {req_type_raw} Request",
                f"{user['name']} requested {req_type_raw} for Order {order_id}: {reason}.",
                "tailoring",
            )
        _create_notification(
            conn,
            user["user_id"],
            f"{req_type_raw} Request Submitted",
            f"Your {req_type_raw.lower()} request ({req_id}) for Order {order_id} has been received.",
            "order",
        )

        item_row = conn.execute(
            "SELECT p.name, oi.quantity FROM order_items oi JOIN products p ON oi.product_id = p.product_id WHERE oi.order_id = ? LIMIT 1",
            (order_id,),
        ).fetchone()
        qty_row = conn.execute("SELECT COALESCE(SUM(quantity), 1) AS total_qty FROM order_items WHERE order_id = ?", (order_id,)).fetchone()
        prod_name = (item_row["name"] if item_row else None) or order["customization_notes"] or "Handloom Item"
        qty = int(qty_row["total_qty"]) if qty_row and qty_row["total_qty"] else 1

        sms_res = queue_order_status_sms(
            conn,
            order_id=order_id,
            tracking_id=tracking_id,
            customer_id=user["user_id"],
            status=new_order_status,
            product_name=prod_name,
            quantity=qty,
            total_amount=float(order["total_amount"]),
            order_date=order["order_date"],
            note=reason,
        )
        _write_audit(conn, user["user_id"], f"REQUEST_{req_type_raw.upper()}", "return_exchange_requests", req_id, {"order_id": order_id, "reason": reason})

        req_row = conn.execute("SELECT * FROM return_exchange_requests WHERE request_id = ?", (req_id,)).fetchone()
        ord_row = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order_id,)).fetchone()
        return {
            "request": dict(req_row),
            "order": dict(ord_row),
            "sms_notification": sms_res,
            "message_en": f"{req_type_raw} request submitted for Order {order_id}. Pickup & review updates will arrive by SMS.",
            "message_te": f"ఆర్డర్ {order_id} కోసం { 'రిటర్న్' if req_type_raw == 'Return' else 'మార్పిడి (Exchange)' } అభ్యర్థన నమోదైంది. పికప్ వివరాలు SMS ద్వారా పంపబడతాయి.",
        }


def update_return_exchange_status(token: str, request_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Allow Weaver or Tailor to approve, schedule pickup, complete Refund/Exchange, or decline a request."""
    user = require_user(token)
    if user["role"] not in ("weaver", "tailor"):
        raise AuthError(403, "FORBIDDEN", "Only the Weaver or Tailor can process return/exchange requests.", "చేనేత కళాకారుడు లేదా టైలర్ మాత్రమే దీనిని ప్రాసెస్ చేయగలరు.")

    new_req_status = str(payload.get("status") or "").strip()
    if new_req_status not in VALID_RETURN_DECISIONS:
        raise AuthError(400, "INVALID_STATUS", f"Choose one of: {', '.join(sorted(VALID_RETURN_DECISIONS))}.", "చెల్లని స్థితి.")

    resolution_note = str(payload.get("resolution_note") or "").strip()

    with db_session() as conn:
        req_row = conn.execute("SELECT * FROM return_exchange_requests WHERE request_id = ?", (request_id,)).fetchone()
        if not req_row:
            raise AuthError(404, "RETURN_NOT_FOUND", "Return/exchange request not found.", "రిటర్న్/ఎక్స్చేంజ్ అభ్యర్థన కనుగొనబడలేదు.")

        order = conn.execute("SELECT * FROM orders WHERE order_id = ?", (req_row["order_id"],)).fetchone()
        if not order:
            raise AuthError(404, "ORDER_NOT_FOUND", "Order not found.", "ఆర్డర్ కనుగొనబడలేదు.")

        uid = user["user_id"]
        if uid not in (order["weaver_id"], order["tailor_id"]) and not (user["role"] == "tailor" and order["tailor_id"] is None):
            raise AuthError(403, "FORBIDDEN", "Not authorized to manage this return/exchange request.", "ఈ అభ్యర్థనను మార్చడానికి మీకు అనుమతి లేదు.")

        req_type = req_row["request_type"]
        if new_req_status == "Approved":
            target_order_status = "Return Approved" if req_type == "Return" else "Exchange Approved"
        elif new_req_status == "Pickup Scheduled":
            target_order_status = "Pickup Scheduled"
        elif new_req_status == "Refunded":
            if req_type != "Return":
                raise AuthError(400, "INVALID_TRANSITION", "Refunded applies only to Return requests.", "రిఫండ్ రిటర్న్ అభ్యర్థనకు మాత్రమే వర్తిస్తుంది.")
            target_order_status = "Returned & Refunded"
        elif new_req_status == "Exchanged":
            if req_type != "Exchange":
                raise AuthError(400, "INVALID_TRANSITION", "Exchanged applies only to Exchange requests.", "ఎక్స్చేంజ్ మార్పిడి అభ్యర్థనకు మాత్రమే వర్తిస్తుంది.")
            target_order_status = "Exchanged"
        else:
            target_order_status = "Return Rejected"

        now_iso = utc_now().isoformat()

        # Restore original stock when Return/Exchange completes; reserve replacement item if chosen
        if new_req_status in ("Refunded", "Exchanged") and req_row["status"] not in ("Refunded", "Exchanged"):
            items = conn.execute("SELECT product_id, quantity FROM order_items WHERE order_id = ?", (order["order_id"],)).fetchall()
            for it in items:
                conn.execute(
                    "UPDATE products SET stock = stock + ?, status = 'Available' WHERE product_id = ?",
                    (it["quantity"], it["product_id"]),
                )
            if new_req_status == "Exchanged" and req_row["exchange_product_id"]:
                ex_p = conn.execute("SELECT stock FROM products WHERE product_id = ?", (req_row["exchange_product_id"],)).fetchone()
                if ex_p and int(ex_p["stock"]) > 0:
                    new_st = int(ex_p["stock"]) - 1
                    conn.execute(
                        "UPDATE products SET stock = ?, status = ? WHERE product_id = ?",
                        (new_st, "Sold" if new_st == 0 else "Available", req_row["exchange_product_id"]),
                    )

        conn.execute(
            "UPDATE return_exchange_requests SET status = ?, resolution_note = COALESCE(NULLIF(?, ''), resolution_note), updated_at = ? WHERE request_id = ?",
            (new_req_status, resolution_note, now_iso, request_id),
        )
        conn.execute(
            "UPDATE orders SET status = ?, updated_at = ? WHERE order_id = ?",
            (target_order_status, now_iso, order["order_id"]),
        )

        tracking_id = order["tracking_id"] if "tracking_id" in order.keys() and order["tracking_id"] else generate_tracking_id(order["order_id"])
        record_tracking_event(
            conn,
            order["order_id"],
            tracking_id,
            target_order_status,
            user["role"],
            user["name"],
            resolution_note or f"{req_type} status updated to {new_req_status}.",
        )
        _create_notification(
            conn,
            order["customer_id"],
            target_order_status,
            f"Your {req_type.lower()} request ({request_id}) for Order {order['order_id']} is now '{new_req_status}'.",
            "order",
        )

        item_row = conn.execute(
            "SELECT p.name, oi.quantity FROM order_items oi JOIN products p ON oi.product_id = p.product_id WHERE oi.order_id = ? LIMIT 1",
            (order["order_id"],),
        ).fetchone()
        qty_row = conn.execute("SELECT COALESCE(SUM(quantity), 1) AS total_qty FROM order_items WHERE order_id = ?", (order["order_id"],)).fetchone()
        prod_name = (item_row["name"] if item_row else None) or order["customization_notes"] or "Handloom Item"
        qty = int(qty_row["total_qty"]) if qty_row and qty_row["total_qty"] else 1

        sms_res = queue_order_status_sms(
            conn,
            order_id=order["order_id"],
            tracking_id=tracking_id,
            customer_id=order["customer_id"],
            status=target_order_status,
            product_name=prod_name,
            quantity=qty,
            total_amount=float(order["total_amount"]),
            order_date=order["order_date"],
            note=resolution_note,
        )
        _write_audit(conn, uid, "UPDATE_RETURN_EXCHANGE", "return_exchange_requests", request_id, {"status": new_req_status})

        updated_req = conn.execute("SELECT * FROM return_exchange_requests WHERE request_id = ?", (request_id,)).fetchone()
        updated_ord = conn.execute("SELECT * FROM orders WHERE order_id = ?", (order["order_id"],)).fetchone()
        return {
            "request": dict(updated_req),
            "order": dict(updated_ord),
            "sms_notification": sms_res,
            "message_en": f"{req_type} updated to '{new_req_status}'. Customer notified by SMS.",
            "message_te": f"{'రిటర్న్' if req_type == 'Return' else 'మార్పిడి'} స్థితి '{new_req_status}' గా అప్‌డేట్ చేయబడింది. కస్టమర్‌కు SMS పంపబడింది.",
        }
