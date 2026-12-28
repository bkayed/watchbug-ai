import unittest
import Processing as P
class Tests(unittest.TestCase):
    def test_delayed(self): self.assertEqual(P.select_reason([False,True]),'REASON_SELECTED')
    def test_immediate(self): self.assertEqual(P.select_reason([True]),'REASON_SELECTED')
    def test_missing(self):
        with self.assertRaises(TimeoutError): P.select_reason([False,False,False,True])
