"""Synth-parity Bass ARP: structural and compiled C regression checks."""
import unittest,sys,subprocess,tempfile,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'hardware/ac791n/tools'),str(ROOT/'tests')]
import beta687_bass_arp_print as p
import test_beta686_shared_lfo as parent
INPUT='static void bb65_input(uint32_t notes)\n{\n    uint32_t press=notes&~bb65_prev_held;\n    uint32_t release=bb65_prev_held&~notes,k;\n    bb65_prev_held=notes;bb65_held=notes;\n    if(bb430_page==BB65_PAGE_BASS_SEQ)\n        for(k=0u;k<27u;k++)if(release&(1u<<k))bb66_key_released(k);\n    if(bb65_arp && bb430_page!=BB65_PAGE_BASS_SEQ){\n        if(!notes && bb65_seq_note==BB65_NONE)bb65_stop_note();\n        return;\n    }\n    if(press){\n        for(k=0u;k<27u;k++)if(press&(1u<<k)){\n            bb65_note_on(k);\n            if(bb430_page==BB65_PAGE_BASS_SEQ)bb66_record_key(k);\n            else bb430_mark_page();\n            break;\n        }\n    }else if(bb65_active_note!=BB65_NONE &&\n             !(notes&(1u<<bb65_active_note)) && bb65_seq_note==BB65_NONE){\n        bb65_stop_note();\n    }\n}'
TICK='static void bb65_tick(uint32_t tick)\n{\n    uint32_t s,per,local,at,grid,g;\n    bb67_playhead(tick);\n    bb66_apply_pending(tick);\n    if(bb65_seq_note!=BB65_NONE && (int32_t)(tick-bb65_off_tick)>=0){\n        bb65_seq_note=BB65_NONE;\n        if(!bb65_held || bb65_arp)bb65_stop_note();\n    }\n    if(bb65_arp && bb65_held){\n        uint32_t rate=bb65_arp_rate==0u?12u:(bb65_arp_rate==1u?24u:48u);\n        if((tick%rate)==0u){\n            uint32_t key=bb65_arp_pick(bb65_held);\n            if(key<27u){\n                bb65_note_on(key);bb65_seq_note=(uint8_t)key;\n                bb65_off_tick=tick+((rate*(uint32_t)bb65_gate/100u)?\n                                      rate*(uint32_t)bb65_gate/100u:1u);\n            }\n        }\n        return;\n    }\n    if(bb66_recording && bb66_mode==BB66_REC && tick &&\n       (tick%bb66_period())==0u){bb66_mode=BB66_OVR;bb66_mark();}\n    if(!bb65_seq_enabled)return;\n    per=bb66_period();if(!per)return;\n    local=tick%per;grid=bb440_grid_ticks(bb66_grid);\n    for(s=0u;s<(uint32_t)bb65_length;s++){\n        if(bb65_pattern[s]>=27u)continue;\n        at=bb66_free[s]?((uint32_t)bb66_raw[s]%per):(bb66_step_tick(s)%per);\n        if(local==at){\n            bb65_note_on(bb65_pattern[s]);bb65_seq_note=bb65_pattern[s];\n            g=(grid*(uint32_t)bb66_gate[s]+99u)/100u;\n            if(!g)g=1u;\n            bb65_off_tick=tick+g;\n            bb66_mark();\n        }\n    }\n    (void)bb66_rec_start_tick;\n}'
RECORD='static void bb66_record_key(uint32_t key)\n{\n    if(key<27u)bb66_store(key,0u,0u,0u);\n}'

SNAP='''static void bb66_snapshot(void)
{
    uint32_t k;
    for(k=0u;k<BB65_STEPS;k++){
        bb66_undo_pattern[k]=bb65_pattern[k];
        bb66_undo_gate[k]=bb66_gate[k];
        bb66_undo_raw[k]=bb66_raw[k];bb66_undo_free[k]=bb66_free[k];
    }
    bb66_undo_length=bb65_length;bb66_undo_grid=bb66_grid;
    bb66_undo_swing=bb66_swing;bb66_undo_edit=bb65_edit_step;
    bb66_undo_good=1u;
}'''
RESTORE='''static void bb66_restore(void)
{
    uint32_t k;
    if(!bb66_undo_good || bb66_recording || bb440_countin_active)return;
    for(k=0u;k<BB65_STEPS;k++){
        bb65_pattern[k]=bb66_undo_pattern[k];
        bb66_gate[k]=bb66_undo_gate[k];
        bb66_raw[k]=bb66_undo_raw[k];bb66_free[k]=bb66_undo_free[k];
    }
    bb65_length=bb66_undo_length;bb66_grid=bb66_undo_grid;
    bb66_swing=bb66_undo_swing;bb65_edit_step=bb66_undo_edit;
    bb66_undo_good=0u;bb66_mark();
}'''
CLEAR='''static void bb66_clear(void)
{
    uint32_t k;
    for(k=0u;k<BB65_STEPS;k++){
        bb65_pattern[k]=BB65_NONE;bb66_gate[k]=75u;
        bb66_free[k]=0u;bb66_raw[k]=0u;
    }
    bb66_rec_step=BB65_NONE;
}'''
RESIZE='''static void bb66_half_double(uint32_t tool)
{
    uint32_t s,len=(uint32_t)bb65_length,oldper=bb66_period();
    if(tool==BB66_HALF){
        if(len<=1u || (len&1u))return;
        bb66_snapshot();len/=2u;
        for(s=len;s<BB65_STEPS;s++){
            bb65_pattern[s]=BB65_NONE;bb66_gate[s]=75u;
            bb66_free[s]=0u;bb66_raw[s]=0u;
        }
        bb65_length=(uint8_t)len;
    }else if(tool==BB66_DOUBLE){
        if(len>32u)return;
        bb66_snapshot();
        for(s=0u;s<len;s++){
            bb65_pattern[len+s]=bb65_pattern[s];bb66_gate[len+s]=bb66_gate[s];
            bb66_free[len+s]=bb66_free[s];
            bb66_raw[len+s]=(uint16_t)(bb66_raw[s]+(bb66_free[s]?oldper:0u));
        }
        bb65_length=(uint8_t)(2u*len);
    }
    if(bb65_edit_step>=bb65_length)bb65_edit_step=0u;
    bb66_mark();
}'''
BUTTONS='''static void bb66_buttons(uint32_t p,uint32_t r,uint32_t now)
{
    if(p&(1u<<BB430_BTN_REC)){bb66_rec_button();return;}
    if((r&(1u<<BB430_BTN_SEL)) && bb66_sel_tracking){
        if(!bb66_sel_long){
            if(bb66_tools_open)bb66_tool_execute();
            else if(!bb66_recording && !bb440_countin_active){
                bb66_snapshot();bb65_pattern[bb65_edit_step]=BB65_NONE;
                bb66_free[bb65_edit_step]=0u;bb66_raw[bb65_edit_step]=0u;
                bb66_mark();
            }
        }
    }
}'''
RENDER='''static void bb65_render_seq(uint16_t *px,uint32_t sy)
{
    uint32_t r,c,s,x,y,playing=bb430_seq_running;
    char bpm[4],len[4],sw[4],gate[5],curbar[3],totalbar[3],curstep[3],totalstep[3];
    bb40_num3(bpm,bb430_bpm);bb40_num3(len,bb65_length);
    for(r=0u;r<4u;r++)for(c=0u;c<16u;c++){
        s=r*16u+c;x=8u+c*14u;y=44u+r*31u;
        if(s>=(uint32_t)bb65_length){bb903_rect(px,sy,x,y,11,16,BB430_DARK);continue;}
        if(playing && s==0u)bb903_rect(px,sy,x,y,11,16,BB_YELLOW);
        else if(bb65_pattern[s]<27u)bb903_rect(px,sy,x,y,11,16,BB_GREEN);
        else{bb903_rect(px,sy,x,y,11,1,BB_DIM);bb903_rect(px,sy,x,y+15u,11,1,BB_DIM);}
        if(s==bb65_edit_step){bb903_rect(px,sy,x,y,11,1,BB_CYAN);
            bb903_rect(px,sy,x,y+15u,11,1,BB_CYAN);}
    }
    if(bb66_tools_open){bb903_text(px,sy,8,174,"TOOLS",BB_CYAN,1);}
    else{
        bb903_text(px,sy,151,174,bb65_seq_enabled?"LIVE":"MUTE",
                   bb65_seq_enabled?BB_GREEN:BB_RED,1);
    }
}'''

RELEASE='''static void bb66_key_released(uint32_t key)
{
    uint32_t dur,grid;int32_t gate;
    if(!bb66_recording || bb66_rec_step>=BB65_STEPS ||
       bb66_rec_key!=key || !bb430_seq_running)return;
    dur=bb440_transport_tick-bb66_rec_on_tick;
    grid=bb440_grid_ticks(bb66_grid);
    gate=(int32_t)((dur*100u+grid/2u)/grid);
    if(gate<10)gate=10;if(gate>6400)gate=6400;
    bb66_gate[bb66_rec_step]=(uint16_t)gate;
    bb66_rec_step=BB65_NONE;bb66_rec_key=BB65_NONE;
    bb66_mark();
}'''

def fixture():
    base=parent.p.patch(parent.fixture())
    stub='static void bb65_tick(uint32_t tick)\n{\n    (void)tick;\n}'
    if base.count(stub)!=1:raise RuntimeError('Beta686 fixture changed')
    base=base.replace(stub,TICK,1)
    # The inherited old fixtures have a deliberately short Bass renderer.
    # Extend it to the exact real Beta683 grid/status anchors without losing
    # the parent's required menu/LED/bottom strip assertions.
    a,b,render=p.cdef(base,p.RENDER)
    render=render.replace('    uint32_t playing=bb430_seq_running;',
       '    uint32_t r,c,s,x,y,playing=bb430_seq_running;\n'
       '    char bpm[4],len[4];')
    render=render.replace('    if(bb66_tools_open){',
       '    bb40_num3(bpm,bb430_bpm);bb40_num3(len,bb65_length);\n'
       '    for(r=0u;r<4u;r++)for(c=0u;c<16u;c++){\n'
       '        s=r*16u+c;x=8u+c*14u;y=44u+r*31u;\n'
       '        if(s>=(uint32_t)bb65_length){bb903_rect(px,sy,x,y,11,16,BB430_DARK);continue;}\n'
       '        if(playing && s==0u)bb903_rect(px,sy,x,y,11,16,BB_YELLOW);\n'
       '        else if(bb65_pattern[s]<27u)bb903_rect(px,sy,x,y,11,16,BB_GREEN);\n'
       '        else{bb903_rect(px,sy,x,y,11,1,BB_DIM);bb903_rect(px,sy,x,y+15u,11,1,BB_DIM);}\n'
       '        if(s==bb65_edit_step){bb903_rect(px,sy,x,y,11,1,BB_CYAN);\n'
       '            bb903_rect(px,sy,x,y+15u,11,1,BB_CYAN);}\n'
       '    }\n'
       '    if(bb66_tools_open){',1)
    render=render.replace('        bb903_text(px,sy,8,190,bb440_click_on?',
       '        bb903_text(px,sy,151,174,bb65_seq_enabled?"LIVE":"MUTE",\n'
       '                   bb65_seq_enabled?BB_GREEN:BB_RED,1);\n'
       '        bb903_text(px,sy,8,190,bb440_click_on?',1)
    base=p.replace_function(base,p.RENDER,render,'test-only expanded renderer')
    return (base+'\n'+SNAP+'\n'+RESTORE+'\n'+CLEAR+'\n'+RESIZE+'\n'+INPUT+'\n'+RECORD+'\n'+RELEASE+'\n')

class BassArpParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before=fixture();cls.after=p.patch(cls.before)
    def test_identity_and_validation(self):
        p.validate(self.after)
        self.assertIn('FM-1_984',self.after)
        self.assertNotIn('FM-1_983',self.after)
        self.assertIn('"BASS ARP TICK PRINT 984"',self.after)
    def test_independent_256_event_tick_lane(self):
        self.assertIn('#define BB687_CAP 256u',self.after)
        self.assertIn('bb687_event_t bb687_ev[BB687_CAP],bb687_undo[BB687_CAP];',self.after)
        self.assertIn('bb687_print_note(key,tick,rate);',p.cdef(self.after,p.TICK)[2])
        self.assertNotIn('bb65_pattern[step]=(uint8_t)key;',p.ARP_LANE)
    def test_live_arp_play_without_physical_duplicate(self):
        inp=p.cdef(self.after,p.INPUT)[2]
        self.assertLess(inp.index('if(bb65_arp){'),inp.index('bb66_record_key(k);'))
        self.assertIn('bb66_mode=BB66_REC;bb66_begin_take();',inp)
        self.assertIn('bb66_key_released(k);',inp)
    def test_off_grid_arp_playback(self):
        tick=p.cdef(self.after,p.TICK)[2]
        self.assertIn('if(bb687_play_tick(tick))return;',tick)
        self.assertLess(tick.index('bb687_play_tick(tick)'),tick.index('for(s=0u;s<(uint32_t)bb65_length;s++){'))
        self.assertLess(tick.index(p.TRANSITION),tick.index('    if(bb65_arp && bb65_held){'))
    def test_stored_mono_note_gate_unchanged(self):
        self.assertEqual(p.cdef(self.before,p.RECORD)[2],p.cdef(self.after,p.RECORD)[2])
    def test_undo_clear_resize_hooked(self):
        for sig,mark in ((p.SNAP,'bb687_capture();'),(p.RESTORE,'bb687_restore();'),
                (p.CLEAR,'bb687_clear();'),(p.RESIZE,'bb687_resize(oldper,bb66_period(),tool==BB66_DOUBLE);')):
            self.assertIn(mark,p.cdef(self.after,sig)[2])
    def test_event_capacity(self):
        self.assertIn('bb687_count>BB687_CAP/2u',p.cdef(self.after,p.RESIZE)[2])
    def test_selected_cell_clear(self):
        self.assertIn('bb687_clear_step(bb65_edit_step);',p.cdef(self.after,p.BUTTONS)[2])
    def test_events_visible_on_bass_grid(self):
        ui=p.cdef(self.after,p.RENDER)[2]
        for m in ('arp_cells[s]','bb40_num3(arpcount,bb687_count);','"ARP",BB_DIM','BB40_ORANGE'):
            self.assertIn(m,ui)
    def test_preserve_prior_fm_lfo_and_transport(self):
        for sig in (p.prev.BUTTON,p.prev.LOOP,p.prev.AUDIO,p.prev.LED,
                    'static void bb64_input_scan(void)','static void bb686_lfo_block(void)'):
            self.assertEqual(p.cdef(self.before,sig)[2],p.cdef(self.after,sig)[2],sig)
    def test_fail_closed_legacy_patch(self):
        with self.assertRaises(SystemExit):p.patch(self.after)
        with self.assertRaises(SystemExit):p.patch(self.before.replace('FM-1_983','FM-1_982'))
    def test_compiled_c_tick_lane_not_quantized_to_step(self):
        cc=shutil.which('clang') or shutil.which('gcc')
        if not cc:self.skipTest('C compiler missing')
        harness='''#include <stdint.h>
#define BB65_STEPS 64u
#define BB65_NONE 255u
#define BB65_PAGE_BASS_SEQ 7u
#define BB440_INFO_MASK 0x0381u
static uint8_t bb65_length=64u,bb65_seq_enabled=1u,bb65_gate=75u,bb430_seq_running=1u,bb66_recording=1u,bb430_page=7u,bb66_grid=1u;
static uint8_t bb65_seq_note=BB65_NONE,last_note=BB65_NONE;
static uint32_t bb65_off_tick;
static uint16_t last_mask;
static uint32_t bb66_period(void){return 64u*24u;}
static uint32_t bb440_grid_ticks(uint32_t grid){(void)grid;return 24u;}
static uint16_t bb431_seq_step_mask(uint32_t s){return (uint16_t)(1u<<((s/16u)+1u));}
static void bb903_mark(uint16_t m){last_mask|=m;}
static void bb65_note_on(uint32_t key){last_note=(uint8_t)key;}
'''+p.ARP_LANE+'''
int main(void){
    bb687_print_note(2u,12u,12u);
    bb687_print_note(7u,24u,12u);
    bb687_print_note(10u,36u,12u);
    if(bb687_count!=3u)return 1;
    if(bb687_ev[0].tick!=12u || bb687_ev[1].tick!=24u || bb687_ev[2].tick!=36u)return 2;
    if(bb687_ev[0].gate!=9u || !last_mask)return 3;
    if(!bb687_play_tick(12u) || last_note!=2u || bb65_off_tick!=21u)return 4;
    if(!bb687_play_tick(24u) || last_note!=7u || bb65_off_tick!=33u)return 5;
    bb687_capture();bb687_clear();if(bb687_count)return 6;
    bb687_restore();if(bb687_count!=3u)return 7;
    bb687_clear_step(1u);if(bb687_count!=1u)return 8;
    bb687_clear();bb687_print_note(4u,0u,24u);
    bb687_resize(1536u,3072u,1u);
    if(bb687_count!=2u || bb687_ev[1].tick!=1536u)return 9;
    bb687_resize(1536u,1536u,0u);
    if(bb687_count!=1u)return 10;
    bb66_recording=0u;bb687_print_note(3u,48u,24u);
    if(bb687_count!=1u)return 11;
    bb66_recording=1u;bb65_seq_enabled=0u;
    if(bb687_play_tick(0u))return 12;
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'arp.c';exe=Path(tmp)/'arp';src.write_text(harness)
            cp=subprocess.run([cc,'-std=c11','-Os','-Wall','-Wextra','-Werror','-Wno-unused-variable',str(src),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(cp.returncode,0,cp.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,f'C test returned {run.returncode}: {run.stderr}')

if __name__=='__main__':unittest.main()
