import unittest

from cart import calculate_total


class CartTests(unittest.TestCase):
    def test_multiple_items_without_discount(self):
        self.assertEqual(calculate_total(2000, 3), 6000)

    def test_ten_percent_discount(self):
        self.assertEqual(calculate_total(10000, 2, 10), 18000)

    def test_zero_quantity(self):
        self.assertEqual(calculate_total(2000, 0), 0)

    def test_negative_quantity_rejected(self):
        with self.assertRaises(ValueError):
            calculate_total(2000, -1)

    def test_discount_above_one_hundred_rejected(self):
        with self.assertRaises(ValueError):
            calculate_total(2000, 1, 101)


if __name__ == '__main__':
    unittest.main()
