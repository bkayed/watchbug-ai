import unittest
from Processing import plan_reactivation


class BusinessAcceptanceTests(unittest.TestCase):
    def test_one_customer_multiple_records(self):
        self.assertEqual(plan_reactivation(['SYNTH-001'], 2, 2, 0),
                         'READY_FOR_REACTIVATION')

    def test_standard_and_zero_success(self):
        self.assertEqual(plan_reactivation(['SYNTH-001'], 1, 1, 0),
                         'READY_FOR_REACTIVATION')
        self.assertEqual(plan_reactivation(['SYNTH-001', 'SYNTH-002'], 2, 0, 2),
                         'ZERO_REACTIVATION')

    def test_invalid_summary(self):
        with self.assertRaises(ValueError):
            plan_reactivation(['SYNTH-001'], 1, 1, 1)
        with self.assertRaises(ValueError):
            plan_reactivation(['SYNTH-001'], -1, 0, -1)
        with self.assertRaises(ValueError):
            plan_reactivation(['SYNTH-001', 'SYNTH-001'], 2, 2, 0)


if __name__ == '__main__':
    unittest.main()
