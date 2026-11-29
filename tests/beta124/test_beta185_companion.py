"""B185 full Companion entry patch; no device or Mac signing."""
from pathlib import Path
import ast
import sys
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta185_fm821_complete_companion_v1318 as installer
class Integration(unittest.TestCase):
    def test_entry_and_release_identity(self):
        b184=installer.previous;b183=b184.previous
        text=(ROOT/"companion/bboy_beta128b_crate.py").read_text()
        text=text.replace("import bboy_beta128b_recovery as recovery",b183.IMPORT)
        parent=b184.patch_entry(b183.patch_entry(text))
        result=installer.patch_entry(parent)
        self.assertEqual(result.count(installer.NEW),1)
        self.assertIn(installer.TITLE,result)
        self.assertEqual(result.replace(installer.NEW,installer.OLD).replace(installer.TITLE,b184.TITLE),parent)
        self.assertNotEqual(installer.DISPLAY,b184.DISPLAY)
        self.assertIn("1.3.18",installer.DISPLAY)
        self.assertEqual(installer.DEST.stem,installer.DISPLAY)
        with self.assertRaises(RuntimeError):installer.patch_entry(result)
    def test_ui_contract(self):
        s=(ROOT/"companion/bboy_beta185_selective_restore_ui.py").read_text()
        ast.parse(s)
        self.assertIn("Restore Selected",s)
        self.assertIn("value=False",s)
        self.assertIn("full_audit=full_audit",s)
        self.assertIn("Unchanged banks were not independently reread",s)
if __name__=="__main__":unittest.main()
