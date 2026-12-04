import sys,unittest,subprocess,tempfile,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta199_fm826_ui_review as b199
import beta201_fm827_ui_review as b201
import beta203_fm828_creative_review as b
class CreativeReview(unittest.TestCase):
    def test_source_and_reverse_renderer(self):
        old=b199.transform((ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text())
        old=old.replace("    bb_audio_init();\n    normal_loop();","    bb_audio_init();\n    bb145_timer5_begin();\n    normal_loop();")
        old=b201.refine(old)
        # FM793 is an historical source fixture, not the generated B201.
        # Reproduce the single later project codec include in this fixture
        # only. Production transform still requires the exact B201 SHA/ZIP.
        with self.assertRaisesRegex(RuntimeError,"missing/ambiguous anchor: #include"):
            b.refine(old)
        old=b.once(old,'#include "bb71_stage_d.c"','#include "beta191_bb71_stage_d_fx.c"')
        s=b.refine(old)
        for token in ("bb203_modes[track][chop]","bb203_seq_off(tick,0u)","bb203_release_live(BB410_TRACKS,0u)","PAD 08","bb203_step_cell","bb203_restore_working"):
            self.assertIn(token,s)
        self.assertIn("bb65_active_note!=bb65_seq_note",s)
        self.assertIn("#include \"beta191_bb71_stage_d_fx.c\"",s)
        # Compile the actual transformed renderer against an assert-bounded
        # synthetic sample source; compare forward/reverse fractional reads.
        cc=shutil.which("cc")
        if not cc:self.skipTest("host C compiler missing")
        start=s.index("typedef struct {\n    uint64_t phase_q16;\n    uint64_t end_q16;")
        end=s.index("static bb_chop_voice_t bb_chop_current",start)
        vs=s[start:end]
        start=s.index("static int32_t bb_chop_render_voice(")
        end=s.index("static __attribute__((noinline,used)) uint32_t bb410_chop_active_count",start)
        body=s[start:end]
        c='''#include <stdint.h>
#include <assert.h>
#define BB410_TRACKS 3
#define BB_CHOP_COUNT 24
#define BB_CHOP_BREAK_FRAMES 76800u
#define BB_CHOP_EDGE_SOURCE_FRAMES 16u
#define BB_CHOP_MIX_SHIFT 9
static int32_t bb420_sample_at(uint32_t t,uint32_t i){(void)t;assert(i>=100 && i<200);return (int32_t)(i*10);}
'''+vs+body+'''
int main(void){
bb_chop_voice_t a={0},r={0};a.active=1;a.start_frame=100;a.phase_q16=(100ull<<16)+32768;
a.end_q16=200ull<<16;a.step_q16=32768;a.gain_q15=32767;a.age=32;r=a;r.mode=BB203_REV;
int32_t f=bb_chop_render_voice(0,&a,32767),v=bb_chop_render_voice(0,&r,32767);
assert(v>f && a.phase_q16==r.phase_q16);
for(int i=0;i<200;i++)(void)bb_chop_render_voice(0,&r,32767);
assert(!r.active);
return 0;}
'''
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/"r.c").write_text(c)
            subprocess.run([cc,"-std=c99","-fsanitize=undefined","-o",str(p/"r"),str(p/"r.c")],check=True)
            subprocess.run([str(p/"r")],check=True)
    def test_boot_assets(self):
        audio=(b.PROJECT/b.AUDIO).read_text();ui=(b.PROJECT/b.UI).read_text()
        self.assertIn("phase*3u",audio);self.assertIn("p<2205u",audio)
        self.assertIn("BB199_INK 0x0000u",ui)
        self.assertIn("elapsed/33u",ui)
