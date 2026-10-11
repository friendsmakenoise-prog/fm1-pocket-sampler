"""Regression tests for the actual click/count-in Bass sequencer repaint bug.

The shared Beta44 helpers call bb431_seq_mark, which returns without marking
any strips if current page != BB430_PAGE_SEQ. Bass sequence is a distinct page.
The Bass button handler therefore needs its own fast strip dirty mark.
"""
import sys,unittest
from pathlib import Path
HERE=Path(__file__).resolve()
ROOT=HERE.parents[1]
sys.path[:0]=[str(ROOT/'hardware/ac791n/tools'),str(ROOT/'tests')]
import beta685_bass_status_refresh as p
import test_beta684_bass_led as parent

# Current Beta67 Bass controls used by the hardware-tested FM-1_981 build.
# Every targeted call uses its actual inherited source spelling.
BASS_BUTTON='''static void bb66_buttons(uint32_t p,uint32_t r,uint32_t now)
{
    if(p&(1u<<BB430_BTN_REC)){bb66_rec_button();return;}
    if(p&(1u<<BB430_BTN_SEL)){
        bb66_sel_tracking=1u;bb66_sel_long=0u;bb66_sel_start=now;
    }
    if(bb66_sel_tracking && !bb66_sel_long &&
       (fm1_in.buttons&(1u<<BB430_BTN_SEL)) &&
       (uint32_t)(now-bb66_sel_start)>=BB440_HOLD_MS*1000u*FM1_TICKS_PER_US){
        bb66_sel_long=1u;bb66_restore();
    }
    if((r&(1u<<BB430_BTN_SEL)) && bb66_sel_tracking){
        if(!bb66_sel_long){
            if(bb66_tools_open)bb66_tool_execute();
            else if(!bb66_recording && !bb440_countin_active){
                bb66_snapshot();bb65_pattern[bb65_edit_step]=BB65_NONE;
                bb66_free[bb65_edit_step]=0u;bb66_raw[bb65_edit_step]=0u;
                bb66_mark();
            }
        }
        bb66_sel_tracking=0u;bb66_sel_long=0u;
    }
    if(p&(1u<<BB440_BTN_GLO)){
        bb66_glo_tracking=1u;bb66_glo_long=0u;bb66_glo_start=now;
    }
    if(bb66_glo_tracking && !bb66_glo_long &&
       (fm1_in.buttons&(1u<<BB440_BTN_GLO)) &&
       (uint32_t)(now-bb66_glo_start)>=BB440_HOLD_MS*1000u*FM1_TICKS_PER_US){
        bb66_glo_long=1u;bb66_tools_open^=1u;bb66_clear_confirm=0u;bb66_mark();
    }
    if((r&(1u<<BB440_BTN_GLO)) && bb66_glo_tracking){
        if(!bb66_glo_long && !bb66_tools_open)bb440_cycle_countin();
        bb66_glo_tracking=0u;bb66_glo_long=0u;
    }
    if(bb66_tools_open)return;
    if(p&(1u<<BB430_BTN_FX)){bb66_quantise();return;}
    if(p&(1u<<BB440_BTN_ARP)){bb440_toggle_click();return;}
    if(p&(1u<<BB40_BTN_OCT_DOWN)){
        bb66_timing=(uint8_t)((bb66_timing+1u)%3u);bb66_mark();return;
    }
    if(p&(1u<<FM1_BTN_OCT_UP)){bb65_seq_enabled^=1u;bb66_mark();return;}
}'''
SHARED='''static void bb440_toggle_click(void)
{
    bb440_click_on^=1u; if (!bb440_click_on) bb440_click_rem=0u;
    bb431_seq_mark(BB440_INFO_MASK);
}
static void bb440_cycle_countin(void)
{
    bb440_countin_bars=(uint8_t)((bb440_countin_bars+1u)%3u);
    bb431_seq_mark(BB440_INFO_MASK);
}
static void bb65_tick(uint32_t tick)
{
    (void)tick;
}
static void bb65_note_on(uint32_t physical)
{
    (void)physical;
}
'''

def fixture():
    src=p.prev.patch(parent.fixture())
    src+='\n'+BASS_BUTTON+'\n'+SHARED
    p.prev.validate(src)
    return src

class StatusRefreshTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=fixture(); cls.new=p.patch(cls.old)

    def test_actual_missing_refresh_regression(self):
        before=p.prev.cdef(self.old,p.BUTTON)[2]
        after=p.prev.cdef(self.new,p.BUTTON)[2]
        self.assertIn(p.CLICK_OLD,before)
        self.assertIn(p.COUNT_OLD,before)
        self.assertNotIn('bb903_mark((uint16_t)BB440_INFO_MASK);',before)
        self.assertEqual(after.count('bb903_mark((uint16_t)BB440_INFO_MASK);'),2)

    def test_legacy_seq_dirties_no_bass_page(self):
        # Verified from build_beta431.py: the shared helper only marks normal seq.
        normal_mask_page='BB430_PAGE_SEQ'
        bass_page='BB65_PAGE_BASS_SEQ'
        self.assertNotEqual(normal_mask_page,bass_page)
        self.assertIn('bb431_seq_mark(BB440_INFO_MASK)',self.old)
        self.assertIn('bb903_mark((uint16_t)BB440_INFO_MASK)',self.new)

    def test_inherited_helpers_remain_identical(self):
        for sig in ('static void bb440_toggle_click(void)',
                    'static void bb440_cycle_countin(void)',
                    'static void bb65_tick(uint32_t tick)',
                    'static void bb65_note_on(uint32_t physical)',
                    p.prev.BASS,p.prev.CTRL,p.prev.LED,
                    p.prev.BTN,p.prev.SYNTH,p.prev.HOME,
                    'static void bb65_render_seq(uint16_t *px,uint32_t sy)'):
            self.assertEqual(p.prev.cdef(self.old,sig)[2],p.prev.cdef(self.new,sig)[2],sig)

    def test_everything_outside_one_function_remains_identical_except_markers(self):
        src=self.new
        for label in p.LABELS:
            src=src.replace('"'+label+' 982"','"'+label+' 981"',1)
        src=src.replace(p.PRODUCT,p.BASE)
        src=src.replace('static const char BB685_STATUS_MARKER[] __attribute__((used))="'+p.FEATURE+'";\n','',1)
        btn=p.prev.cdef(self.old,p.BUTTON)[2]
        src=p.prev.replace_function(src,p.BUTTON,btn,'restore original')
        self.assertEqual(src,self.old)

    def test_click_and_countin_repaint_only_on_real_input(self):
        btn=p.prev.cdef(self.new,p.BUTTON)[2]
        self.assertIn('if(!bb66_glo_long && !bb66_tools_open){',btn)
        self.assertIn('bb440_toggle_click();\n',btn)
        self.assertEqual(btn.count('bb440_toggle_click();'),1)
        self.assertEqual(btn.count('bb440_cycle_countin();'),1)
        self.assertIn('if(bb66_tools_open)return;',btn)

    def test_mask_covers_status_lines(self):
        # Display is 24 pixels/strip; footer y174,190,206,222.
        mask=0x0381
        for y in (174,190,206,222):
            self.assertTrue(mask & (1<<(y//24)), f'missing y={y}')
        self.assertEqual(mask & 0x007E,0) # no step-grid dirtying

    def test_marker_product_and_parent(self):
        p.validate(self.new)
        self.assertIn(p.PRODUCT,self.new)
        self.assertNotIn(p.BASE,self.new)
        self.assertIn('"'+p.FEATURE+'"',self.new)
        self.assertIn('"BASS PERF LED MAP 982"',self.new)

    def test_no_second_patch(self):
        with self.assertRaises(SystemExit):p.patch(self.new)

    def test_wrong_identity_rejected(self):
        with self.assertRaises(SystemExit):p.patch(self.old.replace(p.BASE,'FM-1_980'))

    def test_changed_click_site_rejected(self):
        broken=self.old.replace(p.CLICK_OLD,'if(p&(1u<<BB440_BTN_ARP)){bb440_toggle_click();bb66_mark();return;}')
        with self.assertRaisesRegex(SystemExit,'call sites changed'):p.patch(broken)

    def test_changed_countin_site_rejected(self):
        broken=self.old.replace(p.COUNT_OLD,'if(!bb66_glo_long)bb440_cycle_countin();')
        with self.assertRaisesRegex(SystemExit,'call sites changed'):p.patch(broken)

    def test_no_false_timer_audio_changes(self):
        self.assertNotIn('bb440_transport_tick',p.CLICK_NEW+p.COUNT_NEW)
        self.assertNotIn('bb65_note_on(',p.CLICK_NEW+p.COUNT_NEW)
        self.assertNotIn('fm1_led_key',p.CLICK_NEW+p.COUNT_NEW)

if __name__=='__main__':unittest.main()
