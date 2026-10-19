"""Beta 8.7 pinned-source tests and native VCA smoke tests.
These do NOT replace cross-linking the real JieLi firmware, FMUS stress test,
or independent FWSC audit. No hardware access.
"""
import unittest,sys,subprocess,tempfile,ctypes,shutil,math,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
import beta87_dual_comp_controls as ctl
PIN=ROOT/'hardware/ac791n/baselines/bboy_fm772_source.c'
CC=shutil.which('clang') or shutil.which('gcc')

class TestSourceIntegrity(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.before=PIN.read_text()
  cls.after=ctl.patch(cls.before)
 def test_pinned_sha(self):self.assertEqual(ctl.sha(self.before),ctl.PARENT_SHA)
 def test_generated_sha(self):self.assertEqual(ctl.sha(self.after),ctl.TARGET_SHA)
 def test_reversible(self):self.assertEqual(ctl.shadow(self.after),self.before)
 def test_reject_modified_parent(self):
  with self.assertRaises(ValueError):ctl.patch(self.before+' ')
 def test_ten_guarded_edits(self):self.assertEqual(len(ctl.EDITS),12)
 def test_legacy_bypass_preserved(self):
  self.assertIn('''}else{\n                s=bb440_click_mix_one(s);\n                s=bb_chop_mix_one(s);\n            }''',self.after)
 def test_two_audio_buses_only(self):
  self.assertIn('if(bb87_active)bb87_drum_frame=processed;',self.after)
  self.assertIn('else mix+=processed;',self.after)
  self.assertIn('if(bb87_active){\n                int64_t music,drums,joined;',self.after)
 def test_selected_drum_live_and_seq(self):
  self.assertIn('if(pad==(uint32_t)BB432_DRUM_KEY_TO_PAD[bb74_duck_source])bb87_kick=1u;',self.after)
  self.assertIn('bb_sample_trigger(p);',self.before)  # sequencer route
  self.assertIn('bb_sample_trigger(pad);',self.before) # live route
 def test_ui_controls_and_labels(self):
  self.assertIn('else if(bb74_layer==BB74_COMP)',self.after)
  self.assertIn('bb74_master_comp=(uint8_t)next;bb903_mark_full();',self.after)
  self.assertIn('bb74_comp[4]=(uint8_t)next;bb903_mark_full();',self.after)
  self.assertIn('if(delta){bb87_mode^=1u;bb87_sc_env=0u;bb87_kick=0u;bb903_mark_full();}',self.after)
  self.assertIn('K1 MU K2 DR PRE SC',self.after)
  self.assertIn('K1 MUSIC / K2 DRUM / PRE=MODE',self.after)
 def test_no_resource_limit_modifications(self):
  builder=(ROOT/'hardware/ac791n/tools/build_beta87_dual_comp.py').read_text()
  self.assertIn('import build_beta86_gaptrim as previous',builder)
  self.assertIn('previous.main()',builder)
  self.assertNotIn('MIN_FREE_APP=',builder)
  self.assertNotIn('MAX_RAM_DATA=',builder)
 def test_no_64_bit_division(self):
  chunk=self.after.split('/* Beta 8.7: two VCA detector states')[1].split('static inline int32_t bb689_bass_soft_attack')[0]
  self.assertNotRegex(chunk,r'\(int64_t\).*?\s*/\s*[a-zA-Z_]', 'No runtime 64-bit division expected')
  self.assertNotIn('malloc(',chunk)
 def test_marker(self):self.assertEqual(self.after.count(ctl.MARKER),1)

@unittest.skipUnless(CC,'native compiler absent')
class TestNativeDSP(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  original=PIN.read_text();s=ctl.patch(original)
  piece='/* Beta 8.7: two VCA detector states'+s.split('/* Beta 8.7: two VCA detector states',1)[1].split('static inline int32_t bb689_bass_soft_attack',1)[0]
  header='''#include <stdint.h>\nstatic uint8_t bb74_master_comp,bb74_comp[6],bb74_duck_release=120,bb74_duck_attack=10;\nstatic volatile uint8_t bb87_kick;\nstatic uint8_t bb87_mode;\n'''
  wrappers='''
void bb87_test_config(unsigned music,unsigned drum,unsigned sidechain,unsigned release){
 bb74_master_comp=(uint8_t)music;bb74_comp[4]=(uint8_t)drum;bb87_mode=(uint8_t)sidechain;bb74_duck_release=(uint8_t)release;
}
void bb87_test_reset(void){
 unsigned i;
 bb87_phase=0;bb87_low=0;bb87_sc_env=0;bb87_kick=0;
 for(i=0;i<2;i++){bb87_gain[i]=32768;bb87_peak[i]=0;}
}
void bb87_test_hit(void){bb87_kick=1;}
void bb87_test_process(int64_t*music,int64_t*drums,unsigned n){
 unsigned i;for(i=0;i<n;i++)bb87_process(music+i,drums+i);
}
uint32_t bb87_test_gain(unsigned ch){return bb87_gain[ch];}
uint32_t bb87_test_sideenv(void){return bb87_sc_env;}
'''
  cls.temp=tempfile.TemporaryDirectory(prefix='fm87_native_')
  path=Path(cls.temp.name)
  (path/'test.c').write_text(header+piece+wrappers)
  cmd=[CC,'-std=c11','-O2','-shared','-fPIC','-Werror','-o',str(path/'test.so'),str(path/'test.c')]
  p=subprocess.run(cmd,capture_output=True,text=True)
  if p.returncode:raise AssertionError('DSP C compilation failed:\n'+p.stderr)
  cls.lib=ctypes.CDLL(str(path/'test.so'))
  cls.lib.bb87_test_config.argtypes=[ctypes.c_uint]*4
  cls.lib.bb87_test_process.argtypes=[ctypes.POINTER(ctypes.c_int64),ctypes.POINTER(ctypes.c_int64),ctypes.c_uint]
  cls.lib.bb87_test_gain.argtypes=[ctypes.c_uint];cls.lib.bb87_test_gain.restype=ctypes.c_uint32
  cls.lib.bb87_test_sideenv.restype=ctypes.c_uint32
 @classmethod
 def tearDownClass(cls):cls.temp.cleanup()
 def setUp(self):self.lib.bb87_test_reset()
 def go(self, m, d):
  a=(ctypes.c_int64*len(m))(*m);b=(ctypes.c_int64*len(d))(*d)
  self.lib.bb87_test_process(a,b,len(m));return list(a),list(b)
 def test_exact_bypass(self):
  self.lib.bb87_test_config(0,0,0,120)
  m=[-12000000,0,1300,32767,8000000]*150;d=[-14000000,0,2,11000000,5]*150
  a,b=self.go(m,d);self.assertEqual(a,m);self.assertEqual(b,d)
 def test_independent_music_compression(self):
  self.lib.bb87_test_config(100,0,0,120)
  m=[6000000 if i%8<4 else -6000000 for i in range(2000)];d=[3400000]*2000
  a,b=self.go(m,d);self.assertLess(abs(a[-1]),5000000);self.assertEqual(b,d)
 def test_independent_drum_compression(self):
  self.lib.bb87_test_config(0,100,0,120)
  m=[6000000]*2000;d=[3400000]*2000
  a,b=self.go(m,d);self.assertEqual(a,m);self.assertLess(b[-1],3300000)
 def test_selected_pad_sidechain_trigger(self):
  self.lib.bb87_test_config(100,0,1,120)
  dry=[3800000]*700;zero=[0]*700
  a,_=self.go(dry,zero)
  self.assertEqual(a,dry)  # no sidechain without drum event
  self.lib.bb87_test_hit()
  a,b=self.go(dry,zero)
  self.assertLess(a[-1],dry[-1]);self.assertEqual(b,zero)
 def test_sidechain_recovers(self):
  self.lib.bb87_test_config(100,0,1,40)
  self.lib.bb87_test_hit();self.go([3800000]*512,[0]*512)
  early=self.lib.bb87_test_gain(0)
  self.go([3800000]*18000,[0]*18000)
  late=self.lib.bb87_test_gain(0)
  self.assertLess(early,32768);self.assertGreater(late,early)
 def test_music_hp_detector_spares_low_end(self):
  self.lib.bb87_test_config(100,0,0,120)
  fs=44100;n=8192
  low=[int(7000000*math.sin(2*math.pi*35*i/fs)) for i in range(n)]
  high=[int(7000000*math.sin(2*math.pi*2100*i/fs)) for i in range(n)]
  self.go(low,[0]*n);low_gain=self.lib.bb87_test_gain(0)
  self.lib.bb87_test_reset();self.go(high,[0]*n);hi_gain=self.lib.bb87_test_gain(0)
  self.assertGreater(low_gain,hi_gain+500)
 def test_no_automatic_makeup_gain(self):
  self.lib.bb87_test_config(100,100,0,120)
  m=[(i%2*2-1)*2500000 for i in range(2048)]
  a,b=self.go(m,m)
  self.assertTrue(all(abs(x)<=abs(y) for x,y in zip(a,m)))
  self.assertTrue(all(abs(x)<=abs(y) for x,y in zip(b,m)))
 def test_alternating_trigger_never_negative(self):
  self.lib.bb87_test_config(100,100,1,120)
  for i in range(10):
   self.lib.bb87_test_hit();self.go([8000000]*640,[8000000]*640)
   self.assertLessEqual(self.lib.bb87_test_gain(0),32768)
   self.assertLessEqual(self.lib.bb87_test_gain(1),32768)

if __name__=='__main__':unittest.main()
