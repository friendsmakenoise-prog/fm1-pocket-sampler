import sys,unittest,subprocess,tempfile,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta210_fmus_headroom_experiment as b
class Headroom(unittest.TestCase):
    def test_exact_signed_arithmetic(self):
        cc=shutil.which("cc")
        if not cc:self.skipTest("host C compiler missing")
        source="#include <stdint.h>\n#include <assert.h>\n"+b.HELPER+"\nstatic int64_t reference(int64_t sum,uint32_t active){\n"+b.OLD+"\nreturn sum;}\n"+r'''
int main(void){
    uint32_t state=0x5b07u;
    const int32_t bound=402653184;
    for(uint32_t a=0;a<=6;a++){
        for(int32_t i=-8192;i<=8192;i++)assert(reference(i,a)==bb210_headroom(i,a));
        for(int32_t i=0;i<512;i++){
            assert(reference(bound-i,a)==bb210_headroom(bound-i,a));
            assert(reference(-bound+i,a)==bb210_headroom(-bound+i,a));
        }
        for(uint32_t k=0;k<1000000;k++){
            state=1664525u*state+1013904223u;
            int32_t x=(int32_t)(state%805306369u)-bound;
            assert(reference(x,a)==bb210_headroom(x,a));
        }
    }
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/"test.c";f.write_text(source);o=Path(d)/"test"
            subprocess.run([cc,"-std=c99","-O2","-fsanitize=undefined","-fno-sanitize-recover=all","-o",str(o),str(f)],check=True)
            subprocess.run([str(o)],check=True)
