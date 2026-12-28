import unittest
import Processing as P
class Tests(unittest.TestCase):
    def test_dry_run(self): self.assertFalse(P.should_submit(True,True))
    def test_eligible(self): self.assertTrue(P.should_submit(True,False))
    def test_ineligible(self): self.assertFalse(P.should_submit(False,False))
