import unittest
from unittest.mock import patch
import bboy_usb as usb

class LinkTests(unittest.TestCase):
    @patch('bboy_usb.time.sleep')
    @patch('bboy_usb.probe_identity',return_value='FM-1_990')
    def test_three_read_only_probes(self,probe,sleep):
        r=usb.probe_identity_stability('Felucca','Felucca',rounds=3)
        self.assertEqual((r.passes,r.requested,r.identity),(3,3,'FM-1_990'))
        self.assertEqual(len(r.roundtrip_ms),3)
        self.assertEqual(probe.call_count,3)
        self.assertEqual(sleep.call_count,2)
    @patch('bboy_usb.time.sleep')
    @patch('bboy_usb.probe_identity',side_effect=['FM-1_990',TimeoutError('unplugged'),'FM-1_990'])
    def test_timeout_report_no_false_success(self,probe,sleep):
        r=usb.probe_identity_stability('Felucca','Felucca')
        self.assertEqual((r.passes,len(r.errors)),(2,1))
        self.assertIn('Round 2',r.errors[0])
    @patch('bboy_usb.time.sleep')
    @patch('bboy_usb.probe_identity',side_effect=['FM-1_990','FM-1_989','FM-1_990'])
    def test_identity_change_error(self,probe,sleep):
        r=usb.probe_identity_stability('Felucca','Felucca')
        self.assertEqual(r.passes,2)
        self.assertIn('identity changed',r.errors[0])
    def test_bounded_probe_count(self):
        with self.assertRaises(ValueError):usb.probe_identity_stability('a','b',rounds=10)

if __name__=='__main__':unittest.main()
