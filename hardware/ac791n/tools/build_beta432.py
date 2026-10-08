#!/usr/bin/env python3
'''Build FM-1 B-Boy Hardware Beta 4.3.2 — All-Page Live UI + Drum Order.

Beta 4.3.2 builds directly on the hardware-proven Beta 4.2 / FM-1_920
three-source sampler bank and carries forward the first 64-step timing core,
while correcting the hardware UI to the desktop B-Boy Edition control model:

  * HOME is a four-tile launcher; SELECT rotates the highlight and SEL enters;
  * SEQ, not FX, opens/closes the current instrument's sequencer page;
  * EDIT is context-sensitive and returns to the instrument working page;
  * the legacy engineering/performance page is removed from live navigation;
  * DRUM and the DR sequencer lane use the leftmost eight note keys;
  * navigation button edges are captured/cleared before page transitions;
  * all working pages use the live nonblocking strip scheduler while audio runs;
  * sampler waveform analysis is cooperative instead of globally freezing UI;
  * DRUM key order is musical left-to-right: kick, snare, hats, percussion.

The first sequencer pass remains intentionally timing-focused: 4 bars of 1/16,
40..240 BPM, one event per lane per step and live quantised recording. On the
SAMPLER personality the existing top-three A/B/C selectors choose the sampler
sequence lane; SYNTH and DRUM open directly on FM and DR respectively. This
matches the desktop model instead of turning SELECT into a five-lane selector.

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
PRODUCT = "FM-1_932"


def load_beta42_seed():
    if not B42_PATH.is_file():
        raise SystemExit("STOP: hardware/ac791n/tools/build_beta42.py is required")
    src = B42_PATH.read_text()
    for old, new in (
        ("BETA 4.2", "BETA 4.3.2"),
        ("Beta 4.2", "Beta 4.3.2"),
        ("Beta42", "Beta43"),
        ("beta42", "beta43"),
        ("FM-1_920", PRODUCT),
        ("BBOY STARTUP 920", "BBOY STARTUP 932"),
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
        raise SystemExit(f"STOP: Beta 4.3.2 {why} anchor count {n}, expected 1")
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
#define BB430_BTN_SEQ 11u
#define BB430_BTN_PLAY 12u
#define BB430_BTN_REC 13u
#define BB430_BTN_FX 2u
#define BB430_BTN_SEL 3u      /* desktop SEL; upstream panel table calls this matrix position SCL */
#define BB430_BTN_EDIT 6u
#define BB430_BLUE 0x3D1Du
#define BB430_GOLD 0xFD04u
#define BB430_DARK 0x1082u
#define BB430_SEQ_GRID_MASK 0x007Eu
#define BB431_SEQ_HEADER_MASK 0x0001u
#define BB431_SEQ_ROW0_MASK 0x0006u
#define BB431_SEQ_ROW1_MASK 0x0018u
#define BB431_SEQ_ROW2_MASK 0x0030u
#define BB431_SEQ_ROW3_MASK 0x0040u
#define BB430_DRUM_KEY_MASK 0x000000FFu
#define BB432_HOME_TOP_MASK 0x001Eu
#define BB432_HOME_BOTTOM_MASK 0x01E0u

static const char BB430_HOME_MARKER[] __attribute__((used)) = "HOME LAUNCHER 4";
static const char BB430_DESKTOP_MARKER[] __attribute__((used)) = "DESKTOP HOME PARITY";
static const char BB430_SEQ_MARKER[] __attribute__((used)) = "SEQUENCER CORE 64";
static const char BB430_TRACKS_MARKER[] __attribute__((used)) = "FIVE TRACK A B C FM DR";
static const char BB430_GRID_MARKER[] __attribute__((used)) = "FIXED 1/16 FIRST PASS";
static const char BB430_REC_MARKER[] __attribute__((used)) = "LIVE RECORD CORE";
static const char BB430_TRANSPORT_MARKER[] __attribute__((used)) = "GLOBAL TRANSPORT";
static const char BB431_CONTROLS_MARKER[] __attribute__((used)) = "DESKTOP BUTTON MAP SEL3 SEQ11";
static const char BB431_DRUMMAP_MARKER[] __attribute__((used)) = "DRUM LEFT8";
static const char BB431_WORKPAGE_MARKER[] __attribute__((used)) = "SAMPLER WORK PAGE ONLY";
static const char BB431_SEQMODE_MARKER[] __attribute__((used)) = "SEQ FOLLOWS INSTRUMENT";
static const char BB431_FAST_UI_MARKER[] __attribute__((used)) = "SEQ LIVE STRIP FASTLANE";
static const char BB431_COALESCE_MARKER[] __attribute__((used)) = "COALESCED PLAYHEAD ROWS";
static const char BB432_ALLPAGE_UI_MARKER[] __attribute__((used)) = "ALL PAGE LIVE STRIP UI";
static const char BB432_WAVE_UI_MARKER[] __attribute__((used)) = "COOPERATIVE LIVE WAVE CACHE";
static const char BB432_DRUMORDER_MARKER[] __attribute__((used)) = "DRUM ORDER KICK SNARE CHH OHH CONGA CLAP SHAKER RIM";
static const uint8_t BB432_DRUM_KEY_TO_PAD[BB_SAMPLE_PAD_COUNT] __attribute__((used)) = {7u,6u,4u,3u,2u,5u,1u,0u};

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
static uint32_t bb430_drum_prev_notes;
static uint16_t bb430_bpm;
static uint8_t bb430_fm_gate_key;
static uint16_t bb431_seq_dirty_mask;

static __attribute__((noinline,used)) void bb903_render_strip(uint32_t strip, uint32_t buf);

static uint16_t bb431_seq_step_mask(uint32_t step)
{
    switch ((step >> 4) & 3u) {
        case 0u: return BB431_SEQ_ROW0_MASK;
        case 1u: return BB431_SEQ_ROW1_MASK;
        case 2u: return BB431_SEQ_ROW2_MASK;
        default: return BB431_SEQ_ROW3_MASK;
    }
}

static void bb431_seq_mark(uint16_t mask)
{
    if (bb430_page!=BB430_PAGE_SEQ) return;
    bb431_seq_dirty_mask=(uint16_t)(bb431_seq_dirty_mask|mask);
    bb40_cursor_dirty=1u;
}

static void bb431_seq_mark_steps(uint32_t old_step,uint32_t new_step)
{
    bb431_seq_mark((uint16_t)(bb431_seq_step_mask(old_step)|bb431_seq_step_mask(new_step)));
}

static void bb430_mark_page(void)
{
    bb40_cursor_dirty=0u;
    bb40_ui_dirty=1u;
    bb40_wave_cache_valid=0u;
    bb903_not_before=fm1_ticks()+2u*1000u*FM1_TICKS_PER_US;
}

static void bb432_home_mark_selection(uint32_t old_sel,uint32_t new_sel)
{
    uint16_t mask=0u;
    mask|=(old_sel<2u)?BB432_HOME_TOP_MASK:BB432_HOME_BOTTOM_MASK;
    mask|=(new_sel<2u)?BB432_HOME_TOP_MASK:BB432_HOME_BOTTOM_MASK;
    bb903_mark(mask);
    bb903_not_before=fm1_ticks()+2u*1000u*FM1_TICKS_PER_US;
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
    bb430_drum_prev_notes=0u;
    bb430_bpm=90u;
    bb430_fm_gate_key=0xFFu;
    bb431_seq_dirty_mask=0u;
    bb430_seq_clear_all();
    bb40_edit_mode=0u;
    bb_chop_mode=0u;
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
    if (bb430_page==BB430_PAGE_SEQ) bb431_seq_mark((uint16_t)(BB431_SEQ_HEADER_MASK|bb431_seq_step_mask(0u)));
    else if (bb430_page==BB430_PAGE_HOME) { bb903_mark(BB431_SEQ_HEADER_MASK); bb903_not_before=fm1_ticks()+2u*1000u*FM1_TICKS_PER_US; }
}

static __attribute__((noinline,used)) void bb430_seq_stop(void)
{
    uint32_t old=(uint32_t)bb430_seq_step;
    bb430_seq_running=0u; bb430_seq_step=0u; bb430_seq_noteoff_fm();
    if (bb430_page==BB430_PAGE_SEQ) bb431_seq_mark((uint16_t)(BB431_SEQ_HEADER_MASK|bb431_seq_step_mask(old)|bb431_seq_step_mask(0u)));
    else if (bb430_page==BB430_PAGE_HOME) { bb903_mark(BB431_SEQ_HEADER_MASK); bb903_not_before=fm1_ticks()+2u*1000u*FM1_TICKS_PER_US; }
}

static void bb430_seq_toggle(void)
{
    if (bb430_seq_running) bb430_seq_stop(); else bb430_seq_start();
}

static __attribute__((noinline,used)) void bb430_seq_service(uint32_t now)
{
    uint32_t guard=0u,period,old_step=(uint32_t)bb430_seq_step;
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
        bb431_seq_mark_steps(old_step,(uint32_t)bb430_seq_step);
    }
}

static void bb430_record_event(uint32_t event)
{
    if (!bb430_seq_record || !bb430_seq_running) return;
    if (bb430_seq_track>=BB430_SEQ_TRACKS || event>=0xFFu) return;
    bb430_seq_event[bb430_seq_track][bb430_seq_step]=(uint8_t)event;
    bb431_seq_mark(bb431_seq_step_mask((uint32_t)bb430_seq_step));
}

static __attribute__((noinline,used)) void bb431_seq_clear_current(void)
{
    if (bb430_seq_track<BB430_SEQ_TRACKS) {
        bb430_seq_event[bb430_seq_track][bb430_seq_step]=BB430_EVENT_EMPTY;
        bb431_seq_mark(bb431_seq_step_mask((uint32_t)bb430_seq_step));
    }
}

static void bb430_seq_keys(uint32_t notes)
{
    uint32_t pressed=notes&~bb430_seq_prev_notes,k;
    if (bb430_seq_return_page==BB430_PAGE_SAMPLER) {
        bb410_track_keys(notes);
        bb430_seq_track=bb410_active_track;
        for (k=0u;k<BB_CHOP_COUNT;k++) if (pressed&(1u<<k)) {
            bb430_seq_trigger_sampler((uint32_t)bb430_seq_track,k);
            bb430_record_event(k); break;
        }
        bb_sample_from_keys(0u); bb_fm_from_keys(0u);
    } else if (bb430_seq_track==BB430_TRACK_FM) {
        bb_sample_from_keys(0u);
        bb_fm_from_keys(notes);
        for (k=0u;k<27u;k++) if (pressed&(1u<<k)) { bb430_record_event(k); break; }
    } else {
        uint32_t pad;
        bb_sample_from_keys(0u);
        bb_fm_from_keys(0u);
        for (k=0u;k<BB_SAMPLE_PAD_COUNT;k++) {
            if (pressed&(1u<<k)) {
                pad=(uint32_t)BB432_DRUM_KEY_TO_PAD[k];
                bb_sample_trigger(pad); bb430_record_event(pad); break;
            }
        }
    }
    bb430_seq_prev_notes=notes;
}

static __attribute__((noinline,used)) void bb430_drum_keys(uint32_t notes)
{
    uint32_t held=notes&BB430_DRUM_KEY_MASK;
    uint32_t pressed=held&~bb430_drum_prev_notes;
    uint32_t k,pad;
    bb410_track_keys(0u); bb_chop_from_keys(0u); bb_sample_from_keys(0u); bb_fm_from_keys(0u);
    for (k=0u;k<BB_SAMPLE_PAD_COUNT;k++) {
        if (pressed&(1u<<k)) {
            pad=(uint32_t)BB432_DRUM_KEY_TO_PAD[k];
            bb_sample_trigger(pad);
        }
    }
    bb430_drum_prev_notes=held;
}

static void bb430_silence_input_edges(uint32_t notes)
{
    bb430_seq_prev_notes=notes;
    bb430_drum_prev_notes=notes&BB430_DRUM_KEY_MASK;
    bb410_track_prev_notes=notes&BB410_TRACK_KEY_MASK;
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
        bb430_page=BB430_PAGE_SAMPLER; bb_chop_mode=0u; bb40_edit_mode=1u; bb40_edit_stage=bb410_track_state[bb410_active_track].edit_stage;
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
    if (bb430_page==BB430_PAGE_HOME || bb430_page==BB430_PAGE_MIXER) return;
    if (bb430_page==BB430_PAGE_SEQ) {
        bb430_page=bb430_seq_return_page;
        if (bb430_page==BB430_PAGE_SAMPLER) { bb_chop_mode=0u; bb40_edit_mode=1u; }
    } else {
        bb430_seq_return_page=bb430_page;
        if (bb430_page==BB430_PAGE_SYNTH) bb430_seq_track=BB430_TRACK_FM;
        else if (bb430_page==BB430_PAGE_DRUM) bb430_seq_track=BB430_TRACK_DR;
        else bb430_seq_track=bb410_active_track;
        bb430_leave_sampler_performance();
        bb430_page=BB430_PAGE_SEQ;
    }
    bb430_silence_input_edges(notes);
    bb430_mark_page();
}

static __attribute__((noinline,used)) void bb431_edit_current(uint32_t notes)
{
    if (bb430_page==BB430_PAGE_SEQ) {
        bb430_page=bb430_seq_return_page;
        if (bb430_page==BB430_PAGE_SAMPLER) { bb_chop_mode=0u; bb40_edit_mode=1u; }
        bb430_silence_input_edges(notes); bb430_mark_page(); return;
    }
    if (bb430_page==BB430_PAGE_SAMPLER) {
        bb_chop_mode=0u; bb40_edit_mode=1u; bb40_manual_armed=0u;
        bb430_silence_input_edges(notes); bb430_mark_page();
    }
}

static void bb430_home_controls(void)
{
    int32_t d=fm1_in.enc_steps[BB40_ENC_SELECT]; uint32_t e,old=(uint32_t)bb430_home_sel;
    for (e=0u;e<FM1_NENC;e++) fm1_in.enc_steps[e]=0;
    while (d>0) { bb430_home_sel=(uint8_t)((bb430_home_sel+1u)%BB430_HOME_ITEMS); d--; }
    while (d<0) { bb430_home_sel=(uint8_t)((bb430_home_sel+BB430_HOME_ITEMS-1u)%BB430_HOME_ITEMS); d++; }
    if (old!=(uint32_t)bb430_home_sel) bb432_home_mark_selection(old,(uint32_t)bb430_home_sel);
}

static void bb430_seq_controls(uint32_t notes)
{
    int32_t bpm=fm1_in.enc_steps[BB40_ENC_K3]; uint32_t e;
    (void)notes;
    for (e=0u;e<FM1_NENC;e++) fm1_in.enc_steps[e]=0;
    if (bpm) {
        int32_t v=(int32_t)bb430_bpm+bpm;
        if (v<40) v=40;
        if (v>240) v=240;
        bb430_bpm=(uint16_t)v; bb431_seq_mark(BB431_SEQ_HEADER_MASK);
    }
}

static void bb430_route_keys(uint32_t notes)
{
    if (bb430_page==BB430_PAGE_HOME || bb430_page==BB430_PAGE_MIXER) {
        bb430_seq_prev_notes=notes; bb430_drum_prev_notes=notes&BB430_DRUM_KEY_MASK;
        bb_chop_prev_notes=notes&BB_CHOP_KEY_MASK; bb40_edit_prev_notes=notes&BB_CHOP_KEY_MASK;
        bb_sample_from_keys(0u); bb_fm_from_keys(0u); return;
    }
    if (bb430_page==BB430_PAGE_SEQ) { bb430_seq_keys(notes); return; }
    if (bb430_page==BB430_PAGE_SYNTH) {
        bb410_track_keys(0u); bb_chop_from_keys(0u); bb_sample_from_keys(0u); bb_fm_from_keys(notes); return;
    }
    if (bb430_page==BB430_PAGE_DRUM) { bb430_drum_keys(notes); return; }

    /* SAMPLER working page: the old engineering/performance page is retired. */
    bb_chop_mode=0u; bb40_edit_mode=1u;
    bb410_track_keys(notes); bb_sample_from_keys(0u); bb_fm_from_keys(0u);
    if (bb40_edit_stage==BB40_STAGE_TRIM) { bb_chop_from_keys(0u); bb40_trim_keys(notes&BB_CHOP_KEY_MASK); }
    else bb40_chop_keys(notes&BB_CHOP_KEY_MASK);
}

static void bb430_handle_buttons(uint32_t notes)
{
    uint32_t p=fm1_in.pressed;
    const uint32_t owned=(1u<<BB430_BTN_HOME)|(1u<<BB430_BTN_SEL)|(1u<<BB430_BTN_SEQ)|
                         (1u<<BB430_BTN_FX)|(1u<<BB430_BTN_EDIT)|(1u<<BB430_BTN_PLAY)|(1u<<BB430_BTN_REC);
    /* Capture and consume all page/navigation edges before changing page. This
       prevents an unhandled FX/SEQ/EDIT press leaking into a later HOME frame. */
    fm1_in.pressed&=~owned;

    if (p&(1u<<BB430_BTN_HOME)) { bb430_go_home(notes); return; }
    if (p&(1u<<BB430_BTN_PLAY)) bb430_seq_toggle();

    if (bb430_page==BB430_PAGE_HOME) {
        if (p&(1u<<BB430_BTN_SEL)) bb430_enter_home_selection(notes);
        return;
    }

    if (p&(1u<<BB430_BTN_SEQ)) {
        bb430_open_seq(notes);
        return;
    }

    if (p&(1u<<BB430_BTN_EDIT)) {
        bb431_edit_current(notes);
        return;
    }

    if (bb430_page==BB430_PAGE_SEQ) {
        if (p&(1u<<BB430_BTN_SEL)) { bb431_seq_clear_current(); return; }
        if (p&(1u<<BB430_BTN_REC)) { bb430_seq_record^=1u; bb431_seq_mark(BB431_SEQ_HEADER_MASK); }
        return;
    }

    if (bb430_page!=BB430_PAGE_SAMPLER) return;
    if (p&(1u<<BB430_BTN_REC)) bb40_manual_toggle();
    if (fm1_in.pressed&(1u<<BB40_BTN_OCT_DOWN)) {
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
    bb903_text(px,sy,8,214,"SELECT CHOOSE  SEL ENTER",BB_GREEN,1); bb903_text(px,sy,8,228,"SEQ PAGE   PLAY TRANSPORT",BB_DIM,1);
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
    bb903_text(px,sy,8,50,"LEFT 8 KEYS = ONE-SHOTS",BB_WHITE,1);
    bb903_text(px,sy,8,76,"KICK SNARE CHH OHH",BB_GREEN,1); bb903_text(px,sy,8,94,"CONGA CLAP SHAKE RIM",BB_GREEN,1);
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
    bb903_text(px,sy,8,186,"SEL CLEAR      K3 BPM",BB_WHITE,1); bb903_text(px,sy,8,202,"PLAY RUN   REC ARM",BB_GREEN,1);
    bb903_text(px,sy,8,218,"SEQ BACK   HOME MENU",BB_DIM,1);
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
    fm1_led_key(BB430_BTN_SEL,bb430_page==BB430_PAGE_HOME);
    fm1_led_key(BB430_BTN_SEQ,bb430_page==BB430_PAGE_SEQ);
    fm1_led_key(BB430_BTN_FX,0); /* FX is reserved for the desktop quick-FX layer. */
    fm1_led_key(BB430_BTN_PLAY,bb430_seq_running!=0u);
    fm1_led_key(BB430_BTN_REC,bb430_page==BB430_PAGE_SEQ && bb430_seq_record!=0u);
    fm1_led_key(BB430_BTN_EDIT,bb430_page==BB430_PAGE_SAMPLER || bb430_page==BB430_PAGE_SYNTH || bb430_page==BB430_PAGE_DRUM);
    if (bb430_page==BB430_PAGE_SEQ) {
        for (k=24u;k<27u;k++) fm1_led_key(14u+k,bb430_seq_track<3u && k==24u+bb430_seq_track);
        if (bb430_seq_track==BB430_TRACK_DR)
            for (k=0u;k<BB_SAMPLE_PAD_COUNT;k++) fm1_led_key(14u+k,1);
    } else if (bb430_page==BB430_PAGE_DRUM) {
        fm1_led_key(BB40_BTN_OCT_DOWN,0); for (k=24u;k<27u;k++) fm1_led_key(14u+k,0);
        for (k=0u;k<BB_SAMPLE_PAD_COUNT;k++) fm1_led_key(14u+k,1);
    } else if (bb430_page==BB430_PAGE_HOME || bb430_page==BB430_PAGE_SYNTH || bb430_page==BB430_PAGE_MIXER) {
        fm1_led_key(BB40_BTN_OCT_DOWN,0); for (k=24u;k<27u;k++) fm1_led_key(14u+k,0);
    }
}
'''


def patch_generated_source(main: str) -> str:
    # Identity: transformed seed promotes FM-1_920 -> FM-1_932.  Add
    # an explicit architecture source block before the strip renderer.
    anchor = "static __attribute__((noinline,used)) void bb903_render_strip(uint32_t strip, uint32_t buf)"
    if main.count(anchor) != 1:
        raise SystemExit("STOP: Beta 4.3.2 strip-render insertion anchor missing")
    main = main.replace(anchor, home_seq_source() + "\n" + anchor, 1)

    old_render = "    if (bb40_edit_mode) bb903_render_edit(px,sy); else bb903_render_performance(px,sy);"
    new_render = '''    if (bb430_page==BB430_PAGE_HOME) bb430_render_home(px,sy);
    else if (bb430_page==BB430_PAGE_SEQ) bb430_render_seq(px,sy);
    else if (bb430_page==BB430_PAGE_SYNTH) bb430_render_synth(px,sy);
    else if (bb430_page==BB430_PAGE_DRUM) bb430_render_drum(px,sy);
    else if (bb430_page==BB430_PAGE_MIXER) bb430_render_mixer(px,sy);
    else bb903_render_edit(px,sy);'''
    main = replace_once(main, old_render, new_render, "page-aware strip renderer")

    # Beta 4.3.2: replace the complete live strip service structurally.
    # The original 903 rule froze display work while notes/audio were active.
    # 4.3.2 keeps one-strip DMA, but lets every page update during audio.
    service_sig = "static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)"
    if main.count(service_sig) != 1:
        raise SystemExit(f"STOP: Beta 4.3.2 strip service anchor count {main.count(service_sig)}, expected 1")
    service_start = main.index(service_sig)
    service_end = main.index("static void bb903_ui_init", service_start)
    inherited_service = main[service_start:service_end]
    for need in ("bb40_ui_dirty", "bb40_cursor_dirty", "bb903_prepared", "bb903_lcd_ready",
                 "bb903_wave_cache_step", "bb903_first_dirty", "lcd_blit"):
        if need not in inherited_service:
            raise SystemExit(f"STOP: Beta 4.3.2 inherited strip-service behaviour missing: {need}")

    new_service = r'''static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)
{
    uint32_t now=fm1_ticks(),strip,bit,buf;
    uint16_t wave_hold=0u;
    (void)notes;

    if (bb40_ui_dirty) { bb40_ui_dirty=0u; bb40_cursor_dirty=0u; bb903_mark_full(); }
    if (bb40_cursor_dirty) {
        bb40_cursor_dirty=0u;
        if (bb430_page==BB430_PAGE_SEQ) { bb903_mark(bb431_seq_dirty_mask); bb431_seq_dirty_mask=0u; }
        else if (bb430_page==BB430_PAGE_SAMPLER && bb40_edit_mode && bb40_edit_stage==BB40_STAGE_CHOP) {
            bb40_wave_cache_valid=0u; bb903_mark_wave_status();
        } else bb903_mark(BB903_STATUS_MASK);
    }

    if (!bb903_due(now)) return;

    if (bb903_prepared) {
        bit=1u<<bb903_prepared_strip;
        if (bb903_dirty_mask&bit) {
            bb903_prepared=0u;
        } else {
            if (!bb903_lcd_ready()) return;
            lcd_blit(0u,bb903_prepared_strip*BB903_STRIP_H,240u,BB903_STRIP_H,bb903_strip[bb903_prepared_buf]);
            bb903_dma_buf=bb903_prepared_buf; bb903_prepared=0u; bb_audio_service(); return;
        }
    }

    if (!bb903_dirty_mask) return;

    if (bb430_page==BB430_PAGE_SAMPLER && bb40_edit_mode && (bb903_dirty_mask&BB903_WAVE_MASK)) {
        if (!bb903_wave_cache_step()) {
            wave_hold=(uint16_t)(bb903_dirty_mask&BB903_WAVE_MASK);
            bb903_dirty_mask=(uint16_t)(bb903_dirty_mask&~BB903_WAVE_MASK);
        }
    }

    if (!bb903_dirty_mask) {
        bb903_dirty_mask=(uint16_t)(bb903_dirty_mask|wave_hold);
        return;
    }

    strip=bb903_first_dirty();
    if (strip>=BB903_STRIPS) {
        bb903_dirty_mask=(uint16_t)(bb903_dirty_mask|wave_hold);
        return;
    }
    bit=1u<<strip;
    if (lcd_busy) buf=(uint32_t)(bb903_dma_buf^1u);
    else { buf=(uint32_t)(bb903_next_buf&1u); bb903_next_buf^=1u; }
    bb903_dirty_mask=(uint16_t)(bb903_dirty_mask&~bit);
    bb903_render_strip(strip,buf);
    bb903_prepared_strip=(uint8_t)strip; bb903_prepared_buf=(uint8_t)buf; bb903_prepared=1u;
    bb903_dirty_mask=(uint16_t)(bb903_dirty_mask|wave_hold);
}

'''
    main = main[:service_start] + new_service + main[service_end:]

    # Make waveform-cache work audio-cooperative. During active sound analyse
    # two columns per visit and service audio after every column; idle remains 8.
    old_wave_chunk = "span=b-a; limit=bb903_wave_col+BB903_WAVE_CHUNK; if (limit>BB40_VIEW_W) limit=BB40_VIEW_W;"
    new_wave_chunk = "span=b-a; limit=bb903_wave_col+(bb40_audio_idle()?BB903_WAVE_CHUNK:2u); if (limit>BB40_VIEW_W) limit=BB40_VIEW_W;"
    main = replace_once(main, old_wave_chunk, new_wave_chunk, "adaptive waveform chunk")
    old_peak = "        bb40_wave_peak[x]=(uint16_t)peak;\n"
    new_peak = "        bb40_wave_peak[x]=(uint16_t)peak;\n        bb_audio_service();\n"
    main = replace_once(main, old_peak, new_peak, "per-column audio service")

    # Dirty bits now coalesce repeated input themselves: reduce legacy 80/120 ms
    # redraw holds to 2 ms so controls remain legible while audio is running.
    main, n_defer = re.subn(
        r"bb903_not_before\s*=\s*fm1_ticks\(\)\s*\+\s*(?:120u|80u)\s*\*\s*1000u\s*\*\s*FM1_TICKS_PER_US\s*;",
        "bb903_not_before = fm1_ticks() + 2u * 1000u * FM1_TICKS_PER_US;",
        main,
    )
    if n_defer < 3:
        raise SystemExit(f"STOP: Beta 4.3.2 expected >=3 inherited UI defers; found {n_defer}")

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
            if (bb430_page==BB430_PAGE_SYNTH && preset_steps) {
                bb_patch_select_steps(preset_steps);
                bb903_mark(0x0004u);
                bb903_not_before=fm1_ticks()+2u*1000u*FM1_TICKS_PER_US;
            }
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
                        "Beta 4.3.2 initialization")

    # Boot directly into the launcher after the existing B-Boy splash. This
    # happens before audio DMA starts, so a synchronous 10-strip draw is safe.
    show = re.search(r"static void show_normal\(void\)\n\{.*?\n\}", main, re.S)
    if not show:
        raise SystemExit("STOP: Beta 4.3.2 inherited show_normal function missing")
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
        '"GLOBAL TRANSPORT"', '"DESKTOP BUTTON MAP SEL3 SEQ11"', '"DRUM LEFT8"', '"SAMPLER WORK PAGE ONLY"', '"SEQ FOLLOWS INSTRUMENT"', '"SEQ LIVE STRIP FASTLANE"', '"COALESCED PLAYHEAD ROWS"',
        '"ALL PAGE LIVE STRIP UI"', '"COOPERATIVE LIVE WAVE CACHE"', '"DRUM ORDER KICK SNARE CHH OHH CONGA CLAP SHAKER RIM"',
        'BB432_DRUM_KEY_TO_PAD[BB_SAMPLE_PAD_COUNT]', '#define BB430_SEQ_STEPS 64u', 'bb430_seq_event[BB430_SEQ_TRACKS][BB430_SEQ_STEPS]',
        'bb430_render_home', 'bb430_render_seq', 'bb430_seq_service', 'bb430_seq_trigger_sampler', 'bb431_edit_current', 'bb431_seq_clear_current', 'bb430_drum_keys',
        'bb430_route_keys(notes);', 'bb430_handle_buttons', 'bb430_home_controls', 'bb430_seq_controls',
        'bb430_show_static_page();', 'bb430_set_leds();', 'BB430_SEQ_GRID_MASK', 'bb430_page==BB430_PAGE_HOME',
        'bb430_page==BB430_PAGE_SEQ', 'bb430_page==BB430_PAGE_SYNTH', 'bb430_page==BB430_PAGE_DRUM',
        'bb430_page==BB430_PAGE_MIXER', '#define BB430_BTN_SEL 3u', '#define BB430_BTN_SEQ 11u', '"BBOY STARTUP 932"', 'FM-1_932',
    ]
    missing=[x for x in required if x not in src]
    if missing:
        raise SystemExit(f"STOP: Beta 4.3.2 HOME/SEQ source gates missing: {missing}")

    a=src.index("static void normal_loop(void)")
    b=src.index("\nvoid fm1_cstart(void)",a)
    normal=src[a:b]
    for bad in ("lcd_fill(","lcd_sync(","draw_text(","show_normal(","show_live("):
        if bad in normal:
            raise SystemExit(f"STOP: Beta 4.3.2 normal_loop contains direct LCD work: {bad}")
    for need in ("bb430_seq_service(now);","bb430_route_keys(notes);","bb430_set_leds();","bb903_ui_service(notes);"):
        if need not in normal:
            raise SystemExit(f"STOP: Beta 4.3.2 normal-loop service missing: {need}")

    if "bb903_render_performance(px,sy)" in src:
        raise SystemExit("STOP: Beta 4.3.2 legacy sampler performance/test page is still live")
    if "if (bb430_page==BB430_PAGE_DRUM) { bb430_drum_keys(notes); return; }" not in src:
        raise SystemExit("STOP: Beta 4.3.2 DRUM page is not routed to the left-eight mapper")
    if "pad=(uint32_t)BB432_DRUM_KEY_TO_PAD[k];" not in src or "bb_sample_trigger(pad); bb430_record_event(pad);" not in src:
        raise SystemExit("STOP: Beta 4.3.2 DR sequencer lane is not musical-order mapped")
    if "fm1_in.pressed&=~owned;" not in src:
        raise SystemExit("STOP: Beta 4.3.2 navigation edges are not atomically consumed")
    if "if (p&(1u<<BB430_BTN_SEL)) bb430_enter_home_selection(notes);" not in src:
        raise SystemExit("STOP: Beta 4.3.2 HOME SEL-enter path missing")
    if "if (p&(1u<<BB430_BTN_SEQ))" not in src:
        raise SystemExit("STOP: Beta 4.3.2 dedicated SEQ-button route missing")
    if "bb430_seq_return_page==BB430_PAGE_SAMPLER" not in src or "bb430_seq_track=bb410_active_track;" not in src:
        raise SystemExit("STOP: Beta 4.3.2 sampler SEQ does not follow A/B/C instrument selection")
    if "bb431_seq_clear_current();" not in src:
        raise SystemExit("STOP: Beta 4.3.2 SEQ SEL-clear behavior missing")
    if "bb430_select_seq_track(" in src:
        raise SystemExit("STOP: Beta 4.3.2 obsolete five-lane SELECT helper survived")
    if "bb430_sampler_edit_toggle(" in src:
        raise SystemExit("STOP: Beta 4.3.2 obsolete sampler test-page toggle survived")
    if "bb430_page==BB430_PAGE_SAMPLER && bb40_edit_mode" not in src:
        raise SystemExit("STOP: Beta 4.3.2 waveform cache is not sampler-page gated")
    if "bb430_seq_dispatch((uint32_t)bb430_seq_step);" not in src:
        raise SystemExit("STOP: Beta 4.3.2 sequence deadline does not dispatch events")
    for need in (
        "bb431_seq_mark_steps(old_step,(uint32_t)bb430_seq_step);",
        "if (bb430_page!=BB430_PAGE_SEQ) return;",
        "bb903_mark(bb431_seq_dirty_mask); bb431_seq_dirty_mask=0u;",
        "wave_hold=(uint16_t)(bb903_dirty_mask&BB903_WAVE_MASK);",
        "bb903_dirty_mask=(uint16_t)(bb903_dirty_mask&~BB903_WAVE_MASK);",
        "bb40_audio_idle()?BB903_WAVE_CHUNK:2u",
        "BB431_SEQ_ROW0_MASK", "BB431_SEQ_ROW1_MASK", "BB431_SEQ_ROW2_MASK", "BB431_SEQ_ROW3_MASK",
    ):
        if need not in src:
            raise SystemExit(f"STOP: Beta 4.3.2 all-page live UI gate missing: {need}")
    for stale in (
        "if (notes || !bb40_audio_idle() || !bb903_due(now)) return;",
        "if (notes || !bb903_due(now)) return;",
        "if (bb430_page==BB430_PAGE_SAMPLER && !bb40_audio_idle()) return;",
        "120u * 1000u * FM1_TICKS_PER_US",
        "80u * 1000u * FM1_TICKS_PER_US",
    ):
        if stale in src:
            raise SystemExit(f"STOP: Beta 4.3.2 obsolete UI defer/gate survived: {stale}")
    if "bb430_seq_event[bb430_seq_track][bb430_seq_step]" not in src:
        raise SystemExit("STOP: Beta 4.3.2 live record does not write current quantised step")
    if "bb_fm_note_off_key" not in src or "bb_sample_trigger" not in src:
        raise SystemExit("STOP: Beta 4.3.2 FM/drum destinations missing")
    dm=re.search(r"BB432_DRUM_KEY_TO_PAD\[BB_SAMPLE_PAD_COUNT\].*?=\s*\{([^}]*)\};",src,re.S)
    if not dm or [int(x) for x in re.findall(r"\d+",dm.group(1))] != [7,6,4,3,2,5,1,0]:
        raise SystemExit("STOP: Beta 4.3.2 drum key order is not KICK/SNARE/CHH/OHH/CONGA/CLAP/SHAKER/RIM")


def _bb430_const_array_block(src: str, symbol: str) -> str:
    """Return one complete static const array definition for retention comparison."""
    pat = (
        r"static const [^\n;=]*\b" + re.escape(symbol) +
        r"\s*\[[^\]]*\]\s*=\s*\{.*?\n\};"
    )
    m = re.search(pat, src, re.S)
    if not m:
        raise SystemExit(f"STOP: Beta 4.3.2 retained payload symbol missing: {symbol}")
    return m.group(0)


def validate_beta43_retained_payloads(before: str, after: str, drums: list[dict]) -> None:
    # 4.3.2 is a routing/UI/sequencer change, not a sample/voice-bank rewrite.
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
        raise SystemExit(f"STOP: Beta 4.3.2 changed inherited audio payload array(s): {changed}")

    # The old Beta 3.8 validator required the literal
    #     bb_fm_from_keys(notes & ~BB_SAMPLE_KEY_MASK);
    # in the monolithic normal-loop router. 4.3.2 intentionally replaces that
    # router with bb430_route_keys(). Prove the equivalent/new destinations
    # structurally instead of preserving obsolete syntax.
    route = re.search(
        r"static void bb430_route_keys\(uint32_t notes\)\n\{(.*?)\n\}",
        after, re.S,
    )
    if not route:
        raise SystemExit("STOP: Beta 4.3.2 page-aware key router missing")
    body = route.group(1)

    route_required = [
        "bb430_page==BB430_PAGE_SYNTH",
        "bb_fm_from_keys(notes);",
        "bb430_page==BB430_PAGE_DRUM",
        "bb430_drum_keys(notes);",
        "bb40_edit_mode=1u;",
        "bb40_chop_keys(notes&BB_CHOP_KEY_MASK);",
    ]
    missing = [x for x in route_required if x not in body]
    if missing:
        raise SystemExit(f"STOP: Beta 4.3.2 page-aware FM/drum route missing: {missing}")

    dispatch = re.search(
        r"static void bb430_seq_dispatch\(uint32_t step\)\n\{(.*?)\n\}",
        after, re.S,
    )
    if not dispatch:
        raise SystemExit("STOP: Beta 4.3.2 sequencer dispatch function missing")
    db = dispatch.group(1)
    dispatch_required = [
        "BB430_TRACK_FM", "bb_fm_note_on",
        "BB430_TRACK_DR", "bb_sample_trigger",
        "bb430_seq_trigger_sampler",
    ]
    missing = [x for x in dispatch_required if x not in db]
    if missing:
        raise SystemExit(f"STOP: Beta 4.3.2 sequencer destination route missing: {missing}")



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
        raise SystemExit(f"STOP: Beta 4.3.2 retained drum-engine gates missing: {missing}")

    # Compare every generated PCM16 drum payload against the frozen source bank.
    for item in drums:
        sym = DRUM["c_symbol"](item["label"])
        m = re.search(
            rf"static const int16_t {re.escape(sym)}\[\d+\] = \{{(.*?)\n\}};",
            src, re.S,
        )
        if not m:
            raise SystemExit(f"STOP: Beta 4.3.2 retained drum array missing: {sym}")
        vals = [int(x) for x in re.findall(r"-?\d+", m.group(1))]
        if vals != item["samples"]:
            raise SystemExit(f"STOP: Beta 4.3.2 retained drum PCM changed: {sym}")

    # Prove the new page-aware router explicitly reaches both FM and drum paths.
    route = re.search(
        r"static void bb430_route_keys\(uint32_t notes\)\n\{(.*?)\n\}",
        src, re.S,
    )
    if not route:
        raise SystemExit("STOP: Beta 4.3.2 final page-aware key router missing")
    body = route.group(1)
    route_required = [
        "bb430_page==BB430_PAGE_SYNTH",
        "bb_fm_from_keys(notes);",
        "bb430_page==BB430_PAGE_DRUM",
        "bb430_drum_keys(notes);",
        "bb40_edit_mode=1u;",
        "bb40_chop_keys(notes&BB_CHOP_KEY_MASK);",
    ]
    missing = [x for x in route_required if x not in body]
    if missing:
        raise SystemExit(f"STOP: Beta 4.3.2 final FM/drum route missing: {missing}")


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
        "FM-1 B-BOY HARDWARE BETA 4.3.2 - ALL-PAGE LIVE UI + DRUM ORDER - BUILD REPORT",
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
        "SEL        = enter highlighted HOME tile; on SEQ clears current lane/step",
        "SEQ        = open sequencer for current SAMPLER/SYNTH/DRUM; press again to return",
        "EDIT       = context return to current instrument working page",
        "FX         = reserved for the desktop quick-FX layer; no navigation duty",
        "PLAY       = global sequencer transport from any page",
        "REC in SEQ = arm/disarm live quantised recording",
        "",
        "HOME tiles mirror the desktop model concept:",
        "  SAMPLER  -> existing hardware-proven A/B/C sampler working/edit page",
        "  SYNTH    -> dedicated 27-key FM performance page + PRESETS A-E",
        "  DRUM     -> LEFT 8 keys: KICK / SNARE / CHH / OHH / CONGA / CLAP / SHAKER / RIM",
        "  MIXER    -> navigation/visual foundation; functional mixer controls remain later",
        "",
        "SEQUENCER CORE",
        "--------------",
        "Tracks: A / B / C / FM / DR",
        "Length: fixed 64 steps = four bars of 1/16 notes",
        "BPM: 40..240, K3 on SEQ page (default 90)",
        "SEQ follows current instrument: SAMPLER=A/B/C, SYNTH=FM, DRUM=DR",
        "Sampler SEQ: existing top-three A/B/C selectors choose the sampler lane",
        "SELECT dial is not repurposed as a five-lane selector",
        "Sampler lanes: keys 01..24 record/play chop number",
        "FM lane: all 27 keys record/play monophonic FM note; one-step gate",
        "DR lane: leftmost 8 keys map KICK / SNARE / CHH / OHH / CONGA / CLAP / SHAKER / RIM",
        "One event per lane per step in this first timing-core build",
        "All five lanes dispatch together during playback",
        "Sequence keeps running when HOME/instrument page changes",
        "",
        "BETA 4.3.2 TARGET GATES",
        "---------------------",
        "PASS - complete hardware-proven FM-1_920 three-source bank retained",
        "PASS - desktop-inspired four-tile HOME launcher retained",
        "PASS - HOME SELECT dial + SEL button entry matches desktop control map",
        "PASS - dedicated SEQ button owns sequencer enter/return; FX no longer navigates",
        "PASS - sequencer follows current desktop instrument personality instead of SELECT cycling A/B/C/FM/DR",
        "PASS - short SEL on SEQ clears the current lane/current step",
        "PASS - HOME/SEL/SEQ/FX/EDIT/PLAY/REC edges are consumed before page changes",
        "PASS - legacy sampler engineering/performance page removed from live navigation",
        "PASS - DRUM page and DR sequencer lane use the leftmost eight keys in musical order",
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
        "PASS - HOME/SAMPLER/SYNTH/DRUM/MIXER/SEQ all use live nonblocking strip flushing during audio",
        "PASS - sequencer dirty work coalesces to old/new playhead rows rather than six grid strips every step",
        "PASS - sampler waveform cache uses 2-column cooperative chunks while audio is active",
        "PASS - waveform strips may defer independently while header/status/control strips remain live",
        "PASS - inherited 80/120 ms UI defers reduced to 2 ms dirty-bit coalescing",
        "PASS - HOME highlight redraw is restricted to affected tile rows",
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
        "BETA 4.3.2 HARDWARE TEST",
        "----------------------",
        "1. Boot: after B-Boy splash the four-tile HOME launcher must appear.",
        "2. Rotate SELECT: highlight SAMPLER/SYNTH/DRUM/MIXER smoothly; SEL enters.",
        "3. SAMPLER: confirm all FM-1_920 A/B/C edit/chop/source behaviour remains intact.",
        "4. SYNTH: all 27 keys play FM; PRESETS still selects A-E; HOME returns launcher.",
        "5. DRUM: LEFT 8 keys play KICK, SNARE, CHH, OHH, CONGA, CLAP, SHAKER, RIM in that order.",
        "6. Enter SAMPLER/SYNTH/DRUM, press SEQ: page shows 64 cells and 90 BPM; SEQ again returns.",
        "7. From SAMPLER SEQ, use the existing top-three A/B/C selectors; REC + PLAY and record chops on each lane.",
        "8. Confirm A/B/C events coexist and all three sampler lanes play together.",
        "9. HOME->SYNTH->SEQ records FM; HOME->DRUM->SEQ records LEFT-8 drum hits without stealing sampler tracks.",
        "10. While sequence plays, move through HOME/SAMPLER/SYNTH/DRUM/MIXER and confirm every page redraws promptly.",
        "11. On SAMPLER, move trim/chop/zoom controls while sequence audio continues; header/status should react immediately and waveform should catch up smoothly.",
        "12. Adjust K3 BPM while running and confirm tempo changes without UI/audio instability.",
        "13. Leave SEQ while playing: transport must continue; PLAY remains global.",
        "14. Stress HOME/SEQ/SEL/EDIT switching while sequence plays; HOME must never transiently open SEQ.",
        "",
        "BETA 4.3.2 LIMITS",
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
        "Do not flash until .fwsc + Beta432 build report + Beta432 preflight have been independently reviewed.",
        "",
    ]
    (BUILD/"Beta432_Build_Report.txt").write_text("\n".join(lines))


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
        b"NONBLOCKING LCD DMA",b"DEFERRED STRIP FLUSH",b"BBOY STARTUP 932",
        b"SAMPLER TRACKS A B C",b"DISTINCT SOURCE PER TRACK",b"ABC DISTINCT SOURCE BANK",
        b"14400 ULAW8 MONO",b"A DRUM SF_BEATC90_07",b"B GTR SF_CHOPGTR90C_03",b"C BASS SF_MRONBASS90C_02",
        b"HOME LAUNCHER 4",b"DESKTOP HOME PARITY",b"SEQUENCER CORE 64",b"FIVE TRACK A B C FM DR",
        b"FIXED 1/16 FIRST PASS",b"LIVE RECORD CORE",b"GLOBAL TRANSPORT",b"DESKTOP BUTTON MAP SEL3 SEQ11",b"DRUM LEFT8",b"SAMPLER WORK PAGE ONLY",b"SEQ FOLLOWS INSTRUMENT",
        b"ALL PAGE LIVE STRIP UI",b"COOPERATIVE LIVE WAVE CACHE",b"DRUM ORDER KICK SNARE CHH OHH CONGA CLAP SHAKER RIM",
    ]
    missing=[m.decode("ascii") for m in required_markers if m not in app_image]
    if missing:
        raise SystemExit(f"STOP: Beta 4.3.2 linked markers missing: {missing}")
    for item in bank:
        if item["encoded"] not in app_image or app_image.count(item["encoded"])!=1:
            raise SystemExit(f"STOP: exact Beta 4.3.2 source {item['letter']} payload missing/duplicated")
    if (b"FM-1_920" in app_image or b"FM-1_930" in app_image or b"FM-1_931" in app_image or
        b"BBOY STARTUP 920" in app_image or b"BBOY STARTUP 930" in app_image or b"BBOY STARTUP 931" in app_image):
        raise SystemExit("STOP: stale pre-4.3.2 identity survived into Beta 4.3.2")
    if b"usb_update_mode" in app_image:
        raise SystemExit("STOP: mask-ROM usb_update_mode key reappeared")

    elf=BUILD/"bboy_beta43.elf"; symbols=base.tc("common/bin/objdump","-t",elf)
    for sym in (
        "bb_chop_trigger","bb40_preview_mix_one","bb903_render_strip","bb903_ui_service",
        "bb410_track_select","bb410_chop_active_count","bb430_seq_service","bb430_seq_start",
        "bb430_seq_stop","bb430_seq_trigger_sampler","bb430_go_home","bb431_edit_current","bb431_seq_clear_current","bb430_drum_keys",
    ):
        if not re.search(r"\b"+re.escape(sym)+r"$",symbols,re.M):
            raise SystemExit(f"STOP: Beta 4.3.2 required linked anchor missing: {sym}")

    candidate,pkgmeta=base.patch_stock_fwsc(stock_raw,app_image,PRODUCT)
    output=BUILD/"FM1_BBoy_Hardware_Beta432.fwsc"; output.write_bytes(candidate)
    preflight=HW/"tools"/"preflight.py"
    result=subprocess.run([sys.executable,str(preflight),str(output)],cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    (BUILD/"Beta432_Preflight.txt").write_text(result.stdout); print(result.stdout,end="")
    if result.returncode:
        output.unlink(missing_ok=True); raise SystemExit("STOP: golden preflight rejected the Beta 4.3.2 candidate")

    write_report(pkgmeta,buildmeta,bank,output,stock)
    print(f"Beta 4.3.2 source: {GEN}")
    print(f"Beta 4.3.2 app:    {BUILD/'bboy_beta43.bin'}")
    print(f"Beta 4.3.2 package:{output}")
    print(f"Build report:      {BUILD/'Beta432_Build_Report.txt'}")
    print(f"Preflight:         {BUILD/'Beta432_Preflight.txt'}")
    print("DO NOT FLASH YET. Upload the .fwsc + Beta432 build report + Beta432 preflight report for review.")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
