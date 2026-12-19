"""Comprehensive end-to-end automated tests for Modules 4-14 + AI Orchestrator."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
for p in (str(ROOT_DIR), str(BACKEND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from ai_agents import orchestrator  # noqa: E402
import auth  # noqa: E402
import db  # noqa: E402
import generative_design  # noqa: E402
import loom_monitor  # noqa: E402
import market_seed  # noqa: E402
import marketplace  # noqa: E402
import onboarding  # noqa: E402
import pricing  # noqa: E402
import tailoring  # noqa: E402
import virtual_fitting  # noqa: E402
import voice_ai  # noqa: E402


class AllModulesTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        tmp = Path(self.temp_dir.name)
        db.DB_PATH = tmp / "test_full.db"
        generative_design.DESIGN_STORAGE_DIR = tmp / "designs"
        loom_monitor.LOOM_STORAGE_DIR = tmp / "loom"
        virtual_fitting.AVATAR_STORAGE_DIR = tmp / "avatars"

        db.init_db()
        market_seed.seed_market_data()

        self.weaver = auth.register_user(
            {
                "role": "weaver",
                "name": "Weaver Demo",
                "phone": "9011223344",
                "password": "password123",
                "location": "Pochampally",
            }
        )
        onboarding.update_weaver_onboarding(
            self.weaver["token"],
            {
                "loom_type": "Pit Loom",
                "materials": ["Pure Silk"],
                "colours_available": ["Crimson", "Turmeric Gold", "Peacock Teal"],
                "skills": ["Ikat Tie & Dye"],
                "budget": 25000,
                "production_capacity": 10,
                "location": "Pochampally",
            },
        )
        self.tailor = auth.register_user(
            {
                "role": "tailor",
                "name": "Tailor Demo",
                "phone": "9011223345",
                "password": "password123",
                "location": "Hyderabad",
            }
        )
        onboarding.update_tailor_onboarding(
            self.tailor["token"],
            {
                "services": ["Blouse Stitching", "Kurta & Ethnic Wear"],
                "experience_years": 7,
                "location": "Hyderabad",
            },
        )
        self.customer = auth.register_user(
            {
                "role": "customer",
                "name": "Customer Demo",
                "phone": "9011223346",
                "password": "password123",
            }
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_design_generation_pricing_and_orchestrator(self):
        # Module 4: Generate, regenerate, approve
        des1 = generative_design.generate_textile_design(
            self.weaver["token"],
            {"prompt": "Crimson and peacock teal Pochampally ikat silk saree with zari border"},
        )
        d_id = des1["design"]["ai_design_id"]
        self.assertTrue((generative_design.DESIGN_STORAGE_DIR / f"{d_id}.png").is_file())

        des2 = generative_design.generate_textile_design(
            self.weaver["token"],
            {"prompt": "Change border to gold floral motif", "parent_design_id": d_id},
        )
        self.assertEqual(des2["design"]["parent_design_id"], d_id)
        approved = generative_design.approve_design(self.weaver["token"], des2["design"]["ai_design_id"])
        self.assertEqual(approved["design"]["status"], "Approved")

        # Module 5: Pricing guidance
        price_res = pricing.calculate_pricing_guidance(
            self.weaver["token"], {"category": "Saree", "material": "Pure Silk"}
        )
        self.assertEqual(price_res["pricing_type"], "ESTIMATED_GUIDANCE_NOT_COMMERCIAL_QUOTE")
        self.assertGreater(
            price_res["pricing_guidance"]["suggested_selling_price"],
            price_res["cost_breakdown"]["total_production_cost"],
        )

        # Module 12: Handloom Weaver-Only Google Gemini Orchestrator workflow (Tailor & Customer blocked, ZERO prompt storage)
        with self.assertRaises(auth.AuthError) as tailor_err:
            orchestrator.run_orchestrator_workflow(
                self.tailor["token"],
                {"goal": "Suggest a crimson and gold silk saree design with demand and pricing"},
            )
        self.assertEqual(tailor_err.exception.status, 403)
        with self.assertRaises(auth.AuthError) as cust_err:
            orchestrator.run_orchestrator_workflow(
                self.customer["token"],
                {"goal": "Suggest a silk saree"},
            )
        self.assertEqual(cust_err.exception.status, 403)

        orch = orchestrator.run_orchestrator_workflow(
            self.weaver["token"],
            {"goal": "Plan a festive crimson and gold Pochampally silk saree batch with demand and pricing"},
        )
        for expected_agent in (
            "MarketResearchAgent",
            "DemandForecastingAgent",
            "WeaverResourceAgent",
            "DesignGenerationAgent",
            "PricingAgent",
            "RecommendationAgent",
            "VoiceAssistantAgent",
        ):
            self.assertIn(expected_agent, orch["selected_agents"])
        self.assertNotIn("TailorAssistanceAgent", orch["selected_agents"])
        self.assertNotIn("VirtualFittingAgent", orch["selected_agents"])
        self.assertEqual(orch["errors"], [])
        self.assertFalse(orch["prompt_stored"])
        self.assertIn("ai_provider", orch)
        self.assertTrue(len(orch["recommendation"].get("production_plan_en", [])) >= 3)
        self.assertTrue(len(orch["recommendation"].get("production_plan_te", [])) >= 3)
        ephem_design = orch["outputs"]["DesignGenerationAgent"]["design"]
        self.assertTrue((generative_design.DESIGN_STORAGE_DIR / f"{ephem_design['ai_design_id']}.png").is_file())
        self.assertEqual(orch["outputs"]["WeaverResourceAgent"].get("mode"), "weaver_loom_feasibility")

        # Verify prompts and execution logs cannot be stored in DB
        self.assertEqual(orchestrator.list_agent_runs(self.weaver["token"])["runs"], [])
        with db.db_session() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM agent_runs").fetchone()[0], 0)
            self.assertEqual(
                conn.execute(
                    "SELECT COUNT(*) FROM ai_generated_designs WHERE ai_design_id = ?",
                    (ephem_design["ai_design_id"],),
                ).fetchone()[0],
                0,
            )

        app_run = orchestrator.approve_agent_run(self.weaver["token"], orch["run_id"])
        self.assertTrue(app_run["approved"])

    def test_smart_loom_tailoring_cutting_and_virtual_fitting(self):
        # Module 6: Normal vs Anomaly WAV detection + Camera inspection
        norm = loom_monitor.analyze_loom_audio(self.weaver["token"], {"sample_mode": "normal"})
        self.assertFalse(norm["anomaly_detected"])
        anom = loom_monitor.analyze_loom_audio(self.weaver["token"], {"sample_mode": "anomaly"})
        self.assertTrue(anom["anomaly_detected"])

        cam = loom_monitor.analyze_loom_camera_image(self.weaver["token"], {})
        self.assertTrue((loom_monitor.LOOM_STORAGE_DIR / f"{cam['monitor_id']}.png").is_file())

        # Module 7 & 9: Tailor fabric match + 2D cutting optimizer
        match = tailoring.match_fabric_and_interpret_alterations(
            self.tailor["token"],
            {
                "material": "Pure Silk",
                "fabric_length_cm": 250,
                "alteration_request": "Shorten sleeves and keep zari border on hem",
            },
        )
        self.assertGreater(len(match["recommended_garments"]), 0)
        self.assertGreaterEqual(len(match["structured_instructions"]), 2)

        cut = tailoring.run_cutting_optimization(
            self.tailor["token"],
            {"garment_type": "Kurta", "fabric_width_cm": 112, "fabric_length_cm": 250},
        )
        self.assertEqual(cut["placed_count"], cut["total_pieces"])
        self.assertGreater(cut["utilization_pct"], 0)
        self.assertIn("<svg", cut["svg_preview"])

        # Module 8: Virtual fitting 3D-shaded patterned avatar PNG + approval
        av = virtual_fitting.generate_virtual_fitting(
            self.customer["token"],
            {
                "garment_style": "Pochampally Silk Saree",
                "pattern": "Lotus Floral Jaal",
                "colour_hex": "#9f1239",
                "border_hex": "#d97706",
                "measurements": {"height_cm": 162, "chest_cm": 90, "waist_cm": 74, "hip_cm": 96, "shoulder_cm": 39},
            },
        )
        self.assertEqual(av["pattern"], "Lotus Floral Jaal")
        self.assertTrue((virtual_fitting.AVATAR_STORAGE_DIR / f"{av['avatar_id']}.png").is_file())
        av_ok = virtual_fitting.approve_avatar_preview(self.customer["token"], av["avatar_id"])
        self.assertTrue(av_ok["approved"])

    def test_marketplace_orders_enquiries_reviews_and_notifications(self):
        # Module 10: Weaver publishes product
        prd = marketplace.create_product(
            self.weaver["token"],
            {
                "name": "Pochampally Silk Saree Test",
                "category": "Saree",
                "material": "Pure Silk",
                "price": 7500,
                "stock": 3,
            },
        )
        pid = prd["product"]["product_id"]

        # Customer discovers product & places order with Tailor assigned
        listed = marketplace.list_marketplace_products(search="Pochampally", category="Saree")
        self.assertEqual(len(listed["products"]), 1)

        # Register a second weaver and confirm individual weaver dashboard scoping excludes other weavers & their products
        weaver2 = auth.register_user(
            {
                "role": "weaver",
                "name": "Other Weaver",
                "phone": "9011223399",
                "password": "password123",
                "location": "Gadwal",
            }
        )
        marketplace.create_product(
            weaver2["token"],
            {"name": "Other Weaver Gadwal Saree", "category": "Saree", "material": "Pure Silk", "price": 6800, "stock": 2},
        )
        own_only = marketplace.list_marketplace_products(weaver_id=self.weaver["user"]["user_id"])
        self.assertEqual(len(own_only["products"]), 1)
        self.assertEqual(own_only["products"][0]["product_id"], pid)
        self.assertEqual(marketplace.list_artisans(exclude_weavers_for_weaver=True)["weavers"], [])

        ord_res = marketplace.create_order(
            self.customer["token"],
            {
                "product_id": pid,
                "quantity": 1,
                "tailor_id": self.tailor["user"]["user_id"],
                "customization_notes": "Blouse size 36",
            },
        )
        oid = ord_res["order"]["order_id"]
        self.assertEqual(ord_res["order"]["status"], "Pending")

        # Stock decremented from 3 to 2
        after_ord = marketplace.list_marketplace_products(search="Pochampally")
        self.assertEqual(after_ord["products"][0]["stock"], 2)

        # Weaver confirms & delivers order
        upd = marketplace.update_order_status(self.weaver["token"], oid, {"status": "Confirmed"})
        self.assertEqual(upd["order"]["status"], "Confirmed")

        # Customer enquiry + artisan reply + review + notifications
        enq = marketplace.create_enquiry(
            self.customer["token"],
            {"artisan_id": self.weaver["user"]["user_id"], "product_id": pid, "message": "Is border pure zari?"},
        )
        marketplace.reply_enquiry(self.weaver["token"], enq["enquiry_id"], "Yes, tested zari border.")
        rev = marketplace.submit_review(
            self.customer["token"], {"product_id": pid, "rating": 5, "comment": "Beautiful weave!"}
        )
        self.assertIn("review_id", rev)

        ntfs = marketplace.list_notifications_and_analytics(self.weaver["token"])
        self.assertGreater(ntfs["unread_count"], 0)
        self.assertEqual(ntfs["analytics"]["total_orders"], 1)

        # Voice Assistant NLU (Gemini-ready / Local Context Fallback) across Customer, Tailor, Weaver
        v_wish = voice_ai.process_voice_assistant_request(
            self.customer["token"],
            {"transcript": "go to my wishlist", "language": "en", "current_view": "dashboard", "current_tab": "marketplace"},
        )
        self.assertEqual(v_wish["action"], "navigate")
        self.assertEqual(v_wish["target"], "wishlist")

        v_tailor_te = voice_ai.process_voice_assistant_request(
            self.tailor["token"],
            {"transcript": "3D వర్చువల్ ఫిట్టింగ్ చూపించు", "language": "te", "current_view": "dashboard", "current_tab": "tailor_orders"},
        )
        self.assertEqual(v_tailor_te["action"], "navigate")
        self.assertEqual(v_tailor_te["target"], "fitting")

        v_weaver = voice_ai.process_voice_assistant_request(
            self.weaver["token"],
            {"transcript": "check feasibility", "language": "en", "current_view": "dashboard", "current_tab": "onboarding"},
        )
        self.assertEqual(v_weaver["action"], "weaver_action")
        self.assertEqual(v_weaver["target"], "run_feasibility")

        v_weaver_orch = voice_ai.process_voice_assistant_request(
            self.weaver["token"],
            {"transcript": "open ai orchestrator", "language": "en", "current_view": "dashboard", "current_tab": "onboarding"},
        )
        self.assertEqual(v_weaver_orch["action"], "navigate")
        self.assertEqual(v_weaver_orch["target"], "orchestrator")

        v_tailor_orch = voice_ai.process_voice_assistant_request(
            self.tailor["token"],
            {"transcript": "open ai orchestrator", "language": "en", "current_view": "dashboard", "current_tab": "tailor_orders"},
        )
        self.assertNotEqual(v_tailor_orch.get("target"), "orchestrator")


if __name__ == "__main__":
    unittest.main(verbosity=2)
