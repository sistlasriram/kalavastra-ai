"""Automated unit & integration tests for Role-Based Auth, DB Schema, and OTP Reset."""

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


class AuthFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        db.DB_PATH = Path(self.temp_dir.name) / "test_handloom.db"
        db.init_db()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_frontend_files_exist(self):
        frontend = ROOT_DIR / "frontend"
        for filename in ("index.html", "styles.css", "i18n.js", "voice-helper.js", "app.js"):
            self.assertTrue((frontend / filename).is_file(), f"Missing {filename}")

    def test_role_register_login_and_otp_reset_all_roles(self):
        for idx, role in enumerate(["customer", "tailor", "weaver"]):
            phone = f"987654321{idx}"

            # 1. Unregistered login raises USER_NOT_FOUND
            with self.assertRaises(auth.AuthError) as ctx:
                auth.login_user({"role": role, "phone": phone, "password": "secret123"})
            self.assertEqual(ctx.exception.status, 404)
            self.assertEqual(ctx.exception.code, "USER_NOT_FOUND")

            # 2. Register with phone + password
            reg = auth.register_user(
                {
                    "role": role,
                    "name": f"Test {role.title()}",
                    "phone": f"+91 {phone}",
                    "password": "secret123",
                    "language": "te",
                    "location": "Pochampally",
                }
            )
            self.assertEqual(reg["user"]["role"], role)
            self.assertEqual(reg["user"]["phone"], phone)
            token = reg["token"]

            # 3. Verify session lookup
            me = auth.get_user_by_token(token)
            self.assertIsNotNone(me)
            self.assertEqual(me["role"], role)

            # 4. Duplicate registration blocked
            with self.assertRaises(auth.AuthError) as dup_ctx:
                auth.register_user(
                    {
                        "role": role,
                        "name": "Duplicate",
                        "phone": phone,
                        "password": "secret123",
                    }
                )
            self.assertEqual(dup_ctx.exception.code, "ALREADY_REGISTERED")

            # 5. Forgot password -> Send OTP
            otp_res = auth.send_forgot_password_otp({"role": role, "phone": phone})
            dev_otp = otp_res.get("dev_otp")
            self.assertRegex(dev_otp, r"^\d{6}$")

            # 6. Wrong OTP rejected
            wrong_otp = "000000" if dev_otp != "000000" else "111111"
            with self.assertRaises(auth.AuthError) as otp_ctx:
                auth.reset_password_with_otp(
                    {
                        "role": role,
                        "phone": phone,
                        "otp": wrong_otp,
                        "new_password": "newpass456",
                    }
                )
            self.assertEqual(otp_ctx.exception.code, "OTP_MISMATCH")

            # 7. Correct OTP resets password
            reset_res = auth.reset_password_with_otp(
                {
                    "role": role,
                    "phone": phone,
                    "otp": dev_otp,
                    "new_password": "newpass456",
                }
            )
            self.assertIn("message_te", reset_res)

            # 8. Old password fails, new password succeeds
            with self.assertRaises(auth.AuthError) as old_pw_ctx:
                auth.login_user({"role": role, "phone": phone, "password": "secret123"})
            self.assertEqual(old_pw_ctx.exception.code, "INVALID_CREDENTIALS")

            login_ok = auth.login_user({"role": role, "phone": phone, "password": "newpass456"})
            self.assertEqual(login_ok["user"]["name"], f"Test {role.title()}")

            # 9. Language update & logout
            updated = auth.update_user_language(login_ok["token"], "en")
            self.assertEqual(updated["language"], "en")
            auth.logout_token(login_ok["token"])
            self.assertIsNone(auth.get_user_by_token(login_ok["token"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
