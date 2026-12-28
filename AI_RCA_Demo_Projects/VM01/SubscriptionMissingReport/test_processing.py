import unittest
from Processing import validate_inputs
class AcceptanceTests(unittest.TestCase):
    def test_missing_suspension(self):
        with self.assertRaises(FileNotFoundError): validate_inputs(True,False)
    def test_missing_discount(self):
        with self.assertRaises(FileNotFoundError): validate_inputs(False,True)
    def test_present(self): self.assertEqual(validate_inputs(True,True),'INPUTS_READY')
