"""Compile actual injected bass/Home/mixer rendering and controls as C11."""
import ast, shutil, subprocess, tempfile, unittest
from pathlib import Path
P=Path(__file__).resolve().parents[1]/'hardware/ac791n/tools/build_beta642.py'

def literal(name):
    for n in ast.parse(P.read_text()).body:
        if isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id==name for x in n.targets):
            return ast.literal_eval(n.value)
    raise AssertionError(name)

class CompileUIScope(unittest.TestCase):
    def test_undo_prototypes_before_button_dispatch(self):
        """Replicate real generated C ordering: buttons precede bass helper bodies."""
        cc=shutil.which('clang') or shutil.which('cc')
        if not cc:raise unittest.SkipTest('no native C compiler')
        mini='#include <stdint.h>\n#define BB_MSFA_N 64u\n#define FM1_TICKS_PER_US 1u\nstatic uint32_t bb430_seq_running,bb440_transport_tick;\nstatic uint16_t bb430_bpm=90;\nstatic uint8_t bb430_page;\ntypedef struct {uint8_t key;} bb_msfa_voice_t;\nstatic void bb_msfa_voice_init(bb_msfa_voice_t *v,const uint8_t *p,uint8_t n,uint8_t vel){(void)p;(void)n;(void)vel;v->key=1;}\nstatic void bb_msfa_voice_keyup(bb_msfa_voice_t *v){v->key=255;}\nstatic void bb430_mark_page(void){}\nstatic uint32_t fm1_ticks(void){return 0;}\n'
        mini+=literal('BASS_STATE')+"\n"
        mini+="static void bb65_simulated_early_button(void){bb65_snapshot();bb65_restore();}\n"
        mini+=literal('BASS_HELPERS')
        mini+="int main(void){bb65_init();bb65_simulated_early_button();return 0;}\n"
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'bass_order.c';out=Path(d)/'bass_order'
            src.write_text(mini)
            x=subprocess.run([cc,'-std=c11','-Wall','-Werror','-Wno-unused-function',
              '-Wno-unused-variable',str(src),'-o',str(out)],capture_output=True,text=True)
            self.assertEqual(x.returncode,0,x.stderr)
            x=subprocess.run([str(out)],capture_output=True,text=True)
            self.assertEqual(x.returncode,0,x.stderr)
    def test_actual_ui_c_compiles(self):
        cc=shutil.which('clang') or shutil.which('cc')
        if not cc:raise unittest.SkipTest('no native C compiler')
        prefix='''#include <stdint.h>
#define BB_MSFA_N 64u
#define BB40_ENC_K1 0u
#define BB40_ENC_K2 1u
#define BB40_ENC_K3 2u
#define BB40_ENC_K4 3u
#define BB40_ENC_ALGORITHM 4u
#define BB40_ENC_PRESETS 5u
#define FM1_NENC 7u
#define FM1_TICKS_PER_US 1u
#define BB_GREEN 0x1000u
#define BB_WHITE 0x1000u
#define BB_RED 0x1000u
#define BB_YELLOW 0x1000u
#define BB_CYAN 0x1000u
#define BB_DIM 0x1000u
#define BB430_DARK 0x1000u
#define BB430_BLUE 0x1000u
#define BB430_GOLD 0x1000u
#define BB40_ORANGE 0x1000u
#define BB40_PINK 0x1000u
typedef struct {uint8_t key;} bb_msfa_voice_t;
static void bb_msfa_voice_init(bb_msfa_voice_t *v,const uint8_t *p,uint8_t n,uint8_t vel){(void)p;(void)vel;v->key=n;}
static void bb_msfa_voice_keyup(bb_msfa_voice_t *v){v->key=255;}
static uint32_t bb430_seq_running,bb440_transport_tick;
static uint8_t bb430_page,bb430_home_sel;
static uint16_t bb430_bpm=90;
static uint8_t bb64_batt_valid,bb64_batt_bars;
static uint8_t bb53_level[5]={100,100,100,65,100};
static uint8_t bb53_mute[5];
static void bb430_mark_page(void){}
static uint32_t fm1_ticks(void){return 0;}
static struct {int32_t enc_steps[7];} fm1_in;
static void bb40_num3(char *d,uint32_t n){d[0]='0'+(n%10);d[1]=0;}
static void bb903_text(uint16_t *p,uint32_t sy,int32_t x,int32_t y,const char *t,uint16_t color,uint32_t scale){(void)p;(void)sy;(void)x;(void)y;(void)t;(void)color;(void)scale;}
static void bb903_rect(uint16_t *p,uint32_t sy,int32_t x,int32_t y,int32_t w,int32_t h,uint16_t color){(void)p;(void)sy;(void)x;(void)y;(void)w;(void)h;(void)color;}
static void bb430_box(uint16_t *p,uint32_t sy,int32_t x,int32_t y,int32_t w,int32_t h,uint16_t c,uint16_t d){(void)p;(void)sy;(void)x;(void)y;(void)w;(void)h;(void)c;(void)d;}
'''
        text=(prefix+literal('BASS_STATE')+literal('BASS_HELPERS')+
              literal('BASS_UI')+literal('HOME_UI')+literal('MIXER_UI64')+
              '\nint main(void){uint16_t p[240]={0};bb65_init();bb65_render(p,0);bb65_render_seq(p,0);bb430_render_home(p,0);bb430_render_mixer(p,0);bb65_controls();return 0;}\n')
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'ui.c';binary=Path(d)/'ui';src.write_text(text)
            r=subprocess.run([cc,'-std=c11','-Wall','-Werror',
                              '-Wno-unused-function','-Wno-unused-variable',str(src),'-o',str(binary)],
                             text=True,capture_output=True)
            self.assertEqual(r.returncode,0,r.stderr)
            r=subprocess.run([str(binary)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
