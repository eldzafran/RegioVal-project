import os
import tempfile
import unittest
from unittest.mock import patch
import auth
import dashboard
import config
from config import (
    DEFAULT_ECONOMY_DATA,
    validate_email, validate_number,
    generate_salt, hash_password, verify_password,
    psychological_round, select_continent_filter, load_json, backup_json,
    list_backups, restore_json
)
from pricing import compute_region_price

class TestRegioValEngine(unittest.TestCase):

    def test_login_lockout(self):
        auth._failed_logins.clear()
        for _ in range(auth.MAX_LOGIN_ATTEMPTS):
            auth._record_failure("tes")
        self.assertGreater(auth._lock_seconds_left("tes"), 0)
        auth._failed_logins.clear()

    def test_email_validation(self):
        self.assertTrue(validate_email("publisher@studio.com"))
        self.assertFalse(validate_email("invalid-email"))
        self.assertFalse(validate_email(""))

    def test_number_validation(self):
        valid, val = validate_number("29.99", min_val=0.01)
        self.assertTrue(valid)
        self.assertEqual(val, 29.99)

        valid_neg, _ = validate_number("-5", min_val=0.01)
        self.assertFalse(valid_neg)

    def test_invalid_continent_choice_reprompts(self):
        with patch("ui.prompt_input", side_effect=["asal", "2"]), \
             patch("ui.draw_box"), \
             patch("ui.msg_error") as msg_error:
            self.assertEqual(select_continent_filter(), "Asia")
        msg_error.assert_called_once()

    def test_blank_continent_choice_keeps_default(self):
        with patch("ui.prompt_input", return_value=""), patch("ui.draw_box"):
            self.assertEqual(select_continent_filter(), "Semua Benua")

    def test_invalid_economy_and_history_submenus_reprompt(self):
        user = {"email": "publisher@studio.com", "username": "publisher"}
        choices = ["3", "asal", "0", "4", "asal", "0", "0"]
        with patch("dashboard.prompt_input", side_effect=choices), \
             patch("dashboard.clear_screen"), \
             patch("dashboard.print_banner"), \
             patch("dashboard.draw_box"), \
             patch("dashboard.msg_error") as msg_error, \
             patch("dashboard.pause") as pause, \
             patch("dashboard.log_activity"), \
             patch("dashboard.msg_info"):
            dashboard.dashboard_cli(user)
        self.assertEqual(msg_error.call_count, 2)
        self.assertEqual(pause.call_count, 2)

    def test_password_hashing_and_verification(self):
        salt = generate_salt()
        hashed = hash_password("rahasia123", salt)
        self.assertTrue(verify_password("rahasia123", hashed, salt))
        self.assertFalse(verify_password("salah123", hashed, salt))

    def test_legacy_data_file_migrates_and_keeps_backups_accessible(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            legacy_path = os.path.join(temp_dir, "d3_indikator_ekonomi.json")
            current_path = os.path.join(temp_dir, "d2_indikator_ekonomi.json")
            backup_dir = os.path.join(temp_dir, "backups")
            with open(legacy_path, "w", encoding="utf-8") as file:
                file.write('{"regions": {"ID": {"currency": "IDR"}}}')

            with patch.dict(config._LEGACY_DATA_FILES, {current_path: legacy_path}), \
                 patch.object(config, "BACKUP_DIR", backup_dir):
                self.assertEqual(
                    load_json(current_path, {}),
                    {"regions": {"ID": {"currency": "IDR"}}}
                )
                self.assertTrue(os.path.exists(legacy_path))
                backup_name = os.path.basename(backup_json(current_path))
                self.assertIn(backup_name, list_backups(current_path))
                legacy_backup = "d3_indikator_ekonomi.json.20261214_185111.bak"
                with open(os.path.join(backup_dir, legacy_backup), "w", encoding="utf-8") as file:
                    file.write('{"regions": {}}')
                self.assertIn(legacy_backup, list_backups(current_path))
                self.assertTrue(restore_json(current_path, legacy_backup))
                self.assertEqual(load_json(current_path, {}), {"regions": {}})

    def test_cleanup_removes_duplicate_legacy_data_files(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            current_path = os.path.join(temp_dir, "d2_indikator_ekonomi.json")
            legacy_path = os.path.join(temp_dir, "d3_indikator_ekonomi.json")
            with open(current_path, "w", encoding="utf-8") as file:
                file.write('{"regions": {"ID": {"currency": "IDR"}}}')
            with open(legacy_path, "w", encoding="utf-8") as file:
                file.write('{"regions": {"ID": {"currency": "OLD"}}}')

            with patch.dict(config._LEGACY_DATA_FILES, {current_path: legacy_path}):
                config.cleanup_legacy_data_files()

            self.assertTrue(os.path.exists(current_path))
            self.assertFalse(os.path.exists(legacy_path))

    def test_psychological_rounding(self):
        self.assertEqual(psychological_round(240000, "IDR"), 239000.0)
        self.assertEqual(psychological_round(29.60, "USD"), 29.99)
        self.assertEqual(psychological_round(154300, "VND"), 154000.0)

    def test_compute_region_price_us_baseline(self):
        us_data = DEFAULT_ECONOMY_DATA["regions"]["US"]
        res = compute_region_price(29.99, "US", us_data)
        self.assertEqual(res["recommended_local"], 29.99)
        self.assertEqual(res["discount_percent"], 0.0)
        self.assertLess(res["net_usd"], 29.99)

    def test_max_discount_cap(self):
        vn_data = DEFAULT_ECONOMY_DATA["regions"]["VN"]
        res = compute_region_price(30.00, "VN", vn_data, max_discount_pct=20.0)
        self.assertGreaterEqual(res["discount_percent"], -22.0)

    def test_net_revenue_calculation(self):
        us_data = DEFAULT_ECONOMY_DATA["regions"]["US"]
        res = compute_region_price(100.00, "US", us_data, store_fee_pct=30.0, tax_pct=10.0)
        # 99.99 * 0.9 * 0.7 = 62.99
        self.assertAlmostEqual(res["net_usd"], 62.99, places=1)

    def test_reject_nan_and_inf(self):
        for bad in ["nan", "inf", "-inf", "1e999"]:
            valid, _ = validate_number(bad, min_val=0.01)
            self.assertFalse(valid, bad)

    def test_idr_rounding_edge_cases(self):
        self.assertEqual(psychological_round(398000, "IDR"), 399000.0)
        self.assertEqual(psychological_round(400000, "IDR"), 399000.0)
        self.assertEqual(psychological_round(297000, "IDR"), 299000.0)
        self.assertEqual(psychological_round(116000, "IDR"), 119000.0)
        self.assertEqual(psychological_round(399000, "IDR"), 399000.0)
        self.assertEqual(psychological_round(4600, "IDR"), 5000.0)

    def test_idr_prices_end_in_9000(self):
        for raw in range(10000, 1200000, 7300):
            price = psychological_round(raw, "IDR")
            self.assertEqual(int(price) % 10000, 9000, raw)

    def test_max_discount_cap_is_tight(self):
        vn_data = DEFAULT_ECONOMY_DATA["regions"]["VN"]
        res = compute_region_price(30.00, "VN", vn_data, max_discount_pct=20.0)
        self.assertGreaterEqual(res["discount_percent"], -21.0)

    def test_default_discount_cap_matches_ui(self):
        import inspect
        default = inspect.signature(compute_region_price).parameters["max_discount_pct"].default
        self.assertEqual(default, 75.0)

if __name__ == "__main__":
    unittest.main()