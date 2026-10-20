"""Offline source provenance, audio guard and LED duty tests for Beta872.
No chipset compiler, flashing, USB or audio-device calls.
"""
import hashlib,importlib.util,re,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
BASE=ROOT/'hardware/ac791n/baselines/bboy_fm773_source.c'

def load(name):
    spec=importlib.util.spec_from_file_location(name,TOOLS/(name+'.py'))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

class Beta872Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=load('beta871_comp_punch_controls')
        cls.new=load('beta872_chop_led_controls')
        cls.s773=BASE.read_text()
        cls.s775=cls.old.patch(cls.s773)
        cls.s776=cls.new.patch(cls.s775)

    def test_pinned_old_hash(self):
        self.assertEqual(self.new.sha(self.s775),self.new.PARENT_SHA)
    def test_pinned_new_hash(self):
        self.assertEqual(self.new.sha(self.s776),self.new.TARGET_SHA)
    def test_exact_reverse_776_775(self):
        self.assertEqual(self.new.shadow(self.s776),self.s775)
    def test_exact_reverse_to_773(self):
        self.assertEqual(self.old.shadow(self.new.shadow(self.s776)),self.s773)
    def test_wrong_baseline_rejected(self):
        with self.assertRaisesRegex(ValueError,'audited FM-1_775'):
            self.new.patch(self.s773)
    def test_mutated_result_rejected(self):
        with self.assertRaisesRegex(ValueError,'unverified'):
            self.new.shadow(self.s776+' ')
    def test_only_targeted_modifications(self):
        self.assertEqual(len(self.new.EDITS),15)
        for old,new,label in self.new.EDITS:
            self.assertEqual(self.s775.count(old),1,label)
            self.assertEqual(self.s776.count(new),1,label)
    def test_early_slice_declaration_order_and_single_storage(self):
        sym='static volatile uint8_t bb40_active_slices;'
        fn='static __attribute__((noinline,used)) void bb_chop_trigger(uint32_t chop)'
        self.assertEqual(self.s776.count(sym),1)
        self.assertLess(self.s776.index(sym),self.s776.index(fn))
        self.assertEqual(self.s775.count(sym),1)
        self.assertGreater(self.s775.index(sym),self.s775.index(fn))

    def test_native_early_live_chop_trigger_compiles(self):
        # Compile the actual early function, using the production declaration
        # only if it appears before the function's first use. This catches
        # the original JieLi 'undeclared identifier' build failure.
        start=self.s776.index('static __attribute__((noinline,used)) void bb_chop_trigger(uint32_t chop)')
        end=self.s776.index('static __attribute__((noinline,used)) void bb_chop_from_keys(',start)
        fn=self.s776[start:end]
        decl='static volatile uint8_t bb40_active_slices;'
        self.assertIn(decl,self.s776[:start])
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

    def test_track_bounds_active_and_saved(self):
        self.assertIn('if(chop>=bb40_active_slices)return;',self.s776)
        self.assertIn('if(chop>=d->active_slices)return;',self.s776)
        self.assertIn('return chop < bb40_active_slices ? bb40_slice_start[chop] : 0u;',self.s776)
    def test_audition_skips_invalid_events(self):
        self.assertIn('if(k<bb40_active_slices){\n                bb430_seq_trigger_sampler',self.s776)
        self.assertEqual(self.s776.count('bb440_handle_key_event(k);'),self.s775.count('bb440_handle_key_event(k);'))
    def test_manual_record_invalidates_stale_slices(self):
        self.assertIn('for(s=1u;s<BB_CHOP_COUNT;s++){bb40_slice_start[s]=bb40_master_end;bb40_slice_end[s]=bb40_master_end;}',self.s776)
    def test_mixer_led_live_polarity(self):
        self.assertIn('fm1_led_key(14u+mute_keys[k],!bb53_mute[k]);',self.s776)
        self.assertIn('fm1_led_key(14u+9u,!bb65_muted);',self.s776)
    def test_rec_bright_in_manual_mode(self):
        self.assertIn('(bb430_page==BB430_PAGE_SAMPLER && bb40_manual_armed)',self.s776)
    def test_scan_dwell_not_extended(self):
        self.assertIn('fm1__wait((uint32_t)bb64_led_dwell_us-half);',self.s776)
        self.assertIn('bb872_led_column(p);',self.s776)
        self.assertNotIn('fm1__wait(bb64_led_dwell_us);\n        bb872_led_column(p);',self.s776)
    def test_no_new_dsp_or_project_sync_changes(self):
        import difflib
        diff='\n'.join(difflib.unified_diff(self.s775.splitlines(),self.s776.splitlines()))
        for word in ('bb87_normal_target','bb87_music_sample','bb72_project_sync','bb77_ring[', 'bb78_output_mix'):
            self.assertNotIn('+'+word,diff)
    def test_importable_builder(self):
        text=(TOOLS/'build_beta872_chop_led.py').read_text()
        self.assertIn('b871.main()',text)
        self.assertIn('carry.SOURCE_ID=TARGET',text)
        self.assertIn('finally:',text)
        self.assertIn('stage.run_parent_transform',text)
    def test_compiler_memory_gates_unchanged(self):
        report=(ROOT/'scripts/report-beta872-resources.py').read_text()
        self.assertIn('extract_gate(e.__traceback__)',report)
        self.assertIn('memory/headroom constraints violated',report)
        self.assertNotIn('MIN_FREE_APP=',report)
    def test_native_led_duty(self):
        cc='cc'
        a=self.s776.index('static void bb872_led_column(uint32_t p)')
        b=self.s776.index('static void bb64_input_scan(void)',a)
        func=self.s776[a:b]
        code='''#include <stdint.h>\n#include <assert.h>\n#define FM1_NCOL 4\nstatic uint16_t fm1_led[FM1_NCOL]={3,7,1,0};\nstatic uint16_t bb872_dim_mask[FM1_NCOL]={2,0,1,0};\nstatic uint8_t bb64_led_dwell_us=40;\nstatic unsigned on[16],elapsed,mask;\nstatic void fm1__led_lines(uint32_t v){mask=v;}\nstatic void fm1__wait(uint32_t n){for(unsigned bit=0;bit<16;bit++)if(mask&(1u<<bit))on[bit]+=n;elapsed+=n;}\n''' +func+ '''\nint main(void){
bb872_led_column(0);assert(elapsed==40&&on[0]==40&&on[1]==20);
elapsed=0;for(unsigned i=0;i<16;i++)on[i]=0;
bb872_led_column(1);assert(elapsed==40&&on[0]==40&&on[1]==40&&on[2]==40);
elapsed=0;for(unsigned i=0;i<16;i++)on[i]=0;
bb872_led_column(2);assert(elapsed==40&&on[0]==20);
return 0;}'''
        self.compile_run(code,cc)
    def test_native_seq_rejects_stale_other_track_and_current(self):
        a=self.s776.index('static __attribute__((noinline,used)) void bb430_seq_trigger_sampler(')
        b=self.s776.index('static const char BB48_SEQ_MARKER',a)
        fn=self.s776[a:b]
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

    @staticmethod
    def compile_run(code,cc):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/'test.c').write_text(code)
            c=subprocess.run([cc,'-std=c11','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',str(p/'test.c'),'-o',str(p/'test')],capture_output=True,text=True)
            if c.returncode:raise AssertionError('native compile failed: '+c.stderr)
            r=subprocess.run([str(p/'test')],capture_output=True,text=True)
            if r.returncode:raise AssertionError('native test failed: '+r.stderr)

if __name__=='__main__':unittest.main()
