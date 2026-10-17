"""Beta 7.4 UI foundation: reversibility, protected behaviours, native key tests."""
from __future__ import annotations
import importlib.util,re,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CTL=ROOT/'hardware/ac791n/tools/beta74_fx_ui_controls.py'
PINNED=ROOT/'hardware/ac791n/baselines/bboy_fm754_source.c'
spec=importlib.util.spec_from_file_location('bb74',CTL)
ctl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctl)

def function(src: str,signature: str)->str:
    m=re.search(re.escape(signature)+r'\s*\{',src)
    if not m:raise AssertionError('Function not found: '+signature)
    begin=src.index('{',m.start());depth=0
    for i in range(begin,len(src)):
        if src[i]=='{':depth+=1
        elif src[i]=='}':
            depth-=1
            if depth==0:return src[m.start():i+1]
    raise AssertionError('Unbalanced function: '+signature)

def run_c(src: str):
    with tempfile.TemporaryDirectory(prefix='bb74_ui_native_') as dirname:
        p=Path(dirname)/'test.c'; exe=Path(dirname)/'native_test';p.write_text(src)
        c=subprocess.run(['cc','-std=c11','-O0','-Wall','-Wextra','-Werror',str(p),'-o',str(exe)],capture_output=True,text=True)
        if c.returncode:raise AssertionError('Native compile failed:\n'+c.stdout+c.stderr)
        r=subprocess.run([str(exe)],capture_output=True,text=True)
        if r.returncode:raise AssertionError('Native runtime failed:\n'+r.stdout+r.stderr)

class FxUi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=PINNED.read_text();cls.new=ctl.patch(cls.old)
    def test_01_pinned_754_and_reversible_755(self):
        self.assertEqual(ctl.sha(self.old),ctl.PARENT_SHA)
        self.assertEqual(ctl.shadow(self.new),self.old)
        self.assertEqual(self.new.count(ctl.MARKER),1)
        with self.assertRaisesRegex(ValueError,'audited FM-1_754'):
            ctl.patch(self.old+'\n')
    def test_02_no_unintended_arps_or_sequencer_changes(self):
        for sign in ('static void bb430_seq_keys(uint32_t notes)',
                     'static void bb440_cycle_rec_mode(void)',
                     'static void bb66_buttons(uint32_t p,uint32_t r,uint32_t now)',
                     'static uint32_t bb65_arp_pick(uint32_t held)',
                     'static void bb430_route_keys(uint32_t notes)'):
            self.assertEqual(function(self.new,sign),function(self.old,sign),sign)
        for marker in ('BB731 DRUM SELECT FIRST 754','BB73 STEP ARM ARP WAIT SAFE 753',
                       '#include "bb72_project_sync.c"','#include "bb721_arp_bridge.c"'):
            self.assertEqual(self.new.count(marker),self.old.count(marker),marker)
    def test_03_no_new_audio_code_or_flash_writes(self):
        for signature in ('static inline int32_t bb53_gain_i32(int32_t input,uint32_t channel)',
                          'static int32_t bb_sample_mix_one(int32_t synth)',
                          'static void bb52_init(void)'):
            # bb52_init is a forward declaration, not necessarily a definition here.
            if signature.endswith(';'):continue
            self.assertEqual(function(self.new,signature),function(self.old,signature))
        for tok in ('fl_erase(', 'ota_prog(', 'fl_prog(', 'flash_write(', 'flash_erase('):
            self.assertEqual(self.new.count(tok),self.old.count(tok),tok)
        for tok in ('FM-1_754','BB74 MIXER FX UI FOUNDATION 755'):
            if tok.startswith('FM-1_'):self.assertEqual(self.new.count(tok),0)
    def test_04_button_routing_and_preexisting_apply_q(self):
        new=function(self.new,'static void bb430_handle_buttons(uint32_t notes)')
        self.assertIn('bb430_page!=BB430_PAGE_HOME && bb430_page!=BB430_PAGE_SEQ',new)
        self.assertIn('bb430_page!=BB65_PAGE_BASS_SEQ',new)
        self.assertIn('bb440_quantize_current()',new)
        self.assertIn('bb431_edit_current(notes)',new)
        self.assertIn('bb440_cycle_rec_mode()',new)
        self.assertIn('bb74_fx_press(notes);return;',new)
        self.assertIn('if(bb430_page==BB430_PAGE_MIXER)',new)
        self.assertIn('bb74_layer=BB74_MASTER;',new)
    def test_05_native_quick_return_and_upper_key_repeat_model(self):
        fx=function(self.new,'static void bb74_fx_press(uint32_t notes)')
        keys=function(self.new,'static void bb53_mixer_keys(uint32_t notes)')
        src=r'''
#include <stdint.h>
#include <assert.h>
#define BB430_PAGE_MIXER 4u
#define BB430_PAGE_SYNTH 2u
#define BB74_LEVEL 0u
#define BB74_FILTER 1u
#define BB74_COMP 2u
#define BB74_DUCK 3u
#define BB74_DELAY 4u
#define BB74_CRUSH 5u
#define BB74_MASTER 6u
static uint8_t bb74_layer,bb74_fx_active,bb74_fx_return_page,bb74_fx_return_layer;
static uint8_t bb74_return_env,bb74_return_lfo,bb74_return_edit,bb74_repeat_div;
static uint8_t bb690_open,bb686_page,bb691_open,bb430_page;
static uint8_t bb53_mute[5],bb65_muted;
static uint32_t bb53_mixer_prev,dirty;
static void bb903_mark_full(void){dirty++;}
static void bb430_mark_page(void){dirty++;}
static void bb430_silence_input_edges(uint32_t held){(void)held;}
''' + fx+'\n'+keys+r'''
static void release(void){bb53_mixer_keys(0u);}
int main(void){
  /* Instrument overlay must return through FX1, FX2, previous exact page. */
  bb430_page=BB430_PAGE_SYNTH;bb690_open=1u;bb686_page=2u;bb691_open=1u;
  bb74_fx_press(0u);assert(bb430_page==BB430_PAGE_MIXER);
  assert(bb74_layer==BB74_DELAY && bb74_fx_active);
  assert(!bb690_open && !bb686_page && !bb691_open);
  bb74_fx_press(0u);assert(bb74_layer==BB74_CRUSH);
  bb74_fx_press(0u);assert(bb430_page==BB430_PAGE_SYNTH && !bb74_fx_active);
  assert(bb690_open==1u && bb686_page==2u && bb691_open==1u);
  bb430_page=BB430_PAGE_MIXER;bb74_layer=BB74_FILTER;
  bb74_fx_press(0u);bb74_fx_press(0u);bb74_fx_press(0u);
  assert(bb430_page==BB430_PAGE_MIXER && bb74_layer==BB74_FILTER);
  /* Six mutes low, beat repeat high, no conflicts even when both hands active. */
  release();bb53_mixer_keys(1u<<0);assert(bb53_mute[0]==1u);
  release();bb53_mixer_keys(1u<<9);assert(bb65_muted==1u);
  release();bb53_mixer_keys((1u<<0)|(1u<<21));
  assert(bb74_repeat_div==1u && bb53_mute[0]==0u);
  bb53_mixer_keys((1u<<0)|(1u<<21)|(1u<<24));assert(bb74_repeat_div==3u);
  bb53_mixer_keys((1u<<0)|(1u<<21));assert(bb74_repeat_div==1u);
  bb53_mixer_keys(1u<<0);assert(bb74_repeat_div==0u);
  release();bb53_mixer_keys(1u<<26);assert(bb74_repeat_div==4u);
  release();assert(bb74_repeat_div==0u);
  assert(dirty>0u);return 0;
}
'''
        run_c(src)
    def test_06_mixer_six_channels_and_momentary_keys(self):
        controls=function(self.new,'static void bb53_mixer_controls(void)')
        self.assertIn('BB40_ENC_SELECT,BB40_ENC_ALGORITHM',controls)
        self.assertIn('bb65_level',controls)
        self.assertIn('bb74_filter[c]',controls)
        self.assertIn('bb74_crush[c]',controls)
        keys=function(self.new,'static void bb53_mixer_keys(uint32_t notes)')
        self.assertIn('{21u,23u,24u,26u}',keys)
        self.assertIn('{0u,2u,4u,6u,7u}',keys)
        self.assertIn('bb74_repeat_div=held',keys)
    def test_08_launcher_forwards_required_firmware_references(self):
        launcher = (ROOT/'scripts/build-beta74-fx-ui-macos.sh').read_text()
        invocation = 'python3 hardware/ac791n/tools/build_beta74_fx_ui.py --stock "$STOCK" --reference998 "$REF998" --reference999 "$REF999"'
        self.assertEqual(launcher.count(invocation), 1)
        syntax = subprocess.run(['bash','-n',str(ROOT/'scripts/build-beta74-fx-ui-macos.sh')], capture_output=True,text=True)
        self.assertEqual(syntax.returncode, 0, syntax.stderr)

    def test_07_overlay_and_project_format_unmodified(self):
        for include in ('#include "bb71_stage_d.c"',
                        '#include "bb72_project_sync.c"',
                        '#include "bb71_project_format.h"'):
            self.assertEqual(self.new.count(include),self.old.count(include))
        self.assertEqual(self.new.count('BB71_MAX_RECORD'),self.old.count('BB71_MAX_RECORD'))

if __name__=='__main__':unittest.main()
