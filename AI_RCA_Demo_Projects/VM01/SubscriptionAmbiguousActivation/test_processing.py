import unittest
import Processing as P
class Tests(unittest.TestCase):
    def test_ambiguous(self):
        with self.assertRaises(ConnectionError): P.reconcile(True,None)
    def test_confirmed(self): self.assertEqual(P.reconcile(True,True),'CONFIRMED')
    def test_pending(self): self.assertEqual(P.reconcile(False,None),'PENDING')
