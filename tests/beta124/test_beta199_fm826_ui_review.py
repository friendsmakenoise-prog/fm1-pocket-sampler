import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta199_fm826_ui_review as b
class UIReview(unittest.TestCase):
    def test_transform_ancestor(self):
        old=(ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text()
        new=b.transform(old)
        self.assertNotIn("bb40_boot_splash",new)
        for token in ("bb199_begin();","bb199_tick(now);","bb199_render(px,sy)","bb199_chime(&bb_abuf[half * BB_HALF_WORDS])","bb199_stop();"):
            self.assertIn(token,new)
        for anchor in ("bb430_home_controls(void)","bb430_handle_buttons(","bb_fm_render(int32_t *out)","bb_audio_ack_half();","boot_recovery_requested()"):
            self.assertEqual(old.count(anchor),new.count(anchor),anchor)
        self.assertIn(old[old.index('    bb903_text(px,sy,8,228,'):old.index('\nstatic void bb430_render_synth(')],new)
        with self.assertRaises(RuntimeError):b.transform(new)
    def test_geometry_and_timing(self):
        ys=[-44+i*i*143//64 for i in range(9)]
        self.assertEqual(ys[-1],99)
        self.assertEqual(ys,sorted(ys))
        self.assertLess(27+4*36+4*6+12+5+6,240)
        self.assertLess(ys[-1]+42+6,151)
        ui=(b.PROJECT/b.UI).read_text()
        self.assertIn("elapsed>=3000u",ui);self.assertIn("bb903_dirty_mask || bb903_prepared",ui)
        self.assertNotIn("fm1_delay_ms",ui)
        audio=(b.PROJECT/b.AUDIO).read_text()
        self.assertIn("bb_master_q12",audio);self.assertIn("bb_clip24",audio)
