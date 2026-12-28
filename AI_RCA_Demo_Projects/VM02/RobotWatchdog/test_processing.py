import unittest
from Processing import success_rate


class MetricsTests(unittest.TestCase):
    def test_mixed_statuses(self):
        self.assertEqual(success_rate(['Successful', 'Faulted']), 50.0)

    def test_all_successful(self):
        self.assertEqual(success_rate(['Successful']), 100.0)

    def test_no_jobs(self):
        self.assertEqual(success_rate([]), 0.0)


if __name__ == '__main__':
    unittest.main()
