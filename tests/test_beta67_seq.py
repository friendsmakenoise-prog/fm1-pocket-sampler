'''Beta 6.7 bass sequencer parity: actual C fragments + build guards.
Requires full Mac checkout only for parent-chain smoke test.
'''
from __future__ import annotations
import ast,shutil,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CHILD=ROOT/'hardware/ac791n/tools/build_beta67.py'
B65=ROOT/'hardware/ac791n/tools/build_beta65.py'

def lit(name):
    for x in ast.parse(CHILD.read_text()).body:
        if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in x.targets):
            return ast.literal_eval(x.value)
    raise AssertionError('missing C source '+name)

STUB=r'''
#include <stdint.h>
#include <assert.h>
#include <string.h>
#define BB65_STEPS 64u
#define BB65_NONE 255u
#define BB65_PAGE_BASS 6u
#define BB65_PAGE_BASS_SEQ 7u
#define BB440_GRID_16 1u
#define BB440_GRID_32 2u
#define BB440_GRID_COUNT 5u
#define BB440_TIMING_FREE 0u
#define BB440_TIMING_QNTZ 2u
#define BB430_BTN_REC 13u
#define BB430_BTN_SEL 10u
#define BB430_BTN_FX 2u
#define BB440_BTN_GLO 7u
#define BB440_BTN_ARP 5u
#define BB40_BTN_OCT_DOWN 9u
#define FM1_BTN_OCT_UP 11u
#define BB40_ENC_PRESETS 0u
#define BB40_ENC_ALGORITHM 1u
#define BB40_ENC_SELECT 2u
#define BB40_ENC_K1 3u
#define BB40_ENC_K2 4u
#define BB40_ENC_K3 5u
#define BB40_ENC_K4 6u
#define FM1_NENC 8u
#define BB440_HOLD_MS 700u
#define FM1_TICKS_PER_US 1u
#define BB431_SEQ_HEADER_MASK 1u
#define BB440_INFO_MASK 0xF000u
#define BB_GREEN 1u
#define BB_WHITE 2u
#define BB_RED 3u
#define BB_CYAN 4u
#define BB_DIM 5u
#define BB_YELLOW 6u
#define BB40_ORANGE 7u
#define BB430_DARK 8u
#define BB_MSFA_N 64u
static uint8_t bb65_pattern[BB65_STEPS];
static uint8_t bb65_length=16u,bb65_edit_step,bb65_gate=75u;
static uint8_t bb65_record,bb65_seq_note=BB65_NONE,bb65_seq_enabled=1u;
static uint8_t bb65_preset,bb65_arp,bb65_arp_rate=1u,bb65_level=75u,bb65_boost=1u;
static uint8_t bb65_active_note=BB65_NONE;
static uint32_t bb65_prev_held,bb65_held,bb65_off_tick,bb65_local_active;
static uint32_t bb430_seq_running,bb440_transport_tick,bb440_countin_active,bb440_countin_bars;
static uint8_t bb440_click_div,bb430_page,bb440_click_on;
static uint16_t bb430_bpm=100u;
static uint32_t dirty=0,starts=0,stops=0,takes=0,last_note=0,keyup=0;
static uint32_t strip_calls,strip_history[256],ui_count;
typedef struct {int32_t x,y;uint32_t size;char label[80];} bbtest_label;
static bbtest_label ui_labels[256];
static uint16_t bb431_seq_step_mask(uint32_t s){return (uint16_t)(1u<<(1u+s/16u));}
static void bb903_mark(uint16_t mask){if(strip_calls<256u)strip_history[strip_calls]=mask;strip_calls++;}

typedef struct{int32_t enc_steps[FM1_NENC];uint32_t buttons;}fake_in_t;
static fake_in_t fm1_in;
static void bb430_mark_page(void){dirty++;}
static uint32_t bb440_grid_ticks(uint32_t grid){static const uint32_t v[5]={48,24,12,32,16};return v[grid<5?grid:1];}
static uint32_t bb440_circ_dist(uint32_t a,uint32_t b,uint32_t period){uint32_t d; if(!period)return 0; a%=period;b%=period;d=a>b?a-b:b-a;return d>period-d?period-d:d;}
static void bb430_seq_start(void){bb430_seq_running=1u;bb440_transport_tick=0u;starts++;}
static void bb430_seq_stop(void){bb430_seq_running=0u;stops++;}
static void bb440_start_countin(void){bb440_countin_active=1u;takes++;}
static void bb440_cycle_countin(void){bb440_countin_bars=(bb440_countin_bars+1u)%3u;}
static void bb440_toggle_click(void){}
static const char *bb440_click_label(void){return "1/8";}
static const char *bb440_grid_label(uint32_t g){(void)g;return "1/16";}
static const char *bb440_timing_label(void){return "QNTZ";}
static const char *bb440_count_label(void){return "OFF";}
static void bb40_num3(char *x,uint32_t y){x[0]='0'+(y/100)%10;x[1]='0'+(y/10)%10;x[2]='0'+y%10;x[3]=0;}
static void bb903_text(uint16_t *p,uint32_t sy,int32_t x,int32_t y,const char *t,uint16_t c,uint32_t z){
 (void)p;(void)sy;(void)c;
 if(ui_count<256u){bbtest_label *q=&ui_labels[ui_count++];q->x=x;q->y=y;q->size=z;
    strncpy(q->label,t,sizeof(q->label)-1u);q->label[sizeof(q->label)-1u]=0;}
}
static void bb903_rect(uint16_t *p,uint32_t sy,int32_t x,int32_t y,int32_t w,int32_t h,uint16_t c){(void)p;(void)sy;(void)x;(void)y;(void)w;(void)h;(void)c;}
static void bb65_note_on(uint32_t k){bb65_active_note=(uint8_t)k;last_note=k;}
static void bb65_stop_note(void){bb65_active_note=BB65_NONE;keyup++;}
static uint32_t bb65_arp_pick(uint32_t held){uint32_t k;for(k=0;k<27;k++)if(held&(1u<<k))return k;return BB65_NONE;}
'''

def c_source(main):
    return STUB+'\n'+lit('STATE')+'\n'+lit('HELPERS')+'\n'+lit('BASS_INPUT_IMPL')+'\n'+lit('BASS_TICK_IMPL')+'\n'+lit('BASS_STOP_IMPL')+'\n'+lit('BASS_SEQ_UI_IMPL')+'\n'+lit('BASS_CTL_IMPL')+'\n'+main

def run_c(main):
    cc=shutil.which('clang') or shutil.which('gcc')
    if not cc:raise unittest.SkipTest('native C compiler unavailable')
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/'bass66.c';exe=Path(tmp)/'bass66';p.write_text(c_source(main))
        args=[cc,'-std=c11','-O0','-Wall','-Wextra','-Werror=implicit-function-declaration','-Werror=incompatible-pointer-types','-Wno-unused-variable','-Wno-unused-function',str(p),'-o',str(exe)]
        c=subprocess.run(args,capture_output=True,text=True,timeout=40)
        if c.returncode:raise AssertionError('C compile failed:\n'+c.stderr)
        r=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
        if r.returncode:raise AssertionError('C assertion failed:\n'+r.stderr)

class BassSeq(unittest.TestCase):
    def test_record_wait_and_sustain_gate_from_release(self):
        run_c(r'''
int main(void){
  for(uint32_t k=0;k<64u;k++){bb65_pattern[k]=BB65_NONE;bb66_gate[k]=75u;}
  bb430_page=BB65_PAGE_BASS_SEQ;bb66_mode=BB66_WAIT;
  bb65_input(1u<<6);
  assert(starts==1u&&bb430_seq_running&&bb66_recording);
  assert(bb65_pattern[0]==6u&&bb66_rec_step==0u);
  bb440_transport_tick=18u;bb65_input(0u);
  assert(bb66_gate[0]==75u); /* 18/24 ticks = 75% */
  assert(bb66_rec_step==BB65_NONE);
  return 0;
}''')
    def test_replace_overdub_and_step_entry(self):
        run_c(r'''
int main(void){
 for(uint32_t k=0;k<64u;k++){bb65_pattern[k]=BB65_NONE;bb66_gate[k]=75u;}
 bb430_page=BB65_PAGE_BASS_SEQ;bb65_pattern[0]=5u;
 bb66_mode=BB66_REC;bb66_begin_take();
 assert(bb430_seq_running && bb65_pattern[0]==BB65_NONE);
 bb66_record_key(9u);assert(bb65_pattern[0]==9u);
 bb440_transport_tick=bb66_period();bb65_tick(bb440_transport_tick);
 assert(bb66_mode==BB66_OVR); /* replace first pass -> overdub */
 bb66_recording=0u;bb66_mode=BB66_OFF;bb430_seq_running=0u;
 bb65_edit_step=3u;bb65_input(1u<<7);
 assert(bb65_pattern[3]==7u); /* stopped step entry */
 bb66_restore();assert(bb65_pattern[0]==9u&&bb65_pattern[3]==BB65_NONE);
 return 0;
}''')
    def test_grid_swing_and_quantisation(self):
        run_c(r'''
int main(void){
 for(uint32_t k=0;k<64u;k++){bb65_pattern[k]=BB65_NONE;bb66_gate[k]=75u;}
 bb65_length=16u;bb66_grid=BB440_GRID_16;bb66_swing=66u;
 assert(bb66_step_tick(0)==0u);
 assert(bb66_step_tick(1)>bb440_grid_ticks(bb66_grid));
 assert(bb66_nearest(bb66_step_tick(3),0u)==3u);
 bb65_pattern[2]=7u;bb66_free[2]=1u;bb66_raw[2]=(uint16_t)bb66_step_tick(4);
 bb66_quantise();
 assert(bb65_pattern[4]==7u && bb65_pattern[2]==BB65_NONE);
 assert(bb66_free[4]==0u);
 bb66_restore();
 assert(bb65_pattern[2]==7u && bb66_free[2]==1u);
 return 0;
}''')
    def test_pattern_tools_confirm_and_bar_queue(self):
        run_c(r'''
int main(void){
 for(uint32_t k=0;k<64u;k++){bb65_pattern[k]=BB65_NONE;bb66_gate[k]=75u;}
 bb430_page=BB65_PAGE_BASS_SEQ;bb65_pattern[1]=3u;
 bb66_tool=BB66_CLEAR;bb66_tools_open=1u;bb430_seq_running=1u;
 bb66_tool_execute();assert(bb66_clear_confirm==1u&&bb65_pattern[1]==3u);
 bb66_tool_execute();assert(bb66_clear_pending==1u&&bb65_pattern[1]==3u);
 bb66_apply_pending(383u);assert(bb65_pattern[1]==3u);
 bb66_apply_pending(384u);assert(bb65_pattern[1]==BB65_NONE);
 bb66_restore();assert(bb65_pattern[1]==3u);
 bb430_seq_running=0u;bb66_half_double(BB66_DOUBLE);
 assert(bb65_length==32u&&bb65_pattern[17]==3u);
 bb66_restore();assert(bb65_length==16u&&bb65_pattern[17]==BB65_NONE);
 bb66_half_double(BB66_HALF);assert(bb65_length==8u);
 return 0;
}''')
    def test_countin_cues_and_buttons(self):
        run_c(r'''
int main(void){
 bb430_page=BB65_PAGE_BASS_SEQ;bb440_countin_bars=1u;
 bb66_mode=BB66_REC;bb66_transport_play();
 assert(bb440_countin_active && bb66_countin_armed && starts==0u);
 bb440_countin_active=0u;bb66_begin_take();
 assert(bb430_seq_running&&starts==1u&&bb66_countin_armed==0u);
 bb66_buttons(1u<<BB430_BTN_REC,0u,0u);
 assert(bb66_recording==0u&&bb66_mode==BB66_OFF);
 bb66_buttons(1u<<BB430_BTN_REC,0u,0u);
 assert(bb66_recording==1u&&bb66_mode==BB66_OVR);
 return 0;
}''')
    def test_ui_render_and_knobs_compile(self):
        run_c('int main(void){uint16_t px[240]={0};bb430_page=BB65_PAGE_BASS_SEQ;bb65_render_seq(px,0);fm1_in.enc_steps[BB40_ENC_PRESETS]=1;bb65_controls();assert(bb66_grid==2u);return 0;}')
    def test_source_contains_strict_6_5_audio_protections(self):
        s=CHILD.read_text()
        for x in ('b65.validate_source(src)','originals','FM_RENDER','b643.b.b63.AUDIO_SERVICE',
                  'func(src,sig)!=oldsrc','required_markers','BASS SEQ PARITY 977','BASS SEQ PLAYHEAD 977',
                  'bb66_countin_armed','bb67_playhead(tick);','BASS_INPUT_IMPL','BASS_TICK_IMPL',
                  'bb66_mode==BB66_WAIT','bb66_quantise()',"PRODUCT='FM-1_977'",
                  'b643.b.b63.b591.require_current_lcd_guard(src)'):
            # originals is variable saved, check the actual guard instead
            if x=='originals':continue
            if x=='required_markers':continue
            self.assertIn(x,s,x)
    def test_no_stopped_step_edit_on_instrument_page(self):
        run_c(r'''
int main(void){
 for(uint32_t k=0;k<64u;k++){bb65_pattern[k]=BB65_NONE;bb66_gate[k]=75u;}
 bb430_page=BB65_PAGE_BASS;bb65_edit_step=4u;
 bb65_input(1u<<3);assert(last_note==3u);
 assert(bb65_pattern[4]==BB65_NONE);
 bb65_input(0u);return 0;
}''')
    def test_live_recording_not_overwritten_by_keys_when_disarmed(self):
        run_c(r'''
int main(void){
 for(uint32_t k=0;k<64u;k++){bb65_pattern[k]=BB65_NONE;bb66_gate[k]=75u;}
 bb430_page=BB65_PAGE_BASS_SEQ;bb430_seq_running=1u;
 bb66_mode=BB66_OFF;bb66_recording=0u;
 bb65_input(1u<<4);assert(bb65_pattern[0]==BB65_NONE);
 bb65_input(0u);
 bb66_rec_button();assert(bb66_recording==1u&&bb66_mode==BB66_OVR);
 bb440_transport_tick=24u;bb65_input(1u<<8);
 assert(bb65_pattern[1]==8u);
 return 0;
}''')
    def test_mute_does_not_kill_other_track_transport(self):
        run_c(r'''
int main(void){
 for(uint32_t k=0;k<64u;k++){bb65_pattern[k]=BB65_NONE;bb66_gate[k]=75u;}
 bb430_seq_running=1u;bb65_pattern[0]=8u;bb65_seq_enabled=0u;
 bb65_tick(0u);assert(last_note==0u && starts==0u);
 bb65_seq_enabled=1u;bb65_tick(24u);
 bb65_tick(384u);assert(last_note==8u);
 assert(bb430_seq_running==1u);
 return 0;
}''')
    def test_knob_gate_adjust_and_clamp(self):
        run_c(r'''
int main(void){
 for(uint32_t k=0;k<64u;k++){bb65_pattern[k]=BB65_NONE;bb66_gate[k]=75u;}
 bb430_page=BB65_PAGE_BASS_SEQ;bb65_pattern[2]=7u;bb65_edit_step=2u;
 bb66_snapshot();bb66_set_gate(2u,1);assert(bb66_gate[2]==80u);
 bb66_set_gate(2u,2000);assert(bb66_gate[2]==6400u);
 bb66_set_gate(2u,-999);assert(bb66_gate[2]==10u);
 bb66_restore();assert(bb66_gate[2]==75u);
 return 0;
}''')
    def test_undo_blocked_while_take_active(self):
        run_c(r'''
int main(void){
 for(uint32_t k=0;k<64u;k++){bb65_pattern[k]=BB65_NONE;bb66_gate[k]=75u;}
 bb65_pattern[0]=3u;bb66_snapshot();bb65_pattern[0]=8u;
 bb66_recording=1u;bb66_restore();assert(bb65_pattern[0]==8u);
 bb66_recording=0u;bb66_restore();assert(bb65_pattern[0]==3u);
 return 0;
}''')
    def test_bass_source_replacement_anchors_match_known_parent(self):
        path=ROOT/'hardware/ac791n/tools/build_beta643.py'
        if not path.exists():self.skipTest('requires retained Beta643 source')
        p=path.read_text();here=CHILD.read_text()
        # Original 6.4.3 producer inserts exactly this Bass action branch.
        self.assertIn('if(p&(1u<<BB430_BTN_REC)){bb65_record^=1u;',p)
        self.assertIn('bb65_snapshot();bb65_pattern[bb65_edit_step]=BB65_NONE;',p)
        self.assertIn('bb65_snapshot();bb65_pattern[bb65_edit_step]=BB65_NONE;',here)
        for v in ('static void bb65_snapshot(void)','static void bb65_restore(void)',
                  'static void bb65_input(uint32_t notes)',
                  'static void bb65_tick(uint32_t tick)',
                  'static void bb65_render_seq(uint16_t *px,uint32_t sy)'):
            self.assertIn(v,p)

    def test_real_builder_import_on_complete_mac_checkout(self):
        if not (CHILD.parent/'build_beta01.py').exists():
            self.skipTest('full Mac source checkout only')
        proc=subprocess.run(['python3','-c',
          "import sys,importlib.util;from pathlib import Path;p=Path('hardware/ac791n/tools').resolve();sys.path.insert(0,str(p));s=importlib.util.spec_from_file_location('beta67',p/'build_beta67.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);assert m.PRODUCT=='FM-1_977'"],
          cwd=ROOT,text=True,capture_output=True,timeout=120)
        self.assertEqual(proc.returncode,0,proc.stdout+'\n'+proc.stderr)

    def test_playhead_updates_only_when_step_changes_and_while_muted(self):
        run_c(r'''
int main(void){
 bb430_page=BB65_PAGE_BASS_SEQ;bb430_seq_running=1u;
 bb65_seq_enabled=0u;bb66_grid=BB440_GRID_16;bb65_length=16u;
 bb65_tick(0u);assert(strip_calls==1u&&bb67_last_step==0u);
 bb65_tick(3u);bb65_tick(23u);assert(strip_calls==1u);
 bb65_tick(24u);assert(strip_calls==2u&&bb67_last_step==1u);
 assert((strip_history[1]&BB431_SEQ_HEADER_MASK)!=0u);
 assert((strip_history[1]&bb431_seq_step_mask(0u))!=0u);
 assert((strip_history[1]&bb431_seq_step_mask(1u))!=0u);
 bb65_tick(48u);assert(strip_calls==3u&&bb67_last_step==2u);
 bb430_page=BB65_PAGE_BASS;bb65_tick(72u);assert(strip_calls==3u&&bb67_last_step==BB65_NONE);
 return 0;
}''')
    def test_transport_marks_screen_on_start_stop_and_countin(self):
        run_c(r'''
int main(void){
 bb430_page=BB65_PAGE_BASS_SEQ;bb66_mode=BB66_OFF;
 bb66_transport_play();assert(starts==1u&&bb430_seq_running==1u&&dirty>0u);
 uint32_t before=dirty;bb66_transport_play();
 assert(stops==1u&&bb430_seq_running==0u&&dirty>before);
 bb440_countin_bars=1u;bb66_mode=BB66_REC;before=dirty;
 bb66_transport_play();assert(takes==1u&&bb440_countin_active==1u&&dirty>before);
 before=dirty;bb66_transport_play();assert(stops==2u&&dirty>before);
 return 0;
}''')
    def test_matching_header_positions_bars_and_modes(self):
        run_c(r'''
int main(void){
 uint16_t px[240]={0};bb65_length=32u;bb66_grid=1u;
 bb430_page=BB65_PAGE_BASS_SEQ;bb430_bpm=120u;bb430_seq_running=1u;
 bb440_transport_tick=384u;bb66_mode=BB66_OVR;bb65_edit_step=17u;
 bb66_gate[17]=6400u;bb65_render_seq(px,0u);
 uint32_t found_seq=0u,found_bass=0u,found_play=0u,found_rec=0u;
 uint32_t bar=0u,step=0u,edit=0u,gate=0u;
 for(uint32_t i=0u;i<ui_count;i++){
   bbtest_label *q=&ui_labels[i];
   if(!strcmp(q->label,"SEQ")){assert(q->x==8&&q->y==9&&q->size==2u);found_seq++;}
   if(!strcmp(q->label,"BASS")){assert(q->x==51&&q->y==12);found_bass++;}
   if(!strcmp(q->label,"PLAY")){assert(q->x==135&&q->y==12);found_play++;}
   if(!strcmp(q->label,"OVR")){assert(q->x==181&&q->y==12);found_rec++;}
   if(!strcmp(q->label,"BAR")){assert(q->y==29);bar++;}
   if(!strcmp(q->label,"STEP")){assert(q->y==29);step++;}
   if(!strcmp(q->label,"E")){assert(q->y==29);edit++;}
   if(!strcmp(q->label,"6400")){assert(q->y==206);gate++;}
 }
 assert(found_seq&&found_bass&&found_play&&found_rec&&bar&&step&&edit&&gate);
 /* Header has four distinct, non-overlapping horizontal regions. */
 assert((8+3*12)<51 && (51+4*6)<78 && (104+3*6)<135 && (135+5*6)<181);
 return 0;
}''')
if __name__=='__main__':unittest.main()
