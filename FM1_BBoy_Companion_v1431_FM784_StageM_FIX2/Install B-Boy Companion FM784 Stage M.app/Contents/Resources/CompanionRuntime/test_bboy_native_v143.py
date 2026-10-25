from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parent.parent
SRC = (ROOT / "BBoyNativeHost.m").read_text()

class ArchitectureLauncherTests(unittest.TestCase):
    def test_both_architectures_probed(self):
        self.assertIn('@[@"arm64", @"x86_64"]', SRC)
        self.assertIn('BBRunPython(candidate, cpu,', SRC)
        self.assertIn('MIDI probe rc=', SRC)
    def test_architecture_preserved_at_launch(self):
        self.assertIn('chosenArch = cpu;', SRC)
        self.assertIn('BBRunPython(chosen, chosenArch, arguments,', SRC)
        self.assertIn('BBRun(@"/usr/bin/arch", archArgs', SRC)
    def test_no_flash_related_changes(self):
        self.assertNotIn('fl_prog', SRC)
        self.assertNotIn('fl_erase', SRC)

if __name__ == "__main__": unittest.main()
