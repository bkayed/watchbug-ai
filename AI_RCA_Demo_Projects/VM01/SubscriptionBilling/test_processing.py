import unittest
from Processing import total_payments


class PaymentTests(unittest.TestCase):
    def test_normal_payments(self):
        self.assertEqual(total_payments([{'amount': '12.5'}, {'amount': 7.5}]), 20)

    def test_missing_payment(self):
        self.assertEqual(total_payments([{'amount': '12.5'}, {'amount': None}, {'amount': '7.5'}]), 20)

    def test_empty(self):
        self.assertEqual(total_payments([]), 0)


if __name__ == '__main__':
    unittest.main()
