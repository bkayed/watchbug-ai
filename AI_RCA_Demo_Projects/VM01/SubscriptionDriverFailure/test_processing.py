import unittest
from Processing import start_browser, SessionNotCreatedException
class AcceptanceTests(unittest.TestCase):
    def test_mismatch(self):
        with self.assertRaises(SessionNotCreatedException): start_browser(131, 130)
    def test_match(self): self.assertEqual(start_browser(131,131), 'SESSION_READY')
    def test_reverse_mismatch(self):
        with self.assertRaises(SessionNotCreatedException): start_browser(130,131)
