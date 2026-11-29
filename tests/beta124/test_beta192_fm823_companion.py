"""Paired installer source regressions; no Mac signing or device access."""
from pathlib import Path
import ast,sys,unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta192_fm823_companion_v1320 as b
import test_beta166_fm821_complete_companion_v1311 as prior

class Paired(unittest.TestCase):
    def test_known_b189_routes(self):
        for name in b.EXTRA:
            with self.subTest(name=name):
                if name in ("bboy_beta120_banks.py","bboy_projectui.py"):continue
                if name==b.READER:source=(ROOT/"companion"/name).read_text()
                else:
                    if name==b.prev.ENTRY:
                        a=b.prev.previous.previous;c=a.previous
                        source=(ROOT/"companion"/name).read_text()
                        source=source.replace("import bboy_beta128b_recovery as recovery",c.IMPORT)
                        source=b.prev.previous.patch_entry(a.patch_entry(c.patch_entry(source)))
                    elif name in b.prev.old.PATCHED:source=prior.fm821(name)
                    else:source=(ROOT/"companion"/name).read_text()
                    source=b.prev.patch(name,source)
                updated=b.patch(name,source,"d"*64);ast.parse(updated)
                if name in b.prev.LIVE or name==b.READER:self.assertIn(b.NEW_ID,updated)
                if name in ("bboy_beta127_workflow.py","bboy_beta126_drum_ui.py"):
                    self.assertIn(b.pkg.CANDIDATE,updated)
                    self.assertNotIn(b.prev.pkg.CANDIDATE,updated)
                if name in ("bboy_beta129_profiles.py","bboy_beta130_restore_profile.py"):
                    self.assertIn('"FM-1_821","FM-1_822",IDENTITY',updated)
        self.assertNotEqual(b.SOURCE,b.DEST)
if __name__=="__main__":unittest.main()
