import unittest
import Processing as P
class Tests(unittest.TestCase):
    def test_stale(self):
        with self.assertRaises(ValueError): P.validate_age(72)
    def test_current(self): self.assertEqual(P.validate_age(2),'READY')
    def test_boundary(self): self.assertEqual(P.validate_age(24),'READY')
