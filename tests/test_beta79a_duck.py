"""FM-1_764 Beta 7.9A: source-pinned stage A ducking and native signal checks."""
from __future__ import annotations
import importlib.util, subprocess, tempfile, unittest, re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CTL=ROOT/'hardware/ac791n/tools/beta79a_duck_controls.py'
BASE=ROOT/'hardware/ac791n/baselines/bboy_fm763_source.c'
sp=importlib.util.spec_from_file_location('bb79a_duck',CTL)
mod=importlib.util.module_from_spec(sp);sp.loader.exec_module(mod)

def native(main):
    text='''#include <stdint.h>
#include <assert.h>
#define BB_SAMPLE_PAD_COUNT 16u
static uint8_t bb74_duck[6],bb74_duck_source,bb74_duck_attack=10u,bb74_duck_release=120u;
'''+mod.DSP+'\n'+mod.CHANGES[-1][1]+'\n'+main
    with tempfile.TemporaryDirectory() as temp:
        t=Path(temp);s=t/'test.c';exe=t/'test';s.write_text(text)
        proc=subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-Wno-unused-function',str(s),'-o',str(exe)],capture_output=True,text=True)
        if proc.returncode:raise AssertionError(proc.stderr)
        proc=subprocess.run([str(exe)],capture_output=True,text=True,timeout=20)
        if proc.returncode:raise AssertionError(proc.stdout+' '+proc.stderr)
        # Prohibit any 64-bit divisions of the type that broke Beta 7.8.
        proc=subprocess.run(['clang','-O2','-S','-emit-llvm',str(s),'-o','-'],capture_output=True,text=True)
        if proc.returncode==0 and re.search(r'\b(?:udiv|sdiv) i64\b',proc.stdout):
            raise AssertionError('Forbidden 64-bit variable division')

class Beta79ADuck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent=BASE.read_text()
        cls.child=mod.patch(cls.parent)
    def test_01_exact_audited_parent_sha(self):
        self.assertEqual(mod.sha(self.parent),mod.PARENT_SHA)
    def test_02_reversible(self):
        self.assertEqual(mod.shadow(self.child),self.parent)
        self.assertEqual(self.child.count(mod.MARKER),1)
    def test_03_parent_immutability(self):
        self.assertRaisesRegex(ValueError,'FM-1_763',mod.patch,self.parent+'x')
    def test_04_anchors(self):
        self.assertEqual(len(mod.CHANGES),5)
        for old,new in mod.CHANGES:
            self.assertEqual(self.parent.count(old),1)
            self.assertEqual(self.child.count(new),1)
    def test_05_actual_input_output_routing(self):
        for token in ('bb79_on_pad_trigger(pad);','bb79_frame_start();\n            bb77_delay_begin();','bb77_delay_tap_bus(channel,bb79_channel_bus(channel,','BB432_DRUM_KEY_TO_PAD[bb74_duck_source]'):
            self.assertIn(token,self.child)
    def test_06_no_changes_to_dsp_or_storage(self):
        for token in ('static uint8_t bb77_ring[BB77_RING]','BB78 UPPER KEY AUDIO REPEAT 763','BB77 SHARED FX1 ULAW DELAY 762','BB761 ADAPTIVE CRUSH LEVEL 760','fl_erase(', 'fl_prog_ram(', 'ota_commit(', '#include "bb72_project_sync.c"'):
            self.assertEqual(self.parent.count(token),self.child.count(token))
    def test_07_comp_controls_intentionally_ui_only(self):
        self.assertNotIn('bb79_master_bus',mod.DSP)
        self.assertNotIn('bb79_comp_target',mod.DSP)
        self.assertIn('COMP DSP deliberately DEFERRED',(ROOT/'hardware/ac791n/tools/build_beta79a_duck.py').read_text())
    def test_08_native_zero_duck_exact_bypass(self):
        native('''int main(void){
          for(uint32_t c=0;c<6;c++)for(int i=-9;i<=9;i++){
           int64_t x=(int64_t)i*1177777;
           assert(bb79_channel_bus(c,x)==x);
          }
          bb79_on_pad_trigger(7u);
          for(int j=0;j<100;j++)bb79_frame_start();
          assert(bb79_channel_bus(0u,1234567LL)==1234567LL);
          return 0;
        }''')
    def test_09_native_selected_pad_translation(self):
        native('''int main(void){
          bb79_on_pad_trigger(0u);assert(bb79_trigger==0u);
          bb79_on_pad_trigger(7u);assert(bb79_trigger==1u);
          bb79_trigger=0u;bb74_duck_source=1u;
          bb79_on_pad_trigger(7u);assert(bb79_trigger==0u);
          bb79_on_pad_trigger(6u);assert(bb79_trigger==1u);
          bb79_trigger=0u;bb74_duck_source=15u;
          bb79_on_pad_trigger(15u);assert(bb79_trigger==1u);
          return 0;
        }''')
    def test_10_native_real_duck_and_recovery(self):
        native('''int main(void){
          bb74_duck[5]=100u;
          bb79_on_pad_trigger(7u);
          int64_t src=2000000LL;
          for(int j=0;j<800;j++){bb79_frame_start();(void)bb79_channel_bus(5u,src);}
          assert(bb79_env>0u);
          assert(bb79_channel_bus(5u,src)<src);
          assert(bb79_channel_bus(3u,src)==src);
          for(int j=0;j<64*3500;j++)bb79_frame_start();
          assert(bb79_env==0u);
          assert(bb79_channel_bus(5u,src)==src);
          return 0;
        }''')
    def test_11_native_zero_attack_and_retrigger(self):
        native('''int main(void){
          bb74_duck_attack=0u;bb74_duck[0]=100u;
          bb79_on_pad_trigger(7u);
          for(int j=0;j<64;j++)bb79_frame_start();
          assert(bb79_channel_bus(0u,5000000LL)<2000000LL);
          bb79_on_pad_trigger(7u);
          for(int j=0;j<64;j++)bb79_frame_start();
          assert(bb79_channel_bus(0u,5000000LL)<2000000LL);
          return 0;
        }''')
    def test_12_native_attack_control_and_release_range(self):
        native('''int main(void){
          bb74_duck_attack=250u;bb74_duck_release=250u;bb74_duck[1]=100u;
          bb79_on_pad_trigger(7u);
          for(int j=0;j<64;j++)bb79_frame_start();
          assert(bb79_env>0u && bb79_env<4000u);
          for(int j=0;j<64*500;j++)bb79_frame_start();
          assert(bb79_env<32768u);
          for(int j=0;j<64*6000;j++)bb79_frame_start();
          assert(bb79_env==0u);
          return 0;
        }''')
    def test_13_no_new_audio_ring_and_unsigned_safe(self):
        self.assertNotIn('static uint8_t bb79_ring',mod.DSP)
        self.assertNotIn('int64_t bb79_master_bus',mod.DSP)
        self.assertNotIn('malloc(',mod.DSP)
    def test_14_resource_guard_retained(self):
        report=(ROOT/'scripts/report-beta79a-resources.py').read_text()
        self.assertIn('memory/headroom constraints violated',report)
        self.assertIn('extract_gate(e.__traceback__)',report)
        self.assertNotIn('MIN_FREE_APP=',report)
    def test_15_builder_pins_763_and_requires_audit(self):
        script=(ROOT/'hardware/ac791n/tools/build_beta79a_duck.py').read_text()
        for x in ('PIN_763','comp.PARENT_SHA','comp.shadow(src764)','REVIEW_ONLY','parent.main()'):
            self.assertIn(x,script)
    def test_16_shell_four_command_flow(self):
        shell=(ROOT/'scripts/build-beta79a-duck-macos.sh').read_text()
        self.assertIn('set -euo pipefail',shell)
        self.assertIn('report-beta79a-resources.py',shell)

if __name__=='__main__':unittest.main()
