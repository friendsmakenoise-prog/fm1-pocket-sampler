"""Beta 7.9 / FM-1_764: pinned compiler/regression tests for compression/duck."""
from __future__ import annotations
import importlib.util,re,subprocess,tempfile,unittest,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CTL=ROOT/'hardware/ac791n/tools/beta79_comp_duck_controls.py'
PIN=ROOT/'hardware/ac791n/baselines/bboy_fm763_source.c'
spec=importlib.util.spec_from_file_location('bb79_comp_duck',CTL)
ctl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctl)

def native(program,ir=False):
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp)/'unit.c';bin=Path(temp)/'unit';p.write_text(program)
        cc=subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-Wno-unused-function',str(p),'-o',str(bin)],capture_output=True,text=True)
        if cc.returncode:raise AssertionError('Native C compile failed: '+cc.stderr)
        run=subprocess.run([str(bin)],capture_output=True,text=True,timeout=20)
        if run.returncode:raise AssertionError('Native C execution failed: '+run.stdout+' '+run.stderr)
        if ir and shutil.which('clang'):
            output=subprocess.run(['clang','-std=c11','-O2','-S','-emit-llvm',str(p),'-o','-'],capture_output=True,text=True)
            if output.returncode:raise AssertionError('Clang LLVM compile failed: '+output.stderr)
            # No variable 64-bit division: this triggered missing JieLi __divdi3.
            illegal=re.findall(r'\b(?:sdiv|udiv) i64\b',output.stdout)
            if illegal:raise AssertionError('64-bit division survives in compiler output')

def code_with_tests(test):
    return r'''#include <stdint.h>
#include <assert.h>
#include <stdio.h>
#define BB_SAMPLE_PAD_COUNT 16u
static uint8_t bb74_comp[6], bb74_duck[6], bb74_master_comp;
static uint8_t bb74_duck_source, bb74_duck_attack=10u, bb74_duck_release=120u;
'''+ctl.DSP+'\n'+ctl.CHANGES[-1][1]+'\n'+test

class CompressorDucking79(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent=PIN.read_text(encoding='utf-8')
        cls.source=ctl.patch(cls.parent)

    def test_01_source_is_exact_hardware_tested_fm763(self):
        self.assertEqual(ctl.sha(self.parent),ctl.PARENT_SHA)
        self.assertRaisesRegex(ValueError,'FM-1_763',ctl.patch,self.parent+' ')

    def test_02_exact_reversible_delta(self):
        self.assertEqual(ctl.shadow(self.source),self.parent)
        self.assertEqual(self.source.count(ctl.MARKER),1)

    def test_03_all_anchors_unique(self):
        self.assertEqual(len(ctl.CHANGES),6)
        for old,new in ctl.CHANGES:
            self.assertEqual(self.parent.count(old),1)
            self.assertEqual(self.source.count(new),1)

    def test_04_expected_routing_pre_delay_and_master_post_repeat(self):
        self.assertIn('bb79_channel_bus(channel,bb76_crush_sample(channel,bb75_filter_bus(channel,input)))',self.source)
        self.assertLess(self.source.index('bb79_channel_bus(channel,bb76_crush_sample'),self.source.index('static void bb79_on_pad_trigger(uint32_t pad)\n{'))
        self.assertIn('bb79_master_bus(echoed)',self.source)
        self.assertIn('bb78_output_mix((int64_t)s)',self.source)

    def test_05_selected_pad_is_actual_hardware_map(self):
        self.assertIn('BB432_DRUM_KEY_TO_PAD[bb74_duck_source]',self.source)
        self.assertIn('{7u,6u,4u,3u,2u,5u,1u,0u,8u,9u,10u,11u,12u,13u,14u,15u}',self.source)
        self.assertIn('bb79_on_pad_trigger(pad);',self.source)
        self.assertEqual(self.source.count('bb79_on_pad_trigger(pad);'),1)

    def test_06_inherited_audio_ring_unchanged(self):
        self.assertEqual(self.source.count('static uint8_t bb77_ring[BB77_RING]'),1)
        self.assertEqual(self.parent.count('static uint8_t bb77_ring[BB77_RING]'),1)
        self.assertNotIn('static uint8_t bb79_ring[',ctl.DSP)
        for label in ('BB78 UPPER KEY AUDIO REPEAT 763','BB77 SHARED FX1 ULAW DELAY 762',
                      'BB761 ADAPTIVE CRUSH LEVEL 760','BB751 BASS LFO DEZIP 758'):
            self.assertEqual(self.source.count(label),self.parent.count(label))

    def test_07_do_not_touch_project_storage_or_flash(self):
        for token in ('fl_erase(', 'fl_prog_ram(', 'ota_commit(', 'malloc(', 'calloc(', '#include "bb72_project_sync.c"'):
            self.assertEqual(self.parent.count(token),self.source.count(token))

    def test_08_no_interrupt_or_instrument_ui_change(self):
        for token in ('bb430_page=BB430_PAGE_MIXER;', 'bb430_silence_input_edges(notes)', 'BB74_DUCK',
                      'bb74_repeat_div=held;', 'bb74_duck_source=(uint8_t)next;', 'bb74_master_comp=(uint8_t)next;'):
            self.assertEqual(self.source.count(token),self.parent.count(token))

    def test_09_blocking_strategy_and_no_64bit_divisions(self):
        self.assertIn('#define BB79_BLOCK 64u',ctl.DSP)
        self.assertIn('bb79_frame_start();\n            bb77_delay_begin();',self.source)
        self.assertNotRegex(ctl.DSP,r'/\s*\(\s*(?:int64_t|uint64_t)')
        self.assertIn('static uint32_t bb79_peak[7],bb79_env[7]',ctl.DSP)

    def test_10_native_exact_bypass(self):
        native(code_with_tests(r'''int main(void){
            for(int c=0;c<6;c++)for(int i=-3;i<=3;i++){
                int64_t s=(int64_t)i*7654321;
                assert(bb79_channel_bus((uint32_t)c,s)==s);
            }
            assert(bb79_master_bus(-9876543LL)==-9876543LL);
            for(int i=0;i<200;i++)bb79_frame_start();
            assert(bb79_channel_bus(5u,1234567)==1234567);
            assert(bb79_master_bus(7654321)==7654321);
            return 0;
        }'''))

    def test_11_native_channel_compression_reduces_peaks(self):
        native(code_with_tests(r'''int main(void){
            bb74_comp[0]=100u;
            int64_t first=bb79_channel_bus(0u,5000000LL);
            for(int t=0;t<100;t++){
                for(int i=0;i<64;i++) {bb79_frame_start();(void)bb79_channel_bus(0u,5000000LL);}
            }
            int64_t later=bb79_channel_bus(0u,5000000LL);
            assert(first==5000000LL);
            assert(later<2500000LL && later>0LL);
            assert(bb79_gain[0]<BB79_UNITY);
            assert(bb79_channel_bus(1u,5000000LL)==5000000LL);
            return 0;
        }'''),True)

    def test_12_native_master_compressor_only_when_enabled(self):
        native(code_with_tests(r'''int main(void){
            bb74_master_comp=100u;
            /* Bright sustained signal: alternating 5M sample steps. */
            for(int i=0;i<12000;i++){
                (void)bb79_master_bus((i&1)?-5000000LL:5000000LL);
                bb79_frame_start();
            }
            assert(bb79_master_bus(5000000LL)<3000000LL);
            bb74_master_comp=0u;
            assert(bb79_master_bus(7000000LL)==7000000LL);
            return 0;
        }'''))

    def test_13_native_duck_responds_correct_pad(self):
        native(code_with_tests(r'''int main(void){
            bb74_duck[5]=90u;bb74_duck_source=0u; /* P01 => internal 7 */
            bb79_on_pad_trigger(0u);assert(bb79_duck_trigger==0u);
            bb79_on_pad_trigger(7u);assert(bb79_duck_trigger==1u);
            for(int i=0;i<20;i++)bb79_update_block();
            assert(bb79_duck_env>0u);
            assert(bb79_channel_bus(5u,2000000LL)<2000000LL);
            assert(bb79_channel_bus(4u,2000000LL)==2000000LL);
            bb74_duck_source=1u; /* P02 => internal 6 */
            bb79_on_pad_trigger(7u);assert(bb79_duck_trigger==0u);
            bb79_on_pad_trigger(6u);assert(bb79_duck_trigger==1u);
            return 0;
        }'''))

    def test_14_native_duck_recovers_and_is_retriggerable(self):
        native(code_with_tests(r'''int main(void){
            bb74_duck[0]=100u;bb74_duck_attack=10u;bb74_duck_release=120u;
            bb79_on_pad_trigger(7u);
            for(int i=0;i<20;i++)bb79_update_block();
            assert(bb79_duck_env>0u);
            uint16_t prev=bb79_duck_env;
            bb79_on_pad_trigger(7u);
            bb79_update_block();
            assert(bb79_duck_env>=prev);
            for(int i=0;i<500;i++)bb79_update_block();
            assert(bb79_duck_env==0u && bb79_duck_stage==0u);
            assert(bb79_channel_bus(0u,1000000LL)==1000000LL);
            return 0;
        }'''))

    def test_15_native_attack_zero_and_release_bounds(self):
        native(code_with_tests(r'''int main(void){
            bb74_duck_source=15u;bb74_duck_attack=0u;bb74_duck_release=40u;
            bb74_duck[1]=100u;
            bb79_on_pad_trigger(15u);bb79_update_block();
            assert(bb79_duck_stage==2u && bb79_duck_env>30000u);
            assert(bb79_channel_bus(1u,1000000LL)<250000LL);
            for(int i=0;i<100;i++)bb79_update_block();
            assert(bb79_duck_env==0u);
            return 0;
        }'''))

    def test_16_native_max_amplitude_no_overflow(self):
        native(code_with_tests(r'''int main(void){
            for(int i=0;i<7;i++){
                uint32_t p=bb79_magnitude(0x7fffffffffffffffLL);
                assert(p==8388607u);
                assert(bb79_magnitude(-0x7fffffffffffffffLL)==8388607u);
                uint16_t g=bb79_comp_target((uint32_t)i,8388607u);
                assert(g==BB79_UNITY);
            }
            bb74_comp[0]=100u;
            assert(bb79_comp_target(0u,8388607u)>0u);
            bb74_master_comp=100u;
            assert(bb79_comp_target(6u,8388607u)>0u);
            return 0;
        }'''),True)

    def test_16a_low_end_detector_is_not_audio_filter(self):
        native(code_with_tests(r'''int main(void){
            /* A settled sustained low-frequency/DC reference must not pump. */
            bb74_master_comp=100u;
            for(int i=0;i<12000;i++){
                assert(bb79_master_bus(4000000LL)>0);
                bb79_frame_start();
            }
            assert(bb79_gain[6]>31000u);
            assert(bb79_master_bus(4000000LL)>3800000LL);
            /* Same level at high frequency: much stronger gain reduction. */
            for(int i=0;i<12000;i++){
                (void)bb79_master_bus((i&1)?-4000000LL:4000000LL);
                bb79_frame_start();
            }
            assert(bb79_gain[6]<23000u);
            assert(bb79_master_bus(4000000LL)<2900000LL);
            return 0;
        }'''),True)

    def test_16b_master_does_not_filter_bass_when_bypassed(self):
        native(code_with_tests(r'''int main(void){
            for(int i=0;i<1000;i++){
                int64_t x=(i&1)?-6000000LL:6000000LL;
                assert(bb79_master_bus(x)==x);
                assert(bb79_channel_bus(4u,x)==x);
                bb79_frame_start();
            }
            assert(bb79_env[4]>0u && bb79_env[6]>0u);
            return 0;
        }'''),True)

    def test_16c_comp_control_has_no_auto_makeup(self):
        native(code_with_tests(r'''int main(void){
            bb74_comp[2]=50u;bb74_master_comp=100u;
            for(uint32_t e=1u;e<=8388607u;e+=31729u){
                assert(bb79_comp_target(2u,e)<=BB79_UNITY);
                assert(bb79_comp_target(6u,e)<=BB79_UNITY);
            }
            return 0;
        }'''),True)

    def test_17_build_script_guardrails(self):
        script=(ROOT/'scripts/build-beta79-comp-duck-macos.sh').read_text()
        for x in ('--stock','--reference998','--reference999','JIELI_TOOLCHAIN'):
            self.assertIn(x,script)
        self.assertIn('set -euo pipefail',script)

    def test_18_builder_pins_parent_chain_and_review_only(self):
        script=(ROOT/'hardware/ac791n/tools/build_beta79_comp_duck.py').read_text()
        for x in ('PIN_763','comp.PARENT_SHA','src764=comp.patch(src763)',
                  'comp.shadow(src764)','comp.MARKER', 'parent.main()', 'REVIEW_ONLY'):
            self.assertIn(x,script)

    def test_19_revision_readme_and_companion_gate(self):
        doc=(ROOT/'docs/Beta79_CompDuck_Readme.md').read_text()
        self.assertIn('FM-1_764',doc)
        self.assertIn('Companion v0.14.14',doc)
        self.assertIn('REVIEW ONLY',doc)

if __name__=='__main__':unittest.main()
