import sys,unittest,subprocess,tempfile,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta199_fm826_ui_review as b199
import beta201_fm827_ui_review as b201
import beta203_fm828_creative_review as b203
import beta205_fm829_roll_review as b
class RollReview(unittest.TestCase):
    def test_source_anchors(self):
        s=b199.transform((ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text())
        s=s.replace("    bb_audio_init();\n    normal_loop();","    bb_audio_init();\n    bb145_timer5_begin();\n    normal_loop();")
        s=b201.refine(s)
        s=b203.refine(b203.once(s,'#include "bb71_stage_d.c"','#include "beta191_bb71_stage_d_fx.c"'))
        n=b.refine(s)
        self.assertIn("case BB65_PAGE_BASS_SEQ:\n                avail|=(1u<<BB430_BTN_SEQ)|(1u<<BB430_BTN_REC)|(1u<<BB430_BTN_EDIT); break;",n)
        # Also exercise the later LED case used in exact B203 source.
        expanded=s.replace("case BB65_PAGE_BASS_SEQ:\n                avail|=(1u<<BB430_BTN_SEQ)|(1u<<BB430_BTN_REC); break;",
            "case BB65_PAGE_BASS_SEQ:\n                /* Bass SEQ has the expanded LED map.\n                 * Keep existing actions. */\n                avail|=(1u<<BB430_BTN_SEQ)|(1u<<BB430_BTN_REC)|\n                       (1u<<BB430_BTN_SEL)|(1u<<BB430_BTN_FX); break;")
        self.assertNotEqual(expanded,s)
        self.assertIn("(1u<<BB430_BTN_REC)|(1u<<BB430_BTN_EDIT)|\n                       (1u<<BB430_BTN_SEL)|(1u<<BB430_BTN_FX);",b.refine(expanded))
        self.assertIn('beta205_piano_roll.inc',n)
        self.assertIn('else if(bb205_active()) bb205_render(px,sy);',n)
        self.assertIn('else if(bb205_active())bb205_toggle();',n)
        for token in ("bb203_seq_off(tick,0u)","bb48_tick_noteoffs(tick)","bb430_seq_trigger_sampler","bb_fm_render(int32_t *out)","beta191_bb71_stage_d_fx.c"):
            self.assertEqual(s.count(token),n.count(token))
    def test_roll_assets(self):
        c=(b.PROJECT/b.ROLL).read_text()
        self.assertIn("bb440_capture_undo(BB430_TRACK_FM)",c)
        self.assertIn("bb66_snapshot()",c)
        self.assertIn("bb60_gate_set",c)
        self.assertIn("bb205_remove_fm",c)
        self.assertIn("bb205_key_for_pitch",c)
        self.assertIn("bb66_raw[i]%period",c)
        self.assertNotIn("malloc(",c)
        self.assertIn("0x07E0u",(b.PROJECT/b.UI).read_text())

    def test_actual_roll_c(self):
        cc=shutil.which("cc")
        if not cc:self.skipTest("host C compiler missing")
        # Compile the actual module, not a Python reimplementation. Mock the
        # existing firmware note fields and renderer, assert exact mutations.
        harness=r'''
#include <stdint.h>
#include <assert.h>
#include <string.h>
#define BB65_PAGE_BASS_SEQ 8u
#define BB430_TRACK_FM 3u
#define BB60_SEQ_VOICES 6u
#define BB48_NONE 255u
#define BB65_NONE 255u
#define BB903_STRIP_H 16u
#define BB40_ENC_K1 0u
#define BB40_ENC_K2 1u
#define BB40_ENC_K3 2u
#define BB40_ENC_K4 3u
#define FM1_NENC 7u
static uint8_t bb430_page,bb65_length=16,bb65_edit_step,bb66_grid=1,
bb65_pattern[64],bb66_free[64],bb430_seq_event[5][64],bb440_seq_length[5],
bb440_seq_grid[5],bb440_seq_edit_step[5],bb440_seq_free[5][64],
bb440_seq_velocity[5][64],bb48_note2[64],bb60_note[4][64],bb62_seq_midi[6][64],
bb440_entry_velocity=100,bb430_seq_running,bb440_countin_active,
bb440_recording_active,bb66_recording,bb440_tools_open,bb66_tools_open,bb430_seq_step;
static int8_t bb61_seq_octave[6][64],bb61_live_octave;
static uint16_t bb66_gate[64],bb66_raw[64],bb440_seq_raw_tick[5][64],
bb440_fm_gate[64],bb48_gate2[64],bb60_gate[4][64],bb430_bpm=94,bb687_count,bb49_print_count;
static uint32_t bb440_transport_tick;
static struct{int32_t enc_steps[7];} fm1_in;
static unsigned undo_count,rect_count;static int max_right;
static uint32_t bb440_grid_ticks(uint32_t g){(void)g;return 24;}
static uint32_t bb60_note_at(uint32_t s,uint32_t k){return k==0?bb430_seq_event[3][s]:k==1?bb48_note2[s]:bb60_note[k-2][s];}
static uint32_t bb60_gate_at(uint32_t s,uint32_t k){return k==0?bb440_fm_gate[s]:k==1?bb48_gate2[s]:bb60_gate[k-2][s];}
static void bb60_gate_set(uint32_t s,uint32_t k,uint32_t g){if(k==0)bb440_fm_gate[s]=g;else if(k==1)bb48_gate2[s]=g;else bb60_gate[k-2][s]=g;}
static uint8_t bb62_clip_midi(int32_t m){return m<1?1:m>127?127:m;}
static void bb66_snapshot(void){undo_count++;}
static void bb440_capture_undo(uint32_t t){assert(t==3);undo_count++;}
static void bb903_mark_full(void){}
static uint32_t bb440_step_tick(uint32_t t,uint32_t s){(void)t;return s*24;}
static uint32_t bb66_step_tick(uint32_t s){return s*24;}
static void bb66_store(uint32_t k,uint32_t t,uint32_t s,uint32_t f){bb65_pattern[s]=k;bb66_gate[s]=75;bb66_raw[s]=t;bb66_free[s]=f;}
static uint32_t bb66_current(uint32_t t){return t/24;}
static void bb903_rect(uint16_t *p,uint32_t sy,int32_t x,int32_t y,int32_t w,int32_t h,uint16_t c){
    (void)p;(void)sy;(void)c;assert(x>=0&&x+w<=240&&y>=0&&y+h<=240&&w>0&&h>0);
    rect_count++;if(x+w>max_right)max_right=x+w;
}
static void bb903_text(uint16_t*p,uint32_t sy,int32_t x,int32_t y,const char*t,uint16_t c,uint32_t z){
    (void)p;(void)sy;(void)c;assert(x>=0&&x+(int32_t)strlen(t)*6*(int32_t)z<=240&&y+7*(int32_t)z<=240);
}
static void bb40_num3(char*n,uint32_t p){(void)p;memcpy(n,"000",4);}
static void bb682_number2(char*n,uint32_t p){(void)p;memcpy(n,"00",3);}
static void bb67_number4(char*n,uint32_t p){(void)p;memcpy(n,"0000",5);}
#include "beta205_piano_roll.inc"
int main(void){
    memset(bb430_seq_event,255,sizeof bb430_seq_event);
    memset(bb48_note2,255,sizeof bb48_note2);memset(bb60_note,255,sizeof bb60_note);
    memset(bb65_pattern,255,sizeof bb65_pattern);
    bb440_seq_length[3]=64;bb205_pitch[0]=60;bb205_toggle();
    assert(bb205_midi(0,0)==60&&bb60_gate_at(0,0)==75);
    bb205_pitch[0]=64;bb205_toggle();bb60_gate_set(0,1,300);
    assert(bb205_midi(0,1)==64&&bb60_gate_at(0,1)==300);
    bb205_pitch[0]=60;bb205_toggle();
    assert(bb205_midi(0,0)==64&&bb60_gate_at(0,0)==300&&bb60_note_at(0,1)==255);
    bb205_pitch[0]=64;fm1_in.enc_steps[2]=1;fm1_in.enc_steps[3]=2;
    bb205_controls();assert(bb60_gate_at(0,0)==325&&bb440_seq_velocity[3][0]==108);
    bb430_seq_running=1;bb205_toggle();assert(bb205_midi(0,0)==64);bb430_seq_running=0;
    bb430_page=BB65_PAGE_BASS_SEQ;bb205_pitch[1]=48;bb205_toggle();assert(bb65_pattern[0]==12);
    bb66_gate[0]=300;bb205_pitch[1]=50;bb205_toggle();assert(bb65_pattern[0]==14&&bb66_gate[0]==300);
    bb205_toggle();assert(bb65_pattern[0]==255);
    assert(undo_count>=6);
    /* Four-step phrase: a wrap-crossing note must not paint disabled steps. */
    max_right=0;rect_count=0;
    for(uint32_t sy=0;sy<240;sy+=16)bb205_bar(0,sy,48,43,90,60,96,0,24,1);
    assert(rect_count>=2&&max_right==88); /* spans two physical LCD strips */
    for(uint32_t sy=0;sy<240;sy+=16)bb205_render(0,sy);
    return 0;
}'''
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);(p/"roll.c").write_text(harness)
            subprocess.run([cc,"-std=c99","-fsanitize=undefined","-I",str(b.PROJECT),
                            "-o",str(p/"roll"),str(p/"roll.c")],check=True)
            subprocess.run([str(p/"roll")],check=True)
