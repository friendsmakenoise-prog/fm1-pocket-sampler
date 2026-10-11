#!/usr/bin/env python3
'''B-Boy Beta 6.7: Bass sequencer visual/transport parity with legacy five lanes.

On hardware-tested Beta6.5 FM-1_975. Preserves the actual bass DSP, all six
main FM voices, the 16-pad drum bank, boot/recovery path and sample tracks.
All new Bass lane functions are bounded; only explicit sequencer bridge hooks
are added to the existing global transport. Requires Mac JieLi build + audit.
'''
from __future__ import annotations
import argparse,hashlib,importlib.util,subprocess,sys
from pathlib import Path
from types import FunctionType
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PARENT=HERE/'build_beta65.py'
if not PARENT.is_file():raise SystemExit('STOP: tested Beta65 builder missing')
spec=importlib.util.spec_from_file_location('bboy_beta65_seq_parent',PARENT)
b65=importlib.util.module_from_spec(spec);spec.loader.exec_module(b65)
b643=b65.b643
base=b65.base
PRODUCT='FM-1_977'
MIN_FREE_APP=b65.MIN_FREE_APP
MAX_RAM_DATA=b65.MAX_RAM_DATA
MAX_RAM_FAST=b65.MAX_RAM_FAST
assert len(PRODUCT)==8
STATE_ANCHOR='static uint8_t bb65_pattern[BB65_STEPS];'
BASS_INPUT='static void bb65_input(uint32_t notes)'
BASS_TICK='static void bb65_tick(uint32_t tick)'
BASS_SNAPSHOT='static void bb65_snapshot(void)'
BASS_RESTORE='static void bb65_restore(void)'
BASS_STOP='static void bb65_stop_transport(void)'
BASS_INIT='static void bb65_init(void)'
BASS_SEQ_UI='static void bb65_render_seq(uint16_t *px,uint32_t sy)'
BASS_CTL='static void bb65_controls(void)'
BUTTON=b643.BUTTON
SEQ_TOGGLE='static void bb430_seq_toggle(void)'
BEGIN_TAKE='static void bb440_begin_take(uint32_t now)'
SEQ_START=b643.SEQ_START
SEQ_STOP=b643.SEQ_STOP

# Keep the legacy BASS state and all 6.5 sound-generation functions in place.
# Existing array is [64]; separate timing, gate, undo and recording state are
# intentionally not folded into BB430_SEQ_TRACKS (five verified tracks).
STATE=r'''/* Beta 6.7 - BASS lane runs on the shared 96-PPQN sequencer clock. */
static const char BB66_MARKER[] __attribute__((used))="BASS SEQ PARITY 977";
#define BB66_OFF 0u
#define BB66_REC 1u
#define BB66_OVR 2u
#define BB66_WAIT 3u
#define BB66_HALF 0u
#define BB66_DOUBLE 1u
#define BB66_CLEAR 2u
static uint8_t bb66_mode,bb66_recording,bb66_grid=1u;
static uint8_t bb66_swing=50u,bb66_timing=2u;
static uint8_t bb66_tools_open,bb66_tool,bb66_clear_confirm;
static uint8_t bb66_clear_pending; /* queued clear: commit on bar boundary */
static uint8_t bb66_countin_armed;
static uint8_t bb66_resize_pending; /* queued HALF / DOUBLE */
static uint8_t bb66_free[BB65_STEPS];
static uint16_t bb66_raw[BB65_STEPS],bb66_gate[BB65_STEPS];
static uint8_t bb66_undo_free[BB65_STEPS],bb66_undo_pattern[BB65_STEPS];
static uint16_t bb66_undo_raw[BB65_STEPS],bb66_undo_gate[BB65_STEPS];
static uint8_t bb66_undo_length,bb66_undo_grid,bb66_undo_swing,bb66_undo_edit;
static uint8_t bb66_undo_good,bb66_rec_step=BB65_NONE,bb66_rec_key=BB65_NONE;
static uint32_t bb66_rec_on_tick,bb66_rec_start_tick;
static uint8_t bb66_sel_tracking,bb66_sel_long,bb66_glo_tracking,bb66_glo_long;
/* Mark only changed LCD strips as the real sequencer playhead advances. */
static const char BB67_DISPLAY_MARKER[] __attribute__((used))="BASS SEQ PLAYHEAD 977";
static uint8_t bb67_last_step=BB65_NONE;
static uint32_t bb66_sel_start,bb66_glo_start;
static uint32_t bb66_period(void);
static uint32_t bb66_current(uint32_t tick);
static void bb66_begin_take(void);
static void bb66_transport_play(void);
static void bb66_rec_button(void);
static void bb66_buttons(uint32_t p,uint32_t r,uint32_t now);
static void bb66_quantise(void);
static void bb66_tool_execute(void);
static void bb66_set_gate(uint32_t step,uint32_t delta);
static void bb66_mark(void);
'''

# Runtime functions appear before Home rendering, after transport and UI states.
# No per-audio-sample DSP is added. Scheduling is executed at the inherited
# 96-PPQN tick boundary, like the five legacy tracks.
HELPERS=r'''static void bb66_mark(void)
{
    if(bb430_page==BB65_PAGE_BASS_SEQ)bb430_mark_page();
}
/* Direct strip updates, same step-strip masks as the other tracks. */
static void bb67_playhead(uint32_t tick)
{
    uint32_t step,mask;
    if(bb430_page!=BB65_PAGE_BASS_SEQ || !bb430_seq_running){
        bb67_last_step=BB65_NONE;return;
    }
    step=bb66_current(tick);
    if(step==(uint32_t)bb67_last_step)return;
    mask=(uint32_t)BB431_SEQ_HEADER_MASK | (uint32_t)bb431_seq_step_mask(step);
    if(bb67_last_step<BB65_STEPS)
        mask|=(uint32_t)bb431_seq_step_mask((uint32_t)bb67_last_step);
    bb903_mark((uint16_t)mask);
    bb67_last_step=(uint8_t)step;
}
static void bb67_number2(char out[3],uint32_t n)
{
    out[0]=(char)('0'+((n/10u)%10u));out[1]=(char)('0'+(n%10u));out[2]=0;
}
static void bb67_number4(char out[5],uint32_t n)
{
    if(n>9999u)n=9999u;
    out[0]=(char)('0'+(n/1000u));out[1]=(char)('0'+((n/100u)%10u));
    out[2]=(char)('0'+((n/10u)%10u));out[3]=(char)('0'+(n%10u));out[4]=0;
}
static uint32_t bb66_period(void)
{
    return (uint32_t)bb65_length*bb440_grid_ticks(bb66_grid);
}
static uint32_t bb66_step_tick(uint32_t step)
{
    uint32_t grid=bb440_grid_ticks(bb66_grid),delay=0u;
    if((step&1u) && bb66_grid<=BB440_GRID_32 && bb66_swing>50u)
        delay=(2u*grid*((uint32_t)bb66_swing-50u)+50u)/100u;
    return step*grid+delay;
}
static uint32_t bb66_nearest(uint32_t tick,uint32_t straight)
{
    uint32_t s,best=0u,d,min=0xffffffffu,per=bb66_period();
    if(!per)return 0u;
    tick%=per;
    for(s=0u;s<(uint32_t)bb65_length;s++){
        uint32_t target=straight?s*bb440_grid_ticks(bb66_grid):bb66_step_tick(s);
        d=bb440_circ_dist(tick,target%per,per);
        if(d<min){min=d;best=s;}
    }
    return best;
}
static uint32_t bb66_current(uint32_t tick)
{
    uint32_t s,best=0u,latest=0u,local=bb66_period()?tick%bb66_period():0u;
    for(s=0u;s<(uint32_t)bb65_length;s++){
        uint32_t at=bb66_step_tick(s);
        if(at<=local && at>=latest){latest=at;best=s;}
    }
    return best;
}
static void bb66_snapshot(void)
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
}
static void bb66_restore(void)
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
}
static void bb66_clear(void)
{
    uint32_t k;
    for(k=0u;k<BB65_STEPS;k++){
        bb65_pattern[k]=BB65_NONE;bb66_gate[k]=75u;
        bb66_free[k]=0u;bb66_raw[k]=0u;
    }
    bb66_rec_step=BB65_NONE;
}
static void bb66_half_double(uint32_t tool)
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
}
static void bb66_apply_pending(uint32_t tick)
{
    if(!bb66_clear_pending && !bb66_resize_pending)return;
    if((tick%384u)!=0u)return;
    if(bb66_clear_pending){bb66_clear_pending=0u;bb66_snapshot();bb66_clear();}
    if(bb66_resize_pending){
        uint32_t tool=(uint32_t)bb66_resize_pending-1u;
        bb66_resize_pending=0u;bb66_half_double(tool);
    }
    bb66_mark();
}
static void bb66_tool_execute(void)
{
    if(bb66_recording || bb440_countin_active)return;
    if(bb66_tool==BB66_CLEAR){
        if(!bb66_clear_confirm){bb66_clear_confirm=1u;bb66_mark();return;}
        bb66_clear_confirm=0u;
        if(bb430_seq_running){bb66_clear_pending=1u;bb66_resize_pending=0u;bb66_mark();}
        else{bb66_snapshot();bb66_clear();bb66_mark();}
    }else if(bb430_seq_running){
        bb66_resize_pending=(uint8_t)(bb66_tool+1u);bb66_clear_pending=0u;bb66_mark();
    }else bb66_half_double(bb66_tool);
    bb66_tools_open=0u;bb66_mark();
}
static void bb66_set_gate(uint32_t step,uint32_t delta)
{
    int32_t v,increment;
    if(!delta || step>=BB65_STEPS || bb65_pattern[step]>=27u)return;
    v=(int32_t)bb66_gate[step];increment=v<200?5:(v<800?25:100);
    v+=((int32_t)delta)*increment;if(v<10)v=10;if(v>6400)v=6400;
    bb66_gate[step]=(uint16_t)v;bb66_mark();
}
static void bb66_store(uint32_t key,uint32_t local,uint32_t step,uint32_t free_timing)
{
    if(step>=bb65_length || key>=27u)return;
    bb65_pattern[step]=(uint8_t)key;
    bb66_gate[step]=(uint16_t)bb65_gate;
    bb66_free[step]=(uint8_t)(free_timing!=0u);
    bb66_raw[step]=(uint16_t)(local&0xffffu);
    bb65_edit_step=(uint8_t)step;
    bb66_mark();
}
static void bb66_record_key(uint32_t key)
{
    uint32_t local,step;
    if(key>=27u)return;
    if(!bb430_seq_running && bb66_mode==BB66_WAIT){
        bb66_mode=BB66_REC;bb66_snapshot();bb66_clear();
        bb66_recording=1u;bb65_record=1u;
        bb430_seq_start();
        bb66_store(key,0u,0u,0u);
        bb66_rec_step=0u;bb66_rec_key=(uint8_t)key;
        bb66_rec_on_tick=0u;bb66_rec_start_tick=0u;
        return;
    }
    if(bb430_seq_running && bb66_recording){
        local=bb440_transport_tick%bb66_period();
        step=bb66_timing==BB440_TIMING_QNTZ?bb66_nearest(local,0u):
             (bb66_timing==BB440_TIMING_FREE?bb66_nearest(local,1u):
             (local/bb440_grid_ticks(bb66_grid))%bb65_length);
        bb66_store(key,local,step,bb66_timing==BB440_TIMING_FREE);
        bb66_rec_step=(uint8_t)step;bb66_rec_key=(uint8_t)key;
        bb66_rec_on_tick=bb440_transport_tick;
        bb66_rec_start_tick=bb440_transport_tick;
    }else if(!bb430_seq_running && bb66_mode==BB66_OFF && !bb440_countin_active){
        bb66_snapshot();step=(uint32_t)bb65_edit_step;
        bb66_store(key,bb66_step_tick(step),step,0u);
    }
}
static void bb66_key_released(uint32_t key)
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
}
static void bb66_begin_take(void)
{
    if(bb66_mode==BB66_OFF || bb66_mode==BB66_WAIT)return;
    bb66_countin_armed=0u;
    bb66_snapshot();
    if(bb66_mode==BB66_REC)bb66_clear();
    bb66_recording=1u;bb65_record=1u;bb66_rec_step=BB65_NONE;
    bb430_seq_start();
    bb66_mark();
}
static void bb66_transport_play(void)
{
    if(bb430_seq_running || bb440_countin_active){
        bb430_seq_stop();bb67_last_step=BB65_NONE;bb66_mark();return;
    }
    if(bb66_mode==BB66_WAIT){bb66_mark();return;}
    if(bb66_mode==BB66_REC || bb66_mode==BB66_OVR){
        if(bb440_countin_bars){bb66_countin_armed=1u;bb440_start_countin();bb66_mark();}
        else bb66_begin_take();
        return;
    }
    bb430_seq_start();bb67_last_step=BB65_NONE;bb66_mark();
}
static void bb66_rec_button(void)
{
    if(bb440_countin_active)return;
    if(bb430_seq_running){
        if(bb66_recording){bb66_recording=0u;bb65_record=0u;bb66_mode=BB66_OFF;}
        else{bb66_snapshot();bb66_recording=1u;bb65_record=1u;bb66_mode=BB66_OVR;}
    }else{bb66_mode=(uint8_t)((bb66_mode+1u)%4u);bb65_record=(uint8_t)(bb66_mode!=BB66_OFF);}
    bb66_mark();
}
static void bb66_quantise(void)
{
    uint8_t events[BB65_STEPS];
    uint16_t gates[BB65_STEPS],best[BB65_STEPS];
    uint32_t i,target,actual,d,len=(uint32_t)bb65_length,per=bb66_period();
    if(bb66_recording || bb440_countin_active || !per)return;
    bb66_snapshot();
    for(i=0u;i<BB65_STEPS;i++){
        events[i]=BB65_NONE;gates[i]=75u;best[i]=0xffffu;
    }
    for(i=0u;i<len;i++)if(bb65_pattern[i]<27u){
        actual=bb66_free[i]?(uint32_t)(bb66_raw[i]%per):bb66_step_tick(i);
        target=bb66_nearest(actual,0u);
        d=bb440_circ_dist(actual,bb66_step_tick(target)%per,per);
        if(d<best[target]){
            events[target]=bb65_pattern[i];gates[target]=bb66_gate[i];
            best[target]=(uint16_t)d;
        }
    }
    for(i=0u;i<BB65_STEPS;i++){
        bb65_pattern[i]=events[i];bb66_gate[i]=gates[i];
        bb66_free[i]=0u;bb66_raw[i]=0u;
    }
    bb66_mark();
}
static void bb66_buttons(uint32_t p,uint32_t r,uint32_t now)
{
    if(p&(1u<<BB430_BTN_REC)){bb66_rec_button();return;}
    if(p&(1u<<BB430_BTN_SEL)){
        bb66_sel_tracking=1u;bb66_sel_long=0u;bb66_sel_start=now;
    }
    if(bb66_sel_tracking && !bb66_sel_long &&
       (fm1_in.buttons&(1u<<BB430_BTN_SEL)) &&
       (uint32_t)(now-bb66_sel_start)>=BB440_HOLD_MS*1000u*FM1_TICKS_PER_US){
        bb66_sel_long=1u;bb66_restore();
    }
    if((r&(1u<<BB430_BTN_SEL)) && bb66_sel_tracking){
        if(!bb66_sel_long){
            if(bb66_tools_open)bb66_tool_execute();
            else if(!bb66_recording && !bb440_countin_active){
                bb66_snapshot();bb65_pattern[bb65_edit_step]=BB65_NONE;
                bb66_free[bb65_edit_step]=0u;bb66_raw[bb65_edit_step]=0u;
                bb66_mark();
            }
        }
        bb66_sel_tracking=0u;bb66_sel_long=0u;
    }
    if(p&(1u<<BB440_BTN_GLO)){
        bb66_glo_tracking=1u;bb66_glo_long=0u;bb66_glo_start=now;
    }
    if(bb66_glo_tracking && !bb66_glo_long &&
       (fm1_in.buttons&(1u<<BB440_BTN_GLO)) &&
       (uint32_t)(now-bb66_glo_start)>=BB440_HOLD_MS*1000u*FM1_TICKS_PER_US){
        bb66_glo_long=1u;bb66_tools_open^=1u;bb66_clear_confirm=0u;bb66_mark();
    }
    if((r&(1u<<BB440_BTN_GLO)) && bb66_glo_tracking){
        if(!bb66_glo_long && !bb66_tools_open)bb440_cycle_countin();
        bb66_glo_tracking=0u;bb66_glo_long=0u;
    }
    if(bb66_tools_open)return;
    if(p&(1u<<BB430_BTN_FX)){bb66_quantise();return;}
    if(p&(1u<<BB440_BTN_ARP)){bb440_toggle_click();return;}
    if(p&(1u<<BB40_BTN_OCT_DOWN)){
        bb66_timing=(uint8_t)((bb66_timing+1u)%3u);bb66_mark();return;
    }
    if(p&(1u<<FM1_BTN_OCT_UP)){bb65_seq_enabled^=1u;bb66_mark();return;}
}
'''
BASS_INPUT_IMPL=r'''static void bb65_input(uint32_t notes)
{
    uint32_t press=notes&~bb65_prev_held;
    uint32_t release=bb65_prev_held&~notes,k;
    bb65_prev_held=notes;bb65_held=notes;
    if(bb430_page==BB65_PAGE_BASS_SEQ)
        for(k=0u;k<27u;k++)if(release&(1u<<k))bb66_key_released(k);
    if(bb65_arp && bb430_page!=BB65_PAGE_BASS_SEQ){
        if(!notes && bb65_seq_note==BB65_NONE)bb65_stop_note();
        return;
    }
    if(press){
        for(k=0u;k<27u;k++)if(press&(1u<<k)){
            bb65_note_on(k);
            if(bb430_page==BB65_PAGE_BASS_SEQ)bb66_record_key(k);
            else bb430_mark_page();
            break;
        }
    }else if(bb65_active_note!=BB65_NONE &&
             !(notes&(1u<<bb65_active_note)) && bb65_seq_note==BB65_NONE){
        bb65_stop_note();
    }
}'''

BASS_TICK_IMPL=r'''static void bb65_tick(uint32_t tick)
{
    uint32_t s,per,local,at,grid,g;
    bb67_playhead(tick);
    bb66_apply_pending(tick);
    if(bb65_seq_note!=BB65_NONE && (int32_t)(tick-bb65_off_tick)>=0){
        bb65_seq_note=BB65_NONE;
        if(!bb65_held || bb65_arp)bb65_stop_note();
    }
    if(bb65_arp && bb65_held){
        uint32_t rate=bb65_arp_rate==0u?12u:(bb65_arp_rate==1u?24u:48u);
        if((tick%rate)==0u){
            uint32_t key=bb65_arp_pick(bb65_held);
            if(key<27u){
                bb65_note_on(key);bb65_seq_note=(uint8_t)key;
                bb65_off_tick=tick+((rate*(uint32_t)bb65_gate/100u)?
                                      rate*(uint32_t)bb65_gate/100u:1u);
            }
        }
        return;
    }
    if(bb66_recording && bb66_mode==BB66_REC && tick &&
       (tick%bb66_period())==0u){bb66_mode=BB66_OVR;bb66_mark();}
    if(!bb65_seq_enabled)return;
    per=bb66_period();if(!per)return;
    local=tick%per;grid=bb440_grid_ticks(bb66_grid);
    for(s=0u;s<(uint32_t)bb65_length;s++){
        if(bb65_pattern[s]>=27u)continue;
        at=bb66_free[s]?((uint32_t)bb66_raw[s]%per):(bb66_step_tick(s)%per);
        if(local==at){
            bb65_note_on(bb65_pattern[s]);bb65_seq_note=bb65_pattern[s];
            g=(grid*(uint32_t)bb66_gate[s]+99u)/100u;
            if(!g)g=1u;
            bb65_off_tick=tick+g;
            bb66_mark();
        }
    }
    (void)bb66_rec_start_tick;
}'''

BASS_STOP_IMPL=r'''static void bb65_stop_transport(void)
{
    bb65_seq_note=BB65_NONE;bb65_record=0u;bb65_local_active=0u;
    bb66_mode=BB66_OFF;bb66_recording=0u;bb66_countin_armed=0u;
    bb66_rec_step=BB65_NONE;bb66_rec_key=BB65_NONE;
    bb66_clear_pending=0u;bb66_resize_pending=0u;
    bb66_tools_open=0u;bb66_clear_confirm=0u;
    bb67_last_step=BB65_NONE;
    bb65_stop_note();
}'''

BASS_SEQ_UI_IMPL=r'''static void bb65_render_seq(uint16_t *px,uint32_t sy)
{
    uint32_t r,c,s,x,y,playing=bb430_seq_running;
    uint32_t play=playing?bb66_current(bb440_transport_tick):bb65_edit_step;
    uint32_t tick=playing?bb440_transport_tick:bb66_step_tick((uint32_t)bb65_edit_step);
    uint32_t bars=(bb66_period()+383u)/384u,bar=(tick%bb66_period())/384u+1u;
    char bpm[4],len[4],sw[4],gate[5],curbar[3],totalbar[3],curstep[3],totalstep[3];
    const char *mode=bb66_mode==BB66_OFF?"OFF":
       (bb66_mode==BB66_REC?"REC":(bb66_mode==BB66_OVR?"OVR":"WAIT"));
    uint16_t run=(playing||bb440_countin_active)?BB_YELLOW:BB_DIM;
    bb40_num3(bpm,bb430_bpm);bb40_num3(len,bb65_length);
    bb40_num3(sw,bb66_swing);bb67_number4(gate,bb66_gate[bb65_edit_step]);
    bb67_number2(curbar,bar);bb67_number2(totalbar,bars);
    bb67_number2(curstep,play+1u);bb67_number2(totalstep,bb65_length);
    /* Exact header positions of the legacy SEQ A/B/C/FM/DR pages. */
    bb903_rect(px,sy,0,0,240,5,BB_GREEN);
    bb903_text(px,sy,8,9,"SEQ",BB_GREEN,2);
    bb903_text(px,sy,51,12,"BASS",BB_CYAN,1);
    bb903_text(px,sy,78,12,bpm,BB_WHITE,1);
    bb903_text(px,sy,104,12,"BPM",BB_DIM,1);
    bb903_text(px,sy,135,12,bb440_countin_active?"COUNT":(playing?"PLAY":"STOP"),run,1);
    bb903_text(px,sy,181,12,mode,bb66_mode==BB66_OFF?BB_DIM:BB_RED,1);
    if(bb440_countin_active)bb903_text(px,sy,216,12,"CI",BB_YELLOW,1);
    /* Dedicated navigation line: musical bars, playback step, active edit cursor. */
    bb903_text(px,sy,8,29,"BAR",BB_DIM,1);
    bb903_text(px,sy,31,29,curbar,BB_YELLOW,1);
    bb903_text(px,sy,45,29,"/",BB_DIM,1);
    bb903_text(px,sy,53,29,totalbar,BB_WHITE,1);
    bb903_text(px,sy,105,29,"STEP",BB_DIM,1);
    bb903_text(px,sy,140,29,curstep,BB_YELLOW,1);
    bb903_text(px,sy,154,29,"/",BB_DIM,1);
    bb903_text(px,sy,162,29,totalstep,BB_WHITE,1);
    bb903_text(px,sy,194,29,"E",BB_CYAN,1);
    bb67_number2(curstep,(uint32_t)bb65_edit_step+1u);
    bb903_text(px,sy,205,29,curstep,BB_CYAN,1);
    for(r=0u;r<4u;r++)for(c=0u;c<16u;c++){
        s=r*16u+c;x=8u+c*14u;y=44u+r*31u;
        if(s>=(uint32_t)bb65_length){bb903_rect(px,sy,x,y,11,16,BB430_DARK);continue;}
        if(playing && s==play)bb903_rect(px,sy,x,y,11,16,BB_YELLOW);
        else if(bb65_pattern[s]<27u)bb903_rect(px,sy,x,y,11,16,BB_GREEN);
        else{bb903_rect(px,sy,x,y,11,1,BB_DIM);bb903_rect(px,sy,x,y+15u,11,1,BB_DIM);}
        if(s==bb65_edit_step){bb903_rect(px,sy,x,y,11,1,BB_CYAN);
            bb903_rect(px,sy,x,y+15u,11,1,BB_CYAN);}
        /* Orange quarter-beat markers, as in the other five tracks. */
        if((c&3u)==0u)bb903_rect(px,sy,x,y+17u,11,2,BB40_ORANGE);
        /* Taller marker at the start of an actual 384-tick bar. */
        if((bb66_step_tick(s)%384u)==0u)bb903_rect(px,sy,x,y+17u,11,3,BB40_ORANGE);
    }
    if(bb66_tools_open){
        bb903_text(px,sy,8,174,"SEQ TOOLS",BB40_ORANGE,1);
        bb903_text(px,sy,82,174,bb66_tool==BB66_HALF?"HALF":
                  (bb66_tool==BB66_DOUBLE?"DOUBLE":"CLEAR"),BB_YELLOW,1);
        bb903_text(px,sy,8,192,bb66_clear_confirm?"SEL AGAIN TO CLEAR":"SELECT CHOOSE SEL EXEC",
                  bb66_clear_confirm?BB_YELLOW:BB_WHITE,1);
        bb903_text(px,sy,8,208,"HOLD SEL UNDO  HOLD GLO BACK",BB_DIM,1);
    }else{
        bb903_text(px,sy,8,174,bb440_grid_label(bb66_grid),BB_CYAN,1);
        bb903_text(px,sy,48,174,"SW",BB_DIM,1);bb903_text(px,sy,66,174,sw,BB_WHITE,1);
        bb903_text(px,sy,94,174,"LEN",BB_DIM,1);bb903_text(px,sy,120,174,len,BB_WHITE,1);
        bb903_text(px,sy,151,174,bb65_seq_enabled?"LIVE":"MUTE",
                   bb65_seq_enabled?BB_GREEN:BB_RED,1);
        bb903_text(px,sy,8,190,bb440_click_on?"CLK ON":"CLK OFF",
                   bb440_click_on?BB_YELLOW:BB_DIM,1);
        bb903_text(px,sy,58,190,bb440_click_label(),BB_WHITE,1);
        bb903_text(px,sy,101,190,"CI",BB_DIM,1);
        bb903_text(px,sy,119,190,bb440_count_label(),BB_WHITE,1);
        bb903_text(px,sy,170,190,bb66_timing==BB440_TIMING_FREE?"FREE":
                   (bb66_timing==BB440_TIMING_QNTZ?"QNTZ":"CURR"),BB_CYAN,1);
        bb903_text(px,sy,8,206,"GATE",BB_DIM,1);
        bb903_text(px,sy,41,206,gate,BB_WHITE,1);
        bb903_text(px,sy,89,206,"K1 LEN K2 STEP",BB_GREEN,1);
        bb903_text(px,sy,182,206,"K3 BPM",BB_GREEN,1);
        bb903_text(px,sy,8,222,bb66_clear_pending?"CLEAR NEXT BAR":
          (bb66_resize_pending?"RESIZE NEXT BAR":"PLAY START/STOP REC MODE K4 GATE"),BB_DIM,1);
    }
}'''

BASS_CTL_IMPL=r'''static void bb65_controls(void)
{
    int32_t pre=fm1_in.enc_steps[BB40_ENC_PRESETS];
    int32_t alg=fm1_in.enc_steps[BB40_ENC_ALGORITHM];
    int32_t sel=fm1_in.enc_steps[BB40_ENC_SELECT];
    int32_t k1=fm1_in.enc_steps[BB40_ENC_K1];
    int32_t k2=fm1_in.enc_steps[BB40_ENC_K2];
    int32_t k3=fm1_in.enc_steps[BB40_ENC_K3];
    int32_t k4=fm1_in.enc_steps[BB40_ENC_K4];
    uint32_t e;int32_t v;
    for(e=0u;e<FM1_NENC;e++)fm1_in.enc_steps[e]=0;
    if(bb430_page==BB65_PAGE_BASS){
        if(pre){v=(int32_t)bb65_preset+pre;while(v<0)v+=6;bb65_preset=(uint8_t)(v%6);bb430_mark_page();}
        if(alg){v=(int32_t)bb65_arp+alg;while(v<0)v+=3;bb65_arp=(uint8_t)(v%3);bb65_local_active=0u;bb65_stop_note();bb430_mark_page();}
        if(k1){v=(int32_t)bb65_level+k1*2;if(v<0)v=0;if(v>100)v=100;bb65_level=(uint8_t)v;bb430_mark_page();}
        if(k2){v=(int32_t)bb65_gate+k2*5;if(v<10)v=10;if(v>100)v=100;bb65_gate=(uint8_t)v;bb430_mark_page();}
        if(k3){v=(int32_t)bb65_arp_rate+k3;while(v<0)v+=3;bb65_arp_rate=(uint8_t)(v%3);bb430_mark_page();}
        if(k4){v=(int32_t)bb65_boost+k4;if(v<0)v=0;if(v>3)v=3;bb65_boost=(uint8_t)v;bb430_mark_page();}
        (void)sel;
    }else if(bb430_page==BB65_PAGE_BASS_SEQ){
        if(bb66_tools_open){
            if(sel){v=(int32_t)bb66_tool+sel;while(v<0)v+=3;bb66_tool=(uint8_t)(v%3);bb66_clear_confirm=0u;bb66_mark();}
            return;
        }
        if(sel){
            v=(int32_t)bb440_click_div+(sel>0?1:-1);
            while(v<0)v+=5;bb440_click_div=(uint8_t)(v%5);bb66_mark();
        }
        if(pre){v=(int32_t)bb66_grid+(pre>0?1:-1);while(v<0)v+=BB440_GRID_COUNT;
            bb66_grid=(uint8_t)(v%BB440_GRID_COUNT);bb66_mark();}
        if(alg){v=(int32_t)bb66_swing+alg;if(v<50)v=50;if(v>75)v=75;
            bb66_swing=(uint8_t)v;bb66_mark();}
        if(k1 && !bb66_recording && !bb440_countin_active){
            v=(int32_t)bb65_length+k1;if(v<1)v=1;if(v>64)v=64;
            if(v!=(int32_t)bb65_length){bb66_snapshot();bb65_length=(uint8_t)v;
                if(bb65_edit_step>=bb65_length)bb65_edit_step=0u;bb66_mark();}
        }
        if(k2){v=(int32_t)bb65_edit_step+k2;while(v<0)v+=bb65_length;
            bb65_edit_step=(uint8_t)(v%bb65_length);bb66_mark();}
        if(k3){v=(int32_t)bb430_bpm+k3;if(v<40)v=40;if(v>240)v=240;
            bb430_bpm=(uint16_t)v;bb66_mark();}
        if(k4 && !bb66_recording){bb66_snapshot();bb66_set_gate(bb65_edit_step,k4);}
    }
}'''


def func(src,sig):return b65.func(src,sig)
def once(src,old,new,label):return b65.once(src,old,new,'Beta67 '+label)

def replace_func(src,sig,replacement,label):
    old=func(src,sig)
    if not replacement.startswith(sig):raise SystemExit('STOP: bad signature '+label)
    return once(src,old,replacement.strip(),label)

def edit_func(src,sig,old,new,label):
    original=func(src,sig)
    if original.count(old)!=1:
        raise SystemExit(f'STOP: Beta67 {label} anchor count {original.count(old)} !=1')
    return once(src,original,original.replace(old,new,1),label)


def patch_source(src):
    b65.validate_source(src)
    if PRODUCT in src or 'BASS SEQ PARITY 977' in src:
        raise SystemExit('STOP: Beta67 applied twice')
    # Fingerprint immutable sound, DSP, protected recovery, scan, FM and drum.
    immutable=(b65.FM_RENDER,b643.b.b63.b58.ALLOC_SIG,
        b643.b.b63.b58.PRIOR_SIG,
        b643.b.b63.AUDIO_SERVICE,
        'static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)',
        'static void bb64_input_scan(void)',
        'static void bb64_battery_poll(uint32_t now)',
        b643.b.SAMPLE_MIX,
        'static void bb65_patch(uint8_t patch[155])',
        'static void bb65_note_on(uint32_t physical)',
        'static void bb65_render(uint16_t *px,uint32_t sy)',
        'static void bb430_enter_home_selection(uint32_t notes)',
        'static void bb430_home_controls(void)',
        'static void bb430_route_keys(uint32_t notes)',
        'static void bb53_mixer_controls(void)',
        'static void bb53_mixer_keys(uint32_t notes)')
    saved={sig:func(src,sig) for sig in immutable}
    src=once(src,STATE_ANCHOR,STATE_ANCHOR+'\n'+STATE.rstrip(),
             'early bass lane state and forward declarations')
    # Explicitly initialise extended pad-independent lane memory at boot.
    init=func(src,BASS_INIT)
    needle='    bb65_seq_note=BB65_NONE;bb65_record=0u;bb65_undo_valid=0u;'
    assert init.count(needle)==1, 'STOP: unexpected inherited bass init layout'
    init=init.replace(needle,needle+'''
    bb66_mode=BB66_OFF;bb66_recording=0u;bb66_countin_armed=0u;
    bb66_tools_open=0u;bb66_clear_confirm=0u;
    bb66_resize_pending=0u;bb66_clear_pending=0u;
    bb66_undo_good=0u;bb66_grid=BB440_GRID_16;
    bb66_timing=BB440_TIMING_QNTZ;bb66_swing=50u;
    bb66_rec_step=BB65_NONE;bb66_rec_key=BB65_NONE;
    for(k=0u;k<BB65_STEPS;k++){
        bb66_gate[k]=75u;bb66_free[k]=0u;bb66_raw[k]=0u;
    }''',1)
    src=replace_func(src,BASS_INIT,init,'initialise full sequencer metadata')
    # New Bass timing/undo/recording helpers are inserted before existing Bass
    # functions, after inherited transport functions and their definitions.
    src=once(src,func(src,BASS_SNAPSHOT),HELPERS.rstrip()+'\n'+func(src,BASS_SNAPSHOT),
             'Bass transport and pattern helpers')
    src=replace_func(src,BASS_SNAPSHOT,
        '''static void bb65_snapshot(void)\n{\n    bb66_snapshot();\n}''',
        'route inherited snapshot into full pattern undo')
    src=replace_func(src,BASS_RESTORE,
        '''static void bb65_restore(void)\n{\n    bb66_restore();\n}''',
        'route inherited undo into full pattern state')
    src=replace_func(src,BASS_INPUT,BASS_INPUT_IMPL,'musical keyboard record/release')
    src=replace_func(src,BASS_TICK,BASS_TICK_IMPL,'grid+swing+free timing on shared clock')
    src=replace_func(src,BASS_STOP,BASS_STOP_IMPL,'cancel Bass arm, clear queues at stop')
    src=replace_func(src,BASS_SEQ_UI,BASS_SEQ_UI_IMPL,'complete legacy five-track-style Bass SEQ screen')
    src=replace_func(src,BASS_CTL,BASS_CTL_IMPL,'grid swing tempo cursor gate tools control')
    # Hook the existing count-in completion, NOT the five legacy track takes.
    src=edit_func(src,BEGIN_TAKE,
        '    uint32_t track=bb440_armed_track<BB430_SEQ_TRACKS?',
        '    if(bb66_countin_armed){bb66_begin_take();return;}\n'
        '    uint32_t track=bb440_armed_track<BB430_SEQ_TRACKS?',
        'inherit count-in finish, route Bass to separate lane')
    # The five existing tracks retain the exact original implementation after
    # the early Bass page branch.
    src=edit_func(src,SEQ_TOGGLE,
        '    if (bb430_seq_running || bb440_countin_active) {',
        '    if(bb430_page==BB65_PAGE_BASS_SEQ){bb66_transport_play();return;}\n'
        '    if (bb430_seq_running || bb440_countin_active) {',
        'PLAY arms Bass WAIT/REC/OVR via global transport')
    button=func(src,BUTTON)
    old='''        if(bb430_page==BB65_PAGE_BASS_SEQ){
            if(p&(1u<<BB430_BTN_REC)){bb65_record^=1u;bb430_mark_page();return;}
            if(p&(1u<<BB430_BTN_SEL)){
                bb65_snapshot();bb65_pattern[bb65_edit_step]=BB65_NONE;
                bb430_mark_page();return;
            }
            if(p&(1u<<BB440_BTN_GLO)){
                uint32_t x;bb65_snapshot();
                for(x=0u;x<BB65_STEPS;x++)bb65_pattern[x]=BB65_NONE;
                bb430_mark_page();return;
            }
            if(p&(1u<<BB430_BTN_FX)){bb65_restore();return;}
            if(p&(1u<<FM1_BTN_OCT_UP)){bb65_seq_enabled^=1u;bb430_mark_page();return;}
        }'''
    if button.count(old)!=1:
        raise SystemExit('STOP: inherited Beta65 simple Bass button path changed')
    button=button.replace(old,'''        if(bb430_page==BB65_PAGE_BASS_SEQ){bb66_buttons(p,r,now);return;}''',1)
    # The first existing early navigation branch consumes global HOME/SEQ;
    # our new Bass button handler is called at the same existing position.
    src=replace_func(src,BUTTON,button,'full GLO/SEL/REC/FX/ARP key handling')
    # Promote all earlier stamped unique feature strings without mutating
    # arbitrary 975 text. Inherited 19 expected marker names are explicit.
    markers=('BBOY STARTUP','SEQ DESKTOP PARITY',
        'FM PERFORMANCE CHORD ARP','FM VOICE PRIORITY CLEAR',
        'FM SIX VOICE SAFE DSP','FM USER CHORD SIX',
        'DRUM LANE REC SAFE','FM SIX VOICE CPU TEST',
        'FM SIX VOICE PEAK','FM DIAG LCD IDLE',
        'FM SIX NOTE CHORD SEQ','FM OCTAVE LIVE MIDI',
        'EXT FM PITCH LIVE DR RESIZE','DR GLO CLEAR UI CLEAN',
        'LED STABILITY BATTERY HOME','DR PAD LEVEL BAT RIGHT',
        'BASS SEVENTH VOICE','BASS K4 GAIN SAFE','BASS MUSICAL SUSTAIN')
    for marker in markers:
        src=once(src,'"'+marker+' 975"','"'+marker+' 977"',
                 'inherited stamped marker '+marker)
    n=src.count('FM-1_975')
    if not n:raise SystemExit('STOP: missing inherited Beta65 product identities')
    src=src.replace('FM-1_975',PRODUCT)
    if src.count(PRODUCT)!=n:raise SystemExit('STOP: Beta67 identity transformation incomplete')
    for sig,oldsrc in saved.items():
        if func(src,sig)!=oldsrc:
            raise SystemExit('STOP: unrelated sound/FM/drum/mixer/recovery change '+sig)
    validate_source(src,expected=n)
    return src


def validate_source(src,expected=None):
    must=('"BASS SEQ PARITY 977"','BB66_REC','BB66_OVR','BB66_WAIT',
          'bb66_transport_play();return;','bb66_begin_take();return;',
          'bb66_record_key(k);','bb66_key_released(k);',
          'bb66_apply_pending(tick);','bb66_nearest(local,0u)',
          'bb66_quantise();','bb66_half_double(tool)',
          'bb66_clear_pending=1u','bb66_restore();',
          'bb440_start_countin();','bb440_toggle_click();',
          'bb440_grid_label(bb66_grid)','bb66_swing',
          'bb66_gate[bb65_edit_step]','bb66_free[s]',
          'bb65_pattern[len+s]=bb65_pattern[s]',
          'bb66_clear_confirm','bb66_rec_button();','bb67_playhead(tick);',
          'bb903_text(px,sy,51,12,"BASS"','bb67_number2(curbar,bar)',
          'bb903_mark((uint16_t)mask);','"BASS SEQ PLAYHEAD 977"',
          'bb65_stop_transport();',
          'bb_msfa_voice_compute(&bb65_voice,bb65_block)',
          '"ROUND","BOOM BAP","RUBBER","REESE","ACID BITE","DX SLAP"')
    for s in must:
        if s not in src:raise SystemExit('STOP: Bass sequencer parity missing '+s)
    if 'FM-1_975' in src or PRODUCT not in src:
        raise SystemExit('STOP: Beta67 stale firmware identity')
    if expected is not None and src.count(PRODUCT)!=expected:
        raise SystemExit('STOP: source product identity count changed')
    if src.count('"BASS SEQ PARITY 977"')!=1:
        raise SystemExit('STOP: duplicate Beta67 feature marker')
    b643.b.b63.b591.require_current_lcd_guard(src)

_prev=base.SEED['materialise_beta43']
def materialise_beta67():
    hashes=_prev()
    gen=base.GEN/'bboy_beta43.c'
    generated=patch_source(gen.read_text())
    gen.write_text(generated)
    hashes['bboy_beta43.c']=hashlib.sha256(gen.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta67

_orig=base.SEED['build_app']
co=_orig.__code__;cc=list(co.co_consts);hits=[]
for i,v in enumerate(cc):
    if type(v) is bytes and v==b'FM-1_975':hits.append((i,None))
    elif type(v) is tuple:
        hits.extend((i,j) for j,x in enumerate(v) if type(x) is bytes and x==b'FM-1_975')
if len(hits)!=1 or 'required_markers' not in co.co_varnames:
    raise SystemExit('STOP: Beta67 inherited linker identity missing or ambiguous')
i,j=hits[0]
if j is None:cc[i]=b'FM-1_977'
else:
    v=list(cc[i]);v[j]=b'FM-1_977';cc[i]=tuple(v)
nc=co.replace(co_consts=tuple(cc))
if nc.co_code!=co.co_code or nc.co_names!=co.co_names:
    raise SystemExit('STOP: inherited linker safety code was modified')
fn=FunctionType(nc,_orig.__globals__,_orig.__name__,_orig.__defaults__,_orig.__closure__)
fn.__kwdefaults__=_orig.__kwdefaults__;base.SEED['build_app']=fn

def bb67_fix_legacy_poly_caption(app:bytes)->bytes:
    """Preserve Beta6.2's one-byte-only poly caption correction.

    The earlier guard assumed MONO/POLY/SEQ TOOLS string adjacency in the
    final ELF. The expanded Bass UI can legitimately change rodata order or
    string pooling. Match complete NUL-terminated labels rather than their
    linker-dependent neighbours. Reject all ambiguous or absent layouts.
    Never change DSP, instructions, or any byte except the caption's 2->6.
    """
    old=b'POLY 2 NOTES\x00'
    new=b'POLY 6 NOTES\x00'
    old_count=app.count(old)
    new_count=app.count(new)
    if old_count==0 and new_count==1:
        return app
    if old_count==1 and new_count==0:
        # The historical caption is demonstrably the exact old UI label.
        # Keep a reference to the six-note FM-page marker as a sanity check;
        # do not rewrite arbitrary apparent ASCII in firmware data.
        if app.count(b'FM 6 NOTES\x00')!=1:
            raise SystemExit('STOP: six-note FM UI marker missing near poly caption correction')
        pos=app.index(old)+len(b'POLY ')
        if app[pos]!=ord('2'):
            raise SystemExit('STOP: legacy poly caption digit no longer matches')
        out=bytearray(app)
        out[pos]=ord('6')
        changed=[i for i,(a,b) in enumerate(zip(app,out)) if a!=b]
        if changed!=[pos] or bytes(out).count(new)!=1 or bytes(out).count(old)!=0:
            raise SystemExit('STOP: unsafe poly caption byte correction')
        return bytes(out)
    raise SystemExit('STOP: ambiguous or absent legacy poly caption '
                     f'(old={old_count}, new={new_count}); cannot safely patch')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args();raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: unpinned official V15 stock image')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: JieLi toolchain absent')
    app,meta=base.SEED['build_app']()
    app=bb67_fix_legacy_poly_caption(app)
    src=(base.GEN/'bboy_beta43.c').read_text();validate_source(src)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for token in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if token not in core:raise SystemExit('STOP: original MSFA DSP saturation guard missing')
    if b643.b.b63.b59.b56.b54._verified54 is None or app.count(b643.b.b63.b59.b56.b54._verified54)!=1:
        raise SystemExit('STOP: inherited factory voice bank changed')
    if len(b643.b.b63.b59.b56.b53._encoded53)!=16:
        raise SystemExit('STOP: drum bank count changed')
    for x in b643.b.b63.b59.b56.b53._encoded53:
        if app.count(x['coded'])!=1:raise SystemExit('STOP: inherited drum payload altered '+x['file'])
    for x in base.SOURCE_BANK():
        if app.count(x['encoded'])!=1:raise SystemExit('STOP: inherited sampler payload altered '+x['letter'])
    for v in b643.b.b63.b59.b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(v)!=1:raise SystemExit('STOP: DX7 factory voice changed')
    labels=('BBOY STARTUP','SEQ DESKTOP PARITY','FM PERFORMANCE CHORD ARP',
       'FM VOICE PRIORITY CLEAR','FM SIX VOICE SAFE DSP','FM USER CHORD SIX',
       'DRUM LANE REC SAFE','FM SIX VOICE CPU TEST','FM SIX VOICE PEAK',
       'FM DIAG LCD IDLE','FM SIX NOTE CHORD SEQ','FM OCTAVE LIVE MIDI',
       'EXT FM PITCH LIVE DR RESIZE','DR GLO CLEAR UI CLEAN',
       'LED STABILITY BATTERY HOME','DR PAD LEVEL BAT RIGHT',
       'BASS SEVENTH VOICE','BASS K4 GAIN SAFE','BASS MUSICAL SUSTAIN',
       'BASS SEQ PARITY','BASS SEQ PLAYHEAD')
    for label in labels:
        x=(label+' 977').encode()
        if app.count(x)!=1:raise SystemExit('STOP: linked feature absent '+repr(x))
    for x in (b'BETA 4.3.2 FM-1_977',b'IDENTITY FM-1_977'):
        if app.count(x)!=1:raise SystemExit('STOP: expected firmware identity absent '+repr(x))
    if app.count(b'FM-1_977')!=2 or any(x in app for x in (b'FM-1_975',b'FM-1_976',b'usb_update_mode')):
        raise SystemExit('STOP: wrong or stale embedded device identity')
    reserve=base.base.STOCK_APP_SLOT-len(app)
    if reserve<MIN_FREE_APP:raise SystemExit('STOP: application reserve below safe threshold')
    if meta['ram_data_bss']>MAX_RAM_DATA or meta['ram_text']>MAX_RAM_FAST:
        raise SystemExit('STOP: linked RAM/fast RAM overflow')
    pkg,info=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta67.fwsc';out.write_bytes(pkg)
    pf=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
          cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta67_Preflight.txt').write_text(pf.stdout)
    if pf.returncode:
        out.unlink(missing_ok=True);raise SystemExit('STOP: package preflight failure')
    report=['B-BOY BETA 6.7 -- BASS SEQUENCER UI, PLAYHEAD AND TRANSPORT PARITY',
       '='*68,'',f'Candidate: {out}',f'Identity: {PRODUCT}',
       f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(pkg)}',
       f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',
       f'Free app tail: {reserve}',
       f'RAM data+bss: {meta["ram_data_bss"]} / {MAX_RAM_DATA}',
       f'RAM flash code: {meta["ram_text"]} / {MAX_RAM_FAST}',
       f'Entry point: 0x{meta["entry"]:08X}',
       f'Stock SHA256: {info["stock_sha256"]}',
       f'SLOOP HAL: {meta["sloop_commit"]}',
       'BASS SEQ: real PLAY/STOP/COUNT/REC/OVR/WAIT header and transport redraw',
       'BASS SEQ: live BAR and STEP position; cyan edit cursor; legacy 4x16 beat grid',
       'BASS SEQ: playhead redraw on each step (not only recorded note triggers)',
       'BASS SEQ: note gate, REC/OVR/WAIT, count-in, swing, quantise, step tools',
       'BASS SEQ: confirmed clear, queued clear/resize on shared bar boundary',
       'BASS: 6.5 sound DSP/presets and HELD/SUS unchanged',
       'RETAINED: six FM voice allocator, ABC samples, drums/levels, UI, boot',
       'LED: cosmetic flicker unchanged, per user request',
       'LIMIT: Bass display and transport untested on real FM-1; no project persistence',
       'CANDIDATE ONLY: independently audit before flash']
    (base.BUILD/'Beta67_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pf.stdout);print('Candidate:',out)
    print('Upload firmware, report and preflight for independent audit BEFORE flash')

if __name__=='__main__':main()
