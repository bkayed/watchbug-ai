import unittest
import Processing as P
class Tests(unittest.TestCase):
    def test_net(self): self.assertEqual(P.route('net'),'Queue B')
    def test_mobile(self): self.assertEqual(P.route('mobile'),'Queue A')
    def test_invalid(self):
        with self.assertRaises(ValueError): P.route('other')
