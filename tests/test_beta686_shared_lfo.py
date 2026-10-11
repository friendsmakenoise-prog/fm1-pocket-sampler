"""Offline guards for Beta686 two-LFO page/button/DSP integration."""
import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'hardware/ac791n/tools'),str(ROOT/'tests')]
import beta686_shared_lfo as p
import test_beta685_bass_status as parent

DISP='''static __attribute__((noinline,used)) void bb903_render_strip(uint32_t strip, uint32_t buf)
{
    uint16_t *px=0;uint32_t sy=0;
    if (bb430_page==BB65_PAGE_BASS) bb65_render(px,sy);
    else if(bb430_page==BB65_PAGE_BASS_SEQ)bb65_render_seq(px,sy);
    else if(bb430_page==BB430_PAGE_HOME)bb430_render_home(px,sy);
}'''
LOOP='''static void normal_loop(void)
{
    uint32_t now=0;
    if(now){
        bb65_local_arp(now);
        if (bb430_page==BB430_PAGE_HOME) bb430_home_controls();
        else if(bb430_page==BB65_PAGE_BASS || bb430_page==BB65_PAGE_BASS_SEQ) bb65_controls();
    }
}'''
AUDIO='''static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)
{
    uint32_t b,i;
    for(b=0u;b<BB_HALF_FRAMES/BB_MSFA_N;b++){
        for(i=0;i<BB_MSFA_N;i++){
            int32_t sum=0;
            int32_t s=bb53_gain_i32((int32_t)sum,3u);
            {int64_t bass=(int64_t)(bb65_block[i]>>BB_MSFA_OUTPUT_SHIFT);
             int64_t together=(int64_t)s;
             {uint32_t amp=(uint32_t)(bass>=0?bass:-bass)>>10;
              if(amp>999u)amp=999u;
              if(amp>(uint32_t)bb65_diag_peak)bb65_diag_peak=(uint16_t)amp;}
             if(!bb65_muted && bb65_level) together+=((bass*(int64_t)bb65_level)/100)*(int64_t)(1u<<bb65_boost);
             if(together>8388607LL)together=8388607LL;
             if(together<(-8388608LL))together=(-8388608LL);
             s=(int32_t)together;}
            s=bb_sample_mix_one(s);
            s=bb440_click_mix_one(s);
            s=bb_chop_mix_one(s);
            s=bb40_preview_mix_one(s);
        }
    }
}'''

# Extend inherited old-state fixture without influencing its validated ancestry.
def fixture():
    src=parent.p.patch(parent.fixture())
    src=src.replace('    uint32_t p=fm1_in.pressed;\n', '    uint32_t p=fm1_in.pressed,r=fm1_in.released,owned=0u;\n    fm1_in.pressed&=~owned; fm1_in.released&=~owned;\n',1)
    return src+'\n'+DISP+'\n'+LOOP+'\n'+AUDIO+'\n'

class SharedLFO(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=fixture();cls.new=p.patch(cls.old)

    def test_markers(self):
        p.validate(self.new)
        self.assertIn('FM-1_983',self.new)
        self.assertNotIn('FM-1_982',self.new)

    def test_lfo_button_id5_and_cycle(self):
        self.assertIn('#define BB686_BTN_LFO 5u',self.new)
        btn=p.cdef(self.new,p.BUTTON)[2]
        self.assertIn('(bb686_page+1u)%3u',btn)
        self.assertIn('if(bb686_page && (p&(1u<<BB430_BTN_HOME)))bb686_page=0u;',btn)
        self.assertIn('if(p&(1u<<BB430_BTN_PLAY))bb430_seq_toggle();',btn)

    def test_both_lfos_have_independent_state(self):
        for marker in ('bb686_shape[2]','bb686_rate[2]','bb686_depth[2]',
                       'bb686_phase[2]','bb686_vol[2][2]','bb686_selected^=1u;'):
            self.assertIn(marker,self.new)

    def test_audio_bus_isolated_to_FM_and_Bass(self):
        audio=p.cdef(self.new,p.AUDIO)[2]
        self.assertEqual(audio.count('bb686_gain_sample('),2)
        self.assertIn('s=(int32_t)bb686_gain_sample((int64_t)s,0u);',audio)
        self.assertIn('bb686_gain_sample(bs,1u)',audio)
        for token in ('s=bb_sample_mix_one(s);','s=bb440_click_mix_one(s);',
                      's=bb_chop_mix_one(s);','s=bb40_preview_mix_one(s);'):
            self.assertIn(token,audio)
        self.assertEqual(audio.count('bb686_lfo_block();'),1)

    def test_no_audio_route_by_default(self):
        self.assertIn('bb686_depth[2]={0u,0u}',self.new)
        self.assertIn('bb686_vol[2][2]={{0,0},{0,0}}',self.new)
        self.assertIn('bb686_target[2]={32768,32768}',self.new)

    def test_cycled_pages_and_live_ctrl(self):
        self.assertIn('bb686_page) bb686_render(px,sy);',p.cdef(self.new,p.RENDER)[2])
        self.assertIn('if(bb686_page)bb686_controls();',p.cdef(self.new,p.LOOP)[2])
        self.assertIn('fm1_led_key(BB686_BTN_LFO,bb686_page!=0u);',p.cdef(self.new,p.LED)[2])

    def test_dsp_core_and_scan_are_not_changed(self):
        for sig in ('static void bb65_tick(uint32_t tick)',
                    'static void bb65_note_on(uint32_t physical)',
                    'static void bb64_input_scan(void)',
                    'static __attribute__((noinline,used)) void bb_audio_service(void)',
                    p.prev.prev.BASS,p.prev.prev.CTRL,p.prev.prev.LED):
            if sig==p.prev.prev.LED:continue  # LED status deliberately changes
            self.assertEqual(p.cdef(self.old,sig)[2],p.cdef(self.new,sig)[2],sig)

    def test_shared_display_two_routes_only(self):
        self.assertIn('"CUTOFF: AFTER FILTER FX"',self.new)
        self.assertIn('"FM SYNTH VOL"',self.new)
        self.assertIn('"BASS VOL"',self.new)
        self.assertNotIn('bb686_cutoff(',self.new)

    def test_wrong_prior_version_rejected(self):
        with self.assertRaises(SystemExit):p.patch(self.old.replace('FM-1_982','FM-1_981'))

    def test_patch_twice_rejected(self):
        with self.assertRaises(SystemExit):p.patch(self.new)

    def test_inherited_click_fix_retained(self):
        self.assertEqual(p.cdef(self.new,p.prev.BUTTON)[2].count('bb903_mark((uint16_t)BB440_INFO_MASK);'),2)

    def test_bpm_rate_cache_is_not_bound_to_late_global(self):
        # Generated C declares bb430_bpm after the Bass state anchor where
        # RUNTIME is injected. Read that value from the late normal_loop call,
        # rather than from an early C function with no declaration in scope.
        runtime=p.RUNTIME
        self.assertIn('static void bb686_update_rate(uint32_t bpm)',runtime)
        self.assertNotIn('bb430_bpm',runtime)
        self.assertIn('bb686_update_rate(bb430_bpm);',p.cdef(self.new,p.LOOP)[2])
        self.assertNotIn('bb686_update_rate();',self.new)

    def test_nominal_pitch_lfo_rate_math(self):
        # No 64-bit denominator: 103884 ~= 2^32*64/(44100*60).
        # Compare against the original formula across every supported tempo.
        mul=[1,1,1,2,4,8,3,6]
        div=[4,2,1,1,1,1,1,1]
        for bpm in range(40,241):
            for m,d in zip(mul,div):
                original=(2**32*64*bpm*m)//(44100*60*d)
                computed=(103884*bpm*m)//d
                self.assertGreater(computed,0)
                self.assertLess(computed,2**32)
                self.assertLess(abs(computed-original)/original, 0.000005,
                                (bpm,m,d,original,computed))

    def test_lfo_rate_avoids_missing_jieli_64bit_divide_helper(self):
        # FIX1 solved declaration order, but the original unsigned 64-bit
        # variable division then failed the JieLi link with __udivdi3.
        rate=p.RUNTIME.split('static void bb686_update_rate(uint32_t bpm)',1)[1]
        rate=rate.split('static void bb686_lfo_block(void)',1)[0]
        self.assertIn('103884u',rate)
        self.assertIn('if(r==0u)step>>=2u;',rate)
        self.assertIn('else if(r==1u)step>>=1u;',rate)
        self.assertNotIn('ULL',rate)
        self.assertNotIn('uint64_t',rate)
        # Executable C code (not comments) cannot introduce a 64-bit division.
        import re
        code=re.sub(r'/\*.*?\*/','',rate,flags=re.S)
        self.assertNotIn('/',code)
        self.assertIn('if(bpm<40u)bpm=40u;',rate)
        self.assertIn('if(bpm>240u)bpm=240u;',rate)

if __name__=='__main__':unittest.main()
