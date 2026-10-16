"""Review gates for 7.3.1, including native execution of the actual key handler."""
from __future__ import annotations
import hashlib,importlib.util,subprocess,tempfile,unittest,zipfile,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CTL=ROOT/'hardware/ac791n/tools/beta731_drum_step_controls.py'
spec=importlib.util.spec_from_file_location('bb731',CTL)
ctl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctl)

def source():
    path=ROOT/'hardware/ac791n/build/Beta73_Workflow_Review_Bundle.zip'
    if path.is_file():
        with zipfile.ZipFile(path) as z: data=z.read('bboy_beta43.c')
    else:
        p=ROOT/'hardware/ac791n/build/beta43_src/bboy_beta43.c'
        if not p.is_file():raise RuntimeError('STOP: no audited 753 review bundle or generated source')
        data=p.read_bytes()
    if hashlib.sha256(data).hexdigest()!=ctl.PARENT_753_SHA:
        raise RuntimeError('STOP: test input is not independently audited 753 source')
    return data.decode('utf-8')

def function(s,signature):
    m=re.search(re.escape(signature)+r'\s*\{',s)
    if not m:raise AssertionError('function not found '+signature)
    a=m.start();b=s.index('{',a);depth=0
    for i in range(b,len(s)):
        if s[i]=='{':depth+=1
        if s[i]=='}':
            depth-=1
            if not depth:return s[a:i+1]
    raise AssertionError('unbalanced function '+signature)

def native_run(src):
    with tempfile.TemporaryDirectory(prefix='bb731_native_') as td:
        path=Path(td)/'test.c';exe=Path(td)/'test';path.write_text(src)
        build=subprocess.run(['cc','-std=c11','-O0','-Wall','-Wextra','-Werror',str(path),'-o',str(exe)],capture_output=True,text=True)
        if build.returncode:raise AssertionError(build.stdout+build.stderr)
        run=subprocess.run([str(exe)],capture_output=True,text=True)
        if run.returncode:raise AssertionError(run.stdout+run.stderr)

class DrumStep(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent=source();cls.updated=ctl.patch(cls.parent)
    def test_exact_pinned_parent_and_reversibility(self):
        self.assertEqual(ctl.shadow(self.updated),self.parent)
        self.assertEqual(self.updated.count(ctl.MARKER),1)
        with self.assertRaisesRegex(ValueError,'independently audited'):
            ctl.patch(self.parent+'\n')
    def test_inherited_bridge_handoff_preserved(self):
        bridge='#include "bb721_arp_bridge.c"\n'
        anchor='#include "bb72_project_sync.c"\n'
        stripped=self.updated.replace(bridge,'',1)
        self.assertEqual(stripped.count(bridge),0)
        self.assertEqual(ctl.inherited_shadow_after_bridge_strip(stripped,lambda s:s),
                         self.parent.replace(bridge,'',1))
        with self.assertRaisesRegex(ValueError,'bridge-stripped'):
            ctl.inherited_shadow_after_bridge_strip(self.updated,lambda s:s)
    def test_musical_data_and_flash_not_changed(self):
        for token in ('#include "bb71_stage_d.c"','#include "bb721_arp_bridge.c"',
                      '#include "bb72_project_sync.c"','BB73 STEP ARM ARP WAIT SAFE 753',
                      'FL_RANGE_OK(off, n)', 'BB73_ARP_TRIGGER'):
            self.assertEqual(self.updated.count(token),self.parent.count(token),token)
        for forbidden in ('fl_erase(', 'ota_prog(', 'fl_prog(', 'flash_write(', 'flash_erase('):
            self.assertEqual(self.updated.count(forbidden),self.parent.count(forbidden),forbidden)
        self.assertEqual(function(self.updated,'static uint32_t bb65_arp_pick(uint32_t held)'),
                         function(self.parent,'static uint32_t bb65_arp_pick(uint32_t held)'))
    def test_stop_step_wait_live_key_handler_native(self):
        select=function(self.updated,'static void bb52_select(uint32_t pad)')
        keys=function(self.updated,'static void bb430_seq_keys(uint32_t notes)')
        cycle=function(self.updated,'static void bb440_cycle_rec_mode(void)')
        program=r'''#include <stdint.h>
#include <assert.h>
#define BB430_TRACK_DR 4u
#define BB430_TRACK_FM 3u
#define BB430_PAGE_SAMPLER 1u
#define BB_SAMPLE_PAD_COUNT 3u
#define BB_CHOP_COUNT 3u
#define BB52_PADS 16u
#define BB430_SEQ_GRID_MASK 0xffffu
#define BB440_INFO_MASK 0xffffu
#define BB440_REC_OFF 0u
#define BB440_REC_REC 1u
#define BB440_REC_OVR 2u
#define BB440_REC_WAIT 3u
#define BB440_REC_STEP 4u
#define BB73_ARP_TRIGGER 0xffffffffu
static uint8_t bb52_selected_pad=2,bb440_drum_selected_pad=2,bb52_step_armed=1;
static uint8_t bb430_seq_track=BB430_TRACK_DR,bb430_seq_return_page,bb430_seq_running;
static uint8_t bb440_rec_mode=BB440_REC_OFF,bb440_countin_active,bb440_recording_active;
static uint8_t bb440_record_track,bb440_armed_track,bb430_seq_record,bb903_prepared;
static uint8_t bb410_active_track,bb49_mode,bb52_pad_pending_velocity[16];
static uint32_t bb430_seq_prev_notes,writes,auditions,record_wait_events;
static const uint8_t BB432_DRUM_KEY_TO_PAD[BB_SAMPLE_PAD_COUNT]={2u,3u,4u};
static void bb431_seq_mark(uint16_t v){(void)v;}
static void bb410_track_keys(uint32_t v){(void)v;}
static void bb430_seq_trigger_sampler(uint32_t a,uint32_t b,uint32_t c){(void)a;(void)b;(void)c;}
static void bb_sample_from_keys(uint32_t x){(void)x;}
static void bb48_drive(uint32_t x){(void)x;}
static void bb49_chord_record_route(uint32_t x,uint32_t y){(void)x;(void)y;}
static void bb48_record_release(uint32_t x){(void)x;}
static void bb48_record_press(uint32_t x){(void)x;}
static void bb_sample_trigger(uint32_t v){(void)v;auditions++;}
static void bb430_seq_stop(void){}
static void bb440_capture_undo(uint32_t v){(void)v;}
static void bb440_handle_key_event(uint32_t v){(void)v;if(bb440_rec_mode!=BB440_REC_OFF)writes++;if(bb440_rec_mode==BB440_REC_WAIT)record_wait_events++;}
'''+select+'\n'+keys+'\n'+cycle+r'''
static void hit(unsigned key){bb430_seq_keys(0);bb430_seq_keys(1u<<key);}
int main(void){
 /* OFF never writes. Switching pad selects, existing pad remains safe. */
 hit(1);assert(bb52_selected_pad==3 && !bb52_step_armed && writes==0 && auditions==1);
 hit(1);assert(writes==0 && auditions==2);
 /* First REC tap enters STEP and clears arm; first tap of selected pad safe. */
 bb440_cycle_rec_mode();assert(bb440_rec_mode==BB440_REC_STEP && bb52_step_armed==0);
 hit(1);assert(writes==0 && bb52_step_armed==1);
 hit(1);assert(writes==1);
 /* Different drum always first audition only; repeat to write. */
 hit(2);assert(bb52_selected_pad==4 && bb52_step_armed==1 && writes==1);
 hit(2);assert(writes==2);
 hit(0);assert(bb52_selected_pad==2 && writes==2);
 hit(0);assert(writes==3);
 /* A fresh STEP after leaving STEP is first-tap safe, even same pad. */
 bb440_cycle_rec_mode();assert(bb440_rec_mode==BB440_REC_WAIT);
 hit(0);assert(record_wait_events==1 && writes==4);
 bb440_cycle_rec_mode();assert(bb440_rec_mode==BB440_REC_REC);
 hit(1);assert(writes==5);
 bb440_cycle_rec_mode();assert(bb440_rec_mode==BB440_REC_OVR);
 hit(1);assert(writes==6);
 bb440_cycle_rec_mode();assert(bb440_rec_mode==BB440_REC_OFF);
 bb440_cycle_rec_mode();assert(bb440_rec_mode==BB440_REC_STEP && bb52_step_armed==0);
 hit(0);assert(writes==6);hit(0);assert(writes==7);
 /* Running transport recording is unaffected by STOP-only guard. */
 bb430_seq_running=1;bb440_recording_active=1;
 hit(1);assert(writes==8);
 return 0;
}
'''
        native_run(program)

if __name__=='__main__':unittest.main()
