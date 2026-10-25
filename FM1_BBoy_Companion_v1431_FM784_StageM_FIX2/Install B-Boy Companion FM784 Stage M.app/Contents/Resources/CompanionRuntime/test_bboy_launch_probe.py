"""Offline, no MIDI device needed: launcher decision matrix."""
import unittest
import bboy_launch_probe as probe

class TestLauncherProbe(unittest.TestCase):
    def test_felucca_detected(self):
        self.assertEqual(probe.assess(['Felucca'], ['Felucca']),0)
        self.assertEqual(probe.assess(['Other', 'FM-1'], ['Other', 'FM-1']),0)
    def test_other_ports_not_preferred_over_fm1(self):
        self.assertEqual(probe.assess(['IAC Driver'], ['IAC Driver']),5)
    def test_no_ports_not_mistaken_for_visible_device(self):
        self.assertEqual(probe.assess([], []),10)
        self.assertEqual(probe.assess(['Felucca'], []),10)
    def test_case_insensitive(self):
        self.assertEqual(probe.assess(['FELUCCA'], ['felucca']),0)

if __name__=='__main__': unittest.main()
