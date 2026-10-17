import unittest

from cart import calculate_total


class CartBoundaryTests(unittest.TestCase):
    def test_negative_unit_price_rejected(self):
        with self.assertRaises(ValueError):
            calculate_total(-1, 1)

    def test_negative_discount_rejected(self):
        with self.assertRaises(ValueError):
            calculate_total(100, 1, -1)

    def test_zero_percent_discount_preserves_amount(self):
        self.assertEqual(calculate_total(1234, 2, 0), 2468)

    def test_full_discount_returns_zero(self):
        self.assertEqual(calculate_total(1234, 2, 100), 0)

    def test_half_cent_rounds_up(self):
        self.assertEqual(calculate_total(101, 1, 50), 51)

    def test_large_integer_amount_preserved(self):
        self.assertEqual(calculate_total(9007199254740993, 1, 0), 9007199254740993)


if __name__ == "__main__":
    unittest.main()
