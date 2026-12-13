import unittest,sys,re,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta219_display_timing_transform as t

class DisplayTiming(unittest.TestCase):
    def test_wrong_parent(self):
        with self.assertRaises(RuntimeError):t.refine("wrong")
    def test_edits_order(self):
        last=0
        for a,b,s in t.EDITS:
            self.assertGreaterEqual(a,last)
            self.assertGreaterEqual(b,a)
            last=b
    def test_layout_and_dirty_masks(self):
        self.assertEqual({i for i in range(15) if 0x6304&(1<<i)},{2,8,9,13,14})
        self.assertEqual({i for i in range(15) if 0x6200&(1<<i)},{9,13,14})
        for y in (32,132,148,212,228):
            self.assertEqual(y//16,(y+6)//16)
        changed="".join(s for _,_,s in t.EDITS)
        for label,y in (("FMUS",212),("VPEK",212),("HPEK",212),("HELD",132),("PRINT",132),("LATE",148),("FLIP",148),("GAP",228),("LCD",228)):
            self.assertRegex(changed,rf'bb903_text\(px,sy,\d+u,{y}u,"{label}"')
        self.assertIn("bb212_num(peak,bb591_drawn_us)",changed)
        self.assertIn("bb212_num(total,bb591_drawn_us)",changed)
    def test_actual_parent(self):
        name="Beta217_FM835_AUDIO_PRIORITY_Native_REVIEW_ONLY_DO_NOT_FLASH.zip"
        paths=list((ROOT/"hardware/ac791n/build/beta217_fm835_audio_priority_review").glob("source-*/"+name))+[Path.home()/"Downloads"/name]
        paths=[p for p in paths if p.is_file() and t.sha(p.read_bytes())=="41e647859d6526d6f89e74a56f3f6985c4f192b4b7262fd8820b9fe8f915e5d4"]
        if not paths:self.skipTest("exact owner ZIP not available")
        with zipfile.ZipFile(paths[0]) as z:s=z.read("B217_FM835_AUDIO_PRIORITY_REVIEW_ONLY_DO_NOT_FLASH.c").decode()
        out=t.refine(s)
        self.assertEqual(t.sha(out.encode()),t.CANDIDATE_SHA)
        self.assertEqual(s.count("bb_audio_service();"),out.count("bb_audio_service();"))
        for name in ("bb_fm_render","normal_loop"):
            pattern=rf"(?:static[^\n]* )?void {name}\([^\n]*\)\n\{{[\s\S]*?\n\}}"
            before=re.search(pattern,s);after=re.search(pattern,out)
            self.assertIsNotNone(before,name)
            self.assertIsNotNone(after,name)
            self.assertEqual(before.group(),after.group())
