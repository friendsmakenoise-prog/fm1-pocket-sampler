"""Exact Crate patch and busy-gate tests; no Tk window/device or signer."""
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta183_fm821_complete_companion_v1316 as installer
import bboy_beta183_complete_project_ui as ui
class Integration(unittest.TestCase):
    def test_exact_crate_patch(self):
        original=(ROOT/"companion/bboy_beta128b_crate.py").read_text()
        original=original.replace("import bboy_beta128b_recovery as recovery",installer.IMPORT)
        new=installer.patch_entry(original)
        self.assertEqual(new.count(installer.CALL),1)
        self.assertEqual(new.replace("\n"+installer.ADD_IMPORT,"").replace("\n"+installer.CALL,""),original)
        with self.assertRaises(RuntimeError):installer.patch_entry(new)
    def test_busy_gate(self):
        bank=SimpleNamespace(running=False)
        comp=SimpleNamespace(bank_transfer=bank,project=SimpleNamespace(working=False))
        rec=SimpleNamespace(fm821_busy=False)
        self.assertFalse(ui.busy(comp,rec))
        comp.project.working=True
        self.assertTrue(ui.busy(comp,rec))
        comp.project.working=False;rec.complete_project_busy=True
        self.assertTrue(ui.busy(comp,rec))
    def test_preview_only(self):
        code=(ROOT/"companion/bboy_beta183_complete_project_ui.py").read_text()
        self.assertIn("capture.capture(",code)
        self.assertIn("full.verify(",code)
        self.assertNotIn("send_to_device(",code)
        self.assertNotIn("execute_restore(",code)
if __name__=="__main__":unittest.main()
