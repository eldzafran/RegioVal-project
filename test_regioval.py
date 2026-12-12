import unittest
import auth
from config import (
    DEFAULT_ECONOMY_DATA,
    validate_email, validate_number,
    generate_salt, hash_password, verify_password,
    psychological_round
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

    def test_password_hashing_and_verification(self):
        salt = generate_salt()
        hashed = hash_password("rahasia123", salt)
        self.assertTrue(verify_password("rahasia123", hashed, salt))
        self.assertFalse(verify_password("salah123", hashed, salt))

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