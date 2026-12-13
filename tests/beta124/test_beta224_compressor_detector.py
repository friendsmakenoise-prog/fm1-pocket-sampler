"""Host comparison of exact FM835 and B224 compressor functions."""
import os,re,shutil,subprocess,sys,tempfile,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import beta224_compressor_detector_transform as t
ZIP='Beta217_FM835_AUDIO_PRIORITY_Native_REVIEW_ONLY_DO_NOT_FLASH.zip'
ZIP_SHA='41e647859d6526d6f89e74a56f3f6985c4f192b4b7262fd8820b9fe8f915e5d4'
SOURCE='B217_FM835_AUDIO_PRIORITY_REVIEW_ONLY_DO_NOT_FLASH.c'
def section(s):
    return s[s.index('static uint16_t bb87_gain[2]'):s.index('static inline int32_t bb689_bass_soft_attack(int32_t raw);',s.index('static uint16_t bb87_gain[2]'))]
def harness(old,new):
    header='''#include <stdint.h>
#include <stdio.h>
#include <assert.h>
static uint8_t bb74_master_comp,bb74_comp[6],bb74_duck_attack,bb74_duck_release;
'''
    bodies=''
    for label,src in [('old',old),('new',new)]:
        body='static uint8_t bb87_mode; static volatile uint8_t bb87_kick;\n'+section(src)
        bodies+=re.sub(r'\bbb87_',label+'_',body)+'\n'
    main='''
static uint32_t rng=0xab224u;
static uint32_t next(void){rng=rng*1664525u+1013904223u;return rng;}
int main(void){
 unsigned long count=0;
 for(unsigned half=0;half<8192;half++){
   unsigned mode=(half/3)%2;
   if(old_mode!=mode){old_sc_env=new_sc_env=0;old_kick=new_kick=0;}
   old_mode=new_mode=mode;
   bb74_master_comp=(half%7==0)?0:(half%7==1?100:next()%101);
   bb74_comp[4]=(half%5<3)?0:next()%101;
   bb74_duck_attack=next()%101;bb74_duck_release=next()%201;
   assert(old_phase==0 && new_phase==0);
   for(unsigned i=0;i<256;i++){
      if(next()%23==0)old_kick=new_kick=1;
      int64_t m=(int64_t)(int32_t)(next()&0x07ffffffu)-0x04000000LL;
      int64_t d=(int64_t)(int32_t)(next()&0x07ffffffu)-0x04000000LL;
      int64_t nm=m,nd=d;
      if(bb74_master_comp||bb74_comp[4]){old_process(&m,&d);new_process(&nm,&nd);}
      assert(m==nm && d==nd);
      assert(old_low==new_low && old_phase==new_phase && old_sc_env==new_sc_env && old_kick==new_kick);
      assert(old_gain[0]==new_gain[0] && old_gain[1]==new_gain[1]);
      if((!mode && bb74_master_comp)||old_phase==0)assert(old_peak[0]==new_peak[0]);
      if(bb74_comp[4]||old_phase==0)assert(old_peak[1]==new_peak[1]);
      count++;
   }
 }
 printf("%lu exact output/controller comparisons\\n",count);
 return 0;
}
'''
    return header+bodies+main
class Detector(unittest.TestCase):
    def test_wrong_parent(self):
        with self.assertRaises(RuntimeError):t.refine('wrong')
    def test_preserves_history(self):
        self.assertIn('bb87_low+=(x-bb87_low)>>6;',t.NEW)
        self.assertIn('if(!bb87_mode && bb74_master_comp)',t.NEW)
        self.assertIn('if(bb74_comp[4])',t.NEW)
    def test_actual_source(self):
        paths=[Path(os.environ['B224_PARENT_ZIP'])] if 'B224_PARENT_ZIP' in os.environ else list((ROOT/'hardware/ac791n/build/beta217_fm835_audio_priority_review').glob('source-*/'+ZIP))+[Path.home()/'Downloads'/ZIP]
        paths=[p for p in paths if p.is_file() and t.sha(p.read_bytes())==ZIP_SHA]
        if not paths:self.skipTest('exact owner ZIP absent')
        with zipfile.ZipFile(paths[0]) as z:old=z.read(SOURCE).decode()
        new=t.refine(old)
        self.assertEqual(new.replace(t.NEW,t.OLD,1),old)
        cc=shutil.which('cc');self.assertIsNotNone(cc)
        with tempfile.TemporaryDirectory() as d:
            c=Path(d)/'check.c';exe=Path(d)/'check';c.write_text(harness(old,new))
            subprocess.run([cc,'-std=c11','-O2','-fsanitize=undefined','-fno-sanitize-recover=all',str(c),'-o',str(exe)],check=True)
            subprocess.run([str(exe)],check=True)
if __name__=='__main__':unittest.main()
