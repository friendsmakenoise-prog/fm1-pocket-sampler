import unittest,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta220_display_snapshot_transform as t
class DisplaySnapshot(unittest.TestCase):
    def test_wrong_parent(self):
        with self.assertRaises(RuntimeError):t.refine("wrong")
    def test_strip_geometry(self):
        self.assertEqual({i for i in range(15) if 0x4304&(1<<i)},{2,8,9,14})
        self.assertEqual({i for i in range(15) if 0x4200&(1<<i)},{9,14})
        for y in (32,132,148,228):
            self.assertEqual(y//16,(y+6)//16)
        render=t.EDITS[1][2]
        self.assertIn("bb212_num(total,bb591_drawn_us)",render)
        self.assertIn("bb212_num(peak,bb591_drawn_us)",render)
        self.assertIn("bb212_num(late,bb212_drawn_late)",render)
        self.assertIn("bb212_num(flip,bb212_drawn_flip)",render)
    def test_actual_parent(self):
        name="Beta217_FM835_AUDIO_PRIORITY_Native_REVIEW_ONLY_DO_NOT_FLASH.zip"
        paths=list((ROOT/"hardware/ac791n/build/beta217_fm835_audio_priority_review").glob("source-*/"+name))+[Path.home()/"Downloads"/name]
        paths=[p for p in paths if p.is_file() and t.sha(p.read_bytes())=="41e647859d6526d6f89e74a56f3f6985c4f192b4b7262fd8820b9fe8f915e5d4"]
        if not paths:self.skipTest("exact owner ZIP not available")
        with zipfile.ZipFile(paths[0]) as z:s=z.read("B217_FM835_AUDIO_PRIORITY_REVIEW_ONLY_DO_NOT_FLASH.c").decode()
        out=t.refine(s)
        self.assertEqual(t.sha(out.encode()),t.CANDIDATE_SHA)
        a=s.splitlines(keepends=True);b=out.splitlines(keepends=True)
        # Restore both edits and prove no changes outside them.
        delta=0
        for start,end,repl in t.EDITS:
            n=len(repl.splitlines(keepends=True))
            self.assertEqual("".join(b[start+delta:start+delta+n]),repl)
            delta+=n-(end-start)
        for start,end,repl in reversed(t.EDITS):
            b[start:start+len(repl.splitlines(keepends=True))]=a[start:end]
        self.assertEqual("".join(b),s)
