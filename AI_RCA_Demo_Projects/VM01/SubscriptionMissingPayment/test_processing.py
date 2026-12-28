import unittest
from Processing import evaluate_payment
class AcceptanceTests(unittest.TestCase):
    def test_missing_payment(self):
        for row in ({'confirmed_payment':None,'required_payment':10}, {'required_payment':10}, {'confirmed_payment':'  ','required_payment':10}):
            self.assertEqual(evaluate_payment(row),'DATA_PENDING')
    def test_valid_payment(self):
        self.assertEqual(evaluate_payment({'confirmed_payment':20,'required_payment':10}),'ELIGIBLE')
        self.assertEqual(evaluate_payment({'confirmed_payment':0,'required_payment':10}),'INELIGIBLE')
        self.assertEqual(evaluate_payment({'confirmed_payment':0,'required_payment':0}),'ELIGIBLE')
    def test_negative_payment(self):
        with self.assertRaises(ValueError): evaluate_payment({'confirmed_payment':-1,'required_payment':10})
