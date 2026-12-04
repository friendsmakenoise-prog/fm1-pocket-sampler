import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta199_fm826_ui_review as b199
import beta201_fm827_ui_review as b201
import beta203_fm828_creative_review as b203
import beta205_fm829_roll_review as b
class RollReview(unittest.TestCase):
    def test_source_anchors(self):
        s=b199.transform((ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text())
        s=s.replace("    bb_audio_init();\n    normal_loop();","    bb_audio_init();\n    bb145_timer5_begin();\n    normal_loop();")
        s=b201.refine(s)
        s=b203.refine(b203.once(s,'#include "bb71_stage_d.c"','#include "beta191_bb71_stage_d_fx.c"'))
        n=b.refine(s)
        self.assertIn('beta205_piano_roll.inc',n)
        self.assertIn('else if(bb205_active()) bb205_render(px,sy);',n)
        self.assertIn('else if(bb205_active())bb205_toggle();',n)
        for token in ("bb203_seq_off(tick,0u)","bb48_tick_noteoffs(tick)","bb430_seq_trigger_sampler","bb_fm_render(int32_t *out)","beta191_bb71_stage_d_fx.c"):
            self.assertEqual(s.count(token),n.count(token))
    def test_roll_assets(self):
        c=(b.PROJECT/b.ROLL).read_text()
        self.assertIn("bb440_capture_undo(BB430_TRACK_FM)",c)
        self.assertIn("bb66_snapshot()",c)
        self.assertIn("bb60_gate_set",c)
        self.assertIn("bb205_remove_fm",c)
        self.assertIn("bb205_key_for_pitch",c)
        self.assertIn("bb66_raw[i]%period",c)
        self.assertNotIn("malloc(",c)
        self.assertIn("0x07E0u",(b.PROJECT/b.UI).read_text())
