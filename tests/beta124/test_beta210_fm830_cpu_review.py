import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta210_fm830_cpu_review as b
import beta210_fmus_headroom_experiment as cpu

class CPUReview(unittest.TestCase):
    def test_exact_owner_parent_when_present(self):
        try:old=b.verified_parent()
        except RuntimeError as e:
            if "exact B207 native review ZIP missing" in str(e):
                self.skipTest("owner native bundle not in CI")
            raise
        new=cpu.refine(old)
        self.assertEqual(cpu.sha(new.encode()),cpu.CANDIDATE_SHA)
        self.assertEqual(new.replace(cpu.HELPER,"",1).replace("            sum=bb210_headroom((int32_t)sum,active);",cpu.OLD,1),old)
        self.assertIn('#include "beta207_bb71_stage_d_modes.c"',new)
        self.assertNotIn("beta209_sampler_gate.inc",new)
