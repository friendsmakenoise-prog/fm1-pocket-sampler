import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta212_fmus_phase_transform as t
import beta212_fm830_phase_review as b

class Phase(unittest.TestCase):
    def test_exact_parent_when_present(self):
        try:old=b.verified_parent()
        except RuntimeError as e:
            if "exact B207 native review ZIP missing" in str(e):
                self.skipTest("owner native ZIP not in CI")
            raise
        self.assertEqual(t.sha(old.encode()),t.PARENT_SHA)
        new=t.refine(old)
        self.assertIn("bb212_work[1]+=now-stamp",new)
        self.assertIn("if(bb_audio_free_half()!=half",new)
        self.assertIn("else if(active>=6u)sum=sum/3;",new)
        self.assertNotIn("bb210_headroom",new)
        self.assertNotIn("beta209_sampler_gate.inc",new)
        self.assertEqual(old.count("bb_msfa_voice_compute("),new.count("bb_msfa_voice_compute("))
    def test_refuse_missing_anchor(self):
        with self.assertRaises(RuntimeError):t.refine("")
