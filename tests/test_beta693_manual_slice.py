"""Source and semantic regression tests for FM-1 beta693 manual-slice overlay."""
import importlib.util, subprocess, sys, tempfile, unittest
from pathlib import Path
MOD=Path(__file__).resolve().parents[1]/'hardware/ac791n/tools/beta693_manual_slice.py'
spec=importlib.util.spec_from_file_location('beta693_manual',MOD)
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)

class ManualSliceSource(unittest.TestCase):
    def fixture(self):
        return '''/* dummy baseline */
static uint8_t bb40_displayed_slice;
const char *id1="BETA 4.3.2 FM-1_988"; const char *id2="IDENTITY FM-1_988";
const char *id3="FM-1_988"; const char *id4="FM-1_988"; const char *id5="FM-1_988";
static void bb40_manual_key(uint32_t key) { if(key)bb40_ui_dirty=1u; }
static void bb40_manual_toggle(void) {bb40_preview_stop();}
static void bb40_chop_keys(uint32_t notes) {
    if(notes){
            bb40_cursor_dirty = 1u;
            bb903_not_before = fm1_ticks() + 2u * 1000u * FM1_TICKS_PER_US;
    }
}
static void bb430_handle_buttons(uint32_t notes) {
    uint32_t p=fm1_in.pressed,r=fm1_in.released;
    (void)notes;
    if (bb430_page!=BB430_PAGE_SAMPLER) return;
    if (fm1_in.pressed&(1u<<BB40_BTN_OCT_DOWN)) {
        fm1_in.pressed&=~(1u<<BB40_BTN_OCT_DOWN); bb40_link_chops^=1u; bb40_ui_dirty=1u;
    }
}
static void bb903_render_wave(uint16_t *px, uint32_t sy) {
    uint32_t a=0u,b=100u;
    (void)px;(void)sy;
}
static void bb903_render_edit(uint16_t *px, uint32_t sy) {
    if(bb40_edit_stage==BB40_STAGE_CHOP){
        if (bb40_manual_armed) bb903_text(px,sy,8,184,"MAN REC ARMED  S01 START",BB_RED,1);
        else bb903_text(px,sy,8,184,"KEYS 01-24 SELECT PLAY",BB_GREEN,1);
        bb903_text(px,sy,8,202,bb40_link_chops?"OCT- LINK ON":"OCT- LINK OFF",BB_YELLOW,1);
    }
}
static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes) {
    uint32_t now=fm1_ticks();
    (void)notes;
    if (!bb903_due(now)) return;
}
'''

    def test_patch_installs_all_routes(self):
        src=p.patch(self.fixture())
        for s in ('MANUAL SLICE FEEDBACK INSERT MERGE 990','bb693_split();',
                  'bb693_merge();','OCT+ SPLIT  OCT- MERGE','GLO LINK ON','bb693_last_ui_tick',
                  'bb693_dirty(1u)','bb40_manual_next=(uint8_t)(key+1u)'):
            self.assertIn(s,src)
        self.assertIn('FM-1_988',src)
        self.assertNotIn('bb40_manual_toggle(void) {bb40_preview_stop();}',src)

    def test_one_pass_only(self):
        with self.assertRaises(ValueError):p.patch(p.patch(self.fixture()))

    def test_reject_missing_source(self):
        with self.assertRaises(ValueError):p.patch(self.fixture().replace('static uint8_t bb40_displayed_slice;',''))

    def test_reject_changed_chop_cursor(self):
        with self.assertRaises(ValueError):p.patch(self.fixture().replace('bb40_cursor_dirty = 1u;','bb40_cursor_dirty++;'))

    def test_reject_changed_render_caption(self):
        with self.assertRaises(ValueError):p.patch(self.fixture().replace('MAN REC ARMED  S01 START','CHANGED'))

    def test_reject_changed_ui_gate(self):
        with self.assertRaises(ValueError):p.patch(self.fixture().replace('if (!bb903_due(now)) return;','if (bb903_due(now)) return;'))

    def test_identity_promotion(self):
        s=p.patch(self.fixture());s=p.promote(s,())
        self.assertNotIn('FM-1_988',s)
        self.assertEqual(s.count('FM-1_990'),5)

    def test_no_double_identity(self):
        with self.assertRaises(ValueError):p.promote(p.patch(self.fixture()).replace('id5="FM-1_988"','id5="FM-1_987"'),())

    def test_reject_sixth_generated_identity(self):
        s=p.patch(self.fixture())+'\nconst char *sixth="FM-1_988";\n'
        with self.assertRaisesRegex(ValueError,'expected five generated-C firmware IDs'):
            p.promote(s,())

    def test_reject_incomplete_promotion(self):
        s=p.promote(p.patch(self.fixture()),())
        with self.assertRaisesRegex(ValueError,'firmware identity promotion incomplete'):
            p.validate(s.replace('id5="FM-1_990"','id5="FM-1_988"'),promoted=True)

    def test_preserve_audio_function_boundary(self):
        src=p.patch(self.fixture()); self.assertIn('if(notes){',p.span(src,p.FUNCTIONS['chop_keys'])[2]);
        self.assertIn('bb40_manual_armed=1u;',p.span(src,p.FUNCTIONS['manual_toggle'])[2])

    def test_include_notes_audio_gates(self):
        src=p.patch(self.fixture())
        self.assertIn('if(bb430_seq_running || bb40_manual_armed',src)
        self.assertIn('(uint32_t)(now-bb693_last_ui_tick)>=140u*1000u*FM1_TICKS_PER_US',src)
        self.assertIn('if(bb40_zoom)bb40_wave_cache_valid=0u;',src)

    def test_glo_and_octave_controls_are_scoped(self):
        source=p.patch(self.fixture())
        buttons=p.span(source,p.FUNCTIONS['buttons'])[2]
        self.assertNotIn('FX',buttons)
        self.assertNotIn('bb40_link_chops^=1u; bb40_ui_dirty=1u;',buttons)
        self.assertIn('if(action==1u && (rel&down))bb693_merge();',buttons)
        self.assertIn('if(action==2u && (rel&up))bb693_split();',buttons)
        self.assertIn('if(held==mask || edge==mask)',buttons)

    def test_reject_changed_old_octave_link_handler(self):
        fixture=self.fixture().replace('bb40_link_chops^=1u;', 'bb40_link_chops=1u;')
        with self.assertRaises(ValueError):p.patch(fixture)

class ManualSliceC(unittest.TestCase):
    def test_octave_release_gesture_and_recovery_safety(self):
        test=ManualSliceSource()
        buttons=p.span(p.patch(test.fixture()),p.FUNCTIONS['buttons'])[2]
        src=r'''
#include <stdint.h>
#include <assert.h>
#define BB40_BTN_OCT_DOWN 0u
#define FM1_BTN_OCT_UP 1u
#define BB440_BTN_GLO 7u
#define BB430_PAGE_SAMPLER 1u
#define BB40_STAGE_CHOP 1u
#define BB40_MODE_MAN 3u
static uint32_t bb430_page=BB430_PAGE_SAMPLER;
static uint8_t bb40_edit_mode=1u,bb40_edit_stage=BB40_STAGE_CHOP;
static uint8_t bb40_chop_mode=BB40_MODE_MAN,bb40_manual_armed,bb430_seq_running;
static uint8_t bb40_link_chops=1u;
static uint8_t bb693_oct_pending,bb693_oct_chord;
static uint32_t split_count,merge_count,dirty_count;
static struct { uint32_t pressed,released,buttons; } fm1_in;
static void bb693_split(void){split_count++;}
static void bb693_merge(void){merge_count++;}
static void bb693_dirty(uint8_t wave){(void)wave;dirty_count++;}
''' + buttons + r'''
static void evt(uint32_t held,uint32_t pressed,uint32_t released){
 fm1_in.buttons=held;fm1_in.pressed=pressed;fm1_in.released=released;
 bb430_handle_buttons(0u);
}
int main(void){
 uint32_t up=1u<<FM1_BTN_OCT_UP,down=1u<<BB40_BTN_OCT_DOWN;
 uint32_t glo=1u<<BB440_BTN_GLO;
 uint32_t i;
 for(i=0u;i<4u;i++){
  bb40_chop_mode=(uint8_t)i;
  evt(0u,glo,0u);assert(bb40_link_chops==0u);
  evt(0u,glo,0u);assert(bb40_link_chops==1u);
  evt(up,up,0u);assert(split_count==i);
  evt(0u,0u,up);assert(split_count==i+1u);
  evt(down,down,0u);assert(merge_count==i);
  evt(0u,0u,down);assert(merge_count==i+1u);
 }
 // Never fire on press, and never act on simultaneous octave keys.
 evt(down,down,0u);evt(down|up,up,0u);
 evt(up,0u,down);evt(0u,0u,up);
 assert(merge_count==4u && split_count==4u);
 evt(up|down,up|down,0u);evt(0u,0u,up|down);
 assert(merge_count==4u && split_count==4u);
 // No destructive changes during MAN capture, sequencer, or trim page.
 bb40_manual_armed=1u;evt(up,up,0u);evt(0u,0u,up);
 bb40_manual_armed=0u;bb430_seq_running=1u;
 evt(down,down,0u);evt(0u,0u,down);
 bb430_seq_running=0u;bb40_edit_stage=0u;
 evt(up,up,0u);evt(0u,0u,up);
 assert(merge_count==4u && split_count==4u);
 // No leakage to Synth.
 bb40_edit_stage=BB40_STAGE_CHOP;bb430_page=2u;
 evt(up,up,0u);evt(0u,0u,up);
 assert(merge_count==4u && split_count==4u);
 assert(dirty_count==8u);
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            c=Path(td)/'gesture.c';out=Path(td)/'gesture';c.write_text(src)
            cp=subprocess.run(['clang','-std=c11','-O2','-Wall','-Wextra','-Werror',str(c),'-o',str(out)],capture_output=True,text=True)
            self.assertEqual(cp.returncode,0,cp.stderr)
            exe=subprocess.run([str(out)],capture_output=True,text=True)
            self.assertEqual(exe.returncode,0,exe.stderr)

    def test_manual_capture_split_merge_semantics(self):
        fixture=r'''
#include <stdint.h>
#include <assert.h>
#define BB_CHOP_COUNT 24u
#define BB40_STAGE_CHOP 1u
#define BB40_MODE_MAN 3u
#define BB_CHOP_BREAK_FRAMES 76800u
static uint32_t bb40_slice_start[BB_CHOP_COUNT],bb40_slice_end[BB_CHOP_COUNT];
static int8_t bb40_slice_tune[BB_CHOP_COUNT];
static uint32_t bb40_slice_gain_q15[BB_CHOP_COUNT];
static uint32_t bb40_master_start=100u,bb40_master_end=76000u;
static uint8_t bb40_edit_stage=BB40_STAGE_CHOP,bb40_chop_mode=BB40_MODE_MAN;
static uint8_t bb40_manual_armed=0u,bb40_manual_started=0u,bb40_manual_next=0u;
static uint8_t bb40_active_slices=4u,bb40_selected_slice,bb40_zoom,bb40_wave_cache_valid=1u,bb40_ui_dirty;
static uint8_t bb430_seq_running,bb903_focus_end;
static uint32_t bb40_edit_prev_notes;
static struct {uint32_t notes;} fm1_in;
static struct {uint64_t phase_q16;uint8_t active;} bb40_preview;
static void bb40_preview_stop(void){bb40_preview.active=0u;}
static void bb40_preview_start(uint32_t s,uint32_t e,uint32_t l,uint32_t k){
 (void)e;(void)l;(void)k;bb40_preview.phase_q16=(uint64_t)s<<16u;bb40_preview.active=1u;
}
''' + p.STATE + p.HELPERS + p.MANUAL_KEY + p.MANUAL_TOGGLE + r'''
static void check_contiguous(void){
 uint32_t i;
 assert(bb40_active_slices>=1u && bb40_active_slices<=BB_CHOP_COUNT);
 assert(bb40_slice_start[0]==bb40_master_start);
 assert(bb40_slice_end[bb40_active_slices-1u]==bb40_master_end);
 for(i=0;i<bb40_active_slices;i++){
   assert(bb40_slice_end[i]>bb40_slice_start[i]);
   if(i) assert(bb40_slice_start[i]==bb40_slice_end[i-1u]);
 }
}
int main(void){
 uint32_t i;
 (void)bb693_last_ui_tick;(void)bb693_oct_pending;(void)bb693_oct_chord;
 bb40_manual_toggle();assert(bb40_manual_armed==1u);
 bb40_manual_key(1u);assert(!bb40_manual_started); // S01 is required
 bb40_manual_key(0u);assert(bb40_manual_started && bb40_active_slices==1u);
 check_contiguous();
 bb40_preview.phase_q16=(uint64_t)10000u<<16u;
 bb40_manual_key(1u);assert(bb40_active_slices==2u && bb40_manual_next==2u);
 check_contiguous();
 bb40_preview.phase_q16=(uint64_t)27000u<<16u;
 bb40_manual_key(2u);assert(bb40_active_slices==3u);check_contiguous();
 bb40_manual_key(7u);assert(bb40_active_slices==3u); // only next key accepted
 bb40_manual_toggle();assert(bb40_manual_armed==0u && !bb40_preview.active);
 check_contiguous();
 bb40_selected_slice=1u;bb40_slice_tune[1]=5;bb40_slice_gain_q15[1]=25000u;
 bb693_split();assert(bb40_active_slices==4u && bb40_selected_slice==1u);
 assert(bb40_slice_tune[2]==5 && bb40_slice_gain_q15[2]==25000u);
 check_contiguous();
 bb693_merge();assert(bb40_active_slices==3u && bb40_selected_slice==1u);check_contiguous();
 bb40_selected_slice=0u;bb693_merge();assert(bb40_active_slices==2u);check_contiguous();
 bb430_seq_running=1u;bb693_split();assert(bb40_active_slices==2u);
 bb430_seq_running=0u;bb693_split();assert(bb40_active_slices==3u);check_contiguous();
 bb40_manual_armed=1u;bb693_merge();assert(bb40_active_slices==3u);
 bb40_manual_armed=0u;
 // Check OCT- doubles an equal-grid chop by consuming its next boundary.
 bb40_chop_mode=0u;bb40_active_slices=8u;bb40_selected_slice=2u;
 for(i=0;i<8u;i++){
  bb40_slice_start[i]=100u+i*9000u;
  bb40_slice_end[i]=100u+(i+1u)*9000u;
  bb40_slice_tune[i]=(int8_t)i;
 }
 bb40_master_end=72100u;
 bb693_merge();assert(bb40_chop_mode==BB40_MODE_MAN && bb40_active_slices==7u);
 assert(bb40_selected_slice==2u && bb40_slice_start[2]==18100u && bb40_slice_end[2]==36100u);
 assert(bb40_slice_tune[2]==2);check_contiguous();
 // Inserting splits the selected doubled chop into two equal parts.
 bb693_split();assert(bb40_active_slices==8u && bb40_selected_slice==2u);
 assert(bb40_slice_end[2]==27100u && bb40_slice_start[3]==27100u);check_contiguous();
 // capacity and out-of-range protection
 bb40_selected_slice=1u;
 for(i=0;i<50u;i++){bb693_split();if(bb40_selected_slice>=BB_CHOP_COUNT)break;}
 assert(bb40_active_slices<=BB_CHOP_COUNT);check_contiguous();
 for(i=0;i<50u;i++)bb693_merge();
 assert(bb40_active_slices==1u);check_contiguous();
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'test.c';out=Path(td)/'test';f.write_text(fixture)
            cp=subprocess.run(['clang','-std=c11','-O2','-Wall','-Wextra','-Werror',str(f),'-o',str(out)],capture_output=True,text=True)
            self.assertEqual(cp.returncode,0,cp.stderr)
            exe=subprocess.run([str(out)],capture_output=True,text=True)
            self.assertEqual(exe.returncode,0,exe.stderr)

    def test_no_runtime_64bit_division(self):
        for snippet in (p.STATE,p.HELPERS,p.MANUAL_KEY,p.MANUAL_TOGGLE):
            self.assertNotIn('__udivdi3',snippet)
            self.assertNotIn('malloc(',snippet)

if __name__=='__main__':unittest.main()
