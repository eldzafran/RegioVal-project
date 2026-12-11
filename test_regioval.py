import unittest
from config import (
    DEFAULT_ECONOMY_DATA,
    validate_email, validate_number,
    generate_salt, hash_password, verify_password,
    psychological_round
)
from pricing import compute_region_price

class TestRegioValEngine(unittest.TestCase):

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

    def test_compute_region_price_indonesia(self):
        id_data = DEFAULT_ECONOMY_DATA["regions"]["ID"]
        res = compute_region_price(29.99, "ID", id_data)
        self.assertLess(res["recommended_usd"], 29.99)
        self.assertLess(res["discount_percent"], 0)

if __name__ == "__main__":
    unittest.main()