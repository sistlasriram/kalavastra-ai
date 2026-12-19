"""Automated tests for Phase 2: Onboarding, Market Intelligence, Demand Forecasting & Feasibility."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT_DIR / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import auth  # noqa: E402
import db  # noqa: E402
import intelligence  # noqa: E402
import market_seed  # noqa: E402
import onboarding  # noqa: E402


class Phase2Tests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        db.DB_PATH = Path(self.temp_dir.name) / "test_phase2.db"
        db.init_db()
        market_seed.seed_market_data()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_market_intelligence_and_forecasting_separation(self):
        data = intelligence.get_market_intelligence()
        self.assertGreaterEqual(len(data["opportunities"]), 8)
        self.assertGreater(len(data["top_colours"]), 0)
        self.assertGreater(len(data["top_regions"]), 0)

        first = data["opportunities"][0]
        self.assertEqual(len(first["actual_history"]), 12)
        self.assertEqual(len(first["forecast"]), 3)
        self.assertTrue(all(pt["is_predicted"] is False for pt in first["actual_history"]))
        self.assertTrue(all(pt["is_predicted"] is True for pt in first["forecast"]))
        self.assertGreaterEqual(first["confidence_pct"], 50)

        sarees = intelligence.get_market_intelligence(category="Saree")
        self.assertTrue(all(item["category"] == "Saree" for item in sarees["opportunities"]))

    def test_weaver_onboarding_and_feasibility(self):
        reg = auth.register_user(
            {
                "role": "weaver",
                "name": "Raju Weaver",
                "phone": "9988776655",
                "password": "password123",
                "language": "te",
                "location": "Pochampally",
            }
        )
        token = reg["token"]

        # Running feasibility before onboarding should raise ONBOARDING_INCOMPLETE
        with self.assertRaises(auth.AuthError) as ctx:
            intelligence.analyze_weaver_feasibility(token)
        self.assertEqual(ctx.exception.code, "ONBOARDING_INCOMPLETE")

        # Save weaver resources
        saved = onboarding.update_weaver_onboarding(
            token,
            {
                "loom_type": "Pit Loom",
                "materials": ["Pure Silk", "Cotton-Silk Blend"],
                "colours_available": ["Crimson", "Peacock Teal", "Gold"],
                "skills": ["Ikat Tie & Dye", "Zari Border Weaving"],
                "budget": 18000,
                "production_capacity": 10,
                "location": "Pochampally",
            },
        )
        self.assertEqual(saved["user"]["profile"]["loom_type"], "Pit Loom")
        self.assertEqual(saved["user"]["profile"]["production_capacity"], 10)

        # Run feasibility analysis
        fea = intelligence.analyze_weaver_feasibility(token)
        self.assertGreater(fea["feasible_count"], 0)
        self.assertEqual(fea["total_analyzed"], 8)

        # Pochampally Ikat Silk Saree should be Feasible
        ikat = next(r for r in fea["results"] if r["insight_id"] == "ins_pochampally_ikat_silk")
        self.assertEqual(ikat["feasibility_status"], "Feasible")
        self.assertGreaterEqual(ikat["score"], 85)

    def test_tailor_and_customer_onboarding(self):
        tl = auth.register_user(
            {
                "role": "tailor",
                "name": "Lakshmi Tailor",
                "phone": "9123456780",
                "password": "password123",
            }
        )
        tl_saved = onboarding.update_tailor_onboarding(
            tl["token"],
            {
                "services": ["Blouse Stitching", "Custom Alterations"],
                "experience_years": 8,
                "location": "Warangal",
                "portfolio_url": "https://example.com/lakshmi",
            },
        )
        self.assertEqual(tl_saved["user"]["profile"]["experience_years"], 8)
        self.assertIn("Blouse Stitching", tl_saved["user"]["profile"]["services"])

        cu = auth.register_user(
            {
                "role": "customer",
                "name": "Anitha Customer",
                "phone": "9123456781",
                "password": "password123",
            }
        )
        cu_saved = onboarding.update_customer_profile(
            cu["token"],
            {
                "preferences": "Pochampally Ikat, Peacock Teal",
                "measurements": {"height_cm": 162, "fit_style": "Tailored Slim"},
            },
        )
        self.assertIn("Pochampally Ikat", cu_saved["user"]["profile"]["preferences"])
        self.assertIn("162", cu_saved["user"]["profile"]["measurements"])

        # Customer cannot run weaver feasibility
        with self.assertRaises(auth.AuthError) as ctx:
            intelligence.analyze_weaver_feasibility(cu["token"])
        self.assertEqual(ctx.exception.status, 403)


if __name__ == "__main__":
    unittest.main(verbosity=2)
