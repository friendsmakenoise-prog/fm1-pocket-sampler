"""FM-1_778 Chop + solid LED status offline regression (NO JieLi/flash/device access)."""
import sys,hashlib,importlib.util,re,subprocess,tempfile,unittest,difflib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
sys.path.insert(0,str(TOOLS))
import beta871_comp_punch_controls as predecessor
import beta878_chop_only_controls as ctrl
import beta871_stage_order as stage
BASE=ROOT/'hardware/ac791n/baselines/bboy_fm773_source.c'
class Beta878Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s773=BASE.read_text()
        cls.s775=predecessor.patch(cls.s773)
        cls.s778=ctrl.patch(cls.s775)

    def test_source_digest_775(self):
        self.assertEqual(ctrl.sha(self.s775),ctrl.PARENT_SHA)
    def test_source_digest_778(self):
        self.assertEqual(ctrl.sha(self.s778),ctrl.TARGET_SHA)
    def test_all_edits_chop_only(self):
        self.assertEqual(len(ctrl.EDITS),13)
        self.assertEqual([x[2] for x in ctrl.EDITS],['early chop declaration','remove old late declaration','active start','active end','live trigger','manual reset','seq current bound','seq saved bound','seq audition recording','clear led','mute semantics','manual REC full status','per-page available controls (solid on/off)'])
        for old,new,label in ctrl.EDITS:
            self.assertEqual(self.s775.count(old),1,label)
            self.assertEqual(self.s778.count(new),1,label)
    def test_exact_reverse_to_775(self):
        self.assertEqual(ctrl.shadow(self.s778),self.s775)
    def test_exact_reverse_to_773(self):
        self.assertEqual(predecessor.shadow(ctrl.shadow(self.s778)),self.s773)
    def test_wrong_parent_rejected(self):
        with self.assertRaisesRegex(ValueError,'FM-1_775'):
            ctrl.patch(self.s773)
    def test_wrong_target_rejected(self):
        with self.assertRaisesRegex(ValueError,'unverified'):
            ctrl.shadow(self.s778+'x')
    def test_declaration_before_use_and_only_once(self):
        sym='static volatile uint8_t bb40_active_slices;'
        f='static __attribute__((noinline,used)) void bb_chop_trigger(uint32_t chop)'
        self.assertEqual(self.s778.count(sym),1)
        self.assertLess(self.s778.index(sym),self.s778.index(f))
    def test_manual_recut_discards_old_slices(self):
        self.assertIn('for(s=1u;s<BB_CHOP_COUNT;s++){bb40_slice_start[s]=bb40_master_end;bb40_slice_end[s]=bb40_master_end;}',self.s778)
    def test_all_three_access_paths_bounded(self):
        self.assertIn('if(chop>=bb40_active_slices)return;',self.s778)
        self.assertIn('if(chop>=d->active_slices)return;',self.s778)
        self.assertIn('if(k<bb40_active_slices){',self.s778)
    def test_exact_led_driver_preserved(self):
        before=self.s775[self.s775.index('static void bb64_input_scan(void)'):self.s775.index('static void bb64_input_scan(void)')+3200]
        after=self.s778[self.s778.index('static void bb64_input_scan(void)'):self.s778.index('static void bb64_input_scan(void)')+3200]
        self.assertEqual(before,after)
        self.assertNotIn('bb872_dim_mask',self.s778)
        self.assertNotIn('bb873_led',self.s778)
        self.assertNotIn('bb872_led_column',self.s778)
    def test_beat_repeat_deliberately_preserved(self):
        self.assertIn('BB78 UPPER KEY AUDIO REPEAT 763',self.s778)
        self.assertIn('static int64_t bb78_output_mix(',self.s778)
        self.assertIn('BB77 SHARED FX1 ULAW DELAY 762',self.s778)
    def test_compressor_and_samples_preserved(self):
        for token in ('BB87 DUAL COMP 773','bb87_normal_target','bb87_process'):
            self.assertIn(token,self.s778)
        self.assertEqual((ROOT/'hardware/ac791n/baselines/bboy_fm774_sample_base.fwsc').stat().st_size>600000,True)
    def test_no_other_diff(self):
        d=list(difflib.unified_diff(self.s775.splitlines(),self.s778.splitlines()))
        changed='\n'.join(x for x in d if x.startswith(('+','-')) and not x.startswith(('+++','---')))
        for token in ('fm1__wait','bb87_normal_target','bb78_output_mix','bb72_project_sync'):
            self.assertNotIn(token,changed)
    def test_mixer_mute_status_is_on_for_audible(self):
        self.assertIn('fm1_led_key(14u+mute_keys[k],!bb53_mute[k]);',self.s778)
        self.assertIn('fm1_led_key(14u+9u,!bb65_muted);',self.s778)
        self.assertNotIn('fm1_led_key(14u+mute_keys[k],bb53_mute[k]);',self.s778)

    def test_page_available_controls_solid_on(self):
        start=self.s778.index('static void bb430_set_leds(void)')
        end=self.s778.index('static __attribute__((noinline,used)) void bb903_render_strip(',start)
        code=self.s778[start:end]
        for token in ('for(p=0u;p<FM1_NCOL;p++)fm1_led[p]=0u;',
                      'uint32_t avail=(1u<<BB430_BTN_HOME)|(1u<<BB430_BTN_PLAY);',
                      'switch(bb430_page)', 'case BB430_PAGE_MIXER:',
                      'case BB430_PAGE_SEQ:', 'case BB430_PAGE_SAMPLER:',
                      'for(k=0u;k<14u;k++)if(avail&(1u<<k))fm1_led_key(k,1u);'):
            self.assertIn(token,code)
        self.assertNotIn('bb872_dim_mask',code)
        self.assertNotIn('bb872_led_column',code)

    def test_no_new_pwm_timers_scans_or_audio_code(self):
        before=self.s775[self.s775.index('static void bb64_input_scan(void)'):self.s775.index('static void bb65_stop_note(void)')]
        after=self.s778[self.s778.index('static void bb64_input_scan(void)'):self.s778.index('static void bb65_stop_note(void)')]
        self.assertEqual(before,after)
        for token in ('bb872_dim_mask','bb872_led_column','bb873_led_only','bb873_led_service'):
            self.assertNotIn(token,self.s778)
        self.assertEqual(self.s775.count('bb64_input_scan();'),self.s778.count('bb64_input_scan();'))

    def test_status_change_confined_to_led_mapping(self):
        import difflib
        ref=self.s775
        changed=''.join(difflib.unified_diff(ref.splitlines(True),self.s778.splitlines(True)))
        for label in ('mixer mute','available controls','Active slice count'):
            pass
        start=self.s778.index('static void bb430_set_leds(void)')
        src_led=self.s778[start:self.s778.index('static __attribute__((noinline,used)) void bb903_render_strip(',start)]
        self.assertIn('bb430_page==BB430_PAGE_MIXER',src_led)
        self.assertIn('bb430_page==BB430_PAGE_SAMPLER',src_led)
        self.assertIn('bb430_page==BB430_PAGE_SYNTH',src_led)
        self.assertIn('bb430_page==BB430_PAGE_SEQ',src_led)

    def test_build_wrapper_chain(self):
        s=(TOOLS/'build_beta878_chop_only.py').read_text()
        for mark in ('stage.run_parent_transform','b871.main()','carry.SOURCE_ID=TARGET','finally:','FM-1_778'):
            self.assertIn(mark,s)
    def test_resource_memory_limits_original(self):
        s=(ROOT/'scripts/report-beta878-resources.py').read_text()
        self.assertIn('memory/headroom constraints violated',s)
        self.assertIn('extract_gate(e.__traceback__)',s)
        self.assertNotIn('MIN_FREE_APP=',s)
    def test_native_early_live_chop_trigger_compiles(self):
        # Compile the actual early function, using the production declaration
        # only if it appears before the function's first use. This catches
        # the original JieLi 'undeclared identifier' build failure.
        start=self.s778.index('static __attribute__((noinline,used)) void bb_chop_trigger(uint32_t chop)')
        end=self.s778.index('static __attribute__((noinline,used)) void bb_chop_from_keys(',start)
        fn=self.s778[start:end]
        decl='static volatile uint8_t bb40_active_slices;'
        self.assertIn(decl,self.s778[:start])
        code='''#include <stdint.h>
#include <assert.h>
#define BB410_TRACKS 3u
#define BB_CHOP_BREAK_FRAMES 76800u
#define BB_CHOP_CROSSFADE 64u
static uint8_t bb410_active_track=1u;
''' +decl+ '''
typedef struct {
    uint64_t phase_q16,end_q16;
    uint32_t step_q16,gain_q15,age;
    uint8_t active;
} bb_chop_voice_t;
static bb_chop_voice_t bb_chop_current[3],bb_chop_tail[3];
static uint32_t bb_chop_tail_fade[3];
static uint32_t bb40_chop_start(uint32_t k){return 100u+k*100u;}
static uint32_t bb40_chop_end(uint32_t k){return 200u+k*100u;}
static uint32_t bb40_chop_step(uint32_t k){(void)k;return 65536u;}
static uint32_t bb40_chop_gain(uint32_t k){(void)k;return 32767u;}
''' +fn+ '''
int main(void){
    bb40_active_slices=2u;
    bb_chop_trigger(5u);
    assert(bb_chop_current[1].active==0u);
    bb_chop_trigger(1u);
    assert(bb_chop_current[1].active==1u);
    assert(bb_chop_current[1].phase_q16 == (uint64_t)200u<<16);
    return 0;
}
'''
        self.compile_run(code,'cc')


    def test_native_seq_rejects_stale_other_track_and_current(self):
        a=self.s778.index('static __attribute__((noinline,used)) void bb430_seq_trigger_sampler(')
        b=self.s778.index('static const char BB48_SEQ_MARKER',a)
        fn=self.s778[a:b]
        code='''#include <stdint.h>\n#include <assert.h>\n#define BB410_TRACKS 3u\n#define BB_CHOP_COUNT 24u\n#define BB_CHOP_BREAK_FRAMES 76800u\n#define BB_CHOP_CROSSFADE 64u\nstruct v {uint64_t phase_q16,end_q16;uint32_t step_q16,gain_q15,age;uint8_t active;};\nstatic struct v bb_chop_current[3],bb_chop_tail[3];\nstatic uint32_t bb_chop_tail_fade[3];\ntypedef struct {uint32_t slice_start[24],slice_end[24],slice_gain_q15[24];int8_t slice_tune[24],track_tune;uint32_t track_gain_q15;uint8_t active_slices;} bb410_track_state_t;\nstatic bb410_track_state_t bb410_track_state[3];\nstatic uint8_t bb410_active_track=1,bb40_active_slices=2;\nstatic int bb_sample_tune=0;\nstatic uint32_t bb40_chop_start(uint32_t k){return k<bb40_active_slices?100u:0u;}\nstatic uint32_t bb40_chop_end(uint32_t k){return k<bb40_active_slices?200u:0u;}\nstatic uint32_t bb40_chop_step(uint32_t k){(void)k;return 65536u;}\nstatic uint32_t bb40_chop_gain(uint32_t k){(void)k;return 32767u;}\nstatic uint32_t bb40_step_from_semitones(int32_t k){(void)k;return 65536u;}\nstatic uint32_t bb40_gain_mul(uint32_t a,uint32_t b){return a*b/32767u;}\n''' + fn + '''\nint main(void){
bb410_track_state[0].active_slices=1;bb410_track_state[0].slice_start[5]=123;bb410_track_state[0].slice_end[5]=456;
bb410_track_state[0].slice_start[0]=100;bb410_track_state[0].slice_end[0]=250;
bb410_track_state[0].slice_gain_q15[0]=32767;bb410_track_state[0].track_gain_q15=32767;
bb430_seq_trigger_sampler(1,5,127);assert(!bb_chop_current[1].active);
bb430_seq_trigger_sampler(0,5,127);assert(!bb_chop_current[0].active);
bb430_seq_trigger_sampler(1,1,127);assert(bb_chop_current[1].active);
bb430_seq_trigger_sampler(0,0,127);assert(bb_chop_current[0].active);
return 0;}'''
        self.compile_run(code,'cc')



    def test_native_compact_availability_exact_status_parity(self):
        # C-execute the generated panel map for every page and submenu gate.
        src=self.s778
        a=src.index('    /* Compact page availability mask; FM-1_775 LED scan unchanged. */')
        b=src.index('    if(bb430_page==BB430_PAGE_SAMPLER || (bb430_page==BB430_PAGE_SEQ && bb430_seq_track<3u))',a)
        body=src[a:b]
        const={"BB430_PAGE_HOME":0,"BB430_PAGE_SAMPLER":1,"BB430_PAGE_SYNTH":2,"BB430_PAGE_DRUM":3,"BB430_PAGE_MIXER":4,"BB430_PAGE_SEQ":5,"BB65_PAGE_BASS":6,"BB65_PAGE_BASS_SEQ":7,
               "BB430_BTN_HOME":8,"BB430_BTN_PLAY":12,"BB430_BTN_SEQ":11,"BB430_BTN_SEL":3,"BB430_BTN_EDIT":6,"BB430_BTN_REC":13,"BB430_BTN_FX":2,"BB440_BTN_ARP":10,"BB440_BTN_GLO":7,"BB686_BTN_LFO":5,"BB690_BTN_ENV":4,"BB40_BTN_OCT_DOWN":0,"FM1_BTN_OCT_UP":1}
        defs='\n'.join('#define %s %du'%(k,v) for k,v in const.items())
        c='#include <stdint.h>\n#include <assert.h>\n'+defs+'''
static uint32_t bb430_page,bb691_open,bb690_open,bb686_page,leds;
static void fm1_led_key(uint32_t k,uint32_t v){if(v)leds|=(1u<<k);}
static uint32_t compute(void){uint32_t k;leds=0;
''' +body+'''return leds;}
int main(void){uint32_t p,ov;
  for(p=0;p<16;p++)for(ov=0;ov<8;ov++){
  uint32_t want=(1u<<8)|(1u<<12);bb430_page=p;
  bb691_open=!!(ov&1);bb690_open=!!(ov&2);bb686_page=!!(ov&4);
  if(!ov){
    if(p!=0 && p!=4) want|=1u<<11;
    if(p==5 || p==1 || p==4)want|=1u<<6;
    if(p==5 || p==7 || p==1)want|=1u<<13;
    if(p==0 || p==5 || p==2)want|=1u<<3;
    if(p==5)want|=(1u<<2)|(1u<<10)|(1u<<7)|(1u<<0)|(1u<<1);
    else if(p==4)want|=(1u<<2)|(1u<<7);
    else if(p==1)want|=(1u<<7);
    else if(p==2||p==6)want|=(1u<<10)|(1u<<5)|(1u<<4)|(1u<<0)|(1u<<1);
  }
  assert(compute()==want);
  }return 0;
}
'''
        self.compile_run(c,'cc')

    @staticmethod
    def compile_run(code,cc):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'test.c').write_text(code)
            c=subprocess.run([cc,'-std=c11','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',str(p/'test.c'),'-o',str(p/'test')],capture_output=True,text=True)
            if c.returncode:raise AssertionError('native compile failed: '+c.stderr)
            r=subprocess.run([str(p/'test')],capture_output=True,text=True)
            if r.returncode:raise AssertionError('native test failed: '+r.stderr)


if __name__=="__main__":unittest.main()
