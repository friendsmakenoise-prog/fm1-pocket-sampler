#!/usr/bin/env python3
'''Build FM-1 B-Boy Hardware Beta 4.3 — HOME Launcher + Sequencer Core.

Beta 4.3 builds directly on the hardware-proven Beta 4.2 / FM-1_920
three-source sampler bank. It adds two architectural foundations from the
desktop model:

  * a four-tile HOME launcher (SAMPLER / SYNTH / DRUM / MIXER), navigated by
    SELECT and entered with EDIT;
  * a first fixed-grid 64-step sequencer page for A/B/C/FM/DR, opened with FX
    from HOME and using the global PLAY / REC buttons.

The first sequencer pass is intentionally small and timing-focused: 4 bars of
1/16 steps, 40..240 BPM, one event per track per step, live quantised record,
and simultaneous playback of all five lanes. Swing, variable grids, replace,
over-dub policy, count-in, step tools and persistence remain later milestones.

All Beta 4.2 sample-bank, recovery, strip-UI and package gates remain active.
'''
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import sys
from pathlib import Path

THIS = Path(__file__).resolve()
ROOT = THIS.parents[3]
HW = ROOT / "hardware" / "ac791n"
TOOLS = HW / "tools"
B42_PATH = TOOLS / "build_beta42.py"
PRODUCT = "FM-1_930"


def load_beta42_seed():
    if not B42_PATH.is_file():
        raise SystemExit("STOP: hardware/ac791n/tools/build_beta42.py is required")
    src = B42_PATH.read_text()
    for old, new in (
        ("BETA 4.2", "BETA 4.3"),
        ("Beta 4.2", "Beta 4.3"),
        ("Beta42", "Beta43"),
        ("beta42", "beta43"),
        ("FM-1_920", PRODUCT),
        ("BBOY STARTUP 920", "BBOY STARTUP 930"),
    ):
        src = src.replace(old, new)
    ns = {"__name__": "build_beta43_home_seq_seed", "__file__": str(B42_PATH), "__package__": None}
    exec(compile(src, str(B42_PATH), "exec"), ns)
    needed = (
        "SEED", "DXBANK", "DRUM", "base", "BUILD", "GEN",
        "materialise_beta43", "source_bank", "validate_beta43_source",
    )
    missing = [n for n in needed if n not in ns]
    if missing:
        raise SystemExit("STOP: transformed Beta 4.2 seed missing: " + ", ".join(missing))
    return ns


B42 = load_beta42_seed()
SEED = B42["SEED"]
DXBANK = B42["DXBANK"]
DRUM = B42["DRUM"]
base = B42["base"]
BUILD = B42["BUILD"]
GEN = B42["GEN"]
SOURCE_BANK = B42["source_bank"]
B42_VALIDATE = B42["validate_beta43_source"]
ORIG_MATERIALISE = B42["materialise_beta43"]


def replace_once(src: str, old: str, new: str, why: str) -> str:
    n = src.count(old)
    if n != 1:
        raise SystemExit(f"STOP: Beta 4.3 {why} anchor count {n}, expected 1")
    return src.replace(old, new, 1)


def home_seq_source() -> str:
    return r'''/* ---------------------------------------------------------------------
 * Beta 4.3: desktop-inspired HOME launcher + first 64-step sequencer core.
 */
#define BB430_PAGE_HOME 0u
#define BB430_PAGE_SAMPLER 1u
#define BB430_PAGE_SYNTH 2u
#define BB430_PAGE_DRUM 3u
#define BB430_PAGE_MIXER 4u
#define BB430_PAGE_SEQ 5u
#define BB430_HOME_ITEMS 4u
#define BB430_SEQ_TRACKS 5u
#define BB430_SEQ_STEPS 64u
#define BB430_EVENT_EMPTY 0xFFu
#define BB430_TRACK_FM 3u
#define BB430_TRACK_DR 4u
#define BB430_BTN_HOME 8u
#define BB430_BTN_PLAY 12u
#define BB430_BTN_REC 13u
#define BB430_BTN_FX 2u
#define BB430_BTN_EDIT 6u
#define BB430_BLUE 0x3D1Du
#define BB430_GOLD 0xFD04u
#define BB430_DARK 0x1082u
#define BB430_SEQ_GRID_MASK 0x007Eu

static const char BB430_HOME_MARKER[] __attribute__((used)) = "HOME LAUNCHER 4";
static const char BB430_DESKTOP_MARKER[] __attribute__((used)) = "DESKTOP HOME PARITY";
static const char BB430_SEQ_MARKER[] __attribute__((used)) = "SEQUENCER CORE 64";
static const char BB430_TRACKS_MARKER[] __attribute__((used)) = "FIVE TRACK A B C FM DR";
static const char BB430_GRID_MARKER[] __attribute__((used)) = "FIXED 1/16 FIRST PASS";
static const char BB430_REC_MARKER[] __attribute__((used)) = "LIVE RECORD CORE";
static const char BB430_TRANSPORT_MARKER[] __attribute__((used)) = "GLOBAL TRANSPORT";

static uint8_t bb430_page;
static uint8_t bb430_home_sel;
static uint8_t bb430_seq_return_page;
static uint8_t bb430_seq_track;
static uint8_t bb430_seq_running;
static uint8_t bb430_seq_record;
static uint8_t bb430_seq_step;
static uint8_t bb430_seq_event[BB430_SEQ_TRACKS][BB430_SEQ_STEPS];
static uint32_t bb430_seq_next_tick;
static uint32_t bb430_seq_prev_notes;
static uint16_t bb430_bpm;
static uint8_t bb430_fm_gate_key;

static __attribute__((noinline,used)) void bb903_render_strip(uint32_t strip, uint32_t buf);

static void bb430_mark_page(void)
{
    bb40_cursor_dirty=0u;
    bb40_ui_dirty=1u;
    bb40_wave_cache_valid=0u;
    bb903_not_before=fm1_ticks()+12u*1000u*FM1_TICKS_PER_US;
}

static void bb430_seq_clear_all(void)
{
    uint32_t t,s;
    for (t=0u;t<BB430_SEQ_TRACKS;t++)
        for (s=0u;s<BB430_SEQ_STEPS;s++) bb430_seq_event[t][s]=BB430_EVENT_EMPTY;
}

static void bb430_init(void)
{
    bb430_page=BB430_PAGE_HOME;
    bb430_home_sel=0u;
    bb430_seq_return_page=BB430_PAGE_SAMPLER;
    bb430_seq_track=0u;
    bb430_seq_running=0u;
    bb430_seq_record=0u;
    bb430_seq_step=0u;
    bb430_seq_next_tick=0u;
    bb430_seq_prev_notes=0u;
    bb430_bpm=90u;
    bb430_fm_gate_key=0xFFu;
    bb430_seq_clear_all();
    bb40_edit_mode=0u;
    bb40_ui_dirty=1u;
}

static uint32_t bb430_step_period_ticks(void)
{
    uint32_t us;
    if (bb430_bpm<40u) bb430_bpm=40u;
    if (bb430_bpm>240u) bb430_bpm=240u;
    us=60000000u/((uint32_t)bb430_bpm*4u);
    return us*FM1_TICKS_PER_US;
}

static void bb430_seq_noteoff_fm(void)
{
    if (bb430_fm_gate_key<27u) bb_fm_note_off_key((uint32_t)bb430_fm_gate_key);
    bb430_fm_gate_key=0xFFu;
}

static __attribute__((noinline,used)) void bb430_seq_trigger_sampler(uint32_t track, uint32_t chop)
{
    uint32_t start,end,step,gain;
    int32_t semi;
    const bb410_track_state_t *d;
    if (track>=BB410_TRACKS || chop>=BB_CHOP_COUNT) return;
    if (track==(uint32_t)bb410_active_track) {
        start=bb40_chop_start(chop); end=bb40_chop_end(chop);
        step=bb40_chop_step(chop); gain=bb40_chop_gain(chop);
    } else {
        d=&bb410_track_state[track];
        start=d->slice_start[chop]; end=d->slice_end[chop];
        semi=(int32_t)bb_sample_tune+(int32_t)d->track_tune+(int32_t)d->slice_tune[chop];
        step=bb40_step_from_semitones(semi);
        gain=bb40_gain_mul(d->track_gain_q15,d->slice_gain_q15[chop]);
    }
    if (end<=start || end>BB_CHOP_BREAK_FRAMES) return;
    if (bb_chop_current[track].active) {
        bb_chop_tail[track]=bb_chop_current[track];
        bb_chop_tail_fade[track]=BB_CHOP_CROSSFADE;
    }
    bb_chop_current[track].phase_q16=(uint64_t)start<<16;
    bb_chop_current[track].end_q16=(uint64_t)end<<16;
    bb_chop_current[track].step_q16=step;
    bb_chop_current[track].gain_q15=gain;
    bb_chop_current[track].age=0u;
    bb_chop_current[track].active=1u;
}

static void bb430_seq_dispatch(uint32_t step)
{
    uint32_t t; uint8_t ev;
    bb430_seq_noteoff_fm();
    for (t=0u;t<BB430_SEQ_TRACKS;t++) {
        ev=bb430_seq_event[t][step&63u];
        if (ev==BB430_EVENT_EMPTY) continue;
        if (t<BB410_TRACKS) {
            if (ev<BB_CHOP_COUNT) bb430_seq_trigger_sampler(t,(uint32_t)ev);
        } else if (t==BB430_TRACK_FM) {
            if (ev<27u) { bb_fm_note_on((uint32_t)ev); bb430_fm_gate_key=ev; }
        } else if (t==BB430_TRACK_DR) {
            if (ev<BB_SAMPLE_PAD_COUNT) bb_sample_trigger((uint32_t)ev);
        }
    }
}

static __attribute__((noinline,used)) void bb430_seq_start(void)
{
    uint32_t now=fm1_ticks();
    bb430_seq_running=1u; bb430_seq_step=0u;
    bb430_seq_dispatch(0u);
    bb430_seq_next_tick=now+bb430_step_period_ticks();
    bb430_mark_page();
}

static __attribute__((noinline,used)) void bb430_seq_stop(void)
{
    bb430_seq_running=0u; bb430_seq_step=0u; bb430_seq_noteoff_fm();
    bb430_mark_page();
}

static void bb430_seq_toggle(void)
{
    if (bb430_seq_running) bb430_seq_stop(); else bb430_seq_start();
}

static __attribute__((noinline,used)) void bb430_seq_service(uint32_t now)
{
    uint32_t guard=0u,period;
    if (!bb430_seq_running) return;
    period=bb430_step_period_ticks();
    while ((int32_t)(now-bb430_seq_next_tick)>=0 && guard<4u) {
        bb430_seq_step=(uint8_t)((bb430_seq_step+1u)&63u);
        bb430_seq_dispatch((uint32_t)bb430_seq_step);
        bb430_seq_next_tick+=period;
        guard++;
    }
    if (guard) {
        if (guard>=4u && (int32_t)(now-bb430_seq_next_tick)>=0) bb430_seq_next_tick=now+period;
        bb40_cursor_dirty=1u;
    }
}

static void bb430_select_seq_track(int32_t delta, uint32_t notes)
{
    int32_t t=(int32_t)bb430_seq_track;
    if (!delta) return;
    while (delta>0) { t++; if (t>=5) t=0; delta--; }
    while (delta<0) { t--; if (t<0) t=4; delta++; }
    bb430_seq_track=(uint8_t)t;
    if (bb430_seq_track<3u) bb410_track_select((uint32_t)bb430_seq_track,notes);
    bb430_seq_prev_notes=notes;
    bb_fm_from_keys(0u); bb_sample_from_keys(0u);
    bb430_mark_page();
}

static void bb430_record_event(uint32_t event)
{
    if (!bb430_seq_record || !bb430_seq_running) return;
    if (bb430_seq_track>=BB430_SEQ_TRACKS || event>=0xFFu) return;
    bb430_seq_event[bb430_seq_track][bb430_seq_step]=(uint8_t)event;
    bb40_cursor_dirty=1u;
}

static void bb430_seq_keys(uint32_t notes)
{
    uint32_t pressed=notes&~bb430_seq_prev_notes,k;
    if (bb430_seq_track<3u) {
        for (k=0u;k<BB_CHOP_COUNT;k++) if (pressed&(1u<<k)) {
            bb430_seq_trigger_sampler((uint32_t)bb430_seq_track,k);
            bb430_record_event(k); break;
        }
        bb_sample_from_keys(0u);
    } else if (bb430_seq_track==BB430_TRACK_FM) {
        bb_sample_from_keys(0u);
        bb_fm_from_keys(notes);
        for (k=0u;k<27u;k++) if (pressed&(1u<<k)) { bb430_record_event(k); break; }
    } else {
        bb_sample_from_keys(notes);
        for (k=0u;k<BB_SAMPLE_PAD_COUNT;k++) {
            uint32_t key=BB_SAMPLE_FIRST_KEY+k;
            if (pressed&(1u<<key)) { bb430_record_event(k); break; }
        }
    }
    bb430_seq_prev_notes=notes;
}

static void bb430_silence_input_edges(uint32_t notes)
{
    bb430_seq_prev_notes=notes;
    bb_chop_prev_notes=notes&BB_CHOP_KEY_MASK;
    bb40_edit_prev_notes=notes&BB_CHOP_KEY_MASK;
    bb_sample_from_keys(0u);
    bb_fm_from_keys(0u);
}

static void bb430_leave_sampler_performance(void)
{
    if (bb_chop_mode) { bb_chop_mode=0u; bb_chop_prev_notes=0u; fm1_led_key(BB_CHOP_MODE_BUTTON,0); }
    bb40_edit_mode=0u;
    bb40_manual_armed=0u;
    bb40_preview_stop();
}

static void bb430_sampler_edit_toggle(void)
{
    bb40_edit_mode^=1u;
    if (bb40_edit_mode && bb_chop_mode) { bb_chop_mode=0u; bb_chop_prev_notes=0u; fm1_led_key(BB_CHOP_MODE_BUTTON,0); }
    bb40_manual_armed=0u; bb40_preview_stop();
    bb40_edit_prev_notes=fm1_in.notes&BB_CHOP_KEY_MASK;
    bb430_mark_page();
}

static __attribute__((noinline,used)) void bb430_go_home(uint32_t notes)
{
    if (bb430_page==BB430_PAGE_SAMPLER) bb410_save_working((uint32_t)bb410_active_track);
    bb430_leave_sampler_performance();
    bb430_page=BB430_PAGE_HOME;
    bb430_silence_input_edges(notes);
    bb430_mark_page();
}

static void bb430_enter_home_selection(uint32_t notes)
{
    if (bb430_home_sel==0u) {
        bb430_page=BB430_PAGE_SAMPLER; bb40_edit_mode=1u; bb40_edit_stage=bb410_track_state[bb410_active_track].edit_stage;
    } else if (bb430_home_sel==1u) {
        bb430_leave_sampler_performance(); bb430_page=BB430_PAGE_SYNTH;
    } else if (bb430_home_sel==2u) {
        bb430_leave_sampler_performance(); bb430_page=BB430_PAGE_DRUM;
    } else {
        bb430_leave_sampler_performance(); bb430_page=BB430_PAGE_MIXER;
    }
    bb430_silence_input_edges(notes);
    bb430_mark_page();
}

static void bb430_open_seq(uint32_t notes)
{
    if (bb430_page==BB430_PAGE_SEQ) {
        bb430_page=bb430_seq_return_page;
        if (bb430_page==BB430_PAGE_SAMPLER) bb40_edit_mode=1u;
    } else {
        bb430_seq_return_page=bb430_page==BB430_PAGE_HOME ? (uint8_t)(BB430_PAGE_SAMPLER+bb430_home_sel) : bb430_page;
        if (bb430_seq_return_page==BB430_PAGE_MIXER) bb430_seq_return_page=BB430_PAGE_HOME;
        if (bb430_page==BB430_PAGE_SYNTH) bb430_seq_track=BB430_TRACK_FM;
        else if (bb430_page==BB430_PAGE_DRUM) bb430_seq_track=BB430_TRACK_DR;
        else if (bb430_page==BB430_PAGE_SAMPLER) bb430_seq_track=bb410_active_track;
        else if (bb430_home_sel==1u) bb430_seq_track=BB430_TRACK_FM;
        else if (bb430_home_sel==2u) bb430_seq_track=BB430_TRACK_DR;
        else bb430_seq_track=bb410_active_track;
        bb430_leave_sampler_performance();
        bb430_page=BB430_PAGE_SEQ;
    }
    bb430_silence_input_edges(notes);
    bb430_mark_page();
}

static void bb430_home_controls(void)
{
    int32_t d=fm1_in.enc_steps[BB40_ENC_SELECT]; uint32_t e;
    for (e=0u;e<FM1_NENC;e++) fm1_in.enc_steps[e]=0;
    while (d>0) { bb430_home_sel=(uint8_t)((bb430_home_sel+1u)%BB430_HOME_ITEMS); d--; bb430_mark_page(); }
    while (d<0) { bb430_home_sel=(uint8_t)((bb430_home_sel+BB430_HOME_ITEMS-1u)%BB430_HOME_ITEMS); d++; bb430_mark_page(); }
}

static void bb430_seq_controls(uint32_t notes)
{
    int32_t sel=fm1_in.enc_steps[BB40_ENC_SELECT];
    int32_t bpm=fm1_in.enc_steps[BB40_ENC_K3]; uint32_t e;
    for (e=0u;e<FM1_NENC;e++) fm1_in.enc_steps[e]=0;
    if (sel) bb430_select_seq_track(sel,notes);
    if (bpm) {
        int32_t v=(int32_t)bb430_bpm+bpm;
        if (v<40) v=40;
        if (v>240) v=240;
        bb430_bpm=(uint16_t)v; bb430_mark_page();
    }
}

static void bb430_route_keys(uint32_t notes)
{
    if (bb430_page==BB430_PAGE_HOME || bb430_page==BB430_PAGE_MIXER) {
        bb430_seq_prev_notes=notes; bb_chop_prev_notes=notes&BB_CHOP_KEY_MASK;
        bb40_edit_prev_notes=notes&BB_CHOP_KEY_MASK; return;
    }
    if (bb430_page==BB430_PAGE_SEQ) { bb430_seq_keys(notes); return; }
    if (bb430_page==BB430_PAGE_SYNTH) {
        bb410_track_keys(0u); bb_chop_from_keys(0u); bb_sample_from_keys(0u); bb_fm_from_keys(notes); return;
    }
    if (bb430_page==BB430_PAGE_DRUM) {
        bb410_track_keys(0u); bb_chop_from_keys(0u); bb_sample_from_keys(notes); return;
    }
    if (bb40_edit_mode) {
        bb410_track_keys(notes);
        bb_sample_from_keys(0u);
        if (bb40_edit_stage==BB40_STAGE_TRIM) { bb_chop_from_keys(0u); bb40_trim_keys(notes&BB_CHOP_KEY_MASK); }
        else bb40_chop_keys(notes&BB_CHOP_KEY_MASK);
    } else if (bb_chop_mode) {
        bb410_track_keys(notes); bb40_edit_prev_notes=notes&BB_CHOP_KEY_MASK;
        bb_chop_from_keys(notes&BB_CHOP_KEY_MASK); bb_sample_from_keys(0u);
    } else {
        bb410_track_keys(0u); bb40_edit_prev_notes=notes; bb_chop_from_keys(0u);
        bb_sample_from_keys(notes); bb_fm_from_keys(notes&~BB_SAMPLE_KEY_MASK);
    }
}

static void bb430_handle_buttons(uint32_t notes)
{
    if (fm1_in.pressed&(1u<<BB430_BTN_HOME)) {
        fm1_in.pressed&=~(1u<<BB430_BTN_HOME); bb430_go_home(notes);
    }
    if (fm1_in.pressed&(1u<<BB430_BTN_PLAY)) {
        fm1_in.pressed&=~(1u<<BB430_BTN_PLAY); bb430_seq_toggle();
    }
    if (bb430_page==BB430_PAGE_HOME) {
        if (fm1_in.pressed&(1u<<BB430_BTN_EDIT)) {
            fm1_in.pressed&=~(1u<<BB430_BTN_EDIT); bb430_enter_home_selection(notes);
        }
        if (fm1_in.pressed&(1u<<BB430_BTN_FX)) {
            fm1_in.pressed&=~(1u<<BB430_BTN_FX); bb430_open_seq(notes);
        }
        return;
    }
    if (bb430_page==BB430_PAGE_SEQ) {
        if (fm1_in.pressed&(1u<<BB430_BTN_REC)) {
            fm1_in.pressed&=~(1u<<BB430_BTN_REC); bb430_seq_record^=1u; bb430_mark_page();
        }
        if (fm1_in.pressed&(1u<<BB430_BTN_FX)) {
            fm1_in.pressed&=~(1u<<BB430_BTN_FX); bb430_open_seq(notes);
        }
        return;
    }
    if (bb430_page!=BB430_PAGE_SAMPLER) return;
    if (fm1_in.pressed&(1u<<BB40_BTN_EDIT)) {
        fm1_in.pressed&=~(1u<<BB40_BTN_EDIT); bb430_sampler_edit_toggle();
    }
    if (!bb40_edit_mode && (fm1_in.pressed&(1u<<BB_CHOP_MODE_BUTTON))) {
        fm1_in.pressed&=~(1u<<BB_CHOP_MODE_BUTTON); bb_chop_toggle();
    }
    if (bb40_edit_mode && (fm1_in.pressed&(1u<<BB40_BTN_REC))) {
        fm1_in.pressed&=~(1u<<BB40_BTN_REC); bb40_manual_toggle();
    }
    if (bb40_edit_mode && (fm1_in.pressed&(1u<<BB40_BTN_OCT_DOWN))) {
        fm1_in.pressed&=~(1u<<BB40_BTN_OCT_DOWN); bb40_link_chops^=1u; bb40_ui_dirty=1u;
    }
}

static void bb430_box(uint16_t *px,uint32_t sy,uint32_t x,uint32_t y,uint32_t w,uint32_t h,uint16_t fill,uint16_t line)
{
    bb903_rect(px,sy,x,y,w,h,fill); bb903_rect(px,sy,x,y,w,1u,line); bb903_rect(px,sy,x,y+h-1u,w,1u,line);
    bb903_rect(px,sy,x,y,1u,h,line); bb903_rect(px,sy,x+w-1u,y,1u,h,line);
}

static void bb430_render_home(uint16_t *px,uint32_t sy)
{
    char bpm[4]; uint16_t c0=bb430_home_sel==0u?BB40_ORANGE:BB_DIM;
    uint16_t c1=bb430_home_sel==1u?BB40_PINK:BB_DIM,c2=bb430_home_sel==2u?BB430_GOLD:BB_DIM,c3=bb430_home_sel==3u?BB430_BLUE:BB_DIM;
    bb40_num3(bpm,(uint32_t)bb430_bpm);
    bb903_rect(px,sy,0,0,240,5,BB40_ORANGE);
    bb903_text(px,sy,8,9,"B-BOY EDITION",BB_WHITE,1); bb903_text(px,sy,162,9,bpm,BB_CYAN,1);
    bb903_text(px,sy,188,9,bb430_seq_running?"PLAY":"STOP",bb430_seq_running?BB_YELLOW:BB_DIM,1);
    bb430_box(px,sy,6,34,110,82,BB430_DARK,c0); bb903_text(px,sy,20,49,"SAMPLER",c0,2); bb903_text(px,sy,24,88,"A/B/C CHOP",BB_WHITE,1);
    bb430_box(px,sy,124,34,110,82,BB430_DARK,c1); bb903_text(px,sy,145,49,"SYNTH",c1,2); bb903_text(px,sy,151,88,"6-OP FM",BB_CYAN,1);
    bb430_box(px,sy,6,124,110,82,BB430_DARK,c2); bb903_text(px,sy,28,139,"DRUM",c2,2); bb903_text(px,sy,22,178,"8 ONE-SHOTS",BB_WHITE,1);
    bb430_box(px,sy,124,124,110,82,BB430_DARK,c3); bb903_text(px,sy,143,139,"MIXER",c3,2); bb903_text(px,sy,145,178,"A B C FM DR",BB_WHITE,1);
    bb903_text(px,sy,8,214,"SELECT CHOOSE  EDIT ENTER",BB_GREEN,1); bb903_text(px,sy,8,228,"FX SEQ   PLAY TRANSPORT",BB_DIM,1);
}

static void bb430_render_synth(uint16_t *px,uint32_t sy)
{
    char p[8]="PATCH A"; p[6]=(char)('A'+bb_patch_index);
    bb903_rect(px,sy,0,0,240,5,BB40_PINK); bb903_text(px,sy,8,10,"SYNTH",BB40_PINK,2);
    bb903_text(px,sy,8,50,p,BB_CYAN,2); bb903_text(px,sy,8,86,"27-KEY FM PERFORMANCE",BB_WHITE,1);
    bb903_text(px,sy,8,108,"PRESETS = PATCH A-E",BB_GREEN,1); bb903_text(px,sy,8,130,"PLAY = GLOBAL TRANSPORT",BB_WHITE,1);
    bb903_text(px,sy,8,152,"HOME = LAUNCHER",BB_DIM,1);
}

static void bb430_render_drum(uint16_t *px,uint32_t sy)
{
    bb903_rect(px,sy,0,0,240,5,BB430_GOLD); bb903_text(px,sy,8,10,"DRUM",BB430_GOLD,2);
    bb903_text(px,sy,8,50,"TOP 8 KEYS = ONE-SHOTS",BB_WHITE,1);
    bb903_text(px,sy,8,76,"RIM SHAKE CONGA OHH",BB_GREEN,1); bb903_text(px,sy,8,94,"CHH CLAP SNARE KICK",BB_GREEN,1);
    bb903_text(px,sy,8,126,"PROVEN 8-SAMPLE BANK",BB_CYAN,1); bb903_text(px,sy,8,148,"PLAY = GLOBAL TRANSPORT",BB_WHITE,1);
    bb903_text(px,sy,8,170,"HOME = LAUNCHER",BB_DIM,1);
}

static void bb430_render_mixer(uint16_t *px,uint32_t sy)
{
    uint32_t i; const char *n[5]={"A","B","C","FM","DR"};
    bb903_rect(px,sy,0,0,240,5,BB430_BLUE); bb903_text(px,sy,8,10,"MIXER",BB430_BLUE,2);
    for (i=0u;i<5u;i++) { uint32_t x=24u+i*42u; bb903_text(px,sy,x,58,n[i],BB_WHITE,1); bb903_rect(px,sy,x+3u,80,3,72,BB_DIM); bb903_rect(px,sy,x-2u,116u+(i&1u)*8u,13,4,BB_CYAN); }
    bb903_text(px,sy,8,176,"LEVEL / MUTE SURFACE NEXT",BB_GREEN,1); bb903_text(px,sy,8,198,"HOME = LAUNCHER",BB_DIM,1);
}

static void bb430_render_seq(uint16_t *px,uint32_t sy)
{
    uint32_t r,c,s,x,y; char bpm[4]; const char *tn[5]={"A","B","C","FM","DR"};
    uint16_t run=bb430_seq_running?BB_YELLOW:BB_DIM,rec=bb430_seq_record?BB_RED:BB_DIM;
    bb40_num3(bpm,(uint32_t)bb430_bpm);
    bb903_rect(px,sy,0,0,240,5,BB_GREEN); bb903_text(px,sy,8,9,"SEQ",BB_GREEN,2); bb903_text(px,sy,51,12,tn[bb430_seq_track],BB_CYAN,1);
    bb903_text(px,sy,86,12,bpm,BB_WHITE,1); bb903_text(px,sy,112,12,"BPM",BB_DIM,1); bb903_text(px,sy,156,12,bb430_seq_running?"PLAY":"STOP",run,1); bb903_text(px,sy,202,12,bb430_seq_record?"REC":"ARM",rec,1);
    for (r=0u;r<4u;r++) for (c=0u;c<16u;c++) {
        s=r*16u+c; x=8u+c*14u; y=46u+r*34u;
        if (s==(uint32_t)bb430_seq_step && bb430_seq_running) bb903_rect(px,sy,x,y,11,17,BB_YELLOW);
        else if (bb430_seq_event[bb430_seq_track][s]!=BB430_EVENT_EMPTY) bb903_rect(px,sy,x,y,11,17,BB_GREEN);
        else { bb903_rect(px,sy,x,y,11,1,BB_DIM); bb903_rect(px,sy,x,y+16u,11,1,BB_DIM); }
        if ((c&3u)==0u) bb903_rect(px,sy,x,y+18u,11,2,BB40_ORANGE);
    }
    bb903_text(px,sy,8,186,"SELECT TRACK   K3 BPM",BB_WHITE,1); bb903_text(px,sy,8,202,"PLAY RUN   REC ARM",BB_GREEN,1);
    bb903_text(px,sy,8,218,"FX BACK   HOME MENU",BB_DIM,1);
}

static void bb430_show_static_page(void)
{
    uint32_t strip;
    for (strip=0u;strip<BB903_STRIPS;strip++) {
        bb903_render_strip(strip,0u);
        lcd_blit(0u,strip*BB903_STRIP_H,240u,BB903_STRIP_H,bb903_strip[0]);
        lcd_sync(); fm1_wdt_feed();
    }
}

static void bb430_set_leds(void)
{
    uint32_t k;
    bb40_set_leds();
    fm1_led_key(BB430_BTN_HOME,bb430_page==BB430_PAGE_HOME);
    fm1_led_key(BB430_BTN_PLAY,bb430_seq_running!=0u);
    if (bb430_page==BB430_PAGE_SEQ) {
        fm1_led_key(BB430_BTN_REC,bb430_seq_record!=0u);
        fm1_led_key(BB430_BTN_EDIT,0); fm1_led_key(BB430_BTN_FX,1);
        for (k=24u;k<27u;k++) fm1_led_key(14u+k,bb430_seq_track<3u && k==24u+bb430_seq_track);
    } else if (bb430_page==BB430_PAGE_HOME || bb430_page==BB430_PAGE_SYNTH || bb430_page==BB430_PAGE_DRUM || bb430_page==BB430_PAGE_MIXER) {
        fm1_led_key(BB430_BTN_REC,0); fm1_led_key(BB430_BTN_EDIT,0); fm1_led_key(BB430_BTN_FX,0);
        fm1_led_key(BB40_BTN_OCT_DOWN,0); for (k=24u;k<27u;k++) fm1_led_key(14u+k,0);
    }
}
'''


def patch_generated_source(main: str) -> str:
    # Identity: transformed seed already promotes FM-1_920 -> FM-1_930.  Add
    # an explicit architecture source block before the strip renderer.
    anchor = "static __attribute__((noinline,used)) void bb903_render_strip(uint32_t strip, uint32_t buf)"
    if main.count(anchor) != 1:
        raise SystemExit("STOP: Beta 4.3 strip-render insertion anchor missing")
    main = main.replace(anchor, home_seq_source() + "\n" + anchor, 1)

    old_render = "    if (bb40_edit_mode) bb903_render_edit(px,sy); else bb903_render_performance(px,sy);"
    new_render = '''    if (bb430_page==BB430_PAGE_HOME) bb430_render_home(px,sy);
    else if (bb430_page==BB430_PAGE_SEQ) bb430_render_seq(px,sy);
    else if (bb430_page==BB430_PAGE_SYNTH) bb430_render_synth(px,sy);
    else if (bb430_page==BB430_PAGE_DRUM) bb430_render_drum(px,sy);
    else if (bb430_page==BB430_PAGE_MIXER) bb430_render_mixer(px,sy);
    else if (bb40_edit_mode) bb903_render_edit(px,sy);
    else bb903_render_performance(px,sy);'''
    main = replace_once(main, old_render, new_render, "page-aware strip renderer")

    # The 903 strip service is emitted from a raw C template whose braces are
    # intentionally doubled. Do not key this safety-critical patch to one brace
    # spelling. Patch the single cursor-dirty section structurally inside the
    # live bb903_ui_service() function and verify the inherited behaviour first.
    service_sig = "static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)"
    if main.count(service_sig) != 1:
        raise SystemExit(f"STOP: Beta 4.3 strip service anchor count {main.count(service_sig)}, expected 1")
    service_start = main.index(service_sig)
    service_end = main.index("static void bb903_ui_init", service_start)
    service = main[service_start:service_end]
    cursor_token = "if (bb40_cursor_dirty)"
    if service.count(cursor_token) != 1:
        raise SystemExit(f"STOP: Beta 4.3 cursor-dirty block count {service.count(cursor_token)}, expected 1")
    cursor_start = service.index(cursor_token)
    # Keep the original indentation, including raw-template brace spelling, out
    # of the match. The following notes/audio-idle gate is the stable boundary.
    notes_token = "if (notes || !bb40_audio_idle() || !bb903_due(now)) return;"
    if service.count(notes_token) != 1:
        raise SystemExit(f"STOP: Beta 4.3 strip-service notes gate count {service.count(notes_token)}, expected 1")
    cursor_end = service.index(notes_token, cursor_start)
    inherited_cursor = service[cursor_start:cursor_end]
    for need in ("bb40_cursor_dirty=0u;", "bb903_mark_wave_status();", "BB903_STATUS_MASK"):
        if need not in inherited_cursor:
            raise SystemExit(f"STOP: Beta 4.3 inherited cursor behaviour missing before patch: {need}")
    if "BB430_SEQ_GRID_MASK" in inherited_cursor:
        raise SystemExit("STOP: Beta 4.3 cursor block appears already patched")
    brace_open = "{{" if "{{" in inherited_cursor else "{"
    brace_close = "}}" if "}}" in inherited_cursor else "}"
    new_cursor = (
        "if (bb40_cursor_dirty) " + brace_open + "\n"
        "        bb40_cursor_dirty=0u;\n"
        "        if (bb430_page==BB430_PAGE_SEQ) bb903_mark(BB430_SEQ_GRID_MASK);\n"
        "        else if (bb40_edit_mode && bb40_edit_stage==BB40_STAGE_CHOP) " + brace_open +
        " bb40_wave_cache_valid=0u; bb903_mark_wave_status(); " + brace_close + "\n"
        "        else bb903_mark(BB903_STATUS_MASK);\n"
        "    " + brace_close + "\n    "
    )
    service = service[:cursor_start] + new_cursor + service[cursor_end:]
    main = main[:service_start] + service + main[service_end:]

    old_wave_gate = "    if ((bb903_dirty_mask&BB903_WAVE_MASK) && !bb903_wave_cache_step()) return;"
    new_wave_gate = "    if (bb430_page==BB430_PAGE_SAMPLER && bb40_edit_mode && (bb903_dirty_mask&BB903_WAVE_MASK) && !bb903_wave_cache_step()) return;"
    main = replace_once(main, old_wave_gate, new_wave_gate, "wave-cache page gate")

    # Replace inherited sampler-only button block with page-aware navigation,
    # global transport and sampler-preserving controls.
    old_buttons = '''        now=fm1_ticks();
        if (fm1_in.pressed & (1u << BB40_BTN_EDIT)) {
            fm1_in.pressed &= ~(1u << BB40_BTN_EDIT);
            bb40_edit_toggle();
        }
        if (!bb40_edit_mode && (fm1_in.pressed & (1u << BB_CHOP_MODE_BUTTON))) {
            fm1_in.pressed &= ~(1u << BB_CHOP_MODE_BUTTON);
            bb_chop_toggle();
        }
        if (bb40_edit_mode && (fm1_in.pressed & (1u << BB40_BTN_REC))) {
            fm1_in.pressed &= ~(1u << BB40_BTN_REC);
            bb40_manual_toggle();
        }
        if (bb40_edit_mode && (fm1_in.pressed & (1u << BB40_BTN_OCT_DOWN))) {
            fm1_in.pressed &= ~(1u << BB40_BTN_OCT_DOWN);
            bb40_link_chops ^= 1u;
            bb40_ui_dirty = 1u;
        }'''
    new_buttons = '''        now=fm1_ticks();
        bb430_handle_buttons(fm1_in.notes & 0x07FFFFFFu);'''
    main = replace_once(main, old_buttons, new_buttons, "page-aware button routing")

    old_encoder = '''        if (bb40_edit_mode) {
            bb40_edit_controls();
        } else {
            int32_t preset_steps = fm1_in.enc_steps[BB_PRESETS_ENCODER];
            int32_t tune_steps = fm1_in.enc_steps[BB_SAMPLE_TUNE_ENCODER];
            fm1_in.enc_steps[BB_PRESETS_ENCODER] = 0;
            fm1_in.enc_steps[BB_SAMPLE_TUNE_ENCODER] = 0;
            if (preset_steps) bb_patch_select_steps(preset_steps);
            if (tune_steps) bb_sample_tune_steps(tune_steps);
            for (e=0; e<FM1_NENC; e++)
                if (e != BB_PRESETS_ENCODER && e != BB_SAMPLE_TUNE_ENCODER) fm1_in.enc_steps[e]=0;
        }'''
    new_encoder = '''        if (bb430_page==BB430_PAGE_HOME) bb430_home_controls();
        else if (bb430_page==BB430_PAGE_SEQ) bb430_seq_controls(fm1_in.notes & 0x07FFFFFFu);
        else if (bb430_page==BB430_PAGE_SAMPLER && bb40_edit_mode) bb40_edit_controls();
        else {
            int32_t preset_steps = fm1_in.enc_steps[BB_PRESETS_ENCODER];
            int32_t tune_steps = fm1_in.enc_steps[BB_SAMPLE_TUNE_ENCODER];
            fm1_in.enc_steps[BB_PRESETS_ENCODER] = 0;
            fm1_in.enc_steps[BB_SAMPLE_TUNE_ENCODER] = 0;
            if (bb430_page==BB430_PAGE_SYNTH && preset_steps) bb_patch_select_steps(preset_steps);
            (void)tune_steps;
            for (e=0; e<FM1_NENC; e++)
                if (e != BB_PRESETS_ENCODER && e != BB_SAMPLE_TUNE_ENCODER) fm1_in.enc_steps[e]=0;
        }'''
    main = replace_once(main, old_encoder, new_encoder, "page-aware encoder routing")

    old_keys = '''        notes=fm1_in.notes & 0x07FFFFFFu;
        if (bb40_edit_mode) {
            bb410_track_keys(notes);
            bb_sample_from_keys(0u);
            bb_fm_from_keys(0u);
            if (bb40_edit_stage == BB40_STAGE_TRIM) {
                bb_chop_from_keys(0u);
                bb40_trim_keys(notes & BB_CHOP_KEY_MASK);
            } else {
                bb40_chop_keys(notes & BB_CHOP_KEY_MASK);
            }
        } else if (bb_chop_mode) {
            bb410_track_keys(notes);
            bb40_edit_prev_notes = notes & BB_CHOP_KEY_MASK;
            bb_chop_from_keys(notes & BB_CHOP_KEY_MASK);
            bb_sample_from_keys(0u);
            bb_fm_from_keys(0u);
        } else {
            bb410_track_keys(0u);
            bb40_edit_prev_notes = notes;
            bb_chop_from_keys(0u);
            bb_sample_from_keys(notes);
            bb_fm_from_keys(notes & ~BB_SAMPLE_KEY_MASK);
        }'''
    new_keys = '''        notes=fm1_in.notes & 0x07FFFFFFu;
        bb430_seq_service(now);
        bb430_route_keys(notes);'''
    main = replace_once(main, old_keys, new_keys, "page-aware key routing")

    main = replace_once(main, "        bb40_set_leds();\n        bb903_ui_service(notes);",
                        "        bb430_set_leds();\n        bb903_ui_service(notes);",
                        "page-aware LED service")

    main = replace_once(main, "    bb40_init();\n    bb903_ui_init();\n    bb40_boot_splash();",
                        "    bb40_init();\n    bb903_ui_init();\n    bb430_init();\n    bb40_boot_splash();",
                        "Beta 4.3 initialization")

    # Boot directly into the launcher after the existing B-Boy splash. This
    # happens before audio DMA starts, so a synchronous 10-strip draw is safe.
    show = re.search(r"static void show_normal\(void\)\n\{.*?\n\}", main, re.S)
    if not show:
        raise SystemExit("STOP: Beta 4.3 inherited show_normal function missing")
    new_show = '''static void show_normal(void)
{
    bb430_page=BB430_PAGE_HOME;
    bb430_show_static_page();
    bb40_ui_dirty=0u; bb40_cursor_dirty=0u; bb903_dirty_mask=0u; bb903_prepared=0u;
}'''
    main = main[:show.start()] + new_show + main[show.end():]
    return main


def validate_beta43_home_seq(src: str) -> None:
    required = [
        '"HOME LAUNCHER 4"', '"DESKTOP HOME PARITY"', '"SEQUENCER CORE 64"',
        '"FIVE TRACK A B C FM DR"', '"FIXED 1/16 FIRST PASS"', '"LIVE RECORD CORE"',
        '"GLOBAL TRANSPORT"', '#define BB430_SEQ_STEPS 64u', 'bb430_seq_event[BB430_SEQ_TRACKS][BB430_SEQ_STEPS]',
        'bb430_render_home', 'bb430_render_seq', 'bb430_seq_service', 'bb430_seq_trigger_sampler', 'bb430_sampler_edit_toggle',
        'bb430_route_keys(notes);', 'bb430_handle_buttons', 'bb430_home_controls', 'bb430_seq_controls',
        'bb430_show_static_page();', 'bb430_set_leds();', 'BB430_SEQ_GRID_MASK', 'bb430_page==BB430_PAGE_HOME',
        'bb430_page==BB430_PAGE_SEQ', 'bb430_page==BB430_PAGE_SYNTH', 'bb430_page==BB430_PAGE_DRUM',
        'bb430_page==BB430_PAGE_MIXER', '"BBOY STARTUP 930"', 'FM-1_930',
    ]
    missing=[x for x in required if x not in src]
    if missing:
        raise SystemExit(f"STOP: Beta 4.3 HOME/SEQ source gates missing: {missing}")

    a=src.index("static void normal_loop(void)")
    b=src.index("\nvoid fm1_cstart(void)",a)
    normal=src[a:b]
    for bad in ("lcd_fill(","lcd_sync(","draw_text(","show_normal(","show_live("):
        if bad in normal:
            raise SystemExit(f"STOP: Beta 4.3 normal_loop contains direct LCD work: {bad}")
    for need in ("bb430_seq_service(now);","bb430_route_keys(notes);","bb430_set_leds();","bb903_ui_service(notes);"):
        if need not in normal:
            raise SystemExit(f"STOP: Beta 4.3 normal-loop service missing: {need}")

    if "if (bb40_edit_mode) bb903_render_edit(px,sy); else bb903_render_performance(px,sy);" in src:
        raise SystemExit("STOP: Beta 4.3 inherited two-page strip renderer survived")
    if "bb430_page==BB430_PAGE_SAMPLER && bb40_edit_mode" not in src:
        raise SystemExit("STOP: Beta 4.3 waveform cache is not sampler-page gated")
    if "bb430_seq_dispatch((uint32_t)bb430_seq_step);" not in src:
        raise SystemExit("STOP: Beta 4.3 sequence deadline does not dispatch events")
    if "if (bb430_page==BB430_PAGE_SEQ) bb903_mark(BB430_SEQ_GRID_MASK);" not in src:
        raise SystemExit("STOP: Beta 4.3 sequence playhead is not using bounded strip redraw")
    if "bb430_seq_event[bb430_seq_track][bb430_seq_step]" not in src:
        raise SystemExit("STOP: Beta 4.3 live record does not write current quantised step")
    if "bb_fm_note_off_key" not in src or "bb_sample_trigger" not in src:
        raise SystemExit("STOP: Beta 4.3 FM/drum destinations missing")


def _bb430_const_array_block(src: str, symbol: str) -> str:
    """Return one complete static const array definition for retention comparison."""
    pat = (
        r"static const [^\n;=]*\b" + re.escape(symbol) +
        r"\s*\[[^\]]*\]\s*=\s*\{.*?\n\};"
    )
    m = re.search(pat, src, re.S)
    if not m:
        raise SystemExit(f"STOP: Beta 4.3 retained payload symbol missing: {symbol}")
    return m.group(0)


def validate_beta43_retained_payloads(before: str, after: str, drums: list[dict]) -> None:
    # 4.3 is a routing/UI/sequencer change, not a sample/voice-bank rewrite.
    # Prove the actual hardware-proven 4.2 A/B/C bank, all eight 3.8 drum PCM
    # arrays and all five proven DX7 patch payloads survived byte-for-byte.
    frozen = [
        "BB420_ULAW_DECODE",
        "BB420_SOURCE_A", "BB420_SOURCE_B", "BB420_SOURCE_C",
        "BB_DX7_PITCH_TEST_VOICE", "BB_DX7_FM_STACK_VOICE",
        "BB_DX7_FEEDBACK_VOICE", "BB_DX7_FIXED316_VOICE",
        "BB_DX7_MULTI_ALG5_VOICE",
    ]
    frozen += [DRUM["c_symbol"](item["label"]) for item in drums]

    changed = []
    for sym in frozen:
        if _bb430_const_array_block(before, sym) != _bb430_const_array_block(after, sym):
            changed.append(sym)
    if changed:
        raise SystemExit(f"STOP: Beta 4.3 changed inherited audio payload array(s): {changed}")

    # The old Beta 3.8 validator required the literal
    #     bb_fm_from_keys(notes & ~BB_SAMPLE_KEY_MASK);
    # in the monolithic normal-loop router. 4.3 intentionally replaces that
    # router with bb430_route_keys(). Prove the equivalent/new destinations
    # structurally instead of preserving obsolete syntax.
    route = re.search(
        r"static void bb430_route_keys\(uint32_t notes\)\n\{(.*?)\n\}",
        after, re.S,
    )
    if not route:
        raise SystemExit("STOP: Beta 4.3 page-aware key router missing")
    body = route.group(1)

    route_required = [
        "bb430_page==BB430_PAGE_SYNTH",
        "bb_fm_from_keys(notes);",
        "bb430_page==BB430_PAGE_DRUM",
        "bb_sample_from_keys(notes);",
        "bb_fm_from_keys(notes&~BB_SAMPLE_KEY_MASK);",
    ]
    missing = [x for x in route_required if x not in body]
    if missing:
        raise SystemExit(f"STOP: Beta 4.3 page-aware FM/drum route missing: {missing}")

    dispatch = re.search(
        r"static void bb430_seq_dispatch\(uint32_t step\)\n\{(.*?)\n\}",
        after, re.S,
    )
    if not dispatch:
        raise SystemExit("STOP: Beta 4.3 sequencer dispatch function missing")
    db = dispatch.group(1)
    dispatch_required = [
        "BB430_TRACK_FM", "bb_fm_note_on",
        "BB430_TRACK_DR", "bb_sample_trigger",
        "bb430_seq_trigger_sampler",
    ]
    missing = [x for x in dispatch_required if x not in db]
    if missing:
        raise SystemExit(f"STOP: Beta 4.3 sequencer destination route missing: {missing}")



def validate_beta43_final_drum_source(src: str, drums: list[dict]) -> None:
    """Validate the inherited 8-pad drum engine after the 4.3 router rewrite."""
    required = [
        "#define BB_SAMPLE_FIRST_KEY 19u",
        "#define BB_SAMPLE_PAD_COUNT 8u",
        "#define BB_SAMPLE_KEY_MASK (0xFFu << BB_SAMPLE_FIRST_KEY)",
        "#define BB_SAMPLE_TUNE_ENCODER 2u",
        "BB_SAMPLE_DATA[BB_SAMPLE_PAD_COUNT]",
        "BB_SAMPLE_LENGTH[BB_SAMPLE_PAD_COUNT]",
        "bb_sample_voice[BB_SAMPLE_PAD_COUNT]",
        "bb_sample_tune_steps",
        "v->phase_q16 += v->step_q16",
        "(s1 - s0)",
        "bb_sample_mix_one(s);",
        '"DRUM BANK 8"',
        '"8 SAMPLE VOICES"',
        '"K1 SAMPLE TUNE"',
        '"LINEAR INTERPOLATION"',
        '"C5-G5 DRUM PADS"',
        '"TOP KEY ONE SHOT"',
    ]
    missing = [x for x in required if x not in src]
    if missing:
        raise SystemExit(f"STOP: Beta 4.3 retained drum-engine gates missing: {missing}")

    # Compare every generated PCM16 drum payload against the frozen source bank.
    for item in drums:
        sym = DRUM["c_symbol"](item["label"])
        m = re.search(
            rf"static const int16_t {re.escape(sym)}\[\d+\] = \{{(.*?)\n\}};",
            src, re.S,
        )
        if not m:
            raise SystemExit(f"STOP: Beta 4.3 retained drum array missing: {sym}")
        vals = [int(x) for x in re.findall(r"-?\d+", m.group(1))]
        if vals != item["samples"]:
            raise SystemExit(f"STOP: Beta 4.3 retained drum PCM changed: {sym}")

    # Prove the new page-aware router explicitly reaches both FM and drum paths.
    route = re.search(
        r"static void bb430_route_keys\(uint32_t notes\)\n\{(.*?)\n\}",
        src, re.S,
    )
    if not route:
        raise SystemExit("STOP: Beta 4.3 final page-aware key router missing")
    body = route.group(1)
    route_required = [
        "bb430_page==BB430_PAGE_SYNTH",
        "bb_fm_from_keys(notes);",
        "bb430_page==BB430_PAGE_DRUM",
        "bb_sample_from_keys(notes);",
        "bb_fm_from_keys(notes&~BB_SAMPLE_KEY_MASK);",
    ]
    missing = [x for x in route_required if x not in body]
    if missing:
        raise SystemExit(f"STOP: Beta 4.3 final FM/drum route missing: {missing}")


def materialise_beta43():
    hashes=ORIG_MATERIALISE()
    bank=SOURCE_BANK()
    main_path=GEN/"bboy_beta43.c"

    # Validate the complete inherited hardware-proven 4.2 source BEFORE the
    # page-aware router is intentionally substituted. This preserves every
    # historical bank/DSP/source gate at the architecture it was written for.
    before=main_path.read_text()
    DXBANK["validate_bank_source"](before)
    drums=DRUM["read_bank"]()
    DRUM["validate_bank_source"](before,drums)
    B42_VALIDATE(before,bank)

    main=patch_generated_source(before)
    main_path.write_text(main)

    # After the intentional router replacement, prove immutable audio payloads
    # are byte-for-byte unchanged and prove the NEW live route reaches sampler,
    # FM and drum destinations, including the five-lane sequencer dispatcher.
    validate_beta43_retained_payloads(before,main,drums)
    validate_beta43_home_seq(main)

    hashes["bboy_beta43.c"]=hashlib.sha256(main_path.read_bytes()).hexdigest()
    return hashes


SEED["materialise_beta43"] = materialise_beta43


def write_report(pkgmeta: dict, buildmeta: dict, bank: list[dict], output: Path, stock: Path) -> None:
    lines=[
        "FM-1 B-BOY HARDWARE BETA 4.3 - HOME + 64-STEP SEQUENCER CORE - BUILD REPORT",
        "============================================================================",
        "",
        f"Candidate:       {output}",
        f"Package ID:      {pkgmeta['product']}",
        f"Package SHA256:  {pkgmeta['package_sha256']}",
        f"Package bytes:   {pkgmeta['package_bytes']}",
        f"App bytes:       {pkgmeta['app_bytes']} / {pkgmeta['app_slot']} stock slot",
        f"RAM data+bss:    {buildmeta['ram_data_bss']} / {96*1024}",
        f"RAM flash code:  {buildmeta['ram_text']} / {0x6000}",
        f"Entry point:     0x{buildmeta['entry']:08X}",
        f"Stock source:    {stock}",
        f"Stock SHA256:    {pkgmeta['stock_sha256']}",
        f"SLOOP HAL pin:   {buildmeta['sloop_commit']}",
        f"Dexed/msfa ref:  {SEED['DEXED_REF']}",
        "",
        "HARDWARE HOME / NAVIGATION",
        "--------------------------",
        "HOME       = return to four-tile launcher from any working page",
        "SELECT     = choose SAMPLER / SYNTH / DRUM / MIXER on HOME",
        "EDIT       = enter highlighted HOME tile",
        "FX on HOME = open shared SEQ page",
        "FX in SEQ  = return to previous instrument page",
        "PLAY       = global sequencer transport from any page",
        "REC in SEQ = arm/disarm live quantised recording",
        "",
        "HOME tiles mirror the desktop model concept:",
        "  SAMPLER  -> existing hardware-proven A/B/C sampler edit/performance",
        "  SYNTH    -> dedicated 27-key FM performance page + PRESETS A-E",
        "  DRUM     -> dedicated existing 8-one-shot hardware drum bank page",
        "  MIXER    -> navigation/visual foundation; functional mixer controls remain later",
        "",
        "SEQUENCER CORE",
        "--------------",
        "Tracks: A / B / C / FM / DR",
        "Length: fixed 64 steps = four bars of 1/16 notes",
        "BPM: 40..240, K3 on SEQ page (default 90)",
        "SELECT on SEQ = choose visible/record lane",
        "Sampler lanes: keys 01..24 record/play chop number",
        "FM lane: all 27 keys record/play monophonic FM note; one-step gate",
        "DR lane: existing top 8 hardware drum keys record/play pad",
        "One event per lane per step in this first timing-core build",
        "All five lanes dispatch together during playback",
        "Sequence keeps running when HOME/instrument page changes",
        "",
        "BETA 4.3 TARGET GATES",
        "---------------------",
        "PASS - complete hardware-proven FM-1_920 three-source bank retained",
        "PASS - desktop-inspired four-tile HOME launcher added",
        "PASS - HOME boot page uses the proven 240x24 strip renderer",
        "PASS - waveform cache work is disabled outside sampler edit page",
        "PASS - dedicated SAMPLER/SYNTH/DRUM/MIXER page routing added",
        "PASS - fixed 64-step / five-lane sequencer storage allocated in RAM",
        "PASS - global PLAY transport uses fm1_ticks deadline scheduling",
        "PASS - timing loop is independent of UI redraw cadence",
        "PASS - live record writes the current quantised 1/16 step",
        "PASS - sequencer sampler playback addresses owning A/B/C state directly",
        "PASS - FM lane uses existing proven FM note-on/release path",
        "PASS - drum lane uses existing proven sample-trigger path",
        "PASS - normal_loop contains no direct LCD calls",
        "PASS - FM-1_903 nonblocking double-strip UI remains the live display transport",
        "",
        "RECOVERY / PACKAGE GATES",
        "------------------------",
        "PASS - target app fits exact stock V15 app.bin slot",
        "PASS - stock V15 app-area geometry retained",
        "PASS - UBOOT/config flash head retained byte-for-byte",
        "PASS - VM/BTIF/USR/key_mac side of flash retained byte-for-byte",
        "PASS - official stock V15 ota.bin retained byte-for-byte",
        "PASS - OTA app writes restricted to staging 0xE0000..0xE5000",
        "PASS - OCT- boot recovery retained",
        "PASS - OCT-/OCT+ 3 s application recovery retained",
        "PASS - mask-ROM UBOOT soft-key ignored",
        "PASS - usb_update_mode key absent",
        "PASS - RAM flash-driver section contains no call instructions",
        "",
        "BETA 4.3 HARDWARE TEST",
        "----------------------",
        "1. Boot: after B-Boy splash the four-tile HOME launcher must appear.",
        "2. Rotate SELECT: highlight SAMPLER/SYNTH/DRUM/MIXER smoothly; EDIT enters.",
        "3. SAMPLER: confirm all FM-1_920 A/B/C edit/chop/source behaviour remains intact.",
        "4. SYNTH: all 27 keys play FM; PRESETS still selects A-E; HOME returns launcher.",
        "5. DRUM: top 8 keys play the existing one-shots; HOME returns launcher.",
        "6. HOME -> FX: SEQ page shows 64 cells, A/B/C/FM/DR track and 90 BPM.",
        "7. SELECT lane A; REC arm + PLAY; play several chops. Stop/restart and hear them loop.",
        "8. Add B and C events on different steps; confirm all three sampler lanes play together.",
        "9. Add FM notes and DR hits; confirm five-lane playback without stealing sampler tracks.",
        "10. Adjust K3 BPM while running and confirm tempo changes without UI/audio instability.",
        "11. Leave SEQ while playing: transport must continue; PLAY remains global.",
        "12. Stress HOME/SEQ/track switching while sequence plays; strip UI must remain smooth.",
        "",
        "BETA 4.3 LIMITS",
        "---------------",
        "Sequencer is fixed to 64 x 1/16 steps in this first hardware timing proof.",
        "One event per lane per step; no per-step velocity/gate/chords yet.",
        "No swing, alternate grids, count-in, overdub/replace modes or post-quantise yet.",
        "No sequence persistence yet; power cycle clears the pattern.",
        "MIXER tile is the navigation foundation only in this build.",
        "The hardware drum bank is still the proven 8-one-shot bank, not the desktop 16-pad kit yet.",
        "",
        "IMPORTANT",
        "---------",
        "Do not flash until .fwsc + Beta43 build report + Beta43 preflight have been independently reviewed.",
        "",
    ]
    (BUILD/"Beta43_Build_Report.txt").write_text("\n".join(lines))


def main() -> int:
    ap=argparse.ArgumentParser()
    ap.add_argument("--stock",type=Path,required=True,help="official M-VAVE V15 FM-1.fwsc")
    args=ap.parse_args()
    stock=args.stock.expanduser().resolve(); stock_raw=stock.read_bytes()
    if hashlib.sha256(stock_raw).hexdigest()!=base.STOCK_SHA256:
        raise SystemExit("STOP: --stock is not the frozen official V15 FM-1.fwsc")
    bank=SOURCE_BANK()
    if base.use_docker():
        chk=subprocess.run(["docker","info"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if chk.returncode:
            raise SystemExit("Docker Desktop is not running; it is required for the Linux pi32v2 toolchain on macOS")

    app_image,buildmeta=SEED["build_app"]()
    src=(GEN/"bboy_beta43.c").read_text()
    DXBANK["validate_bank_source"](src)
    drums=DRUM["read_bank"]()
    validate_beta43_final_drum_source(src,drums)
    B42_VALIDATE(src,bank)
    validate_beta43_home_seq(src)

    required_markers=[
        b"PATCH BANK 5",b"SAMPLER ALPHA",b"DRUM BANK 8",b"CHOP MODE 24",
        b"SAMPLER EDIT ALPHA",b"STOCK STYLE STRIP UI",b"DOUBLE 240X24 RGB565",
        b"NONBLOCKING LCD DMA",b"DEFERRED STRIP FLUSH",b"BBOY STARTUP 930",
        b"SAMPLER TRACKS A B C",b"DISTINCT SOURCE PER TRACK",b"ABC DISTINCT SOURCE BANK",
        b"14400 ULAW8 MONO",b"A DRUM SF_BEATC90_07",b"B GTR SF_CHOPGTR90C_03",b"C BASS SF_MRONBASS90C_02",
        b"HOME LAUNCHER 4",b"DESKTOP HOME PARITY",b"SEQUENCER CORE 64",b"FIVE TRACK A B C FM DR",
        b"FIXED 1/16 FIRST PASS",b"LIVE RECORD CORE",b"GLOBAL TRANSPORT",
    ]
    missing=[m.decode("ascii") for m in required_markers if m not in app_image]
    if missing:
        raise SystemExit(f"STOP: Beta 4.3 linked markers missing: {missing}")
    for item in bank:
        if item["encoded"] not in app_image or app_image.count(item["encoded"])!=1:
            raise SystemExit(f"STOP: exact Beta 4.3 source {item['letter']} payload missing/duplicated")
    if b"FM-1_920" in app_image or b"BBOY STARTUP 920" in app_image:
        raise SystemExit("STOP: stale Beta 4.2 identity survived into Beta 4.3")
    if b"usb_update_mode" in app_image:
        raise SystemExit("STOP: mask-ROM usb_update_mode key reappeared")

    elf=BUILD/"bboy_beta43.elf"; symbols=base.tc("common/bin/objdump","-t",elf)
    for sym in (
        "bb_chop_trigger","bb40_preview_mix_one","bb903_render_strip","bb903_ui_service",
        "bb410_track_select","bb410_chop_active_count","bb430_seq_service","bb430_seq_start",
        "bb430_seq_stop","bb430_seq_trigger_sampler","bb430_go_home",
    ):
        if not re.search(r"\b"+re.escape(sym)+r"$",symbols,re.M):
            raise SystemExit(f"STOP: Beta 4.3 required linked anchor missing: {sym}")

    candidate,pkgmeta=base.patch_stock_fwsc(stock_raw,app_image,PRODUCT)
    output=BUILD/"FM1_BBoy_Hardware_Beta43.fwsc"; output.write_bytes(candidate)
    preflight=HW/"tools"/"preflight.py"
    result=subprocess.run([sys.executable,str(preflight),str(output)],cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (BUILD/"Beta43_Preflight.txt").write_text(result.stdout); print(result.stdout,end="")
    if result.returncode:
        output.unlink(missing_ok=True); raise SystemExit("STOP: golden preflight rejected the Beta 4.3 candidate")

    write_report(pkgmeta,buildmeta,bank,output,stock)
    print(f"Beta 4.3 source:   {GEN}")
    print(f"Beta 4.3 app:      {BUILD/'bboy_beta43.bin'}")
    print(f"Beta 4.3 package:  {output}")
    print(f"Build report:      {BUILD/'Beta43_Build_Report.txt'}")
    print(f"Preflight:         {BUILD/'Beta43_Preflight.txt'}")
    print("DO NOT FLASH YET. Upload the .fwsc + Beta43 build report + Beta43 preflight report for review.")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
