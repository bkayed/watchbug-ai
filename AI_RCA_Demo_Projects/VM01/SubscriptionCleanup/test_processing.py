import unittest
import Processing as P
class Tests(unittest.TestCase):
    def test_technical(self): self.assertEqual(len(P.remaining([{'status':'TECHNICAL_FAILURE'}])),1)
    def test_terminal(self): self.assertEqual(P.remaining([{'status':'SUCCESS'},{'status':'BUSINESS_REJECTED'}]),[])
    def test_unprocessed(self): self.assertEqual(len(P.remaining([{'status':'UNPROCESSED'}])),1)
