"""Beta690 ENV source/parity checks, compiler envelope smoke tests."""
from __future__ import annotations
import unittest,sys,shutil,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'hardware/ac791n/tools'),str(ROOT/'tests')]
import beta690_env as env
import test_beta689_bass_bank as b689

BASE_STOP='''static void bb65_stop_note(void)
{
    if(bb65_active_note!=BB65_NONE)bb_msfa_voice_keyup(&bb65_voice);
    bb65_active_note=BB65_NONE;
}'''

def fixture():
    source=b689.p.patch(b689.fixture())
    # Earlier lightweight fixtures omit the full six-voice summation loop.
    anchor='            {int64_t bass=(int64_t)bb689_bass_soft_attack'
    assert source.count(anchor)==1
    source=source.replace(anchor,'            int64_t v=(int64_t)raw[j];\n            bb55_last_sample[j]=raw[j];\n'+anchor,1)
    return source+'\n'+BASE_STOP+'\n'

class SharedEnv(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before=fixture()
        cls.after=env.patch(cls.before)
    def test_marker_and_identity(self):
        env.validate(self.after)
        self.assertNotIn('FM-1_986',self.after)
    def test_preserved_audio_nonenv(self):
        for sig in env.PRESERVE:
            if sig in self.before:
                self.assertEqual(env.cdef(self.before,sig)[2],env.cdef(self.after,sig)[2])
    def test_per_preset_bass_and_poly(self):
        self.assertIn('bb690_bass_adsr[10][4]',self.after)
        self.assertIn('bb690_apply(raw[j],j)',env.cdef(self.after,env.AUDIO)[2])
        self.assertIn('bb55_last_sample[j]=bb690_voice[j].bypass?raw[j]:(int32_t)v;',env.cdef(self.after,env.AUDIO)[2])
        self.assertIn('bb690_apply(bb689_bass_soft_attack(',env.cdef(self.after,env.AUDIO)[2])
    def test_genuine_4_knob_ui(self):
        self.assertIn('BB690_BTN_ENV 4u',self.after)
        for x in ('BB40_ENC_K1','BB40_ENC_K2','BB40_ENC_K3','BB40_ENC_K4'):
            self.assertIn(x,env.cdef(self.after,'static void bb690_controls(void)')[2])
    def test_conservative_neutral_defaults(self):
        self.assertIn('bb690_fm_adsr[4]={0u,0u,100u,0u}',self.after)
        self.assertEqual(self.after.count('{0u,0u,100u,0u}'),11)
    def test_preserve_source_payloads(self):
        for sig in (env.PRESERVE[0],env.PRESERVE[1],env.PRESERVE[2],
                    'static void bb687_print_note(uint32_t key,uint32_t tick,uint32_t rate)'):
            if sig in self.before:
                self.assertEqual(env.cdef(self.before,sig)[2],env.cdef(self.after,sig)[2])
    def test_idempotence_failclosed(self):
        with self.assertRaises(SystemExit):env.patch(self.after)
    def test_edited_dsp_guard_failclosed(self):
        damaged=self.before.replace('s=bb_sample_mix_one(s);','s=broken_mix_one(s);',1)
        with self.assertRaises(SystemExit):env.patch(damaged)
    def test_core_compiled_with_real_state_math(self):
        if not shutil.which('clang') and not shutil.which('gcc'):self.skipTest('C compiler unavailable')
        # Compile envelope core unchanged, with only the FM device state stubbed.
        code='''#include <stdint.h>
#include <assert.h>
#define BB_MSFA_OUTPUT_SHIFT 0
static uint8_t bb65_preset;
static uint8_t bb55_key[6]={255,255,255,255,255,255};
'''+env.RUNTIME+'''
int main(void){
  unsigned j;
  bb690_open=1;bb690_target=1;assert(bb690_open && bb690_target);
  for(j=0;j<BB690_VOICES;j++){bb690_voice[j].bypass=1u;bb690_voice[j].level=32768u;}
  assert(bb690_apply(12345,0u)==12345); /* default genuinely transparent */
  bb690_bass_adsr[0][0]=5;bb690_bass_adsr[0][1]=10;
  bb690_bass_adsr[0][2]=40;bb690_bass_adsr[0][3]=25;
  bb690_note_on(6u);
  assert(bb690_apply(12345,6u)==0);
  for(j=0;j<300;j++)bb690_tick_voice(6u);
  assert(bb690_voice[6].stage==BB690_SUSTAIN);
  assert(bb690_apply(10000,6u)>3950 && bb690_apply(10000,6u)<4050);
  bb690_note_off(6u);
  for(j=0;j<1000;j++)bb690_tick_voice(6u);
  assert(bb690_apply(12345,6u)==0);
  bb690_fm_adsr[0]=2;bb55_key[0]=1u;bb690_fm_voice_sync();
  assert(bb690_voice[0].bypass==0u);
  bb55_key[0]=255u;bb690_fm_voice_sync();
  for(j=0;j<8;j++)bb690_tick_voice(0u);
  assert(bb690_voice[0].stage==BB690_OFF);
  return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/'env.c').write_text(code)
            compiler=shutil.which('clang') or shutil.which('gcc')
            run=subprocess.run([compiler,'-std=c11','-Os','-Wall','-Werror','-Wno-unused-function',str(p/'env.c'),'-o',str(p/'env')],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr)
            result=subprocess.run([str(p/'env')],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)

if __name__=='__main__':unittest.main()
