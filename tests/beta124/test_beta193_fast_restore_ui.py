from pathlib import Path
import sys, unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta193_fm823_fast_restore_v1321 as b
class UI(unittest.TestCase):
    def test_actual_installed_ui_patch(self):
        source=(ROOT/"companion"/b.UI).read_text()
        s=b.p.patch(b.UI,source)
        s=b.prior.patch(b.UI,s,b.SHA)
        updated=b.patch_ui(s)
        self.assertIn("bboy_beta193_fast_restore as restore",updated)
        self.assertIn("full_audit=full_audit",updated)
        self.assertIn("CRC equality is not byte-exact proof",updated)
        self.assertIn("Unknown bank state",updated)
        self.assertIn("a missing song is allowed",updated)
        self.assertNotIn("restore.prepare_song_only(target",updated)
        self.assertNotEqual(b.SOURCE,b.DEST)
if __name__=="__main__":unittest.main()
