"""FM-1_761 controlled page transition guard: source and native C regressions."""
from pathlib import Path
import importlib.util,re,subprocess,tempfile,unittest
ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'hardware/ac791n/tools/beta762_navigation_gate_controls.py'
spec=importlib.util.spec_from_file_location('bb762',SCRIPT)
ctl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctl)
PIN=ROOT/'hardware/ac791n/baselines/bboy_fm760_source.c'

def extract(src,signature):
    m=re.search(re.escape(signature)+r'\s*\{',src)
    if not m:raise AssertionError('missing function: '+signature)
    start=m.start();brace=src.index('{',start);depth=0
    for pos in range(brace,len(src)):
        if src[pos]=='{':depth+=1
        elif src[pos]=='}':
            depth-=1
            if depth==0:return src[start:pos+1]
    raise AssertionError('unterminated function')

class NavigationVoiceGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent=PIN.read_text();cls.changed=ctl.patch(cls.parent)
    def test_parent_pin_and_reversible(self):
        self.assertEqual(ctl.sha(self.parent),ctl.PARENT_SHA)
        self.assertEqual(ctl.shadow(self.changed),self.parent)
    def test_refuse_unexpected_parent(self):
        with self.assertRaisesRegex(ValueError,'audited'):
            ctl.patch(self.parent+' ')
    def test_unique_compiled_marker(self):
        self.assertEqual(self.changed.count(ctl.MARKER),1)
        self.assertEqual(self.changed.count('static void bb430_silence_input_edges'),1)
    def test_common_page_nav_call_sites_unchanged(self):
        for sig in ('static __attribute__((noinline,used)) void bb430_go_home(uint32_t notes)',
                    'static void bb74_fx_press(uint32_t notes)',
                    'static void bb430_enter_home_selection(uint32_t notes)'):
            self.assertEqual(extract(self.changed,sig),extract(self.parent,sig))
            self.assertIn('bb430_silence_input_edges(notes);',extract(self.changed,sig))
    def test_note_scheduler_unchanged(self):
        for sig in ('static __attribute__((noinline,used)) void bb48_step_play(uint32_t step,uint32_t abs_tick)',
                    'static __attribute__((noinline,used)) void bb430_seq_service(uint32_t now)',
                    'static __attribute__((noinline,used)) void bb47_poly_all_off(uint32_t notes)',
                    'static __attribute__((noinline,used)) void bb48_drive(uint32_t notes)'):
            self.assertEqual(extract(self.changed,sig),extract(self.parent,sig))
    def test_no_new_flash_writes_or_effect_changes(self):
        for marker in ('BB761 ADAPTIVE CRUSH LEVEL 760','BB751', 'BB75', 'BB74'):
            self.assertEqual(self.changed.count(marker),self.parent.count(marker))
        for token in ('fl_erase(', 'ota_prog(', 'fl_prog(', 'flash_write(', 'flash_erase('):
            self.assertEqual(self.changed.count(token),self.parent.count(token))
    def test_native_sequence_voice_preservation(self):
        body=extract(self.changed,'static void bb430_silence_input_edges(uint32_t notes)')
        harness=r'''#include <stdint.h>
#include <assert.h>
#define BB430_DRUM_KEY_MASK 0xffffu
#define BB410_TRACK_KEY_MASK 0xffffu
#define BB_CHOP_KEY_MASK 0xffffu
static uint32_t bb430_seq_prev_notes,bb430_drum_prev_notes,bb410_track_prev_notes,bb_chop_prev_notes,bb40_edit_prev_notes;
static uint32_t bb430_seq_running,bb48_seq_mask,bb48_held_physical,live_held,voices;
static unsigned starts,hard_stops,drives;
static void bb_sample_from_keys(uint32_t n){(void)n;}
static void bb_fm_from_keys(uint32_t n){(void)n;}
static void bb47_poly_all_off(uint32_t n){(void)n;hard_stops++;voices=0;}
static void bb48_drive(uint32_t n){
  uint32_t next=n|bb48_seq_mask;
  starts+=(unsigned)__builtin_popcount(next&~voices);
  voices=next;live_held=n;bb48_held_physical=n;drives++;
}
'''+body+r'''
int main(void){
  bb430_seq_running=1;bb48_seq_mask=(1u<<6);voices=(1u<<6);live_held=(1u<<4);
  bb430_silence_input_edges((1u<<4));
  assert(voices==(1u<<6)&&live_held==0&&starts==0&&hard_stops==0&&drives==1);
  bb430_silence_input_edges(0);
  assert(voices==(1u<<6)&&starts==0&&hard_stops==0&&drives==2);
  bb430_seq_running=0;bb48_seq_mask=0;
  bb430_silence_input_edges(0);
  assert(hard_stops==1&&voices==0);
  return 0;
}
'''
        with tempfile.TemporaryDirectory(prefix='bb762_native_') as td:
            f=Path(td)/'guard.c';exe=Path(td)/'guard';f.write_text(harness)
            compile=subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror',str(f),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(compile.returncode,0,compile.stdout+compile.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stdout+run.stderr)
    def test_launcher_paths_explicit(self):
        launcher=(ROOT/'scripts/build-beta762-navigation-guard-macos.sh').read_text()
        self.assertIn('--stock "$STOCK" --reference998 "$REF998" --reference999 "$REF999"',launcher)
        self.assertIn('JIELI_TOOLCHAIN',launcher)

if __name__=='__main__':unittest.main()
