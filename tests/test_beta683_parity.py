"""Unit tests for Beta683 display-only overlay, no JieLi hardware required."""
import sys
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
sys.path.insert(0,str(TOOLS))
sys.path.insert(0,str(ROOT/'tests'))
import beta683_seq_parity_patch as p
import beta682_display_patch as d
import test_beta682_display as tests682
from beta68_header_patch import _function

DR_NORMAL='''    if(bb440_tools_open){
        bb903_text(px,sy,8,174,"DRUM TOOLS",BB40_ORANGE,1);
    }else{
        bb903_text(px,sy,8,174,bb440_grid_label(bb52_grid[p]),BB_CYAN,1);
        bb903_text(px,sy,48,174,"SW",BB_DIM,1);bb903_text(px,sy,66,174,sw,BB_WHITE,1);
        bb903_text(px,sy,94,174,"BAR",BB_DIM,1);bb903_text(px,sy,123,174,bars,BB_WHITE,1);
        bb903_text(px,sy,158,174,bb52_mute[p]?"MUTE":"LIVE",bb52_mute[p]?BB_RED:BB_GREEN,1);
        bb903_text(px,sy,8,190,"HITS",BB_DIM,1);bb903_text(px,sy,44,190,hits,BB_WHITE,1);
        bb903_text(px,sy,83,190,"CLICK",BB_DIM,1);
        bb903_text(px,sy,123,190,bb440_click_on?"ON":"OFF",BB_WHITE,1);
        bb903_text(px,sy,168,190,bb440_timing_label(),BB_CYAN,1);
        bb903_text(px,sy,8,206,"LVL",BB_DIM,1);bb903_text(px,sy,36,206,vel,BB_WHITE,1);
        bb903_text(px,sy,76,206,"KEY SELECT + HIT",BB_GREEN,1);
        bb903_text(px,sy,8,222,bb63_clear_pending?"CLEAR NEXT BAR":
          (bb62_resize_pending?"RESIZE NEXT BAR":"K1 BAR K2 STEP K3 BPM K4 LVL"),BB_DIM,1);
    }
'''

BASS='''static void bb65_render_seq(uint16_t *px,uint32_t sy)
{
    uint32_t playing=bb430_seq_running;
    uint16_t run=(playing||bb440_countin_active)?BB_YELLOW:BB_DIM;
    bb903_text(px,sy,8,9,"SEQ",BB_GREEN,2);
    bb903_text(px,sy,51,12,"BASS",BB_CYAN,1);
'''+p.BASS_HEADER_OLD+'''
    bb903_text(px,sy,8,29,"BAR",BB_DIM,1);
    bb903_text(px,sy,105,29,"STEP",BB_DIM,1);
    bb903_text(px,sy,194,29,"E",BB_CYAN,1);
    bb66_gate[bb65_edit_step]=75u;
    if(bb66_tools_open){
        bb903_text(px,sy,8,174,"SEQ TOOLS",BB40_ORANGE,1);
    }else{
        bb903_text(px,sy,8,174,bb440_grid_label(bb66_grid),BB_CYAN,1);
        bb903_text(px,sy,8,190,bb440_click_on?"CLK ON":"CLK OFF",BB_DIM,1);
        bb903_text(px,sy,119,190,bb440_count_label(),BB_WHITE,1);
        bb903_text(px,sy,8,206,"GATE",BB_DIM,1);
        bb903_text(px,sy,41,206,gate,BB_WHITE,1);
'''+p.BASS_KNOBS_OLD+'''
        bb903_text(px,sy,8,222,bb66_clear_pending?"CLEAR NEXT BAR":
           (bb66_resize_pending?"RESIZE NEXT BAR":'''+p.BASS_FOOTER_OLD+'''),BB_DIM,1);
    }
}'''

def fixture():
    source=tests682.fixture()
    source=d.patch(source)
    a,b,dr=d._drum_definition(source)
    dr=dr.replace('    bb440_grid_label(bb52_grid[p]);',DR_NORMAL.rstrip())
    assert DR_NORMAL.splitlines()[2].strip() in dr
    source=source[:a]+dr+source[b:]
    a,b,bass=_function(source,p.BASS_SIG)
    source=source[:a]+BASS+source[b:]
    d.validate(source)
    return source

class ScreenParity(unittest.TestCase):
    def test_parent_build_and_new_identity(self):
        old=fixture();new=p.patch(old)
        p.validate(new)
        self.assertNotIn('FM-1_979',new)
        self.assertIn('FM-1_980',new)
        self.assertEqual(new.count('"ALL SEQ SCREEN PARITY 980"'),1)

    def test_drum_preserves_all_code_outside_status_header(self):
        old=fixture();patched=p.patch(old)
        old_dr=d._drum_definition(old)[2];new_dr=d._drum_definition(patched)[2]
        a,b,status=p._status_span(old_dr)
        expected=old_dr[:a]+p.DR_STATUS+old_dr[b:]
        expected=expected.replace(d.DR_HEADER_NEW,p.DR_HEADER,1)
        self.assertEqual(new_dr,expected)
        self.assertIn('bb52_count_step(p,step);',new_dr)

    def test_bass_preserves_everything_outside_three_text_changes(self):
        old=fixture();patched=p.patch(old)
        orig=_function(old,p.BASS_SIG)[2]
        new=_function(patched,p.BASS_SIG)[2]
        self.assertEqual(new.replace(p.BASS_FOOTER_NEW,p.BASS_FOOTER_OLD)
                         .replace(p.BASS_KNOBS_NEW,p.BASS_KNOBS_OLD)
                         .replace(p.BASS_HEADER_NEW,p.BASS_HEADER_OLD),orig)

    def test_native_sample_and_fm_renderer_untouched(self):
        old=fixture();patched=p.patch(old)
        self.assertEqual(_function(old,p.NATIVE_SIG)[2],_function(patched,p.NATIVE_SIG)[2])

    def test_drum_click_countin_timing_are_visible(self):
        dr=d._drum_definition(p.patch(fixture()))[2]
        for term in ('"CLK ON":"CLK OFF"','bb440_click_label()',
                     'bb440_count_label()','bb440_timing_label()',
                     'bb52_mute[p]', 'bb52_grid[p]', 'bb52_bars', 'bb52_swing[p]',
                     '"K1 BAR K2 STEP K3 BPM K4 LVL"','bb903_text(px,sy,209,174,hits'):
            with self.subTest(term=term):self.assertIn(term,dr)

    def test_longest_pad_name_not_under_bpm(self):
        # Font-size-1 glyphs use approximately 6-7 pixels (same as legacy SEQ).
        longest=len('SHAKER')*7
        self.assertLess(51+longest,101)
        self.assertIn('bb903_text(px,sy,51,12,bb52_pad_labels[p]',p.DR_HEADER)
        self.assertIn('bb903_text(px,sy,101,12,bpm',p.DR_HEADER)

    def test_drum_128_step_navigation_remains(self):
        dr=d._drum_definition(p.patch(fixture()))[2]
        for v in ('bb682_count>128u','bb52_current_step(p,bb440_transport_tick)',
                  'bb40_num3(bb682_cs','bb40_num3(bb682_ts','bb40_num3(bb682_es'):
            self.assertIn(v,dr)

    def test_bass_gate_help_fits_screen(self):
        bass=_function(p.patch(fixture()),p.BASS_SIG)[2]
        self.assertIn('K4 GATE',bass)
        self.assertLessEqual(65+len('K1 LEN K2 STEP K3 BPM K4 GATE')*6,240)

    def test_normal_grid_and_tools_untouched(self):
        old=fixture();new=p.patch(old)
        for sig in (p.BASS_SIG,p.DR_SIG):
            x=d._drum_definition(old)[2] if sig==p.DR_SIG else _function(old,sig)[2]
            y=d._drum_definition(new)[2] if sig==p.DR_SIG else _function(new,sig)[2]
            self.assertIn('if(bb440_tools_open)' if sig==p.DR_SIG else 'if(bb66_tools_open)',y)
            self.assertEqual(x.count('for(r=0u;r<4u;r++)for(c=0u;c<16u;c++){'), y.count('for(r=0u;r<4u;r++)for(c=0u;c<16u;c++){'))

    def test_preexisting_lcd_step17_fix(self):
        self.assertIn('#define BB431_SEQ_HEADER_MASK 0x0003u',p.patch(fixture()))

    def test_unexpected_drum_status_fails_closed(self):
        broken=fixture().replace('bb903_text(px,sy,8,174,bb440_grid_label(bb52_grid[p]),BB_CYAN,1);','bb903_text(px,sy,8,174,"UNEXPECTED",BB_CYAN,1);')
        with self.assertRaisesRegex(SystemExit,'drum normal status'):
            p.patch(broken)

    def test_missing_original_bass_caption_fails_closed(self):
        broken=fixture().replace(p.BASS_FOOTER_OLD,'"DIFFERENT BASS FOOTER"')
        with self.assertRaisesRegex(SystemExit,'Bass display anchor'):p.patch(broken)

    def test_second_patch_rejected(self):
        with self.assertRaises(SystemExit):p.patch(p.patch(fixture()))

    def test_missing_parent_feature_rejected(self):
        with self.assertRaises(SystemExit):p.patch(fixture().replace('"DR PAD NAV 979"','"DR PAD NAV 978"'))

    def test_no_format_changes_to_fm_note_editor(self):
        src=p.patch(fixture())
        self.assertIn('bb903_text(px,sy,181,12,bb440_rec_label()',src)

if __name__=='__main__':unittest.main()
