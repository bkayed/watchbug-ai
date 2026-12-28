import unittest
import Processing as P
class Tests(unittest.TestCase):
    def test_missing(self):
        with self.assertRaises(KeyError): P.validate_schema(['customer_code'])
    def test_valid(self): self.assertEqual(P.validate_schema(['customer_code','status']),'READY')
    def test_extra(self): self.assertEqual(P.validate_schema(['customer_code','status','extra']),'READY')
