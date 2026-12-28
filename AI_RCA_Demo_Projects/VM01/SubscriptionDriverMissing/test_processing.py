import unittest
import Processing as P
class Tests(unittest.TestCase):
    def test_missing(self):
        with self.assertRaises(FileNotFoundError): P.start_driver(False)
    def test_present(self): self.assertEqual(P.start_driver(True),'SESSION_READY')
    def test_no_download(self):
        with self.assertRaises(FileNotFoundError): P.start_driver(False)
