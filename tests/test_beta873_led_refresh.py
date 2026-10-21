"""FM-1_777 source preservation, reversible transforms and native LED timing.
Never accesses chipset, MIDI, physical flash, USB or audio device.
"""
import hashlib, importlib.util, re, subprocess, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
BASE=ROOT/'hardware/ac791n/baselines/bboy_fm773_source.c'

def load(name):
    spec=importlib.util.spec_from_file_location(name,TOOLS/(name+'.py'))
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

class Beta873LEDTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c871=load('beta871_comp_punch_controls')
        cls.c872=load('beta872_chop_led_controls')
        cls.c873=load('beta873_led_heartbeat_controls')
        cls.s773=BASE.read_text()
        cls.s775=cls.c871.patch(cls.s773)
        cls.s776=cls.c872.patch(cls.s775)
        cls.s777=cls.c873.patch(cls.s776)

    def test_exact_parent_sha(self):
        self.assertEqual(self.c873.sha(self.s776),self.c873.PARENT_SHA)

    def test_exact_target_sha(self):
        self.assertEqual(self.c873.sha(self.s777),self.c873.TARGET_SHA)

    def test_reverse_777_to_776(self):
        self.assertEqual(self.c873.shadow(self.s777),self.s776)

    def test_reverse_777_to_773(self):
        self.assertEqual(self.c871.shadow(self.c872.shadow(self.c873.shadow(self.s777))),self.s773)

    def test_reject_wrong_source(self):
        with self.assertRaisesRegex(ValueError,'expected independently audited'):
            self.c873.patch(self.s775)

    def test_reject_mutated_target(self):
        with self.assertRaisesRegex(ValueError,'unverified'):
            self.c873.shadow(self.s777+' ')

    def test_edits_only_one_occurrence(self):
        self.assertEqual(len(self.c873.EDITS),5)
        for a,b,label in self.c873.EDITS:
            self.assertEqual(self.s776.count(a),1,label)
            self.assertEqual(self.s777.count(b),1,label)

    def test_fm1_776_musical_behaviour_preserved(self):
        for marker in ('bb87_process(&music,&drums);', 's=bb40_preview_mix_one(s);',
                       'bb78_output_mix((int64_t)s)', 'bb430_seq_trigger_sampler(',
                       'if(chop>=bb40_active_slices)return;',
                       'bb40_active_slices=1u;',
                       'fm1_led_key(14u+mute_keys[k],!bb53_mute[k]);',
                       'static const char BB64_MARKER',
                       '#define BBOY_PERFORMANCE_GAP_READ_DISABLED 1'):
            self.assertIn(marker,self.s777,marker)
        self.assertEqual(self.s777.count('bb87_process(&music,&drums);'),self.s776.count('bb87_process(&music,&drums);'))
        self.assertEqual(self.s777.count('bb430_set_leds();'),self.s776.count('bb430_set_leds();'))

    def test_fixed_dwell_no_beat_dependent_adaptation(self):
        self.assertIn('static const uint8_t bb64_led_dwell_us=40u;',self.s777)
        self.assertNotIn('static uint32_t bb64_led_dwell(',self.s777)
        self.assertNotIn('bb64_scan_frame_us',self.s777)
        self.assertNotIn('bb64_scan_start',self.s777)
        self.assertIn('fm1__wait((uint32_t)bb64_led_dwell_us-half);',self.s777)

    def test_led_only_refresh_gated_by_audio_pending(self):
        heartbeat=self.s777.split('static void bb777_led_heartbeat(void)\n{',1)[1].split('\n}',1)[0]
        self.assertIn('if(!bb_audio_started || bb777_scan_busy)return;',heartbeat)
        self.assertIn('BB777_LED_GAP_US*FM1_TICKS_PER_US',heartbeat)
        self.assertIn('if(bb_audio_pending()&BB_AUDIO_HALF)return;',heartbeat)
        self.assertIn('bb777_matrix_scan(0u);',heartbeat)
        self.assertNotIn('fm1__frame()',heartbeat)

    def test_normal_input_scan_still_commits_frame(self):
        self.assertIn('if(sample_keys)fm1_in.raw[p]=(uint8_t)fm1__rows();',self.s777)
        self.assertIn('if(sample_keys)fm1__frame();',self.s777)
        self.assertIn('bb777_matrix_scan(1u);',self.s777)
        self.assertEqual(self.s777.count('bb64_input_scan();'),self.s776.count('bb64_input_scan();'))

    def test_audio_service_uses_heartbeat_only_after_audio(self):
        start=self.s777.index('static __attribute__((noinline,used)) void bb_audio_service(void)')
        end=self.s777.index('/* Two independent note envelopes',start)
        block=self.s777[start:end]
        self.assertIn('if (!(p & BB_AUDIO_HALF)) {bb777_led_heartbeat(); return;}',block)
        self.assertIn('bb_audio_ack_half(); bb_audio_halves++;',block)
        self.assertNotIn('bb_audio_ack_half(); bb_audio_halves++;\n    bb777_led_heartbeat();',block)
        self.assertNotIn('bb777_led_heartbeat();\n    bb_fm_render(',block)

    def test_recovery_keyboard_scanner_untouched(self):
        a=self.s776.split('static int boot_recovery_requested(void)',1)[1].split('static void service_update(void)',1)[0]
        b=self.s777.split('static int boot_recovery_requested(void)',1)[1].split('static void service_update(void)',1)[0]
        self.assertEqual(a,b)
        self.assertIn('fm1_input_scan();',b)

    def test_builder_still_chains_verified_776_and_774_banks(self):
        script=(TOOLS/'build_beta873_led_refresh.py').read_text()
        self.assertIn('stage.run_parent_transform(b872.ctrl,original[2],original[0],s)',script)
        self.assertIn('b872.main()',script)
        self.assertIn('carry.SOURCE_ID=TARGET',script)
        self.assertIn('finally:',script)
        self.assertIn('FM-1_777',script)
        self.assertIn('original_source_id',script)
        self.assertIn('ctrl.TARGET_SHA',script)

    def test_memory_limits_not_relaxed(self):
        report=(ROOT/'scripts/report-beta873-resources.py').read_text()
        self.assertIn('memory/headroom constraints violated',report)
        self.assertIn('extract_gate(e.__traceback__)',report)
        self.assertIn('build_beta873_led_refresh.py',report)
        self.assertNotIn('MIN_FREE_APP=',report)
        self.assertNotIn('MAX_RAM_DATA=',report)

    def test_nested_builder_stage_order_and_restoration(self):
        # Exercise the REAL FM-1_777 builder wrapper with stubbed inherited
        # builds so no toolchain, image or flash action is ever run.
        import sys,types,zipfile
        from unittest.mock import patch as mock_patch
        fake_parent=types.ModuleType('build_beta872_chop_led')
        fake_parent.ctrl=self.c872
        fake_parent.TARGET='FM-1_776'
        fake_parent.CANDIDATE=Path('/test/776.fwsc')
        fake_parent.REPORT=Path('/test/report.txt')
        fake_parent.PREFLIGHT=Path('/test/preflight.txt')
        fake_parent.BUNDLE=Path('/test/bundle.zip')
        fake_carry=types.ModuleType('beta871_sample_carry')
        fake_carry.SOURCE_ID='FM-1_776'
        stage=load('beta871_stage_order')
        previous=(fake_parent.ctrl.patch,fake_parent.ctrl.shadow,fake_parent.ctrl.TARGET_SHA)
        source_id=fake_carry.SOURCE_ID
        target=self.c873
        builder=None
        def fake_parent_build():
            self.assertEqual(fake_carry.SOURCE_ID,'FM-1_777')
            self.assertEqual(fake_parent.ctrl.TARGET_SHA,target.TARGET_SHA)
            self.assertEqual(fake_parent.ctrl.patch(self.s775),self.s777)
            self.assertEqual(fake_parent.ctrl.shadow(self.s777),self.s775)
            builder.CANDIDATE.write_bytes(b'REVIEW ONLY - NOT FLASHABLE')
            builder.REPORT.write_text('Generated stronger compressor source SHA: '+target.TARGET_SHA)
            with zipfile.ZipFile(builder.BUNDLE,'w') as z:
                z.writestr('TEST_ONLY.txt','stub')
        fake_parent.main=fake_parent_build
        fake_imports={'build_beta872_chop_led':fake_parent,
                      'beta871_stage_order':stage,
                      'beta871_sample_carry':fake_carry,
                      'beta873_led_heartbeat_controls':self.c873}
        with mock_patch.dict(sys.modules,fake_imports):
            builder=load('build_beta873_led_refresh')
            with tempfile.TemporaryDirectory() as d:
                out=Path(d)
                paths={'CANDIDATE':out/'test.fwsc','REPORT':out/'test_report.txt',
                       'PREFLIGHT':out/'test_preflight.txt','BUNDLE':out/'test_bundle.zip'}
                with mock_patch.multiple(builder,**paths):
                    builder.main()
                    with zipfile.ZipFile(paths['BUNDLE']) as z:
                        self.assertIn('build_beta873_led_refresh.py',z.namelist())
                        self.assertIn('beta873_led_heartbeat_controls.py',z.namelist())
        self.assertEqual((fake_parent.ctrl.patch,fake_parent.ctrl.shadow,fake_parent.ctrl.TARGET_SHA),previous)
        self.assertEqual(fake_carry.SOURCE_ID,source_id)

    def test_native_led_only_input_isolation_and_priority(self):
        start=self.s777.index('static uint16_t bb872_dim_mask[FM1_NCOL];')
        end=self.s777.index('static void bb65_stop_note(void)',start)
        block=self.s777[start:end]
        code='''#include <stdint.h>
#include <assert.h>
#define FM1_NCOL 4u
#define FM1_SETTLE_US 2u
#define FM1_TICKS_PER_US 1u
#define BB_AUDIO_HALF 0x80u
#define BB777_LED_GAP_US 12000u
static uint8_t bb_audio_started=1u,bb777_scan_busy;
static const uint8_t bb64_led_dwell_us=40u;
static uint32_t bb777_last_scan,ticks=100000u;
static uint8_t pending;
static uint16_t fm1_led[4]={3,7,1,0};
struct {uint8_t raw[4];} fm1_in={{0x77,0x77,0x77,0x77}};
static unsigned words,rows,keys,frames,light,waited;
static uint32_t fm1_ticks(void){return ticks;}
static uint32_t bb_audio_pending(void){return pending;}
static void fm1__sr_word(uint32_t v){(void)v;words++;}
static uint32_t fm1__rows(void){rows++;return 0x35u;}
static void fm1__keys(uint32_t p){(void)p;keys++;}
static void fm1__led_lines(uint32_t v){light=v;}
static void fm1__wait(uint32_t n){waited+=n;ticks+=n;}
static void fm1__frame(void){frames++;}
''' + block + '''
int main(void){
    bb777_last_scan=ticks;
    bb777_led_heartbeat(); assert(words==0u);
    ticks+=12000u; pending=BB_AUDIO_HALF;
    bb777_led_heartbeat();assert(words==0u); /* priority to audio */
    pending=0u;
    bb777_led_heartbeat();assert(words==4u && keys==4u && rows==0u && frames==0u);
    assert(fm1_in.raw[0]==0x77u && waited==4u*(FM1_SETTLE_US+40u));
    assert(!bb777_scan_busy && light==0u);
    bb777_led_heartbeat();assert(words==4u); /* no immediate duplicate scan */
    ticks+=12000u;
    bb777_scan_busy=1u;bb777_led_heartbeat();assert(words==4u);bb777_scan_busy=0u;
    bb64_input_scan();assert(words==8u && rows==4u && frames==1u);
    assert(fm1_in.raw[0]==0x35u && fm1_in.raw[3]==0x35u);
    bb_audio_started=0u;ticks+=12000u;
    bb777_led_heartbeat();assert(words==8u); /* inactive audio -> no heartbeat */
    return 0;
}
'''
        self.compile_run(code)

    def test_native_led_duty_full_and_half(self):
        start=self.s777.index('static void bb872_led_column(uint32_t p)')
        end=self.s777.index('/* One shared GPIO/shift-register scan.',start)
        fn=self.s777[start:end]
        code='''#include <stdint.h>
#include <assert.h>
#define FM1_NCOL 4
static uint16_t fm1_led[4]={3,7,1,0};
static uint16_t bb872_dim_mask[4]={2,0,1,0};
static const uint8_t bb64_led_dwell_us=40;
static uint32_t on[4],elapsed,lines;
static void fm1__led_lines(uint32_t v){lines=v;}
static void fm1__wait(uint32_t n){elapsed+=n;for(unsigned i=0;i<4;i++)if(lines&(1u<<i))on[i]+=n;}
''' +fn+ '''
int main(void){
    bb872_led_column(0);assert(elapsed==40u && on[0]==40u && on[1]==20u);
    elapsed=0;for(unsigned i=0;i<4;i++)on[i]=0;
    bb872_led_column(1);assert(elapsed==40u && on[0]==40u && on[1]==40u && on[2]==40u);
    return 0;
}
'''
        self.compile_run(code)

    @staticmethod
    def compile_run(code):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'test.c').write_text(code)
            r=subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',str(p/'test.c'),'-o',str(p/'test')],capture_output=True,text=True)
            if r.returncode:raise AssertionError(r.stderr)
            r=subprocess.run([str(p/'test')],capture_output=True,text=True)
            if r.returncode:raise AssertionError(r.stderr)

if __name__=='__main__':unittest.main()
