import unittest
from Processing import classify_incident, severity_for_count


class SeverityTests(unittest.TestCase):
    def test_major(self):
        self.assertEqual(severity_for_count(45), 'Major')

    def test_boundaries(self):
        self.assertEqual([severity_for_count(n) for n in (2, 32, 33, 112, 113)], ['Minor', 'Minor', 'Major', 'Major', 'Critical'])

    def test_input_contract(self):
        self.assertEqual(classify_incident({'segment_id': 'DEMO-PON-01', 'affected_customers': 45}), 'Major')


if __name__ == '__main__':
    unittest.main()
