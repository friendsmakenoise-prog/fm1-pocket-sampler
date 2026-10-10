"""Native controls + source/link fail-closed checks for Beta 6.4.3."""
import ast,shutil,subprocess,tempfile,unittest
from pathlib import Path
P=Path(__file__).resolve().parents[1]/'hardware/ac791n/tools/build_beta643.py'

def lit(name):
 for n in ast.parse(P.read_text()).body:
  if isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id==name for x in n.targets):
   return ast.literal_eval(n.value)
 raise AssertionError('missing '+name)

STUB=r'''#include <stdint.h>
#include <assert.h>
#define BB_MSFA_N 64u
#define BB40_ENC_K1 0u
#define BB40_ENC_K2 1u
#define BB40_ENC_K3 2u
#define BB40_ENC_K4 3u
#define BB40_ENC_ALGORITHM 4u
#define BB40_ENC_PRESETS 5u
#define FM1_NENC 7u
#define FM1_TICKS_PER_US 1u
static uint32_t bb430_seq_running,bb440_transport_tick;
static uint16_t bb430_bpm=90;
static uint8_t bb430_page;
typedef struct {uint8_t key;} bb_msfa_voice_t;
static void bb_msfa_voice_init(bb_msfa_voice_t *v,const uint8_t *p,uint8_t n,uint8_t vel){(void)p;(void)vel;v->key=n;}
static void bb_msfa_voice_keyup(bb_msfa_voice_t *v){v->key=255;}
static void bb430_mark_page(void){}
static uint32_t fm1_ticks(void){return 0;}
static struct {int32_t enc_steps[7];} fm1_in;
'''

class BassGainControl(unittest.TestCase):
 def test_real_gain_control_clamp_default_and_seq_gate_isolation(self):
  cc=shutil.which('clang') or shutil.which('gcc') or shutil.which('cc')
  if not cc:self.skipTest('host C compiler unavailable')
  ui=lit('BASS_UI');start=ui.index('static void bb65_controls(void)');openbrace=ui.index('{',start)
  d=0;end=None
  for i in range(openbrace,len(ui)):
   if ui[i]=='{':d+=1
   if ui[i]=='}':
    d-=1
    if d==0:end=i+1;break
  self.assertIsNotNone(end)
  program=STUB+lit('BASS_STATE')+lit('BASS_HELPERS')+'\n'+ui[start:end]+r'''
int main(void){
 bb65_init();assert(bb65_boost==2);
 bb430_page=BB65_PAGE_BASS;
 fm1_in.enc_steps[BB40_ENC_K4]=-8;bb65_controls();assert(bb65_boost==0);
 fm1_in.enc_steps[BB40_ENC_K4]=1;bb65_controls();assert(bb65_boost==1);
 fm1_in.enc_steps[BB40_ENC_K4]=1;bb65_controls();assert(bb65_boost==2);
 fm1_in.enc_steps[BB40_ENC_K4]=1;bb65_controls();assert(bb65_boost==3);
 fm1_in.enc_steps[BB40_ENC_K4]=5;bb65_controls();assert(bb65_boost==3);
 bb430_page=BB65_PAGE_BASS_SEQ;
 fm1_in.enc_steps[BB40_ENC_K4]=-1;bb65_controls();
 assert(bb65_boost==3 && bb65_gate==70);
 bb430_page=BB65_PAGE_BASS;
 fm1_in.enc_steps[BB40_ENC_K1]=-50;bb65_controls();assert(bb65_level==0);
 fm1_in.enc_steps[BB40_ENC_K1]=50;bb65_controls();assert(bb65_level==100);
 return 0;
}'''
  with tempfile.TemporaryDirectory() as td:
   src=Path(td)/'gain.c';bin=Path(td)/'gain';src.write_text(program)
   p=subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror','-Wno-unused-variable','-Wno-unused-function',str(src),'-o',str(bin)],capture_output=True,text=True)
   self.assertEqual(p.returncode,0,p.stderr)
   p=subprocess.run([str(bin)],capture_output=True,text=True)
   self.assertEqual(p.returncode,0,p.stderr)
 def test_required_marker_and_boost_audio_code_are_checked(self):
  code=P.read_text()
  self.assertIn("b'BASS K4 GAIN SAFE 974'",code)
  self.assertIn("'(int64_t)(1u<<bb65_boost)'",code)
  self.assertIn('bb65_diag_peak=(uint16_t)amp',code)
  self.assertIn('if(together>8388607LL)together=8388607LL;',code)
  self.assertIn('if(together<(-8388608LL))together=(-8388608LL);',code)
  self.assertIn('BASS K4 GAIN SAFE 974',lit('BASS_STATE'))
  self.assertIn('K4 GAIN',lit('BASS_UI'))
