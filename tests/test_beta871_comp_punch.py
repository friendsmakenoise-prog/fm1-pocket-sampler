"""FM-1_775 stronger compressor + exact FM-1_774 sample continuity.
Native C audio checks; not a substitute for real JieLi link / physical stress test.
"""
import unittest,sys,ctypes,subprocess,tempfile,shutil,math,hashlib,struct,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
sys.path.insert(0,str(TOOLS))
import beta871_comp_punch_controls as ctrl
import beta871_sample_carry as carry
import bboy_rom_format871 as fmt
BASE=ROOT/'hardware/ac791n/baselines/bboy_fm773_source.c'
REF=ROOT/'hardware/ac791n/baselines/bboy_fm774_sample_base.fwsc'
OLDBANK=ROOT/'hardware/ac791n/baselines/bboy_fm773_oldbank_TEST_ONLY.bank'
SIG=TOOLS/'beta871_oldbank_signature.bin'
CC=shutil.which('clang') or shutil.which('gcc')

def piece(s):
    return '/* Beta 8.7: two VCA detector states'+s.split('/* Beta 8.7: two VCA detector states',1)[1].split('static inline int32_t bb689_bass_soft_attack',1)[0]

class TestPinnedSource(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.old=BASE.read_text();cls.new=ctrl.patch(cls.old)
 def test_source_pinned(self):self.assertEqual(ctrl.sha(self.old),ctrl.PARENT_SHA)
 def test_source_hash(self):self.assertEqual(ctrl.sha(self.new),ctrl.TARGET_SHA)
 def test_exact_reversal(self):self.assertEqual(ctrl.shadow(self.new),self.old)
 def test_refuses_unexpected_parent(self):
  with self.assertRaises(ValueError):ctrl.patch(self.old+' ')
 def test_only_two_edits(self):
  self.assertEqual(self.new,self.old.replace(ctrl.OLD_TARGET,ctrl.NEW_TARGET,1).replace(ctrl.OLD_PEAK,ctrl.NEW_PEAK,1))
 def test_original_dsp_routing_preserved(self):
  for token in ('bb87_active=(uint8_t)(bb74_master_comp || bb74_comp[4]);','bb87_process(&music,&drums);','if(bb87_active)bb87_drum_frame=processed;','if(pad==(uint32_t)BB432_DRUM_KEY_TO_PAD[bb74_duck_source])bb87_kick=1u;'):
   self.assertIn(token,self.new)
 def test_fixed_point_no_new_division(self):
  self.assertNotIn('/(uint32_t)peak',ctrl.NEW_TARGET)
  self.assertNotIn('malloc(',piece(self.new))
 def test_build_inherits_safety_checks(self):
  s=(TOOLS/'build_beta871_comp_punch.py').read_text()
  self.assertIn('b87.main()',s)
  self.assertNotIn('MIN_FREE_APP=',s)
  self.assertNotIn('MAX_RAM_DATA=',s)
  self.assertNotIn('MAX_RAM_FAST=',s)
  self.assertIn('move_bank(',s)
 def test_unchanged_kick_mode_math(self):
  a=piece(self.old);b=piece(self.new)
  self.assertIn('target[0]=(uint16_t)(32768u-((uint32_t)bb87_sc_env*amount_m*75u)/10000u);',a)
  self.assertIn('target[0]=(uint16_t)(32768u-((uint32_t)bb87_sc_env*amount_m*75u)/10000u);',b)

@unittest.skipUnless(CC,'requires native C compiler')
class TestNativeAudio(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  t=tempfile.TemporaryDirectory(prefix='fm871_audio_');cls.tmp=t
  cls.libs={}
  header='''#include <stdint.h>
static uint8_t bb74_master_comp,bb74_comp[6],bb74_duck_release=120,bb74_duck_attack=10;
static volatile uint8_t bb87_kick;
static uint8_t bb87_mode;
'''
  wrapper='''
void setup(unsigned mu,unsigned dr,unsigned mode,unsigned release){bb74_master_comp=(uint8_t)mu;bb74_comp[4]=(uint8_t)dr;bb87_mode=(uint8_t)mode;bb74_duck_release=(uint8_t)release;}
void reset(void){unsigned i;bb87_phase=0;bb87_low=0;bb87_sc_env=0;bb87_kick=0;for(i=0;i<2;i++){bb87_gain[i]=32768;bb87_peak[i]=0;}}
void hit(void){bb87_kick=1;}
void render(int64_t *m,int64_t *d,unsigned n){for(unsigned i=0;i<n;i++)bb87_process(m+i,d+i);}
unsigned getgain(unsigned bus){return bb87_gain[bus];}
unsigned target(unsigned peak,unsigned amount){return bb87_normal_target((uint16_t)peak,(uint8_t)amount);}
'''
  old=BASE.read_text();new=ctrl.patch(old)
  for label,s in [('before',old),('after',new)]:
   c=Path(t.name)/(label+'.c');so=Path(t.name)/(label+'.so');c.write_text(header+piece(s)+wrapper)
   p=subprocess.run([CC,'-std=c11','-O2','-shared','-fPIC','-o',str(so),str(c)],capture_output=True,text=True)
   if p.returncode:raise AssertionError(p.stderr)
   lib=ctypes.CDLL(str(so));lib.setup.argtypes=[ctypes.c_uint]*4;lib.render.argtypes=[ctypes.POINTER(ctypes.c_int64),ctypes.POINTER(ctypes.c_int64),ctypes.c_uint];lib.getgain.argtypes=[ctypes.c_uint];lib.getgain.restype=ctypes.c_uint;lib.target.argtypes=[ctypes.c_uint,ctypes.c_uint];lib.target.restype=ctypes.c_uint
   cls.libs[label]=lib
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def go(self,label,mu,dr,mode,m,d,hit=False):
  lib=self.libs[label];lib.reset();lib.setup(mu,dr,mode,120)
  if hit:lib.hit()
  a=(ctypes.c_int64*len(m))(*m);b=(ctypes.c_int64*len(d))(*d);lib.render(a,b,len(m));return list(a),list(b),lib.getgain(0),lib.getgain(1)
 def test_maximum_music_louder_threshold_less_gain(self):
  s=[6000000 if i%8<4 else -6000000 for i in range(3000)]
  before=self.go('before',100,0,0,s,[0]*len(s));after=self.go('after',100,0,0,s,[0]*len(s))
  self.assertLess(after[2],before[2]-2000)
  self.assertTrue(8192<=after[2]<=32768)
 def test_mid_amount_not_slammed(self):
  a=self.libs['after'];self.assertEqual(a.target(1800,0),32768)
  self.assertGreater(a.target(1800,20),a.target(1800,60))
  self.assertGreater(a.target(1800,60),a.target(1800,100))
 def test_ceiling_minimum_q15_quarter_gain(self):
  lib=self.libs['after'];self.assertEqual(lib.target(65535,100),8192)
  self.assertEqual(lib.target(0,100),32768)
 def test_normal_target_monotonic(self):
  t=self.libs['after'].target
  for amount in (0,1,10,25,50,75,100):
   vals=[t(peak,amount) for peak in (0,16,128,256,512,1024,2048,8192,65535)]
   self.assertTrue(all(a>=b for a,b in zip(vals,vals[1:])))
   self.assertTrue(all(8192<=x<=32768 for x in vals))
 def test_two_bus_independence(self):
  m=[6600000 if i%2 else -6600000 for i in range(2048)];d=[-4400000 if i%2 else 4400000 for i in range(2048)]
  x,y,gm,gd=self.go('after',80,0,0,m,d)
  self.assertEqual(y,d);self.assertLess(gm,32768)
  x,y,gm,gd=self.go('after',0,80,0,m,d)
  self.assertEqual(x,m);self.assertLess(gd,32768)
 def test_exact_bypass(self):
  m=[-14000000,1,0,7000000,5500000]*250;d=m[::-1]
  self.assertEqual(self.go('after',0,0,0,m,d)[:2],(m,d))
 def test_sidechain_unchanged(self):
  m=[5500000]*1200;d=[0]*1200
  b=self.go('before',100,0,1,m,d,hit=True)
  a=self.go('after',100,0,1,m,d,hit=True)
  self.assertEqual(a,b)
 def test_low_end_spared_by_music_detector(self):
  n=8192;f=44100
  low=[int(6800000*math.sin(2*math.pi*35*i/f)) for i in range(n)]
  hi=[int(6800000*math.sin(2*math.pi*1800*i/f)) for i in range(n)]
  lo=self.go('after',100,0,0,low,[0]*n)[2]
  hi=self.go('after',100,0,0,hi,[0]*n)[2]
  self.assertGreater(lo,hi)
 def test_no_auto_gain(self):
  m=[-7500000,7500000]*800
  a,b,_,_=self.go('after',100,100,0,m,m)
  self.assertTrue(all(abs(x)<=abs(y) for x,y in zip(a,m)))
  self.assertTrue(all(abs(x)<=abs(y) for x,y in zip(b,m)))
 def test_code_footprint_measurable_native(self):
  sizes={};t=Path(self.tmp.name)
  for label,fn in [('before',ctrl.OLD_TARGET),('after',ctrl.NEW_TARGET)]:
   c=t/(label+'_target.c');o=t/(label+'_target.o');c.write_text('#include <stdint.h>\n'+fn.replace('static uint16_t','uint16_t',1)+'\n')
   p=subprocess.run([CC,'-std=c11','-Oz','-c',str(c),'-o',str(o)],capture_output=True,text=True)
   self.assertEqual(p.returncode,0,p.stderr)
   nm=subprocess.run(['nm','-S',str(o)],capture_output=True,text=True)
   m=re.search(r'([0-9a-fA-F]{3,})\s+[A-Z]\s+bb87_normal_target',nm.stdout)
   # Some macOS nm versions omit the size; check object total if needed.
   sizes[label]=int(m.group(1),16) if m else o.stat().st_size
  self.assertGreater(sizes['before'],0)
  self.assertGreater(sizes['after'],0)
  # Host sizing is INFORMATIONAL, not a proxy for JieLi linked size.
  print('HOST VCA target bytes (Oz): old=%d, new=%d (JieLi unmeasured)'%(sizes['before'],sizes['after']))

class TestSampleContinuity(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.reference=REF.read_bytes();cls.oldbank=OLDBANK.read_bytes();cls.signature=SIG.read_bytes()
 def test_pinned_774_image(self):self.assertEqual(carry.sha(self.reference),carry.REF_SHA)
 def test_pinned_samples(self):
  e,ar,jl,app=carry.parse(self.reference,'FM-1_774')
  self.assertEqual(carry.sha(app[carry.REF_OFF:carry.REF_OFF+carry.SIZE]),carry.REF_BANK_SHA)
 def test_old_bank_fixture_and_signature(self):
  self.assertEqual(carry.sha(self.oldbank),carry.OLD_BANK_SHA)
  self.assertEqual(self.oldbank[:64],self.signature)
 def test_reject_wrong_reference(self):
  with self.assertRaises(ValueError):carry.move_bank(self.reference,b'NOT 774',self.signature)
 def test_reject_wrong_signature(self):
  with self.assertRaises(ValueError):carry.move_bank(self.reference,self.reference,b'WRONG')
 def test_synthetic_linked_rebank_and_protection(self):
  # Data-only synthetic 775, NOT real DSP build. Exercise real rebank and all checksums.
  e,ar,jl,app=carry.parse(self.reference,'FM-1_774');off=carry.REF_OFF
  logical=bytearray(fmt.unwrap(self.reference))
  ar[fmt.APP_START+off:fmt.APP_START+off+carry.SIZE]=self.oldbank
  assert app.count(b'FM-1_774')==2
  for i in range(len(app)):
   if app[i:i+8]==b'FM-1_774':ar[fmt.APP_START+i:fmt.APP_START+i+8]=b'FM-1_775'
  fmt.update_row(ar,32,fmt.crc(ar[fmt.APP_START:fmt.APP_START+fmt.APP_SLOT]))
  fmt.update_row(ar,0,fmt.crc(ar[32:fmt.AREA_LENGTH]))
  entry=e['flash.bin'];fl=bytearray(entry['data']);fl[fmt.FLASH_START:fmt.FLASH_END]=fmt.sfc(ar)
  logical[entry['offset']:entry['offset']+len(fl)]=fl
  row=bytearray(entry['row']);struct.pack_into('<H',row,4,fmt.crc(fl))
  logical[entry['row_at']:entry['row_at']+80]=fmt.crypt(row)
  head=bytearray(fmt.crypt(logical[:64]));struct.pack_into('<H',head,2,fmt.crc(logical[64:64+8*80]));struct.pack_into('<H',head,0,fmt.crc(head[2:]))
  logical[:64]=fmt.crypt(head)
  fmt.BASELINE_ID='FM-1_775';fake=fmt.wrap(bytes(logical))
  out,meta=carry.move_bank(fake,self.reference,self.signature)
  self.assertEqual(meta['bank_sha'],carry.REF_BANK_SHA)
  self.assertEqual(carry.parse(out,'FM-1_775')[3][off:off+carry.SIZE],carry.parse(self.reference,'FM-1_774')[3][off:off+carry.SIZE])
  self.assertEqual(carry.parse(out,'FM-1_775')[3][:off],carry.parse(fake,'FM-1_775')[3][:off])

if __name__=='__main__':unittest.main()
