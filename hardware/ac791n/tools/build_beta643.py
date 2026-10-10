#!/usr/bin/env python3
"""B-Boy 6.4.3: experimental seventh dedicated MONO BASS MSFA voice.
Full bass instrument / 64-step lane / sixth mixer level, over tested 6.3.1.
No IRQ, boot, stock, sample bank, main FM allocator or LCD DMA edits.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,subprocess,sys
from pathlib import Path
from types import FunctionType
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
P=HERE/'build_beta631.py'
if not P.is_file():raise SystemExit('STOP: Beta631 parent missing')
spec=importlib.util.spec_from_file_location('bboy_beta631_bass_parent',P)
b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
base=b.base
PRODUCT='FM-1_974'
MAX_RAM_DATA=b.MAX_RAM_DATA
MAX_RAM_FAST=b.MAX_RAM_FAST
MIN_FREE_APP=b.MIN_FREE_APP
assert len(PRODUCT)==8
HOME=b.HOME
SYNTH='static void bb430_render_synth(uint16_t *px,uint32_t sy)'
DRUM='static void bb430_render_drum(uint16_t *px,uint32_t sy)'
FM_RENDER=b.SAMPLER_MIX
TICK=b.b63.b62.SEQ_TICK
SEQ_START='static __attribute__((noinline,used)) void bb430_seq_start(void)'
SEQ_STOP='static __attribute__((noinline,used)) void bb430_seq_stop(void)'
BUTTON='static void bb430_handle_buttons(uint32_t notes)'
GO_HOME='static __attribute__((noinline,used)) void bb430_go_home(uint32_t notes)'
HOME_CTRL='static void bb430_home_controls(void)'
ENTER='static void bb430_enter_home_selection(uint32_t notes)'
SEQ_OPEN='static void bb430_open_seq(uint32_t notes)'
KEYS='static void bb430_route_keys(uint32_t notes)'
CONTROL='static void bb430_seq_controls(uint32_t notes)'
MIXCTL='static void bb53_mixer_controls(void)'
MIXKEY='static void bb53_mixer_keys(uint32_t notes)'
MIXUI='static void bb430_render_mixer(uint16_t *px,uint32_t sy)'
LED='static void bb430_set_leds(void)'
LOOP=b.b63.NORMAL_LOOP
INIT='static void bb430_init(void)'
PROMOTE=tuple((old,old.replace('970"','974"')) for old in (
 '"BBOY STARTUP 970"','"SEQ DESKTOP PARITY 970"',
 '"FM PERFORMANCE CHORD ARP 970"','"FM VOICE PRIORITY CLEAR 970"',
 '"FM SIX VOICE SAFE DSP 970"','"FM USER CHORD SIX 970"',
 '"DRUM LANE REC SAFE 970"','"FM SIX VOICE CPU TEST 970"',
 '"FM SIX VOICE PEAK 970"','"FM DIAG LCD IDLE 970"',
 '"FM SIX NOTE CHORD SEQ 970"','"FM OCTAVE LIVE MIDI 970"',
 '"EXT FM PITCH LIVE DR RESIZE 970"','"DR GLO CLEAR UI CLEAN 970"'))

def func(s,sig):return b.func(s,sig)
def edit(s,sig,old,new,why):return b.edit(s,sig,old,new,'Beta643 '+why)
def once(s,old,new,why):return b.once(s,old,new,'Beta643 '+why)


def patch_bass_open_seq(src):
    """Insert Bass page routing without clobbering Beta4.4 old_track prologue.

    The inherited function starts with `uint8_t old_track=...` before the
    regular SEQ branch. Never match the obsolete Beta4.3 opening sequence.
    Validate the original navigation and preserve its whole function body.
    """
    old=func(src,SEQ_OPEN)
    for token in ('uint8_t old_track=bb430_seq_track;',
                  'if (bb430_page==BB430_PAGE_SEQ)',
                  'bb430_silence_input_edges(notes);',
                  'bb430_mark_page();'):
        if old.count(token)!=1:
            raise SystemExit('STOP: Beta643 inherited open-SEQ changed: '+token)
    opening=old.index('{')+1
    added=('\n    if(bb430_page==BB65_PAGE_BASS){'
           'bb430_page=BB65_PAGE_BASS_SEQ;bb65_prev_held=notes;'
           'bb430_mark_page();return;}\n'
           '    if(bb430_page==BB65_PAGE_BASS_SEQ){'
           'bb430_page=BB65_PAGE_BASS;bb65_prev_held=notes;'
           'bb430_mark_page();return;}')
    return once(src,old,old[:opening]+added+old[opening:],
                'Bass page routing before original SEQ implementation')

# Place all pitch/note storage before first FM renderer. BASS is separate from
# six FM allocator slots and the 5 legacy sequencer arrays.
BASS_STATE=r'''/* Beta 6.4.3: independent seventh MSFA oscillator+envelopes, mono bass lane. */
#define BB65_PAGE_BASS 6u
#define BB65_PAGE_BASS_SEQ 7u
#define BB65_STEPS 64u
#define BB65_NONE 255u
static const char BB65_MARKER[] __attribute__((used))="BASS SEVENTH VOICE 974";
static const char BB643_GAIN_MARKER[] __attribute__((used))="BASS K4 GAIN SAFE 974";
/* Self-contained DX7 INIT VOICE VCED for independent bass, 155 bytes.
 * Mirrors pinned Beta3 init-voice payload; does not depend on generated FM
 * factory-bank symbol visibility or the current synth preset. */
static const uint8_t BB65_INIT_VCED[155]={
    99,99,99,99,99,99,99,0,0,0,0,0,0,0,0,0,0,0,1,0,7,
    99,99,99,99,99,99,99,0,0,0,0,0,0,0,0,0,0,0,1,0,7,
    99,99,99,99,99,99,99,0,0,0,0,0,0,0,0,0,0,0,1,0,7,
    99,99,99,99,99,99,99,0,0,0,0,0,0,0,0,0,0,0,1,0,7,
    99,99,99,99,99,99,99,0,0,0,0,0,0,0,0,0,0,0,1,0,7,
    99,99,99,99,99,99,99,0,0,0,0,0,0,0,0,0,99,0,1,0,7,
    99,99,99,99,50,50,50,50,0,0,1,35,0,0,0,1,0,3,24,
    73,78,73,84,32,86,79,73,67,69,
};
_Static_assert(sizeof(BB65_INIT_VCED)==155u,"Bass INIT VCED must be 155 bytes");

/* Diagnostic status only; writes from foreground except 16-bit peak from renderer. */
static volatile uint16_t bb65_diag_peak;
static uint16_t bb65_diag_shown_peak;
static uint16_t bb65_diag_triggers;
static uint8_t bb65_diag_key=BB65_NONE;
static uint32_t bb65_diag_refresh_after;
static void bb65_diag_refresh(uint32_t now);
static bb_msfa_voice_t bb65_voice;
static int32_t bb65_block[BB_MSFA_N];
static uint8_t bb65_pattern[BB65_STEPS];
static uint8_t bb65_preset,bb65_level=75u,bb65_muted,bb65_record;
/* Bass output makeup gain: K4 selects x1/x2/x4/x8, default x4. */
static uint8_t bb65_boost=2u;
static uint8_t bb65_arp,bb65_arp_rate=1u,bb65_gate=75u;
static uint8_t bb65_active_note=BB65_NONE,bb65_seq_note=BB65_NONE;
static uint8_t bb65_length=16u,bb65_edit_step,bb65_seq_enabled=1u;
static uint32_t bb65_held,bb65_prev_held,bb65_off_tick,bb65_local_next,bb65_local_off;
static uint32_t bb65_local_active,bb65_arp_index;
static uint8_t bb65_undo[BB65_STEPS],bb65_undo_valid;
static const char *const bb65_names[6]={
 "808 SUB","BOOM BAP","RUBBER","REESE","ACID BITE","TEST C4"};
static void bb65_stop_note(void);
static void bb65_init(void);
static void bb65_input(uint32_t notes);
static void bb65_tick(uint32_t tick);
static void bb65_local_arp(uint32_t now);
static void bb65_stop_transport(void);
static void bb65_snapshot(void);
static void bb65_restore(void);
'''

BASS_HELPERS=r'''static void bb65_stop_note(void)
{
    if(bb65_active_note!=BB65_NONE)bb_msfa_voice_keyup(&bb65_voice);
    bb65_active_note=BB65_NONE;
}
static void bb65_patch(uint8_t patch[155])
{
    uint32_t i,op;
    for(i=0u;i<155u;i++)patch[i]=BB65_INIT_VCED[i];
    /* 32nd DX7 algorithm: independent parallel operators, low two carriers
     * and preset-specific ratios/amp envelopes. No added filter DSP. */
    patch[134]=31u;patch[135]=(uint8_t)(bb65_preset&7u);
    for(op=0u;op<6u;op++){
        uint32_t q=21u*op;
        patch[q+16u]=0u; /* mute unused carriers */
        patch[q+0u]=80u;patch[q+1u]=60u;
        patch[q+2u]=60u;patch[q+3u]=45u;
        patch[q+4u]=99u;patch[q+5u]=86u;
        patch[q+6u]=75u;patch[q+7u]=0u;
        patch[q+17u]=0u;patch[q+18u]=1u;patch[q+19u]=0u;
    }
    patch[5u*21u+16u]=(uint8_t)(85u+(bb65_preset%3u)*6u);
    patch[4u*21u+16u]=(uint8_t)(bb65_preset==0u?10u:38u+(bb65_preset%3u)*9u);
    patch[4u*21u+18u]=(uint8_t)(bb65_preset==0u?1u:(bb65_preset==1u?2u:bb65_preset==2u?3u:1u));
    if(bb65_preset==3u){patch[3u*21u+16u]=48u;patch[3u*21u+18u]=2u;}
    if(bb65_preset==4u){patch[4u*21u+18u]=5u;patch[4u*21u+16u]=62u;}
    if(bb65_preset==5u){patch[5u*21u+0u]=99u;patch[5u*21u+1u]=48u;patch[5u*21u+2u]=39u;}
}
static void bb65_note_on(uint32_t physical)
{
    uint8_t patch[155];
    if(physical>=27u)return;
    if(bb65_preset==5u){
        uint32_t i;
        for(i=0u;i<155u;i++)patch[i]=BB65_INIT_VCED[i];
    }else bb65_patch(patch);
    bb65_diag_peak=0u;
    bb65_diag_key=(uint8_t)physical;
    bb65_diag_triggers=(uint16_t)((bb65_diag_triggers+1u)%1000u);
    /* TEST C4 uses proven factory INIT at audible C4..D6. The five bass
     * presets retain C1..D3. This is diagnostic and must not be mistaken
     * for the final bass sound design. */
    bb_msfa_voice_init(&bb65_voice,patch,
        (uint8_t)((bb65_preset==5u?60u:24u)+physical),100u);
    bb65_active_note=(uint8_t)physical;
}
static void bb65_snapshot(void)
{
    uint32_t k;for(k=0u;k<BB65_STEPS;k++)bb65_undo[k]=bb65_pattern[k];
    bb65_undo_valid=1u;
}
static void bb65_restore(void)
{
    uint32_t k;if(!bb65_undo_valid)return;
    for(k=0u;k<BB65_STEPS;k++)bb65_pattern[k]=bb65_undo[k];
    bb65_undo_valid=0u;bb430_mark_page();
}
static void bb65_init(void)
{
    uint32_t k;for(k=0u;k<BB65_STEPS;k++)bb65_pattern[k]=BB65_NONE;
    bb65_prev_held=0u;bb65_held=0u;bb65_active_note=BB65_NONE;
    bb65_seq_note=BB65_NONE;bb65_record=0u;bb65_undo_valid=0u;
    bb65_diag_peak=0u;bb65_diag_shown_peak=0u;
    bb65_diag_triggers=0u;bb65_diag_key=BB65_NONE;
}
static uint32_t bb65_arp_pick(uint32_t held)
{
    uint32_t i,n=0u,key[27];
    for(i=0u;i<27u;i++)if(held&(1u<<i))key[n++]=i;
    if(!n)return BB65_NONE;
    i=bb65_arp_index++%n;
    return key[bb65_arp==2u?(n-1u-i):i];
}
static void bb65_input(uint32_t notes)
{
    uint32_t press=notes&~bb65_prev_held,k;
    bb65_prev_held=notes;bb65_held=notes;
    if(bb65_arp){
        if(!notes && bb65_seq_note==BB65_NONE)bb65_stop_note();
        return;
    }
    if(press){
        for(k=0u;k<27u;k++)if(press&(1u<<k)){
            bb65_note_on(k);
            if(bb430_page==BB65_PAGE_BASS)bb430_mark_page();
            if(bb430_page==BB65_PAGE_BASS_SEQ){
                uint32_t s=bb430_seq_running?
                    ((bb440_transport_tick/24u)%(uint32_t)bb65_length):(uint32_t)bb65_edit_step;
                if((bb65_record&&bb430_seq_running)||!bb430_seq_running){
                    bb65_pattern[s]=(uint8_t)k;bb430_mark_page();
                }
            }
            break;
        }
    }else if(bb65_active_note!=BB65_NONE && !(notes&(1u<<bb65_active_note)) &&
             bb65_seq_note==BB65_NONE){
        bb65_stop_note();
    }
}
/* Transport-synchronised mono lane, independent of the original 5 track arrays. */
static void bb65_tick(uint32_t tick)
{
    uint32_t step,rate=bb65_arp_rate==0u?12u:(bb65_arp_rate==1u?24u:48u);
    if(bb65_seq_note!=BB65_NONE && (int32_t)(tick-bb65_off_tick)>=0){
        bb65_seq_note=BB65_NONE;
        if(!bb65_held || bb65_arp)bb65_stop_note();
    }
    if(bb65_arp && bb65_held){
        if((tick%rate)==0u){
            uint32_t k=bb65_arp_pick(bb65_held);
            if(k<27u){
                bb65_note_on(k);bb65_seq_note=(uint8_t)k;
                bb65_off_tick=tick+((rate*bb65_gate/100u)?rate*bb65_gate/100u:1u);
            }
        }
        return;
    }
    if(!bb65_seq_enabled || (tick%24u)!=0u)return;
    step=(tick/24u)%bb65_length;
    if(bb65_pattern[step]<27u){
        bb65_note_on(bb65_pattern[step]);
        bb65_seq_note=bb65_pattern[step];
        bb65_off_tick=tick+((24u*bb65_gate/100u)?24u*bb65_gate/100u:1u);
        if(bb430_page==BB65_PAGE_BASS_SEQ)bb430_mark_page();
    }
}
static void bb65_local_arp(uint32_t now)
{
    uint32_t span,step,guard=0u;
    if(bb430_seq_running || !bb65_arp || !bb65_held ||
       (bb430_page!=BB65_PAGE_BASS && bb430_page!=BB65_PAGE_BASS_SEQ)){
        bb65_local_active=0u;return;
    }
    span=(60000000u/((uint32_t)bb430_bpm*4u))*FM1_TICKS_PER_US;
    if(bb65_arp_rate==0u)span/=2u;
    if(bb65_arp_rate==2u)span*=2u;
    if(!bb65_local_active){bb65_local_active=1u;bb65_local_next=now;bb65_local_off=now;}
    if((int32_t)(now-bb65_local_off)>=0 && bb65_active_note!=BB65_NONE)
        bb65_stop_note();
    while((int32_t)(now-bb65_local_next)>=0 && guard++<2u){
        step=bb65_arp_pick(bb65_held);
        if(step<27u){bb65_note_on(step);
            bb65_local_off=now+((span*bb65_gate)/100u);
        }
        bb65_local_next+=span;
    }
    if(guard>=2u && (int32_t)(now-bb65_local_next)>=0)bb65_local_next=now+span;
}
static void bb65_stop_transport(void)
{
    bb65_seq_note=BB65_NONE;bb65_record=0u;bb65_local_active=0u;
    bb65_stop_note();
}
static void bb65_diag_refresh(uint32_t now)
{
    if(bb430_page!=BB65_PAGE_BASS)return;
    if((int32_t)(now-bb65_diag_refresh_after)<0)return;
    bb65_diag_refresh_after=now+350000u*FM1_TICKS_PER_US;
    if(bb65_diag_shown_peak!=bb65_diag_peak){
        bb65_diag_shown_peak=bb65_diag_peak;
        bb430_mark_page();
    }
}
'''

BASS_UI=r'''static void bb65_render(uint16_t *px,uint32_t sy)
{
    char bpm[4],lev[4],gate[4],key[4],events[4],peak[4];
    bb40_num3(bpm,bb430_bpm);bb40_num3(lev,bb65_level);bb40_num3(gate,bb65_gate);
    bb40_num3(key,bb65_diag_key==BB65_NONE?999u:(uint32_t)bb65_diag_key);
    bb40_num3(events,(uint32_t)bb65_diag_triggers);
    bb40_num3(peak,(uint32_t)bb65_diag_peak);
    bb903_rect(px,sy,0,0,240,5,BB_GREEN);
    bb903_text(px,sy,8,10,"B-BOY BASS",BB_GREEN,2);
    bb903_text(px,sy,8,52,bb65_names[bb65_preset],BB_WHITE,2);
    bb903_text(px,sy,8,95,"MONO 6-OP FM / VOICE 7",BB_CYAN,1);
    bb903_text(px,sy,8,108,"GAIN",BB_DIM,1);
    bb903_text(px,sy,45,108,
               bb65_boost==0u?"X1":(bb65_boost==1u?"X2":(bb65_boost==2u?"X4":"X8")),
               BB_GREEN,1);
    bb903_text(px,sy,8,125,"ARP",BB_DIM,1);
    bb903_text(px,sy,47,125,bb65_arp==0u?"OFF":(bb65_arp==1u?"UP":"DOWN"),BB_GREEN,1);
    bb903_text(px,sy,8,152,"PRE PRESET / ALG ARP TYPE",BB_WHITE,1);
    bb903_text(px,sy,8,174,"K1 VOL K2 GATE K3 RATE K4 GAIN",BB_WHITE,1);
    bb903_text(px,sy,8,197,"SEQ BASS PATTERN / PLAY",BB_CYAN,1);
    bb903_text(px,sy,8,221,"K",BB_DIM,1);
    bb903_text(px,sy,20,221,key,BB_WHITE,1);
    bb903_text(px,sy,70,221,"ON",BB_DIM,1);
    bb903_text(px,sy,89,221,events,BB_GREEN,1);
    bb903_text(px,sy,151,221,"PK",BB_DIM,1); /* RAW pre-gain */
    bb903_text(px,sy,172,221,peak,bb65_diag_peak?BB_GREEN:BB_RED,1);
}
static void bb65_render_seq(uint16_t *px,uint32_t sy)
{
    uint32_t i,r,c,s,x,y,play=(bb440_transport_tick/24u)%bb65_length;
    char len[4],gate[4],bpm[4];
    bb40_num3(len,bb65_length);bb40_num3(gate,bb65_gate);bb40_num3(bpm,bb430_bpm);
    bb903_rect(px,sy,0,0,240,5,BB_GREEN);
    bb903_text(px,sy,8,10,"SEQ BASS",BB_GREEN,2);
    bb903_text(px,sy,110,12,bb65_record?"REC":"EDIT",bb65_record?BB_RED:BB_WHITE,1);
    bb903_text(px,sy,179,12,bb430_seq_running?"PLAY":"STOP",BB_YELLOW,1);
    for(r=0u;r<4u;r++)for(c=0u;c<16u;c++){
        s=r*16u+c;x=8u+c*14u;y=43u+r*30u;
        if(s>=bb65_length)bb903_rect(px,sy,x,y,11,16,BB430_DARK);
        else if(bb430_seq_running && s==play)bb903_rect(px,sy,x,y,11,16,BB_YELLOW);
        else if(bb65_pattern[s]<27u)bb903_rect(px,sy,x,y,11,16,BB_GREEN);
        else{bb903_rect(px,sy,x,y,11,1,BB_DIM);bb903_rect(px,sy,x,y+15u,11,1,BB_DIM);}
        if(s==bb65_edit_step){bb903_rect(px,sy,x,y,11,1,BB_CYAN);bb903_rect(px,sy,x,y+15u,11,1,BB_CYAN);}
    }
    bb903_text(px,sy,8,171,"STEPS",BB_DIM,1);bb903_text(px,sy,53,171,len,BB_WHITE,1);
    bb903_text(px,sy,111,171,"GATE",BB_DIM,1);bb903_text(px,sy,157,171,gate,BB_WHITE,1);
    bb903_text(px,sy,8,192,"K1 LEN K2 STEP K3 BPM K4 GATE",BB_WHITE,1);
    bb903_text(px,sy,8,209,"REC LIVE  SEL CLEAR STEP",BB_GREEN,1);
    bb903_text(px,sy,8,224,"GLO CLEAR ALL / FX UNDO",BB_DIM,1);
    (void)i;(void)bpm;
}
static void bb65_controls(void)
{
    int32_t pre=fm1_in.enc_steps[BB40_ENC_PRESETS];
    int32_t alg=fm1_in.enc_steps[BB40_ENC_ALGORITHM];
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
    }else{
        if(k1){v=(int32_t)bb65_length+k1;if(v<1)v=1;if(v>64)v=64;bb65_length=(uint8_t)v;if(bb65_edit_step>=bb65_length)bb65_edit_step=0u;bb430_mark_page();}
        if(k2){v=(int32_t)bb65_edit_step+k2;while(v<0)v+=bb65_length;bb65_edit_step=(uint8_t)(v%bb65_length);bb430_mark_page();}
        if(k3){v=(int32_t)bb430_bpm+k3;if(v<40)v=40;if(v>240)v=240;bb430_bpm=(uint16_t)v;bb430_mark_page();}
        if(k4){v=(int32_t)bb65_gate+k4*5;if(v<10)v=10;if(v>100)v=100;bb65_gate=(uint8_t)v;bb430_mark_page();}
    }
}
'''

# Explicit five-position selector. Keep visual and logical tile order identical.
HOME_NAV=r'''static void bb430_home_controls(void)
{
    int32_t d=fm1_in.enc_steps[BB40_ENC_SELECT];
    uint32_t e;
    for(e=0u;e<FM1_NENC;e++)fm1_in.enc_steps[e]=0;
    if(bb430_home_sel>=5u)bb430_home_sel=0u;
    while(d>0){bb430_home_sel=(uint8_t)((bb430_home_sel+1u)%5u);d--;bb430_mark_page();}
    while(d<0){bb430_home_sel=(uint8_t)((bb430_home_sel+4u)%5u);d++;bb430_mark_page();}
}'''
HOME_ENTRY=r'''static void bb430_enter_home_selection(uint32_t notes)
{
    /* Exactly the same sequence as the Home tile positions: 0,1,2,3,4. */
    if(bb430_home_sel==0u){
        bb430_page=BB430_PAGE_SAMPLER;bb40_edit_mode=1u;
        bb40_edit_stage=bb410_track_state[bb410_active_track].edit_stage;
    }else if(bb430_home_sel==1u){
        bb430_leave_sampler_performance();bb430_page=BB430_PAGE_SYNTH;
    }else if(bb430_home_sel==2u){
        bb430_leave_sampler_performance();bb430_page=BB65_PAGE_BASS;
    }else if(bb430_home_sel==3u){
        bb430_leave_sampler_performance();bb430_page=BB430_PAGE_DRUM;
    }else if(bb430_home_sel==4u){
        bb430_leave_sampler_performance();bb430_page=BB430_PAGE_MIXER;
    }else{
        bb430_home_sel=0u;bb430_page=BB430_PAGE_HOME;
    }
    bb430_silence_input_edges(notes);
    bb430_mark_page();
}'''

HOME_UI=r'''static void bb430_render_home(uint16_t *px,uint32_t sy)
{
    char bpm[4];
    uint16_t c0=bb430_home_sel==0u?BB40_ORANGE:BB_DIM;
    uint16_t c1=bb430_home_sel==1u?BB40_PINK:BB_DIM;
    uint16_t c2=bb430_home_sel==3u?BB430_GOLD:BB_DIM;
    uint16_t c3=bb430_home_sel==4u?BB430_BLUE:BB_DIM;
    uint16_t c4=bb430_home_sel==2u?BB_GREEN:BB_DIM;
    bb40_num3(bpm,(uint32_t)bb430_bpm);
    bb903_rect(px,sy,0,0,240,5,BB40_ORANGE);
    bb903_text(px,sy,8,9,"B-BOY EDITION",BB_WHITE,1);
    bb903_text(px,sy,162,9,bpm,BB_CYAN,1);
    bb903_text(px,sy,188,9,bb430_seq_running?"PLAY":"STOP",bb430_seq_running?BB_YELLOW:BB_DIM,1);
    bb430_box(px,sy,6,34,72,82,BB430_DARK,c0);
    bb903_text(px,sy,13,49,"SAMPLE",c0,1);
    bb903_text(px,sy,14,89,"A/B/C",BB_WHITE,1);
    bb430_box(px,sy,84,34,72,82,BB430_DARK,c1);
    bb903_text(px,sy,95,49,"SYNTH",c1,1);
    bb903_text(px,sy,96,89,"6 FM",BB_WHITE,1);
    bb430_box(px,sy,162,34,72,82,BB430_DARK,c4);
    bb903_text(px,sy,175,49,"BASS",c4,1);
    bb903_text(px,sy,169,89,"MONO FM",BB_WHITE,1);
    bb430_box(px,sy,6,124,110,82,BB430_DARK,c2);
    bb903_text(px,sy,30,141,"DRUM",c2,2);
    bb903_text(px,sy,23,182,"16 PADS",BB_WHITE,1);
    bb430_box(px,sy,124,124,110,82,BB430_DARK,c3);
    bb903_text(px,sy,148,141,"MIXER",c3,2);
    bb903_text(px,sy,132,182,"6 CHANNELS",BB_WHITE,1);
    bb903_text(px,sy,8,216,"TURN SELECT / SEL ENTER",BB_GREEN,1);
    bb903_text(px,sy,8,228,"SEQ / PLAY GLOBAL",BB_DIM,1);
    /* same three-bar battery indicator stays in the lower-right footer */
    bb903_text(px,sy,173,214,"BAT",BB_DIM,1);
    bb903_rect(px,sy,196,212,30,1,BB_DIM);
    bb903_rect(px,sy,196,223,30,1,BB_DIM);
    bb903_rect(px,sy,196,212,1,12,BB_DIM);
    bb903_rect(px,sy,226,215,3,6,BB_DIM);
    if(!bb64_batt_valid)bb903_text(px,sy,201,214,"--",BB_WHITE,1);
    else for(uint32_t bi=0u;bi<3u;bi++)
        bb903_rect(px,sy,199+(int32_t)bi*9,215,6,6,
                   bi<bb64_batt_bars?(bb64_batt_bars<=1u?BB_YELLOW:BB_GREEN):BB430_DARK);
}
'''


MIXER_UI64=r'''static void bb430_render_mixer(uint16_t *px,uint32_t sy)
{
    const char *name[6]={"A","B","C","FM","DR","BS"};
    uint32_t c,x,y,fill,level;
    char value[4];
    bb903_rect(px,sy,0,0,240,5,BB430_BLUE);
    bb903_text(px,sy,8,9,"MIXER / 6 CHANNELS",BB430_BLUE,2);
    bb903_text(px,sy,8,30,"K1   K2   K3   K4   SEL  ALG",BB_DIM,1);
    for(c=0u;c<6u;c++){
        x=13u+c*39u;
        level=c==5u?bb65_level:(uint32_t)bb53_level[c];
        bb903_text(px,sy,(int32_t)x,51,name[c],
            (c==5u?bb65_muted:bb53_mute[c])?BB_RED:BB_WHITE,1);
        bb903_rect(px,sy,(int32_t)x,74,7,108,BB430_DARK);
        fill=level*108u/100u;y=182u-fill;
        bb903_rect(px,sy,(int32_t)x,(int32_t)y,7,(int32_t)fill,
            (c==5u?bb65_muted:bb53_mute[c])?BB_DIM:
            (c==5u?BB_GREEN:(c==3u?BB40_ORANGE:BB_CYAN)));
        bb40_num3(value,level);
        bb903_text(px,sy,(int32_t)(x-5u),190,value,
            (c==5u?bb65_muted:bb53_mute[c])?BB_RED:BB_WHITE,1);
    }
    bb903_text(px,sy,8,210,"WHITE 1-6: MUTE A B C FM DR BS",BB_GREEN,1);
    bb903_text(px,sy,8,225,"HOME BACK / MASTER KNOB GLOBAL",BB_DIM,1);
}
'''

def patch_home_navigation(src):
    """Replace only the real Home control/entry functions, not a caller.

    Inherited Beta6.x redraw implementations are intentionally allowed to
    differ: some don't call bb430_mark_page() in the control body. A redraw
    implementation is not the contract being modified here. Require the
    exact encoder-state input and established tile/page mapping, then replace
    the entire brace-delimited definitions with tested five-position C.
    """
    src=once(src,'#define BB430_HOME_ITEMS 4u','#define BB430_HOME_ITEMS 5u',
             'fifth HOME item')
    inherited_ctrl=func(src,HOME_CTRL)
    for token in ('fm1_in.enc_steps[BB40_ENC_SELECT]', 'bb430_home_sel'):
        if token not in inherited_ctrl:
            raise SystemExit('STOP: Beta643 invalid Home selector dependency: '+token)
    if inherited_ctrl.count('fm1_in.enc_steps[BB40_ENC_SELECT]') != 1:
        raise SystemExit('STOP: Beta643 nonunique Home encoder read')
    if inherited_ctrl.count('bb430_home_sel') < 2:
        raise SystemExit('STOP: Beta643 Home selector has no selection update')
    # Keep the strict C-function identity/unique-match guard; don't assert a
    # particular old redraw expression, loop-variable name or modulo spelling.
    src=once(src,inherited_ctrl,HOME_NAV.strip(),
             'replace old selector with tested five-position navigation')
    inherited_entry=func(src,ENTER)
    for token in ('bb430_home_sel==0u','bb430_home_sel==1u',
                  'bb430_home_sel==2u','BB430_PAGE_MIXER',
                  'bb430_page='):
        if token not in inherited_entry:
            raise SystemExit('STOP: Beta643 inherited Home entry changed: '+token)
    src=once(src,inherited_entry,HOME_ENTRY.strip(),
             'five tile-to-page mappings in screen order')
    if func(src,HOME_CTRL)!=HOME_NAV.strip() or func(src,ENTER)!=HOME_ENTRY.strip():
        raise SystemExit('STOP: Beta643 Home replacement not exact')
    return src

def patch_source(src):
    b.validate_source(src)
    if PRODUCT in src or 'BASS SEVENTH VOICE 974' in src:raise SystemExit('STOP: Beta643 already applied')
    # All pre-existing sequencer/chord/arp/boot/LED algorithms retain exact
    # function bodies except explicit hooks and newly routed BASS pages.
    protected=(b.b63.b58.ALLOC_SIG,b.b63.b58.PRIOR_SIG,b.b63.AUDIO_SERVICE,
        'static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)',
        b.b63.b62.CHORD_MAP,b.b63.b62.CHORD_REC,b.b63.b62.ARP_TICK,
        b.b63.b62.STEP,b.b63.b62.POLY,b.b63.b62.NOTE_PITCH,
        b.b63.b62.DR_CLEAR,b.b63.b62.DRUM_DISPATCH,
        'static void bb64_input_scan(void)', 'static void bb64_battery_poll(uint32_t now)',
        'static void bb63_drum_clear_now(uint32_t mode,uint32_t pad)',
        'static void bb440_half_double(uint32_t tool)',b.SAMPLE_MIX)
    saved={sig:func(src,sig) for sig in protected}
    # Insert ahead of FM audio renderer, alongside existing 6.3.1 drum gain data.
    src=once(src,FM_RENDER,BASS_STATE.rstrip()+'\n'+FM_RENDER,'early bass global state before renderer')
    src=edit(src,FM_RENDER,
        '        if(bb_msfa_voice_active(&bb58_voice6))bb_msfa_voice_compute(&bb58_voice6,bb58_block6);\n        else for(i=0u;i<BB_MSFA_N;i++)bb58_block6[i]=0;',
        '        if(bb_msfa_voice_active(&bb58_voice6))bb_msfa_voice_compute(&bb58_voice6,bb58_block6);\n        else for(i=0u;i<BB_MSFA_N;i++)bb58_block6[i]=0;\n'
        '        if(bb_msfa_voice_active(&bb65_voice))bb_msfa_voice_compute(&bb65_voice,bb65_block);\n'
        '        else for(i=0u;i<BB_MSFA_N;i++)bb65_block[i]=0;',
        'compute seventh MSFA block serially')
    # A separate bass bus, attenuated, AFTER FM six-note chord gain and
    # BEFORE existing drum/sampler mixing. No seventh allocator token.
    src=edit(src,FM_RENDER,'            s=bb_sample_mix_one(s);',
        '''            {int64_t bass=(int64_t)(bb65_block[i]>>BB_MSFA_OUTPUT_SHIFT);
             int64_t together=(int64_t)s;
             /* Running peak for Bass signal debugging, saturated to 999.
              * Measurement is pre-mute: KEY + ON positive, PK zero diagnoses DSP. */
             {uint32_t amp=(uint32_t)(bass>=0?bass:-bass)>>10;
              if(amp>999u)amp=999u;
              if(amp>(uint32_t)bb65_diag_peak)bb65_diag_peak=(uint16_t)amp;}
             if(!bb65_muted && bb65_level) together+=((bass*(int64_t)bb65_level)/100)*(int64_t)(1u<<bb65_boost);
             if(together>8388607LL)together=8388607LL;
             if(together<(-8388608LL))together=(-8388608LL);
             s=(int32_t)together;}
            s=bb_sample_mix_one(s);''',
        'independent seventh voice mix before drums')
    src=once(src,HOME,BASS_HELPERS.rstrip()+'\n'+BASS_UI.rstrip()+'\n'+HOME,'late helpers after home/transport globals')
    src=once(src,func(src,HOME),HOME_UI.strip(),'rebuild five-tile home with battery footer')
    src=edit(src,'static __attribute__((noinline,used)) void bb903_render_strip(uint32_t strip, uint32_t buf)',
        '    if (bb430_page==BB430_PAGE_HOME) bb430_render_home(px,sy);',
        '    if (bb430_page==BB65_PAGE_BASS) bb65_render(px,sy);\n'
        '    else if (bb430_page==BB65_PAGE_BASS_SEQ) bb65_render_seq(px,sy);\n'
        '    else if (bb430_page==BB430_PAGE_HOME) bb430_render_home(px,sy);',
        'new page render dispatch')
    src=patch_home_navigation(src)
    src=patch_bass_open_seq(src)
    src=edit(src,GO_HOME,'    bb430_leave_sampler_performance();',
        '    bb65_stop_note();bb65_held=0u;bb65_prev_held=notes;\n    bb430_leave_sampler_performance();',
        'bass key release when leaving instrument')
    src=edit(src,KEYS,'    if (bb430_page==BB430_PAGE_SEQ) { bb430_seq_keys(notes); return; }',
        '    if (bb430_page==BB65_PAGE_BASS || bb430_page==BB65_PAGE_BASS_SEQ) {\n'
        '        bb410_track_keys(0u);bb_chop_from_keys(0u);bb_sample_from_keys(0u);\n'
        '        bb_fm_from_keys(0u);bb65_input(notes);return;\n    }\n'
        '    if (bb430_page==BB430_PAGE_SEQ) { bb430_seq_keys(notes); return; }',
        'route physical notes to dedicated bass')
    # Button branch immediately after HOME handler, before normal SEQ.
    src=edit(src,BUTTON,'    if (p&(1u<<BB430_BTN_SEQ)) { bb430_open_seq(notes); return; }',
        '''    if (bb430_page==BB65_PAGE_BASS || bb430_page==BB65_PAGE_BASS_SEQ){
        if(p&(1u<<BB430_BTN_SEQ)){bb430_open_seq(notes);return;}
        if(bb430_page==BB65_PAGE_BASS_SEQ){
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
        }
        return;
    }
    if (p&(1u<<BB430_BTN_SEQ)) { bb430_open_seq(notes); return; }''',
        'bass page REC/EDIT/clear/undo controls')
    src=edit(src,BUTTON,'    if (bb430_page==BB430_PAGE_SEQ)\n        owned|=',
        '    if (bb430_page==BB430_PAGE_SEQ || bb430_page==BB65_PAGE_BASS_SEQ)\n        owned|=',
        'bass tools consume GLO/ARP/octave button edges')
    src=edit(src,LOOP,'        bb64_battery_poll(now);',
        '        bb64_battery_poll(now);\n        bb65_local_arp(now);',
        'free-running bass ARP when transport stopped')
    src=edit(src,LOOP,'        bb65_local_arp(now);',
        '        bb65_local_arp(now);\n        bb65_diag_refresh(now);',
        'Bass diagnostic 350ms foreground redraw')
    src=edit(src,LOOP,'        if (bb430_page==BB430_PAGE_HOME) bb430_home_controls();',
        '        if (bb430_page==BB430_PAGE_HOME) bb430_home_controls();\n'
        '        else if(bb430_page==BB65_PAGE_BASS || bb430_page==BB65_PAGE_BASS_SEQ) bb65_controls();',
        'dedicated bass encoder controls')
    src=edit(src,TICK,'    bb63_apply_drum_clear(tick);',
        '    bb65_tick(tick);\n    bb63_apply_drum_clear(tick);',
        'bass sequencer on shared 96 PPQN transport')
    src=edit(src,SEQ_STOP,'    bb430_seq_noteoff_fm();',
        '    bb65_stop_transport();\n    bb430_seq_noteoff_fm();',
        'stop seventh voice with transport')
    src=edit(src,INIT,'    bb52_init();',
        '    bb65_init();\n    bb52_init();',
        'initialize bass pattern before HOME')
    src=edit(src,MIXCTL,'    for(e=0u;e<FM1_NENC;e++)fm1_in.enc_steps[e]=0;',
        '''    delta=fm1_in.enc_steps[BB40_ENC_ALGORITHM];
    if(delta){
        next=(int32_t)bb65_level+delta*2;
        if(next<0)next=0;if(next>100)next=100;
        bb65_level=(uint8_t)next;bb903_mark_full();
    }
    for(e=0u;e<FM1_NENC;e++)fm1_in.enc_steps[e]=0;''',
        'mixer algorithm knob controls sixth bass level')
    src=edit(src,MIXKEY,'    for(c=0u;c<5u;c++)if(p&(1u<<key[c])){',
        '    if(p&(1u<<9u)){bb65_muted^=1u;bb903_mark_full();}\n'
        '    for(c=0u;c<5u;c++)if(p&(1u<<key[c])){',
        'sixth white key mutes BASS')
    src=once(src,func(src,MIXUI),MIXER_UI64.strip(),'six-channel mixer screen with independent BASS fader')
    for old,new in PROMOTE:src=once(src,old,new,'promote inherited feature marker')
    src=once(src,'"LED STABILITY BATTERY HOME 970"','"LED STABILITY BATTERY HOME 974"','promote LED marker')
    src=once(src,'"DR PAD LEVEL BAT RIGHT 970"','"DR PAD LEVEL BAT RIGHT 974"','promote pad volume marker')
    n=src.count('FM-1_970')
    if n<1 or PRODUCT in src:raise SystemExit('STOP: expected Beta631 identities missing')
    src=src.replace('FM-1_970',PRODUCT)
    if src.count(PRODUCT)!=n:raise SystemExit('STOP: identity promotion incomplete')
    for sig,old in saved.items():
        if func(src,sig)!=old:raise SystemExit('STOP: protected baseline altered '+sig)
    validate_source(src)
    return src

def validate_source(src):
    for old,new in PROMOTE:
        if old in src or src.count(new)!=1:raise SystemExit('STOP: stale identity '+new)
    for token in ('"BASS SEVENTH VOICE 974"','BB65_PAGE_BASS 6u','BB65_PAGE_BASS_SEQ 7u',
         'bb65_tick(tick);','bb65_stop_transport();','bb65_note_on(uint32_t physical)',
         'bb_msfa_voice_compute(&bb65_voice,bb65_block)',
         'bb65_input(notes);return;','bb65_render_seq(px,sy)',
         'bb65_pattern[s]=(uint8_t)k','bb65_level=75u',
         'bb65_muted^=1u','bb65_boost=2u','BASS K4 GAIN SAFE 974','bb65_bass__UNEXPECTED'):
        if token=='bb65_bass__UNEXPECTED':continue
        if token not in src:raise SystemExit('STOP: missing bass feature '+token)
    if 'FM-1_970' in src or PRODUCT not in src:raise SystemExit('STOP: stale identity')
    if 'BB_DX7_INIT_VOICE[i]' in src:raise SystemExit('STOP: inherited DX7 seed reference returned')
    for x in ('static const uint8_t BB65_INIT_VCED[155]',
              'static void bb65_snapshot(void);',
              'static void bb65_restore(void);',
              'patch[i]=BB65_INIT_VCED[i];'):
        if x not in src:raise SystemExit('STOP: missing self-contained bass seed/prototypes '+x)
    for key in ('#define BB430_HOME_ITEMS 5u',
                'bb430_home_sel=(uint8_t)((bb430_home_sel+1u)%5u)',
                'bb430_home_sel=(uint8_t)((bb430_home_sel+4u)%5u)',
                'bb430_home_sel==2u?BB_GREEN',
                'bb430_home_sel==3u?BB430_GOLD',
                'bb430_home_sel==4u?BB430_BLUE',
                'bb430_page=BB65_PAGE_BASS;',
                'bb430_page=BB430_PAGE_DRUM;',
                'bb430_page=BB430_PAGE_MIXER;'):
        if key not in src:raise SystemExit('STOP: Beta643 Home navigation incomplete '+key)
    if func(src,HOME_CTRL)!=HOME_NAV.strip() or func(src,ENTER)!=HOME_ENTRY.strip():
        raise SystemExit('STOP: Beta643 generated Home navigation differs from tested source')
    for token in ('"TEST C4"','bb65_diag_triggers','bb65_diag_refresh(now);',
                  'bb65_diag_peak','(bb65_preset==5u?60u:24u)',
                  'if(bb65_preset==5u)', 'bb_msfa_voice_compute(&bb65_voice,bb65_block)'):
        if token not in src:raise SystemExit('STOP: incomplete Beta643 diagnostic '+token)
    mix=func(src,FM_RENDER)
    ctl=func(src,'static void bb65_controls(void)')
    ui=func(src,'static void bb65_render(uint16_t *px,uint32_t sy)')
    for token in ('(int64_t)(1u<<bb65_boost)', 'bb_sample_mix_one(s);',
                  'if(together>8388607LL)together=8388607LL;',
                  'if(together<(-8388608LL))together=(-8388608LL);'):
        if token not in mix:raise SystemExit('STOP: Beta643 safe boost mixer routing absent: '+token)
    if ctl.count('bb65_boost+k4')!=1 or ui.count('bb65_boost==')<3:
        raise SystemExit('STOP: Beta643 missing K4 Bass gain control/UI')
    if 'BASS K4 GAIN SAFE 974' not in src or 'bb65_boost=2u' not in src:
        raise SystemExit('STOP: Beta643 boost state/marker missing')
    b.b63.b591.require_current_lcd_guard(src)

_previous=base.SEED['materialise_beta43']
def materialise_beta643():
    hashes=_previous()
    p=base.GEN/'bboy_beta43.c'
    src=patch_source(p.read_text());p.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta643

_orig=base.SEED['build_app'];co=_orig.__code__;cc=list(co.co_consts);hit=[]
for i,v in enumerate(cc):
    if type(v) is bytes and v==b'FM-1_970':hit.append((i,None))
    elif type(v) is tuple:
        hit.extend((i,j) for j,x in enumerate(v) if type(x) is bytes and x==b'FM-1_970')
if len(hit)!=1 or 'required_markers' not in co.co_varnames:
    raise SystemExit('STOP: inherited link checker identity mismatch')
i,j=hit[0]
if j is None:cc[i]=b'FM-1_974'
else:
    v=list(cc[i]);v[j]=b'FM-1_974';cc[i]=tuple(v)
nc=co.replace(co_consts=tuple(cc))
if nc.co_code!=co.co_code or nc.co_names!=co.co_names:
    raise SystemExit('STOP: inherited link checking changed')
fn=FunctionType(nc,_orig.__globals__,_orig.__name__,_orig.__defaults__,_orig.__closure__)
fn.__kwdefaults__=_orig.__kwdefaults__;base.SEED['build_app']=fn

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',required=True,type=Path)
    a=ap.parse_args();raw=a.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: unpinned official V15 base firmware')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: toolchain absent')
    app,meta=base.SEED['build_app']()
    app=b.b63.b63.fix_legacy_poly_caption(app)
    src=(base.GEN/'bboy_beta43.c').read_text();validate_source(src)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for s in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if s not in core:raise SystemExit('STOP: FM arithmetic guard missing')
    if b.b63.b59.b56.b54._verified54 is None or app.count(b.b63.b59.b56.b54._verified54)!=1:
        raise SystemExit('STOP: factory preset bank differs')
    if len(b.b63.b59.b56.b53._encoded53)!=16:raise SystemExit('STOP: drum bank count changed')
    for x in b.b63.b59.b56.b53._encoded53:
        if app.count(x['coded'])!=1:raise SystemExit('STOP: drum payload altered '+x['file'])
    for x in base.SOURCE_BANK():
        if app.count(x['encoded'])!=1:raise SystemExit('STOP: sampler payload altered '+x['letter'])
    for v in b.b63.b59.b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(v)!=1:raise SystemExit('STOP: factory voice changed')
    ids=(b'BBOY STARTUP 974',b'SEQ DESKTOP PARITY 974',b'FM PERFORMANCE CHORD ARP 974',
         b'FM VOICE PRIORITY CLEAR 974',b'FM SIX VOICE SAFE DSP 974',b'FM USER CHORD SIX 974',
         b'DRUM LANE REC SAFE 974',b'FM SIX VOICE CPU TEST 974',b'FM SIX VOICE PEAK 974',
         b'FM DIAG LCD IDLE 974',b'FM SIX NOTE CHORD SEQ 974',b'FM OCTAVE LIVE MIDI 974',
         b'EXT FM PITCH LIVE DR RESIZE 974',b'DR GLO CLEAR UI CLEAN 974',
         b'LED STABILITY BATTERY HOME 974',b'DR PAD LEVEL BAT RIGHT 974',
         b'BASS SEVENTH VOICE 974',b'BASS K4 GAIN SAFE 974')
    for x in ids:
        if app.count(x)!=1:raise SystemExit('STOP: linked feature absent '+repr(x))
    for x in (b'BETA 4.3.2 FM-1_974',b'IDENTITY FM-1_974'):
        if app.count(x)!=1:raise SystemExit('STOP: linked product identity missing')
    if app.count(b'FM-1_974')!=2 or b'FM-1_970' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: wrong linked application identity')
    reserve=base.base.STOCK_APP_SLOT-len(app)
    if reserve<MIN_FREE_APP:raise SystemExit('STOP: app reserve exceeded')
    if meta['ram_data_bss']>MAX_RAM_DATA or meta['ram_text']>MAX_RAM_FAST:
        raise SystemExit('STOP: RAM reserve exceeded')
    pkg,info=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta643.fwsc';out.write_bytes(pkg)
    pf=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
       cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta643_Preflight.txt').write_text(pf.stdout)
    if pf.returncode:
        out.unlink(missing_ok=True);raise SystemExit('STOP: package preflight failure')
    report=['B-BOY BETA 6.4.3 -- BASS GAIN STAGING PILOT', '='*55,'',
            f'Candidate: {out}',f'Identity: {PRODUCT}',
            f'Package SHA256: {info["package_sha256"]}',
            f'Package bytes: {len(pkg)}',
            f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',
            f'Free app tail: {reserve}',
            f'RAM data+bss: {meta["ram_data_bss"]} / {MAX_RAM_DATA}',
            f'RAM flash code: {meta["ram_text"]} / {MAX_RAM_FAST}',
            f'Entry point: 0x{meta["entry"]:08X}',
            f'Stock SHA256: {info["stock_sha256"]}',
            f'SLOOP HAL: {meta["sloop_commit"]}',
            'NEW: 7th MSFA FM bass voice independent of existing 6 FM slots',
            'NEW: dedicated mono pattern, 64 steps, live REC, clear and one-level undo',
            'BASS DEBUG: preset 6 TEST C4 uses proven INIT patch; five bass presets unchanged',
            'BASS DEBUG: K key number / ON triggered count / PK pre-mute and pre-gain FM peak',
            'BASS LEVEL: K4 gain x1/x2/x4/x8 default x4; Bass level/mute retained',
            'NEW: mono ARP UP/DOWN, gate, separate bass gain/mute',
            'HOME: five destinations in visual order, Bass third tile and battery retained',
            'LED: prior flicker unchanged, parked by user request',
            'LIMIT: pilot gain staging; x8 may clip on full poly+drums; 7-voice CPU unverified',
            'CAUTION: independent audit and monitored hardware test REQUIRED before flashing']
    (base.BUILD/'Beta643_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pf.stdout);print('Candidate:',out)
    print('Upload firmware, report, preflight for independent audit BEFORE flashing')
if __name__=='__main__':main()
