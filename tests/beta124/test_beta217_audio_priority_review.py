import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta217_audio_priority_transform as t
import beta217_fm835_audio_priority_review as b

class AudioPriority(unittest.TestCase):
    def test_reject_wrong_parent(self):
        with self.assertRaises(RuntimeError):t.refine("")
    def test_diagnostic_strip_mask(self):
        ys=[32,155,220]
        expected=set()
        for y in ys:expected.update(range(y//16,(y+6)//16+1))
        actual={i for i in range(15) if 0x6604&(1<<i)}
        self.assertEqual(actual,expected)
        self.assertLess(198+6*4-1,240)
    def test_actual_parent_reversible_diff(self):
        try:s=b.verified_parent()
        except RuntimeError as e:
            if "exact B212 native review ZIP missing" in str(e):
                self.skipTest("owner native ZIP not in CI")
            raise
        new=t.refine(s)
        self.assertEqual(t.sha(new.encode()),t.CANDIDATE_SHA)
        self.assertEqual(new.count("bb_audio_service();"),s.count("bb_audio_service();")+2)
        self.assertNotIn("bb215_prepare",new)
        for old,replacement in reversed(t.CHANGES):
            self.assertEqual(new.count(replacement),1)
            new=new.replace(replacement,old,1)
        self.assertEqual(new,s)
