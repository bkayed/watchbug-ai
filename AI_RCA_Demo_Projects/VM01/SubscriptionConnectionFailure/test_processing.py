import unittest
from Processing import open_portal
class AcceptanceTests(unittest.TestCase):
    def test_unreachable(self):
        with self.assertRaises(ConnectionError): open_portal(False,True)
    def test_ready(self): self.assertEqual(open_portal(True,True),'PORTAL_READY')
    def test_no_session(self):
        with self.assertRaises(RuntimeError): open_portal(True,False)
