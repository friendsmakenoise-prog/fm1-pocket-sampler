import sys,unittest,subprocess,tempfile,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta199_fm826_ui_review as b199
import beta201_fm827_ui_review as b201
import beta203_fm828_creative_review as b203
import beta205_fm829_roll_review as b205
import beta207_fm830_sampler_modes_review as b

class Modes(unittest.TestCase):
    def test_codec_anchors_and_bounds(self):
        s=(b.PROJECT/"beta191_bb71_stage_d_fx.c").read_text()
        n=b.codec(s)
        self.assertEqual(b.sha(n.encode()),b.B207_CODEC_SHA)
        self.assertEqual(b.sha((b.PROJECT/b.MODE).read_bytes()),b.B207_MODE_SHA)
        self.assertIn("+(size_t)dr+sample_n+",n)
        self.assertLess(n.index("!bb207_modes_valid"),n.index("bb71d_unpack_seq(sections[0].bytes)"))
        self.assertIn("bb207_modes_load(sp+BB71D_SAMPLE_LEN",n)
        self.assertIn("#define BB721_WIRE_CAP 7616u",n)

    def test_actual_renderer_and_mode_codec(self):
        cc=shutil.which("cc")
        if not cc:self.skipTest("host C compiler missing")
        # Use exact owner ZIP when present. CI's historical fixture exercises
        # the same transformations but is not a native-image provenance claim.
        try:old=b.verified_b205()
        except RuntimeError:
            old=b199.transform((ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text())
            old=old.replace("    bb_audio_init();\n    normal_loop();","    bb_audio_init();\n    bb145_timer5_begin();\n    normal_loop();")
            old=b201.refine(old)
            old=b203.refine(b203.once(old,'#include "bb71_stage_d.c"','#include "beta191_bb71_stage_d_fx.c"'))
            old=b205.refine(old)
        s=b.refine(old)
        a=s.index("typedef struct {\n    uint64_t phase_q16;\n    uint64_t end_q16;")
        z=s.index("static bb_chop_voice_t bb_chop_current",a)
        renderer=s[s.index("static int32_t bb_chop_render_voice("):s.index("static __attribute__((noinline,used)) uint32_t bb410_chop_active_count")]
        header=r'''#include <stdint.h>
#include <stddef.h>
#include <assert.h>
#include <string.h>
#define BB410_TRACKS 3u
#define BB_CHOP_COUNT 24u
#define BB_CHOP_BREAK_FRAMES 76800u
#define BB_CHOP_EDGE_SOURCE_FRAMES 16u
#define BB_CHOP_MIX_SHIFT 9
static uint32_t lo,hi;
static int32_t bb420_sample_at(uint32_t t,uint32_t i){assert(t<3 && i>=lo && i<hi);return (int32_t)(i%1000);}
'''
        main=r'''
#include "beta207_sampler_modes.inc"
int main(void){
    uint8_t buf[40],saved[3][24];
    assert(bb207_modes_pack(buf)==0);assert(bb207_modes_valid(0,0));
    for(unsigned t=0;t<3;t++)for(unsigned k=0;k<24;k++)bb203_modes[t][k]=(uint8_t[]){0,1,2,3,6,7}[(t+k)%6];
    memcpy(saved,bb203_modes,sizeof saved);assert(bb207_modes_pack(buf)==40);assert(bb207_modes_valid(buf,40));
    memset(bb203_modes,0,sizeof bb203_modes);assert(bb207_modes_load(buf,40));assert(!memcmp(saved,bb203_modes,sizeof saved));
    buf[4]=0x44;assert(!bb207_modes_load(buf,40));assert(!memcmp(saved,bb203_modes,sizeof saved));
    assert(!bb207_modes_load(buf,39));assert(bb207_modes_load(0,0));assert(bb207_modes_pack(buf)==0);
    for(unsigned rev=0;rev<2;rev++){unsigned m=rev;for(unsigned i=0;i<3;i++){m=bb207_mode_next(m);assert(m==(rev|(unsigned[]){2,6,0}[i]));}}
    for(unsigned t=0;t<3;t++)for(unsigned len=2;len<100;len++)for(unsigned rev=0;rev<2;rev++){
        lo=76800-len;hi=76800;bb_chop_voice_t v={0};v.active=1;v.start_frame=lo;v.phase_q16=(uint64_t)lo<<16;v.end_q16=(uint64_t)hi<<16;v.step_q16=123456;v.gain_q15=32767;v.mode=6|rev;
        for(unsigned i=0;i<500;i++){(void)bb_chop_render_voice(t,&v,32767);assert(v.active);}
        v.mode=rev;for(unsigned i=0;i<500&&v.active;i++)(void)bb_chop_render_voice(t,&v,32767);assert(!v.active);
    }
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/"modes.c").write_text(header+s[a:z]+renderer+main)
            subprocess.run([cc,"-std=c99","-fsanitize=undefined","-I",str(b.PROJECT),"-o",str(p/"modes"),str(p/"modes.c")],check=True)
            subprocess.run([str(p/"modes")],check=True)
