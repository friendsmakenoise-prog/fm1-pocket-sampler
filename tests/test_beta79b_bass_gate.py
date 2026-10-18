"""Offline Bass gate safety and native C regression. Not a firmware build."""
import sys, subprocess, tempfile, unittest, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'hardware/ac791n/tools'))
import beta79b_bass_gate_controls as fix
BASE=ROOT/'hardware/ac791n/baselines/bboy_fm763_source.c'

def grab(source,name):
    m=re.search(r'(?:static\s+)?(?:inline\s+)?(?:__attribute__\(\(noinline,used\)\)\s+)?(?:void|int64_t|int32_t) '+re.escape(name)+r'\([^\n]*\)\s*\{',source)
    if not m:raise ValueError('not found '+name)
    start=m.start();depth=0
    for i in range(source.index('{',start),len(source)):
        if source[i]=='{':depth+=1
        elif source[i]=='}':
            depth-=1
            if not depth:return source[start:i+1]
    raise ValueError('unbalanced '+name)

class TestBass(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=BASE.read_text();cls.new=fix.patch(cls.old)
    def test_pinned_parent(self):self.assertEqual(fix.sha(self.old),fix.PARENT_SHA)
    def test_reversible(self):self.assertEqual(fix.shadow(self.new),self.old)
    def test_exact_candidate_sha(self):self.assertEqual(fix.sha(self.new),fix.TARGET_SHA)
    def test_changes_are_small(self):self.assertLess(len(self.new)-len(self.old),950)
    def test_no_dsp_changed(self):
        for fn in ('bb65_note_on','bb65_tick','bb76_insert_bus','bb77_delay_tap_bus'):
            self.assertEqual(grab(self.old,fn),grab(self.new,fn),fn)
    def test_recorder_gate_formula_identical(self):self.assertEqual(grab(self.old,'bb66_key_released'),grab(self.new,'bb66_key_released'))
    def test_global_stop_commits_before_clock_reset(self):
        s=grab(self.new,'bb430_seq_stop');self.assertLess(s.index('bb66_key_released(bb66_rec_key)'),s.index('bb430_seq_running=0u'))
    def test_second_key_closes_before_stepping(self):
        s=grab(self.new,'bb66_record_key');self.assertLess(s.index('bb66_key_released(bb66_rec_key)'),s.index('local=bb440_transport_tick'))
    def test_rec_off_closes_before_flag(self):
        self.assertIn('if(bb66_recording){bb66_key_released(bb66_rec_key);bb66_recording=0u;',grab(self.new,'bb66_rec_button'))
    def test_leave_bass_seq_closes(self):
        for name in ('bb430_open_seq','bb430_go_home'):
            self.assertIn('bb66_key_released(bb66_rec_key)',grab(self.new,name))
    def test_arp_release_unblocked(self):
        self.assertNotIn('bb430_page==BB65_PAGE_BASS_SEQ && !bb65_arp',grab(self.new,'bb65_input'))
    def test_native_real_recording_functions(self):
        src=grab(self.new,'bb66_record_key')+'\n'+grab(self.new,'bb66_key_released')
        defs=r'''
#include <stdint.h>
#include <assert.h>
#define BB65_NONE 255u
#define BB65_STEPS 64u
#define BB66_WAIT 3u
#define BB66_REC 1u
#define BB66_OVR 2u
#define BB66_STEP 4u
#define BB440_TIMING_QNTZ 2u
#define BB440_TIMING_FREE 1u
static uint8_t bb430_seq_running=1u,bb66_mode=BB66_OVR,bb66_recording=1u,bb65_record=1u,bb440_countin_active;
static uint8_t bb66_rec_step=BB65_NONE,bb66_rec_key=BB65_NONE,bb65_length=16u,bb65_edit_step=0u,bb66_grid=1u,bb66_timing=BB440_TIMING_QNTZ;
static uint32_t bb440_transport_tick=0u,bb66_rec_on_tick,bb66_rec_start_tick;
static uint16_t bb66_gate[BB65_STEPS];
static uint8_t bb65_pattern[BB65_STEPS];
static int marks;
static void bb66_mark(void){marks++;}
static uint32_t bb66_period(void){return 384u;}
static uint32_t bb440_grid_ticks(uint32_t x){(void)x;return 24u;}
static uint32_t bb66_nearest(uint32_t local,uint32_t straight){(void)straight;return (local+12u)/24u%16u;}
static uint32_t bb66_step_tick(uint32_t s){return s*24u;}
static void bb66_snapshot(void){}
static void bb66_clear(void){}
static void bb430_seq_start(void){bb430_seq_running=1;bb440_transport_tick=0;}
static void bb66_store(uint32_t key,uint32_t local,uint32_t step,uint32_t free_timing){
 (void)local;(void)free_timing;bb65_pattern[step]=(uint8_t)key;bb66_gate[step]=75u;
}
static void bb66_key_released(uint32_t key);
'''
        main=r'''
static void reset_all(void){
 bb430_seq_running=1;bb66_mode=BB66_OVR;bb66_recording=1;
 bb66_rec_step=BB65_NONE;bb66_rec_key=BB65_NONE;bb440_transport_tick=0;
 for(int i=0;i<64;i++){bb65_pattern[i]=BB65_NONE;bb66_gate[i]=75;}
}
int main(void){
 reset_all();bb440_transport_tick=1;bb66_record_key(4);
 bb440_transport_tick=13;bb66_key_released(4);
 assert(bb66_gate[0]==50 && bb66_rec_step==BB65_NONE);
 reset_all();bb440_transport_tick=1;bb66_record_key(4);
 bb440_transport_tick=29;bb66_record_key(7);
 assert(bb66_gate[0]==117);
 assert(bb66_rec_key==7 && bb66_rec_step==1);
 bb66_key_released(4);
 assert(bb66_rec_key==7);
 bb440_transport_tick=41;bb66_key_released(7);
 assert(bb66_gate[1]==50);
 reset_all();bb440_transport_tick=1;bb66_record_key(8);
 bb440_transport_tick=49;bb66_key_released(bb66_rec_key);
 assert(bb66_gate[0]==200);
 bb430_seq_running=0;bb440_transport_tick=0;
 assert(bb66_gate[0]==200);
 reset_all();bb440_transport_tick=1;bb66_record_key(9);
 bb440_transport_tick=16;bb66_key_released(2);assert(bb66_rec_key==9);
 bb66_recording=0;bb66_key_released(9);assert(bb66_gate[0]==75);
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as temp:
            c=Path(temp)/'bass.c';out=Path(temp)/'bass';c.write_text(defs+'\n'+src+'\n'+main)
            cp=subprocess.run(['cc','-std=c99','-O2','-Wall','-Wextra','-Werror','-Wno-unused-function','-Wno-unused-variable','-Wno-misleading-indentation',str(c),'-o',str(out)],capture_output=True,text=True)
            self.assertEqual(cp.returncode,0,cp.stderr)
            rp=subprocess.run([str(out)],capture_output=True,text=True)
            self.assertEqual(rp.returncode,0,rp.stderr)
    def test_guard_does_not_weaken_resources(self):
        b=(ROOT/'hardware/ac791n/tools/build_beta79b_bass_gate.py').read_text()
        for a in ('MIN_FREE_APP=','MAX_RAM_DATA=','MAX_RAM_FAST='): self.assertNotIn(a,b)
        self.assertIn('PIN_763,bass.PARENT_SHA',b)
    def test_no_auto_flash(self):
        s=(ROOT/'scripts/build-beta79b-bass-gate-macos.sh').read_text()
        self.assertNotIn('M-UPGRADE',s)
        self.assertNotIn('ota_write',s)
        self.assertIn('report-beta79b-resources.py',s)
if __name__=='__main__':unittest.main()
