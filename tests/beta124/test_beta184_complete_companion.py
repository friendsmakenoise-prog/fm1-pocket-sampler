"""B184 clone entry patch and guarded UI contract tests."""
from pathlib import Path
import sys
import ast
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta184_fm821_complete_companion_v1317 as installer

class Integration(unittest.TestCase):
    def test_exact_entry(self):
        text=(ROOT/"companion/bboy_beta128b_crate.py").read_text()
        text=text.replace("import bboy_beta128b_recovery as recovery",installer.previous.IMPORT)
        parent=installer.previous.patch_entry(text)
        changed=installer.patch_entry(parent)
        self.assertIn(installer.TITLE,changed)
        self.assertEqual(changed.count(installer.NEW),1)
        self.assertEqual(changed.count(installer.previous.CALL),1)
        self.assertEqual(changed.replace(installer.NEW,installer.OLD).replace(
            installer.TITLE,installer.re.search(installer.TITLE_RE,parent).group()),parent)
        with self.assertRaises(RuntimeError):installer.patch_entry(changed)
    def test_guarded_ui_source(self):
        s=(ROOT/"companion/bboy_beta184_selective_restore_ui.py").read_text()
        ast.parse(s)
        self.assertIn("restore.prepare_song_only(",s)
        self.assertIn("restore.prepare(",s)
        self.assertIn("messagebox.askyesno(",s)
        self.assertIn("restore.execute(p,restore.CONSENT",s)
        self.assertIn("Hold HOME + SELECT",s)
        self.assertNotIn("drum_writer.send(",s)
        self.assertNotIn("send_to_device(",s)
if __name__=="__main__":unittest.main()
