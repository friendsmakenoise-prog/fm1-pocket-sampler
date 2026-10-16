"""Beta73 source gates + compiled native C workflow and ARP logic tests."""
from __future__ import annotations
import importlib.util,hashlib,re,subprocess,tempfile,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CTL=ROOT/'hardware/ac791n/tools/beta73_workflow_controls.py'
spec=importlib.util.spec_from_file_location('workflow',CTL)
ctl=importlib.util.module_from_spec(spec);spec.loader.exec_module(ctl)

def source():
    review=ROOT/'hardware/ac791n/build/Beta721_MusicalSync_Review_Bundle.zip'
    if review.is_file():
        with zipfile.ZipFile(review) as z:data=z.read('bboy_beta43.c')
    else:
        generated=ROOT/'hardware/ac791n/build/beta43_src/bboy_beta43.c'
        if not generated.is_file():raise RuntimeError('STOP: missing 752 generated source or pinned 752 review bundle')
        data=generated.read_bytes()
    result=data.decode('utf-8')
    if ctl.sha(result)!=ctl.PARENT_SHA:raise RuntimeError('STOP: audit source is not exact 752 source')
    return result

def function(src,signature):
    first=src.index(signature)
    start=src.index('{',first)
    depth=0
    for i in range(start,len(src)):
        if src[i]=='{':depth+=1
        if src[i]=='}':
            depth-=1
            if depth==0:return src[first:i+1]
    raise AssertionError('unbalanced C function '+signature)

def compile_and_run(body):
    with tempfile.TemporaryDirectory(prefix='bb73_host_') as td:
        p=Path(td)/'test.c';exe=Path(td)/'bb73'
        p.write_text(body)
        cmd=['cc','-std=c11','-O1','-Wall','-Wextra','-Werror',str(p),'-o',str(exe)]
        build=subprocess.run(cmd,capture_output=True,text=True)
        if build.returncode:raise AssertionError(build.stdout+build.stderr)
        run=subprocess.run([str(exe)],capture_output=True,text=True)
        if run.returncode:raise AssertionError(run.stdout+run.stderr)

class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.parent=source()
        cls.new=ctl.patch(cls.parent)
    def test_byte_exact_parent_and_reverse(self):
        self.assertEqual(ctl.shadow(self.new),self.parent)
        self.assertNotEqual(self.new,self.parent)
        self.assertEqual(self.new.count(ctl.MARKER),1)
    def test_actual_parent_validator_handoff_strips_bridge(self):
        # Reproduce the failing Mac call order: parent removed the bridge
        # include before the 7.3 wrapper receives the validation source.
        bridge='#include "bb721_arp_bridge.c"\n'
        self.assertEqual(self.new.count(bridge),1)
        stripped=self.new.replace(bridge,'',1)
        expected=self.parent.replace(bridge,'',1)
        self.assertEqual(ctl.shadow_after_parent_bridge_strip(stripped),expected)
        # The old call erroneously tried to reverse the stripped view.
        with self.assertRaisesRegex(ValueError,'reverse audit'):
            ctl.shadow(stripped)
        with self.assertRaisesRegex(ValueError,'handoff changed'):
            ctl.shadow_after_parent_bridge_strip(self.new)
        with self.assertRaisesRegex(ValueError,'not a Beta 7.3 candidate'):
            ctl.shadow_after_parent_bridge_strip(stripped.replace('BB73 STEP ARM','BB73 FAIL ARM',1))
    def test_stop_is_non_destructive_and_step_explicit(self):
        s=self.new
        self.assertIn('bb440_rec_mode==BB440_REC_STEP &&',s)
        self.assertIn('bb66_mode==BB66_STEP && !bb440_countin_active',s)
        self.assertNotIn('if(bb52_step_armed)bb440_handle_key_event(pad)',s)
        self.assertIn('bb440_handle_key_event(pad);',s)
        self.assertIn('bb440_rec_mode==BB440_REC_OFF?BB440_REC_STEP',s)
        self.assertIn('bb66_mode==BB66_OFF?BB66_STEP',s)
    def test_arp_wait_does_not_print_raw_key_zero(self):
        self.assertIn('bb440_handle_key_event(BB73_ARP_TRIGGER);',self.new)
        self.assertIn('if(event!=BB73_ARP_TRIGGER)bb440_store_event',self.new)
        self.assertIn('bb48_record_release(0u);',self.new)
        self.assertIn('if(bb65_local_active){bb65_local_active=0u;bb65_stop_note();}',self.new)
    def test_snapshot_usb_flash_unchanged(self):
        for token in ('#include "bb71_stage_d.c"', '#include "bb721_arp_bridge.c"',
                      '#include "bb72_project_sync.c"','FL_RANGE_OK(off, n)'):
            self.assertEqual(self.new.count(token),self.parent.count(token),token)
        for forbidden in ('fl_erase(', 'ota_prog(', 'fl_prog(', 'flash_write(', 'flash_erase('):
            self.assertEqual(self.new.count(forbidden),self.parent.count(forbidden),forbidden)
        self.assertIn('static const uint8_t rate_table[5]={12u,24u,48u,32u,16u}',self.new)
    def test_native_arp_modes_and_old_rates(self):
        arp=function(self.new,'static uint32_t bb65_arp_pick(uint32_t held)')
        program='''#include <stdint.h>\n#include <assert.h>\n#define BB65_NONE 255u\nstatic uint32_t bb65_arp,bb65_arp_index;\nstatic uint8_t bb73_bass_arp_dir=1;\nstatic uint32_t bb73_bass_random=0x73b0a714u;\n'''+arp+'''
int main(void){
 uint32_t held=7u, expected[5]={0,1,2,1,0},i;
 bb65_arp=1;bb65_arp_index=0;for(i=0;i<3;i++)assert(bb65_arp_pick(held)==i);
 bb65_arp=2;bb65_arp_index=0;for(i=0;i<3;i++)assert(bb65_arp_pick(held)==2-i);
 bb65_arp=3;bb65_arp_index=0;bb73_bass_arp_dir=1;
 for(i=0;i<5;i++)assert(bb65_arp_pick(held)==expected[i]);
 bb65_arp=4;for(i=0;i<1000;i++)assert(bb65_arp_pick(held)<3);
 assert(bb65_arp_pick(0)==BB65_NONE);
 return 0;
}
'''
        compile_and_run(program)
    def test_native_step_and_arp_wait_gates(self):
        handle=function(self.new,'static void bb440_handle_key_event(uint32_t event)')
        cycle=function(self.new,'static void bb440_cycle_rec_mode(void)')
        program='''#include <stdint.h>\n#include <assert.h>\n#define BB430_TRACK_DR 4u\n#define BB430_SEQ_TRACKS 5u\n#define BB430_SEQ_GRID_MASK 65535u\n#define BB440_INFO_MASK 65535u\n#define BB440_REC_OFF 0u\n#define BB440_REC_REC 1u\n#define BB440_REC_OVR 2u\n#define BB440_REC_WAIT 3u\n#define BB440_REC_STEP 4u\n#define BB73_ARP_TRIGGER 0xffffffffu\nstatic uint8_t bb440_countin_active,bb430_seq_running,bb440_rec_mode;\nstatic uint8_t bb430_seq_track,bb440_recording_active,bb440_record_track;\nstatic uint8_t bb440_armed_track,bb430_seq_record,bb430_seq_step;\nstatic uint32_t bb440_transport_tick,bb440_clock_next_tick;\nstatic uint32_t event_writes,step_writes,snapshots,starts;\nstatic void bb440_capture_undo(uint32_t v){(void)v;snapshots++;}\nstatic void bb57_clear_selected_drum(void){}\nstatic void bb440_clear_track(uint32_t v){(void)v;}\nstatic void bb440_dispatch_tick(uint32_t v){(void)v;}\nstatic uint32_t bb440_ppqn_period_ticks(void){return 100;}\nstatic uint32_t fm1_ticks(void){return 100;}\nstatic void bb440_store_event(uint32_t a,uint32_t b,uint32_t c,uint32_t d,uint32_t e){(void)a;(void)b;(void)c;(void)d;(void)e;event_writes++;}\nstatic void bb431_seq_mark(uint16_t v){(void)v;}\nstatic void bb430_record_event(uint32_t v){(void)v;event_writes++;}\nstatic void bb440_step_entry(uint32_t v){(void)v;step_writes++;}\nstatic void bb430_seq_stop(void){starts++;}\n'''+handle+'\n'+cycle+'''
int main(void){
 bb430_seq_track=3;bb440_rec_mode=BB440_REC_OFF;bb440_handle_key_event(5);assert(step_writes==0 && event_writes==0);
 bb440_cycle_rec_mode();assert(bb440_rec_mode==BB440_REC_STEP);
 bb440_handle_key_event(5);assert(step_writes==1 && event_writes==0);
 bb440_cycle_rec_mode();assert(bb440_rec_mode==BB440_REC_WAIT);
 bb440_handle_key_event(BB73_ARP_TRIGGER);assert(bb430_seq_running && event_writes==0 && bb440_recording_active);
 bb440_handle_key_event(BB73_ARP_TRIGGER);assert(event_writes==0);
 bb440_handle_key_event(5);assert(event_writes==1);
 bb430_seq_running=0;bb440_recording_active=0;bb440_rec_mode=BB440_REC_WAIT;
 bb440_handle_key_event(7);assert(event_writes==2);
 return 0;
}
'''
        compile_and_run(program)

if __name__=='__main__':unittest.main()
