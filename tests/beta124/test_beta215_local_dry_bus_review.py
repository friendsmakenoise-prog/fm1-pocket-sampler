import sys,unittest,subprocess,tempfile,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta215_local_dry_bus_transform as t
import beta215_fm834_local_dry_bus_review as b

HEAD="""#include <stdint.h>
#include <assert.h>
#include <string.h>
static int32_t bb75_pole[6],bb76_held[6],bb162_crush_target[6];
static uint16_t bb75_alpha[6],bb75_wet[6],bb76_wet[6],bb751_bass_alpha_live;
static uint8_t bb75_enabled[6],bb75_mode[6],bb76_rem[6],bb74_delay[6],bb761_bits=10,bb76_hold_frames=8;
static uint32_t bb761_peak[6],bb77_active,bb77_tail;
static int32_t bb77_frame_send;
"""
TAIL="""
#define SNAP(X) X(pole,bb75_pole) X(held,bb76_held) X(fwet,bb75_wet) X(cwet,bb76_wet) X(rem,bb76_rem) X(peak,bb761_peak) X(bass,bb751_bass_alpha_live) X(active,bb77_active) X(tail,bb77_tail) X(send,bb77_frame_send)
#define DECL(n,v) unsigned char n[sizeof(v)];
struct snap{SNAP(DECL)};
#define CAP(n,v) memcpy(p->n,&v,sizeof(v));
#define LOAD(n,v) memcpy(&v,p->n,sizeof(v));
static void capture(struct snap*p){SNAP(CAP)}
static void load(const struct snap*p){SNAP(LOAD)}
static uint32_t rng=17;
static uint32_t next(void){rng=rng*1664525u+1013904223u;return rng;}
int main(void){
 struct snap before,expected,actual;
 for(unsigned block=0;block<10000;block++){
  for(unsigned c=0;c<6;c++){
   bb75_enabled[c]=(next()>>24)%4==0;bb75_mode[c]=1+(next()>>24)%2;bb75_alpha[c]=next()%32768;
   bb162_crush_target[c]=(next()>>24)%4==0?next()%32768:0;bb74_delay[c]=(next()>>24)%4==0?next()%101:0;
   if(block%7==0){bb75_wet[c]=0;bb76_wet[c]=0;}
  }
  const uint32_t dry_mask=bb215_prepare();
  for(unsigned i=0;i<64;i++){
   bb77_frame_send=0;
   for(unsigned c=0;c<6;c++){
    int64_t in=i%7==0?INT64_C(1000000000):i%11==0?-INT64_C(1000000000):i%3==0?0:(int32_t)(next()%134217728)-67108864;
    capture(&before);int64_t ref=reference(c,in);capture(&expected);load(&before);
    int64_t got=bb76_insert_bus(c,in,dry_mask);capture(&actual);
    assert(ref==got);assert(!memcmp(&expected,&actual,sizeof actual));
   }
  }
 }
 assert(bb76_insert_bus(6,1234,63u)==1234);
 return 0;
}
"""
def function(s,name):
    a=s.index("static int64_t "+name+"(uint32_t ")
    if s[s.index(")",a)+1]==";":
        a=s.index("static int64_t "+name+"(uint32_t ",a+1)
    return s[a:s.index("\n}",a)+2]
class DryBus(unittest.TestCase):
    def test_transform_anchor(self):
        with self.assertRaises(RuntimeError):t.refine("")
        self.assertIn("bb76_rem[channel]=0u;",t.NEW)
        self.assertIn(t.OLD.split("\n")[2],t.NEW)
    def test_exact_source_and_c_equivalence(self):
        try:s=b.verified_parent()
        except RuntimeError as e:
            if "exact B212 native review ZIP missing" in str(e):
                self.skipTest("owner native ZIP not in CI")
            raise
        self.assertEqual(t.sha(s.encode()),t.PARENT_SHA)
        n=t.refine(s)
        self.assertEqual(t.sha(n.encode()),t.CANDIDATE_SHA)
        self.assertNotIn('bb214_dry_mask',n)
        self.assertIn('const uint32_t dry_mask=bb215_prepare();',n)
        self.assertEqual(s.count('bb76_insert_bus('),n.count('bb76_insert_bus('))
        cc=shutil.which("cc")
        if not cc:self.skipTest("host compiler unavailable")
        source=HEAD+"\n".join(function(s,n) for n in ("bb75_filter_bus","bb76_crush_sample","bb77_delay_tap_bus"))+t.OLD.replace("bb76_insert_bus","reference")+t.NEW+TAIL
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"test.c";out=Path(d)/"test";f.write_text(source)
            subprocess.run([cc,"-std=c99","-O2","-fsanitize=undefined","-fno-sanitize-recover=all","-o",str(out),str(f)],check=True)
            subprocess.run([str(out)],check=True)
