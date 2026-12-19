"""Automated tests for Customer Shopping Website: Storefront, Product Detail, Cart, Wishlist & Checkout."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
for p in (str(ROOT_DIR), str(BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import auth  # noqa: E402
import db  # noqa: E402
import generative_design  # noqa: E402
import direct_chat  # noqa: E402
import market_seed  # noqa: E402
import marketplace  # noqa: E402
import sms_tracking  # noqa: E402
import support_chat  # noqa: E402
import tailoring  # noqa: E402
import virtual_fitting  # noqa: E402


class CustomerShoppingTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        tmp = Path(self.temp_dir.name)
        db.DB_PATH = tmp / "test_shop.db"
        generative_design.DESIGN_STORAGE_DIR = tmp / "designs"
        virtual_fitting.AVATAR_STORAGE_DIR = tmp / "avatars"
        db.init_db()
        market_seed.seed_market_data()
        market_seed.seed_marketplace_catalog()

        self.customer = auth.register_user(
            {
                "role": "customer",
                "name": "Priya Shopper",
                "phone": "9888777666",
                "password": "password123",
                "language": "te",
            }
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_storefront_catalog_sorting_and_detail(self):
        all_prods = marketplace.list_marketplace_products()["products"]
        self.assertGreaterEqual(len(all_prods), 36)
        for cat in ("Saree", "Fabric", "Dupatta", "Stole"):
            cat_res = marketplace.list_marketplace_products(category=cat)["products"]
            self.assertGreaterEqual(len(cat_res), 9)

        res_asc = marketplace.list_marketplace_products(category="Saree", sort_by="price_asc")
        self.assertGreaterEqual(len(res_asc["products"]), 9)
        prices = [p["price"] for p in res_asc["products"]]
        self.assertEqual(prices, sorted(prices))

        detail = marketplace.get_product_detail("prd_demo_ikat")
        self.assertEqual(detail["product"]["product_id"], "prd_demo_ikat")
        self.assertTrue((generative_design.DESIGN_STORAGE_DIR / "prd_demo_ikat.png").is_file())
        self.assertGreaterEqual(len(detail["reviews"]), 1)

    def test_wishlist_cart_and_atomic_checkout(self):
        tok = self.customer["token"]

        # 1. Toggle wishlist
        wl1 = marketplace.toggle_wishlist(tok, "prd_demo_ikat")
        self.assertTrue(wl1["saved"])
        self.assertIn("prd_demo_ikat", wl1["product_ids"])

        # 2. Add two products to cart & update qty
        marketplace.add_to_cart(tok, {"product_id": "prd_demo_ikat", "quantity": 1})
        cart2 = marketplace.add_to_cart(tok, {"product_id": "prd_demo_kurta", "quantity": 2})
        self.assertEqual(cart2["item_count"], 3)
        self.assertEqual(cart2["subtotal"], 8450.0 + 2 * 1350.0)

        # 3. Handloom checkout (purely handloom items, no tailor mixed in)
        order_res = marketplace.checkout_cart(
            tok,
            {
                "shipping_address": "H.No 12-4, Jubilee Hills, Hyderabad - 500033",
                "payment_method": "UPI (Simulated)",
            },
        )
        self.assertEqual(order_res["order"]["total_amount"], 8450.0 + 2700.0)
        self.assertEqual(order_res["order"]["payment_method"], "UPI (Simulated)")

        # 4. Separate Customer Tailoring Booking to a registered Tailor
        artisans = marketplace.list_artisans(role_filter="tailor")
        self.assertGreaterEqual(len(artisans["tailors"]), 2)
        chosen_tailor = artisans["tailors"][0]
        self.assertIn("specialty_garments", chosen_tailor)

        tl_res = marketplace.book_tailoring_service(
            tok,
            {
                "tailor_id": chosen_tailor["user_id"],
                "garment_type": "Bridal / Designer Blouse",
                "fabric_source": "Pochampally Silk Saree Blouse Piece",
                "customization_notes": "Boat neck, elbow sleeves",
                "shipping_address": "H.No 12-4, Jubilee Hills, Hyderabad - 500033",
                "colour_hex": "#9f1239",
                "border_hex": "#d97706",
                "measurements": {"height_cm": 158, "chest_cm": 88, "waist_cm": 72, "hip_cm": 94, "shoulder_cm": 38},
            },
        )
        self.assertEqual(tl_res["order"]["tailor_id"], chosen_tailor["user_id"])
        self.assertEqual(tl_res["fee"], 950.0)

        # Tailor logs in & sees BOTH the Customer Store Product Order + notification AND the Tailor Booking
        tl_login = auth.login_user({"role": "tailor", "phone": chosen_tailor["phone"], "password": "Handloom@123"})
        tl_notifs = marketplace.list_notifications_and_analytics(tl_login["token"])["notifications"]
        self.assertTrue(any(order_res["order"]["order_id"] in n["message"] for n in tl_notifs))
        self.assertTrue(any(tl_res["order"]["order_id"] in n["message"] for n in tl_notifs))

        tl_orders = marketplace.list_orders(tl_login["token"])["orders"]
        self.assertEqual(len(tl_orders), 2)
        store_ord = next(o for o in tl_orders if o["order_id"] == order_res["order"]["order_id"])
        self.assertTrue(store_ord["is_store_order"])
        self.assertEqual(len(store_ord["items"]), 2)
        # Claim & confirm the store product order as Tailor
        claimed = marketplace.update_order_status(tl_login["token"], store_ord["order_id"], {"status": "Confirmed"})
        self.assertEqual(claimed["order"]["tailor_id"], chosen_tailor["user_id"])

        ord_spec = next(o for o in tl_orders if o["order_id"] == tl_res["order"]["order_id"])
        self.assertEqual(ord_spec["garment_type"], "Bridal / Designer Blouse")
        self.assertEqual(ord_spec["measurements"]["chest_cm"], 88)
        self.assertEqual(ord_spec["colour_hex"], "#9f1239")

        # Synchronized 2D Cutting & Virtual Fitting using identical customer measurements & colours
        cut = tailoring.run_cutting_optimization(
            tl_login["token"],
            {
                "garment_type": ord_spec["garment_type"],
                "fabric_width_cm": 112,
                "fabric_length_cm": 140,
                "measurements": ord_spec["measurements"],
                "colour_hex": ord_spec["colour_hex"],
                "border_hex": ord_spec["border_hex"],
            },
        )
        self.assertEqual(cut["template_key"], "Blouse")
        self.assertEqual(cut["colour_hex"], "#9f1239")
        self.assertIn("#9f1239", cut["svg_preview"])
        # Chest 88cm -> bodice width = 88/2 + 4 = 48.0cm
        self.assertEqual(cut["pieces_used"][0]["width_cm"], 48.0)

        vfit = virtual_fitting.generate_virtual_fitting(
            tl_login["token"],
            {
                "garment_style": ord_spec["garment_type"],
                "colour_hex": ord_spec["colour_hex"],
                "border_hex": ord_spec["border_hex"],
                "measurements": ord_spec["measurements"],
            },
        )
        self.assertEqual(vfit["colour_hex"], cut["colour_hex"])
        self.assertEqual(vfit["measurements"]["chest_cm"], 88.0)

        # 5. Cart is cleared & stock decremented
        empty_cart = marketplace.get_cart(tok)
        self.assertEqual(empty_cart["item_count"], 0)

        ikat_after = marketplace.get_product_detail("prd_demo_ikat")["product"]
        self.assertEqual(ikat_after["stock"], 5)

        orders = marketplace.list_orders(tok)["orders"]
        self.assertEqual(len(orders), 2)

        # 6. Structured Payment Details validation & masked receipts (COD, UPI, Debit/Credit Card)
        marketplace.add_to_cart(tok, {"product_id": "prd_demo_dupatta", "quantity": 1})
        upi_ord = marketplace.checkout_cart(
            tok,
            {
                "shipping_address": "H.No 12-4, Jubilee Hills, Hyderabad - 500033",
                "payment_method": "UPI (Simulated)",
                "payment_details": {"upi_app": "PhonePe", "upi_id": "priya@ybl"},
            },
        )
        self.assertIn("PhonePe (priya@ybl)", upi_ord["order"]["payment_method"])
        self.assertIn("Ref #UPI-", upi_ord["order"]["payment_method"])

        marketplace.add_to_cart(tok, {"product_id": "prd_demo_tussar", "quantity": 1})
        card_ord = marketplace.checkout_cart(
            tok,
            {
                "shipping_address": "H.No 12-4, Jubilee Hills, Hyderabad - 500033",
                "payment_method": "Card (Simulated)",
                "payment_details": {
                    "card_type": "Debit Card",
                    "network": "Visa",
                    "card_holder": "PRIYA SHOPPER",
                    "last4": "6789",
                    "expiry": "08/29",
                },
            },
        )
        self.assertIn("Debit Card • Visa ****6789", card_ord["order"]["payment_method"])
        self.assertIn("Ref #CARD-", card_ord["order"]["payment_method"])

        marketplace.add_to_cart(tok, {"product_id": "prd_demo_linen", "quantity": 1})
        cod_ord = marketplace.checkout_cart(
            tok,
            {
                "shipping_address": "H.No 12-4, Jubilee Hills, Hyderabad - 500033",
                "payment_method": "COD",
                "payment_details": {
                    "phone": "9888777666",
                    "slot": "Morning (9 AM - 1 PM)",
                    "door_mode": "Cash at Doorstep",
                },
            },
        )
        self.assertIn("COD • Cash at Doorstep", cod_ord["order"]["payment_method"])
        self.assertIn("Ph 9888777666", cod_ord["order"]["payment_method"])

        # 7. Customer Support Chat (Google Gemini-ready + SQLite-grounded) in English & Telugu
        sup_en = support_chat.send_support_message(tok, {"message": "Where is my latest order?", "language": "en"})
        self.assertIn(cod_ord["order"]["order_id"], sup_en["assistant_message"]["message"])
        sup_te = support_chat.send_support_message(tok, {"message": "టైలర్ మరియు కొలతలు ఎలా ఎంచుకోవాలి?", "language": "te"})
        self.assertIn("టైలర్", sup_te["assistant_message"]["message"])
        hist = support_chat.list_support_messages(tok)
        self.assertEqual(len(hist["messages"]), 4)
        cleared = support_chat.clear_support_messages(tok)
        self.assertTrue(cleared["cleared"])
        self.assertEqual(len(support_chat.list_support_messages(tok)["messages"]), 0)

        # 8. Direct Customer <-> Tailor Mobile-Number Chat (Interact)
        c_msg = direct_chat.send_interact_message(
            tok,
            {"recipient_phone": chosen_tailor["phone"], "message": "Namaste! Please keep 1 inch margin on blouse sleeves."},
        )
        self.assertEqual(c_msg["peer"]["phone"], chosen_tailor["phone"])

        tl_contacts = direct_chat.list_interact_contacts(tl_login["token"])
        self.assertGreaterEqual(tl_contacts["total_unread"], 1)

        tl_reply = direct_chat.send_interact_message(
            tl_login["token"],
            {"recipient_phone": self.customer["user"]["phone"], "message": "Sure! Noted 1 inch margin for sleeve fitting."},
        )
        self.assertEqual(tl_reply["peer"]["phone"], self.customer["user"]["phone"])

        thread = direct_chat.get_interact_messages(tok, peer_phone=chosen_tailor["phone"])
        self.assertEqual(len(thread["messages"]), 2)
        c_contacts_after = direct_chat.list_interact_contacts(tok)
        self.assertEqual(c_contacts_after["total_unread"], 0)

        # 9. Automated Order SMS Notifications, Retry, Duplicate Prevention, OTP Verification & Real-Time Tracking
        tracked_oid = cod_ord["order"]["order_id"]
        tracking_id = cod_ord["tracking_id"]
        self.assertTrue(tracking_id.startswith("KLVTRK-"))
        self.assertIn(tracking_id, cod_ord["sms_notification"]["preview"])
        self.assertIn(tracked_oid, cod_ord["sms_notification"]["preview"])

        # Advance through remaining statuses including simulated transient SMS retry on Shipped
        for st, extra in [
            ("Order Confirmed", {}),
            ("Order Processing", {}),
            ("Production Started", {}),
            ("Tailoring Started", {}),
            ("Shipped", {"_simulate_sms_failures": 2}),
            ("Out for Delivery", {}),
            ("Delivered", {}),
        ]:
            upd = marketplace.update_order_status(tl_login["token"], tracked_oid, {"status": st, **extra})
            self.assertEqual(upd["order"]["status"], st)

        # Duplicate prevention check for same status
        dup_upd = marketplace.update_order_status(tl_login["token"], tracked_oid, {"status": "Delivered"})
        self.assertTrue(dup_upd["sms_notification"]["duplicate_prevented"])

        sms_tracking.flush_sms_queue(timeout=4.0)

        sms_hist = sms_tracking.list_sms_notification_history(tok, order_id=tracked_oid)
        self.assertEqual(len(sms_hist["history"]), 8)
        shipped_sms = [h for h in sms_hist["history"] if h["message_type"] == "Shipped"][0]
        self.assertEqual(shipped_sms["retry_count"], 2)
        self.assertEqual(shipped_sms["delivery_status"], "Delivered (Simulated)")
        self.assertIn("+91-XXXXXX7666", shipped_sms["masked_mobile"])

        # Customer mobile verification OTP + public tracking OTP lookup + privacy rejection
        otp_req = sms_tracking.send_tracking_lookup_otp({"order_ref": tracking_id, "phone": self.customer["user"]["phone"]})
        self.assertIn("dev_otp", otp_req)
        with self.assertRaises(auth.AuthError) as mismatch_err:
            sms_tracking.track_order_details("", {"order_ref": tracking_id, "phone": "9000000001", "otp": otp_req["dev_otp"]})
        self.assertEqual(mismatch_err.exception.status, 403)

        tracked_bundle = sms_tracking.track_order_details(
            "",
            {"order_ref": tracking_id, "phone": self.customer["user"]["phone"], "otp": otp_req["dev_otp"]},
        )
        self.assertTrue(tracked_bundle["phone_verified"])
        self.assertEqual(len(tracked_bundle["timeline"]), 8)
        self.assertTrue(all(step["completed"] for step in tracked_bundle["timeline"]))

        # Consent withdrawal check blocks SMS transmission on subsequent cancellation
        sms_tracking.update_sms_consent(tok, False)
        marketplace.add_to_cart(tok, {"product_id": "prd_demo_linen", "quantity": 1})
        optout_ord = marketplace.checkout_cart(tok, {"shipping_address": "12-10-44, Warangal, Telangana", "payment_method": "COD", "sms_consent": False})
        sms_tracking.flush_sms_queue(timeout=3.0)
        optout_hist = sms_tracking.list_sms_notification_history(tok, order_id=optout_ord["order"]["order_id"])
        self.assertEqual(optout_hist["history"][0]["delivery_status"], "Skipped (No Consent)")

        # Re-enable consent and cancel order -> Cancellation SMS sent
        sms_tracking.update_sms_consent(tok, True)
        with db.db_session() as conn:
            conn.execute("UPDATE orders SET sms_consent = 1 WHERE order_id = ?", (optout_ord["order"]["order_id"],))
        marketplace.update_order_status(tok, optout_ord["order"]["order_id"], {"status": "Cancelled"})
        sms_tracking.flush_sms_queue(timeout=3.0)
        cancel_hist = sms_tracking.list_sms_notification_history(tok, order_id=optout_ord["order"]["order_id"])
        self.assertEqual(cancel_hist["history"][0]["message_type"], "Cancelled")
        self.assertEqual(cancel_hist["history"][0]["delivery_status"], "Delivered (Simulated)")

        # 10. Post-Delivery Return & Exchange Lifecycle (Delivered items only + SMS updates + stock restoration)
        upi_oid = upi_ord["order"]["order_id"]
        with self.assertRaises(auth.AuthError) as not_deliv_err:
            marketplace.request_return_or_exchange(
                tok,
                upi_oid,
                {"request_type": "Return", "reason": "Shade difference"},
            )
        self.assertEqual(not_deliv_err.exception.code, "ORDER_NOT_DELIVERED")

        # Return flow on already-Delivered order (tracked_oid)
        ret_res = marketplace.request_return_or_exchange(
            tok,
            tracked_oid,
            {
                "request_type": "Return",
                "reason": "Colour / Motif Mismatch",
                "details": "Shade appears darker than expected.",
                "refund_method": "Original Payment Mode / UPI",
            },
        )
        self.assertEqual(ret_res["order"]["status"], "Return Requested")
        ret_id = ret_res["request"]["request_id"]

        # Prevent duplicate return request on the same delivered order
        with self.assertRaises(auth.AuthError) as dup_ret_err:
            marketplace.request_return_or_exchange(tok, tracked_oid, {"request_type": "Return", "reason": "Duplicate"})
        self.assertEqual(dup_ret_err.exception.status, 409)

        marketplace.update_return_exchange_status(tl_login["token"], ret_id, {"status": "Approved"})
        marketplace.update_return_exchange_status(tl_login["token"], ret_id, {"status": "Pickup Scheduled"})
        refund_done = marketplace.update_return_exchange_status(tl_login["token"], ret_id, {"status": "Refunded"})
        self.assertEqual(refund_done["order"]["status"], "Returned & Refunded")

        # Deliver UPI order then test Exchange flow
        marketplace.update_order_status(tl_login["token"], upi_oid, {"status": "Delivered"})
        ex_res = marketplace.request_return_or_exchange(
            tok,
            upi_oid,
            {
                "request_type": "Exchange",
                "reason": "Size / Fitting Issue",
                "exchange_product_id": "prd_demo_tussar",
                "exchange_preference": "Switch to Tussar Silk Terracotta",
            },
        )
        self.assertEqual(ex_res["order"]["status"], "Exchange Requested")
        ex_id = ex_res["request"]["request_id"]
        marketplace.update_return_exchange_status(tl_login["token"], ex_id, {"status": "Approved"})
        marketplace.update_return_exchange_status(tl_login["token"], ex_id, {"status": "Pickup Scheduled"})
        ex_done = marketplace.update_return_exchange_status(tl_login["token"], ex_id, {"status": "Exchanged"})
        self.assertEqual(ex_done["order"]["status"], "Exchanged")

        sms_tracking.flush_sms_queue(timeout=4.0)
        ex_track = sms_tracking.track_order_details(tok, {"order_ref": upi_oid})
        self.assertEqual(ex_track["return_exchange"]["status"], "Exchanged")
        self.assertTrue(any(s["step"] == "Exchanged" for s in ex_track["timeline"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
