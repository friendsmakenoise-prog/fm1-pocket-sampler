import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta199_fm826_ui_review as old
import beta201_fm827_ui_review as b
class UIRefine(unittest.TestCase):
    def test_ancestor_geometry(self):
        # Ancestor exercises renderer anchors; actual B199 hash gate is native-only.
        s=old.transform((ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text())
        s=s.replace("    bb_audio_init();\n    normal_loop();","    bb_audio_init();\n    bb145_timer5_begin();\n    normal_loop();")
        n=b.refine(s)
        self.assertIn('beta201_boot_ui.inc',n)
        self.assertIn('BB432_DRUM_KEY_TO_PAD[i]',n)
        self.assertIn('i%4u)*57',n)
        self.assertIn('bb145_timer5_begin();\n    bb199_begin();',n)
        for token in ("bb430_handle_buttons(","bb_audio_ack_half();","bb_fm_render(int32_t *out)"):
            self.assertEqual(s.count(token),n.count(token))
    def test_animation_bounds(self):
        ys=[99-149*(24-i)**2//576 for i in range(25)]
        self.assertEqual(ys[0],-50);self.assertEqual(ys[-1],99)
        self.assertEqual(ys,sorted(ys))
        for a,z in zip(ys,ys[1:]):
            strips=range(max(0,a)//16,(min(240,z+48)-1)//16+1)
            self.assertTrue(all(0<=i<15 for i in strips))
        ui=(b.PROJECT/b.UI).read_text()
        self.assertIn("elapsed/33u",ui);self.assertIn("elapsed>=3000u",ui)
        self.assertIn("bb903_dirty_mask|=",ui)
        audio=(b.PROJECT/b.AUDIO).read_text()
        self.assertIn("bb_master_q12",audio);self.assertIn("24255u",audio)
