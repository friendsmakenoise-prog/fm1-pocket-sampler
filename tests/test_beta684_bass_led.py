"""Regression tests for Beta684 Bass performance/LED patch (no JieLi)."""
from pathlib import Path
import unittest,sys,re

HERE=Path(__file__).resolve()
ROOT=HERE.parents[1]
sys.path[:0]=[str(ROOT/'hardware/ac791n/tools'),str(ROOT/'tests')]
# b683 fixture imported from already installed test_beta683_parity.py on Mac.
import beta684_bass_perf_led_patch as p
import test_beta683_parity as parent

SYNTH='''static void bb430_render_synth(uint16_t *px,uint32_t sy)
{
    bb903_text(px,sy,8,150,"2-VOICE RETRIGGER 4.7.1",BB_DIM,1);
    bb903_text(px,sy,8,160,"128 PRESETS / 6 FM VOICES",BB_WHITE,1);
}'''
BASS='''static void bb65_render(uint16_t *px,uint32_t sy)
{
    char bpm[4],lev[4],gate[4],key[4],events[4],peak[4],sus[4];
    bb903_text(px,sy,8,152,"PRE PRESET / ALG ARP TYPE",BB_WHITE,1);
    bb903_text(px,sy,8,174,"K1 VOL K2 GATE K3 RATE K4 GAIN",BB_WHITE,1);
}'''
CTRL='''static void bb65_controls(void)
{
    int32_t pre=0,alg=0,k1=0,k2=0,k3=0,k4=0,v=0;
    if(bb430_page==BB65_PAGE_BASS){
'''+p.OLD_CONTROLS+'''
    }else if(bb430_page==BB65_PAGE_BASS_SEQ){
        if(k1)bb65_length++;
    }
}'''
BTN='''static void bb430_handle_buttons(uint32_t notes)
{
    uint32_t p=fm1_in.pressed;
    if (bb430_page==BB65_PAGE_BASS || bb430_page==BB65_PAGE_BASS_SEQ){
        if(p&(1u<<BB430_BTN_SEQ)){bb430_open_seq(notes);return;}
        if(bb430_page==BB65_PAGE_BASS_SEQ){
            if(p&(1u<<BB430_BTN_REC)){bb66_rec_button();return;}
        }
        return;
    }
}'''
HOME='''static __attribute__((noinline,used)) void bb430_go_home(uint32_t notes)
{
    bb65_stop_note();bb65_held=0u;bb65_prev_held=notes;
    bb430_leave_sampler_performance();
}'''
LED='''static void bb430_set_leds(void)
{
    uint32_t k,p;
    bb40_set_leds();
    fm1_led_key(BB430_BTN_HOME,bb430_page==BB430_PAGE_HOME);
    fm1_led_key(BB430_BTN_SEQ,bb430_page==BB430_PAGE_SEQ);
    fm1_led_key(BB430_BTN_PLAY,bb430_seq_running!=0u || bb440_countin_active);
    fm1_led_key(BB430_BTN_REC,bb430_page==BB430_PAGE_SEQ &&
        (bb440_rec_mode!=BB440_REC_OFF || bb440_recording_active));
    fm1_led_key(BB430_BTN_SEL,bb430_page==BB430_PAGE_HOME ||
        (bb430_page==BB430_PAGE_SEQ && (bb440_tools_open || bb440_sel_tracking || bb440_undo_valid)));
    fm1_led_key(BB430_BTN_EDIT,
        (bb430_page==BB430_PAGE_SAMPLER && bb40_edit_mode) ||
        (bb430_page==BB430_PAGE_SYNTH && bb49_perf_open) ||
        (bb430_page==BB430_PAGE_SEQ && bb430_seq_track==BB430_TRACK_FM && bb440_fm_note_edit));
    fm1_led_key(BB430_BTN_FX,0u);
    fm1_led_key(BB440_BTN_ARP,
        (bb430_page==BB430_PAGE_SEQ && bb440_click_on) ||
        (bb430_page==BB430_PAGE_SYNTH && bb49_perf_open));
    fm1_led_key(BB440_BTN_GLO,bb430_page==BB430_PAGE_SEQ &&
        (bb440_tools_open || bb440_countin_bars!=BB440_COUNT_OFF));
    fm1_led_key(BB40_BTN_OCT_DOWN,bb430_page==BB430_PAGE_SEQ &&
        bb440_rec_timing!=BB440_TIMING_QNTZ);
    fm1_led_key(FM1_BTN_OCT_UP,bb430_page==BB430_PAGE_SEQ &&
        (bb430_seq_track==BB430_TRACK_DR ? bb52_mute[bb52_selected_pad] : bb440_seq_mute[bb430_seq_track]));
    for(k=0u;k<BB_SAMPLE_PAD_COUNT;k++){
        p=(uint32_t)BB432_DRUM_KEY_TO_PAD[k];
        if(bb430_page==BB430_PAGE_DRUM ||
           (bb430_page==BB430_PAGE_SEQ && bb430_seq_track==BB430_TRACK_DR)){
            fm1_led_key(14u+k, (p==bb52_selected_pad) && !bb52_mute[p]);
        }else if(bb430_page==BB430_PAGE_MIXER){
            fm1_led_key(14u+k,0u);
        }
    }
    if(bb430_page==BB430_PAGE_MIXER){
        static const uint8_t mute_keys[5]={0u,2u,4u,6u,7u};
        for(k=0u;k<5u;k++)fm1_led_key(14u+mute_keys[k],bb53_mute[k]);
    }
    if(bb430_page==BB430_PAGE_SEQ && bb430_seq_track<3u)
        for(k=24u;k<27u;k++)fm1_led_key(14u+k,k==24u+bb430_seq_track);
}'''
PROTECTED='''static void bb64_input_scan(void)
{
    fm1__keys(0);
}
static __attribute__((noinline,used)) void bb_audio_service(void)
{
    bb_msfa_voice_compute();
}
static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)
{
    bb903_render_strip(0,0);
}'''

def fixture():
    src=p.prev.patch(parent.fixture())
    src=src+('\n'+p.STATE_OLD+'\n')+'\n'.join([SYNTH,BASS,CTRL,BTN,HOME,LED,PROTECTED])+'\n'
    src+='static const char BB471_RETRIGGER_MARKER[] __attribute__((used))="FM RETRIGGER 9471";\n'
    p.prev.validate(src)
    return src

class BassPerfLED(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.old=fixture();cls.new=p.patch(cls.old)

    def test_identity_and_source(self):
        p.validate(self.new)
        self.assertGreaterEqual(self.new.count(p.PRODUCT),1)
        self.assertNotIn(p.BASE,self.new)

    def test_synth_old_ui_label_removed_preserving_retrigger_code(self):
        self.assertNotIn('2-VOICE RETRIGGER 4.7.1',self.new)
        self.assertIn('FM RETRIGGER 9471',self.new)
        self.assertIn('"FM SYNTH"',self.new)

    def test_mode_separate_from_preset_browser(self):
        c=p.cdef(self.new,p.CTRL)[2]
        self.assertIn('if(bb684_perf_open)',c)
        self.assertEqual(c.count('bb65_preset+pre'),1)
        self.assertIn('bb684_last_direction=bb65_arp',c)
        self.assertIn('bb65_arp=bb684_last_direction',c)

    def test_panel_button_does_not_modify_seq_arp_click(self):
        fn=p.cdef(self.new,p.BTN)[2]
        self.assertIn('bb684_perf_open^=1u',fn)
        self.assertIn('bb430_page==BB65_PAGE_BASS &&',fn)
        self.assertIn('bb430_open_seq(notes);return;',fn)

    def test_exit_to_home_closes_page(self):
        self.assertIn('bb684_perf_open=0u;',p.cdef(self.new,p.HOME)[2])

    def test_leds_include_all_bass_indicators(self):
        fn=p.cdef(self.new,p.LED)[2]
        for x in ('bb66_mode!=BB66_OFF','bb66_sel_tracking','bb66_tools_open',
                  'bb66_timing!=BB440_TIMING_QNTZ','!bb65_seq_enabled',
                  'bb684_perf_open','14u+9u,bb65_muted'):
            self.assertIn(x,fn)

    def test_led_scan_unchanged(self):
        for sig in ('static void bb64_input_scan(void)',
                    'static __attribute__((noinline,used)) void bb_audio_service(void)',
                    'static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)'):
            self.assertEqual(p.cdef(self.old,sig)[2],p.cdef(self.new,sig)[2])

    def test_original_three_seq_renderers_still_identical(self):
        for sig in (p.prev.DR_SIG,p.prev.BASS_SIG,p.prev.NATIVE_SIG):
            self.assertEqual(p.cdef(self.old,sig)[2],p.cdef(self.new,sig)[2])

    def test_50_bank_not_implicitly_added(self):
        self.assertIn(p.STATE_OLD,self.new)
        self.assertNotIn('BB684_FACTORY_BANK',self.new)

    def test_reject_duplicate_patch(self):
        with self.assertRaises(SystemExit):p.patch(self.new)

    def test_reject_stale_source(self):
        with self.assertRaises(SystemExit):p.patch(self.old.replace('FM-1_980','FM-1_979'))

    def test_reject_unexpected_led_anchor(self):
        broken=self.old.replace('fm1_led_key(BB430_BTN_SEQ,bb430_page==BB430_PAGE_SEQ);',
                  'fm1_led_key(BB430_BTN_SEQ,0);')
        with self.assertRaises(SystemExit):p.patch(broken)

    def test_reject_historical_caption_missing(self):
        broken=self.old.replace('2-VOICE RETRIGGER 4.7.1','FM SYNTH')
        with self.assertRaises(SystemExit):p.patch(broken)

if __name__=='__main__':unittest.main()
