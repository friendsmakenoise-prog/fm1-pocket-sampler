"""Compile actual 6.4.2 Bass bus/peak insertion under C11."""
import ast,shutil,subprocess,tempfile,unittest
from pathlib import Path
P=Path(__file__).resolve().parents[1]/'hardware/ac791n/tools/build_beta643.py'


def patched_mix_fragment():
    tree=ast.parse(P.read_text())
    for node in ast.walk(tree):
        if not isinstance(node,ast.Call) or not isinstance(node.func,ast.Name) or node.func.id!='edit':continue
        if len(node.args)<4:continue
        old=node.args[2]; new=node.args[3]
        if isinstance(old,ast.Constant) and old.value=='            s=bb_sample_mix_one(s);':
            assert isinstance(new,ast.Constant)
            return new.value
    raise AssertionError('bass mix injection not found')


class AudioMixCompiler(unittest.TestCase):
    def test_render_signal_measurement_and_mix_compiles(self):
        cc=shutil.which('clang') or shutil.which('gcc') or shutil.which('cc')
        if not cc:self.skipTest('C compiler unavailable')
        frag=patched_mix_fragment()
        c=r'''#include <stdint.h>
#include <assert.h>
#define BB_MSFA_OUTPUT_SHIFT 4
static int32_t bb65_block[64];
static uint8_t bb65_muted,bb65_level=75,bb65_boost=2;
static volatile uint16_t bb65_diag_peak;
static int32_t bb_sample_mix_one(int32_t x){return x;}
static int32_t one(int32_t initial,uint32_t i){
  int32_t s=initial;
'''+frag+r'''
  return s;
}
int main(void){
 bb65_block[0]=4096000;
 assert(one(0,0)==768000);
 bb65_boost=0;assert(one(0,0)==192000);
 bb65_boost=1;assert(one(0,0)==384000);
 bb65_boost=3;assert(one(0,0)==1536000);
 bb65_boost=2;
 assert(one(8000000,0)==8388607); /* maximum 24-bit clips before downstream */
 assert(one(-8000000,0)==-7232000);
 assert(bb65_diag_peak>0);
 bb65_muted=1;
 assert(one(0,0)==0);
 assert(bb65_diag_peak>0); /* meter reads pre-mute and pre-boost voice */
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)/'audio.c';exe=Path(td)/'audio'
            path.write_text(c)
            p=subprocess.run([cc,'-std=c11','-O0','-Wall','-Wextra','-Werror',str(path),'-o',str(exe)],text=True,capture_output=True)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            r=subprocess.run([str(exe)],text=True,capture_output=True)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
