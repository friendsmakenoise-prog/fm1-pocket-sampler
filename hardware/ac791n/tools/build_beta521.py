#!/usr/bin/env python3
"""B-Boy hardware Beta 5.2.1: independent drum UI stability fixes.

Build the fully validated Beta 5.1 app first (including byte-locked stock WAVs,
PCM->G.711 data audit, unchanged A/B/C and factory FM voices), then make narrow,
fail-closed source transformations.  Never changes the stock boot/OTA partitions.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import re
import subprocess
import sys
from pathlib import Path
from types import FunctionType

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
B51=HERE/'build_beta51.py'
if not B51.is_file():raise SystemExit('STOP: Beta 5.1 FIX2 source overlay required')
spec=importlib.util.spec_from_file_location('bboy_beta51_proven',B51)
b51=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b51)
base=b51.base
PRODUCT='FM-1_955'
MIN_FREE_APP=8192
FRAG=HERE/'beta521'/'lane_engine.inc'
if len(PRODUCT)!=8 or not FRAG.is_file():raise SystemExit('STOP: Beta 5.2.1 overlay incomplete')


def once(src,old,new,why):
    n=src.count(old)
    if n!=1:raise SystemExit(f'STOP: 5.2 {why}: expected one anchor, found {n}')
    return src.replace(old,new,1)


def change_function(src,signature,old,new,why):
    if src.count(signature)!=1:
        raise SystemExit('STOP: 5.2 missing/nonunique function for '+why)
    start=src.index(signature)
    op=src.index('{',start+len(signature))
    end=base._find_matching_brace(src,op)+1
    func=src[start:end]
    func=once(func,old,new,why)
    return src[:start]+func+src[end:]


def prepend_in_function(src,signature,code,why):
    if src.count(signature)!=1:
        raise SystemExit('STOP: 5.2 missing/nonunique function '+why)
    start=src.index(signature)
    op=src.index('{',start+len(signature))
    return src[:op+1]+'\n'+code+'\n'+src[op+1:]


def patch_source(src):
    if src.count('"BBOY STARTUP 953"')!=1 or src.count('"DRUM ULAW8 953"')!=1:
        raise SystemExit('STOP: expected fully validated 5.1 source identity/encoded drums')
    if '"DRUM INDEPENDENT LANES 954"' in src:
        raise SystemExit('STOP: duplicate drum-lane injection')
    # Promote exactly the four identity-owned diagnostics and linked 8-char marker.
    for old,new in (
        ('"BBOY STARTUP 953"','"BBOY STARTUP 955"'),
        ('"SEQ DESKTOP PARITY 953"','"SEQ DESKTOP PARITY 955"'),
        ('"FM PERFORMANCE CHORD ARP 953"','"FM PERFORMANCE CHORD ARP 955"'),
        ('"FM VOICE PRIORITY CLEAR 953"','"FM VOICE PRIORITY CLEAR 955"'),
    ):src=once(src,old,new,'identity '+old)
    ids=src.count('FM-1_953')
    if ids<1 or 'FM-1_955' in src:raise SystemExit('STOP: malformed source ID before 5.2 promotion')
    src=src.replace('FM-1_953','FM-1_955')
    if src.count('FM-1_955')!=ids:raise SystemExit('STOP: incomplete product ID promotion')

    # Per-voice velocity multiplier, applied *after* the existing edges/retrigger
    # fades and *before* adding to the unchanged synthesizer/loop bus.
    src=once(src,'static bb_sample_voice_t bb_sample_voice[BB_SAMPLE_PAD_COUNT];',
             'static void bb52_init(void);\n'
             'static uint8_t bb52_pad_velocity[BB_SAMPLE_PAD_COUNT];\n'
             'static uint8_t bb52_pad_pending_velocity[BB_SAMPLE_PAD_COUNT];\n'
             'static bb_sample_voice_t bb_sample_voice[BB_SAMPLE_PAD_COUNT];',
             'existing drum voice and pending velocity storage')
    src=change_function(src,'static void bb_sample_start_now(uint32_t pad, uint32_t step_q16)',
             '    v->phase_q16 = 0u;',
             '    bb52_pad_velocity[pad]=bb52_pad_pending_velocity[pad];\n'
             '    v->phase_q16 = 0u;',
             'velocity commits only at new drum onset, not during fade')
    src=change_function(src,'static __attribute__((noinline,used)) void bb_sample_from_keys(uint32_t notes)',
             '        if ((notes & bit) && !(bb_sample_prev_notes & bit))\n'
             '            bb_sample_trigger(pad);',
             '        if ((notes & bit) && !(bb_sample_prev_notes & bit)) {\n'
             '            bb52_pad_pending_velocity[pad]=127u;\n'
             '            bb_sample_trigger(pad);\n'
             '        }',
             'legacy manual drum key full-velocity audition')
    src=change_function(src,'static int32_t bb_sample_mix_one(int32_t synth)',
          '        sample24 = (int32_t)(((int64_t)x * gain_q15) >> BB_SAMPLE_MIX_SHIFT);',
          '        gain_q15 = (int32_t)(((int64_t)gain_q15 * bb52_pad_velocity[pad]) / 127);\n'
          '        sample24 = (int32_t)(((int64_t)x * gain_q15) >> BB_SAMPLE_MIX_SHIFT);',
          'per-hit gain with existing fade')
    # Early prototypes support the existing REC/UNDO/QUANT functions, which
    # appear earlier than the big drum helper block in the generated C.
    declarations='''
static void bb52_select(uint32_t pad);
static void bb52_snapshot(void);
static void bb52_restore(void);
static void bb52_clear_all(void);
static void bb52_erase_step(uint32_t pad,uint32_t step);
static uint32_t bb52_insert(uint32_t pad,uint32_t tick,uint32_t vel);
static void bb52_step_entry(uint32_t pad);
static void bb52_record_event(uint32_t pad,uint32_t tick);
static void bb52_quantize(void);
static void bb52_half_double(uint32_t tool);
static uint32_t bb52_current_step(uint32_t pad,uint32_t tick);
static uint32_t bb52_steps(uint32_t pad);
static uint32_t bb52_period(void);
static void bb52_dispatch_tick(uint32_t tick);
static void bb52_render(uint16_t *px,uint32_t sy);
'''
    src=once(src,'static void bb440_clear_track(uint32_t track)',
             declarations+'\n'
             'static void bb440_capture_undo (uint32_t track);\n'
             +FRAG.read_text()+'\nstatic void bb440_clear_track(uint32_t track)',
             'drum engine declarations before REC/UNDO/WAIT code')
    # The old DR mask is no longer a playback source; it remains a frozen
    # historical diagnostic, so inherited Beta 5.1 checks remain auditable.
    src=change_function(src,'static int bb440_event_active(uint32_t track,uint32_t step)',
             'if (track==BB430_TRACK_DR) return bb430_seq_event[track][step]!=0u;',
             'if (track==BB430_TRACK_DR) return 0;',
             'disable legacy shared DR playback mask')
    src=change_function(src,'static void bb440_clear_track(uint32_t track)',
             '    if (track>=BB430_SEQ_TRACKS) return;',
             '    if (track>=BB430_SEQ_TRACKS) return;\n'
             '    if(track==BB430_TRACK_DR)bb52_clear_all();',
             'clear all drum lanes at first REC pass')
    src=change_function(src,'static void bb440_capture_undo(uint32_t track)',
             '    bb440_undo_valid=1u; bb440_undo_track=(uint8_t)track;',
             '    bb440_undo_valid=1u; bb440_undo_track=(uint8_t)track;\n'
             '    if(track==BB430_TRACK_DR)bb52_snapshot();',
             '8-lane undo snapshot')
    src=change_function(src,'static __attribute__((noinline,used)) void bb440_undo(void)',
             '    bb440_seq_length[t]=bb440_undo_length;',
             '    if(t==BB430_TRACK_DR){\n'
             '        bb52_restore();bb440_undo_valid=0u;\n'
             '        bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));return;\n'
             '    }\n'
             '    bb440_seq_length[t]=bb440_undo_length;',
             'drum undo return')
    # WAIT-for-note uses this older direct store path at tick 0.
    src=change_function(src,'static void bb440_store_event(uint32_t track,uint32_t step,uint32_t event,uint32_t local,uint32_t free_timing)',
             '    if (track>=BB430_SEQ_TRACKS || step>=BB430_SEQ_STEPS) return;',
             '    if (track>=BB430_SEQ_TRACKS || step>=BB430_SEQ_STEPS) return;\n'
             '    if(track==BB430_TRACK_DR){\n'
             '        if(event<BB52_PADS){\n'
             '            (void)bb52_insert(event,local,bb440_entry_velocity);\n'
             '            bb52_edit_step[event]=0u;\n'
             '            bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));\n'
             '        }return;\n'
             '    }',
             'WAIT-for-note first drum hit into independent lane')
    src=change_function(src,'static void bb440_step_entry(uint32_t event)',
             '    if (track>=BB430_SEQ_TRACKS) return;',
             '    if (track>=BB430_SEQ_TRACKS) return;\n'
             '    if(track==BB430_TRACK_DR){bb52_step_entry(event);return;}',
             'drum stopped step entry')
    src=change_function(src,'static void bb430_record_event(uint32_t event)',
             '    period=bb440_track_period(track); local=bb440_transport_tick%period;',
             '    if(track==BB430_TRACK_DR){\n'
             '        bb52_record_event(event,bb440_transport_tick%bb52_period());return;\n'
             '    }\n'
             '    period=bb440_track_period(track); local=bb440_transport_tick%period;',
             'drum live record timing')
    src=change_function(src,'static __attribute__((noinline,used)) void bb431_seq_clear_current(void)',
             '    bb440_capture_undo(track);',
             '    bb440_capture_undo(track);\n'
             '    if(track==BB430_TRACK_DR){\n'
             '        bb52_erase_step((uint32_t)bb440_drum_selected_pad,\n'
             '                       (uint32_t)bb52_edit_step[bb52_selected_pad]);\n'
             '        bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));return;\n'
             '    }',
             'drum lane clear selected step')
    src=change_function(src,'static __attribute__((noinline,used)) void bb440_quantize_current(void)',
             '    bb440_capture_undo(t); len=(uint32_t)bb440_seq_length[t]; period=bb440_track_period(t);',
             '    if(t==BB430_TRACK_DR){bb52_quantize();return;}\n'
             '    bb440_capture_undo(t); len=(uint32_t)bb440_seq_length[t]; period=bb440_track_period(t);',
             'selected drum apply quantise')
    src=change_function(src,'static void bb440_half_double(uint32_t tool)',
             '    len=(uint32_t)bb440_seq_length[t];',
             '    if(t==BB430_TRACK_DR){bb52_half_double(tool);return;}\n'
             '    len=(uint32_t)bb440_seq_length[t];',
             'all drum lane half/double')
    src=change_function(src,'static void bb440_toggle_mute(void)',
             '    if (t<BB430_SEQ_TRACKS) { bb440_seq_mute[t]^=1u; bb431_seq_mark(BB440_INFO_MASK); }',
             '    if (t==BB430_TRACK_DR){\n'
             '        bb52_mute[bb52_selected_pad]^=1u;bb431_seq_mark(BB440_INFO_MASK);return;\n'
             '    }\n'
             '    if (t<BB430_SEQ_TRACKS) { bb440_seq_mute[t]^=1u; bb431_seq_mark(BB440_INFO_MASK); }',
             'per-pad mute OCT+')
    # Prevent duplicate triggers in old mask dispatcher, use new tick lanes only.
    src=change_function(src,'static void bb440_dispatch_event(uint32_t track,uint32_t step,uint32_t abs_tick)',
             'if (ev) for (p=0u;p<BB_SAMPLE_PAD_COUNT;p++) if (ev&(1u<<p)) bb_sample_trigger(p);',
             '/* independent drums are dispatched by bb52_dispatch_tick() */',
             'disable shared mask drum triggers')
    src=change_function(src,'static void bb440_dispatch_event(uint32_t track,uint32_t step,uint32_t abs_tick)',
             'uint8_t ev; uint32_t p;',
             'uint8_t ev;',
             'remove obsolete pad loop variable after legacy dispatch removal')
    src=change_function(src,'static __attribute__((noinline,used)) void bb440_dispatch_tick(uint32_t tick)',
             '    old=(uint32_t)bb430_seq_step;',
             '    bb52_dispatch_tick(tick);\n    old=(uint32_t)bb430_seq_step;',
             'eight lane PPQN dispatch')
    src=change_function(src,'static __attribute__((noinline,used)) void bb440_dispatch_tick(uint32_t tick)',
             '    newstep=bb440_current_step((uint32_t)bb430_seq_track,tick);',
             '    newstep=bb430_seq_track==BB430_TRACK_DR\n'
             '        ?bb52_current_step(bb52_selected_pad,tick)\n'
             '        :bb440_current_step((uint32_t)bb430_seq_track,tick);',
             'drum selection playhead step')
    src=change_function(src,'static __attribute__((noinline,used)) void bb440_dispatch_tick(uint32_t tick)',
             '        period=bb440_track_period((uint32_t)bb440_record_track);',
             '        period=bb440_record_track==BB430_TRACK_DR?bb52_period()\n'
             '               :bb440_track_period((uint32_t)bb440_record_track);',
             'REC auto-overdub follows actual 1-4 bar drum pattern')
    # The inherited BB44 selection is by physical key -> actual pad mapping.
    src=change_function(src,'static void bb430_seq_keys(uint32_t notes)',
             'pad=(uint32_t)BB432_DRUM_KEY_TO_PAD[k]; bb440_drum_selected_pad=(uint8_t)pad;\n'
             '            bb_sample_trigger(pad); bb440_handle_key_event(pad);',
             'pad=(uint32_t)BB432_DRUM_KEY_TO_PAD[k]; bb52_select(pad);\n'
             '            bb52_pad_pending_velocity[pad]=127u;bb_sample_trigger(pad); bb440_handle_key_event(pad);',
             'hit key immediately selects lane, auditions and records')
    src=change_function(src,'static __attribute__((noinline,used)) void bb430_drum_keys(uint32_t notes)',
             '            bb_sample_trigger(pad);',
             '            bb52_pad_pending_velocity[pad]=127u;bb_sample_trigger(pad);',
             'drum page always auditions at full velocity')
    # Extend the original per-track encoder map only for DR. All other tracks
    # and their encoder handling remain byte-identical to Beta 5.1.
    sig='static void bb430_seq_controls(uint32_t notes)'
    # Atomic, brace-balanced replacement: the scanner must never be asked to
    # rescan a function while an injected if/else is still open.  The original
    # two-pass insertion attempted this and caused the FIX0 Mac STOP.
    src=change_function(src,sig,
        '    if (pre) {\n'
        '        v=(int32_t)bb440_seq_grid[t]+(pre>0?1:-1);\n'
        '        while (v<0) v+=BB440_GRID_COUNT; v%=BB440_GRID_COUNT; bb440_seq_grid[t]=(uint8_t)v;\n'
        '        if (bb440_seq_edit_step[t]>=bb440_seq_length[t]) bb440_seq_edit_step[t]=0u;\n'
        '        bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));\n'
        '    }',
        '    if (pre) {\n'
        '        if(t==BB430_TRACK_DR){\n'
        '            uint32_t p=bb52_selected_pad;\n'
        '            v=(int32_t)bb52_grid[p]+(pre>0?1:-1);\n'
        '            while(v<0)v+=BB440_GRID_COUNT;v%=BB440_GRID_COUNT;\n'
        '            bb52_grid[p]=(uint8_t)v;\n'
        '            if(bb52_edit_step[p]>=bb52_steps(p))bb52_edit_step[p]=0u;\n'
        '        }else{\n'
        '            v=(int32_t)bb440_seq_grid[t]+(pre>0?1:-1);\n'
        '            while (v<0) v+=BB440_GRID_COUNT; v%=BB440_GRID_COUNT; bb440_seq_grid[t]=(uint8_t)v;\n'
        '            if (bb440_seq_edit_step[t]>=bb440_seq_length[t]) bb440_seq_edit_step[t]=0u;\n'
        '        }\n'
        '        bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));\n'
        '    }',
        'DR selected lane grid - atomic balanced block')
    src=change_function(src,sig,
        '        v=(int32_t)bb440_seq_swing[t]+alg; if (v<50) v=50; if (v>75) v=75;\n'
        '        bb440_seq_swing[t]=(uint8_t)v; bb431_seq_mark(BB440_INFO_MASK);',
        '        if(t==BB430_TRACK_DR){\n'
        '            uint32_t p=bb52_selected_pad;\n'
        '            v=(int32_t)bb52_swing[p]+alg;if(v<50)v=50;if(v>75)v=75;\n'
        '            bb52_swing[p]=(uint8_t)v;\n'
        '        }else{\n'
        '            v=(int32_t)bb440_seq_swing[t]+alg;if(v<50)v=50;if(v>75)v=75;\n'
        '            bb440_seq_swing[t]=(uint8_t)v;\n'
        '        }bb431_seq_mark(BB440_INFO_MASK);',
        'DR independent swing')
    src=change_function(src,sig,
        '    if (k1) {\n'
        '        v=(int32_t)bb440_seq_length[t]+k1; if (v<1) v=1; if (v>64) v=64;\n'
        '        bb440_seq_length[t]=(uint8_t)v;\n'
        '        if (bb440_seq_edit_step[t]>=bb440_seq_length[t]) bb440_seq_edit_step[t]=(uint8_t)(bb440_seq_length[t]-1u);\n'
        '        bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));\n'
        '    }',
        '    if (k1) {\n'
        '        if(t==BB430_TRACK_DR){\n'
        '            v=(int32_t)bb52_bars+k1;if(v<1)v=1;if(v>4)v=4;\n'
        '            bb52_bars=(uint8_t)v;\n'
        '            for(e=0u;e<BB52_PADS;e++)\n'
        '                if(bb52_edit_step[e]>=bb52_steps(e))bb52_edit_step[e]=0u;\n'
        '        }else{\n'
        '            v=(int32_t)bb440_seq_length[t]+k1; if (v<1) v=1; if (v>64) v=64;\n'
        '            bb440_seq_length[t]=(uint8_t)v;\n'
        '            if (bb440_seq_edit_step[t]>=bb440_seq_length[t]) bb440_seq_edit_step[t]=(uint8_t)(bb440_seq_length[t]-1u);\n'
        '        }\n'
        '        bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));\n'
        '    }',
        'DR 1-4 bars - atomic balanced block')
    src=change_function(src,sig,
        '        if (t==BB430_TRACK_FM && bb440_fm_note_edit) bb440_fm_event_cursor(k2);',
        '        if(t==BB430_TRACK_DR){\n'
        '            uint32_t p=bb52_selected_pad,n=bb52_steps(p);\n'
        '            v=(int32_t)bb52_edit_step[p]+k2;\n'
        '            while(v<0)v+=(int32_t)n;v%=(int32_t)n;\n'
        '            bb52_edit_step[p]=(uint8_t)v;\n'
        '            bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));\n'
        '        }else if (t==BB430_TRACK_FM && bb440_fm_note_edit) bb440_fm_event_cursor(k2);',
        'DR selected lane cursor')
    # Lane definitions are already inserted ahead of REC/UNDO/WAIT above.
    src=change_function(src,'static void bb430_init(void)',
             '    bb40_edit_mode=0u; bb_chop_mode=0u; bb40_ui_dirty=1u;',
             '    bb52_init();\n    bb40_edit_mode=0u; bb_chop_mode=0u; bb40_ui_dirty=1u;',
             'all eight lanes initialised at boot')
    src=change_function(src,'static void bb430_render_seq(uint16_t *px,uint32_t sy)',
             '    uint32_t r,c,s,x,y,t=(uint32_t)bb430_seq_track,edit=(uint32_t)bb440_seq_edit_step[bb430_seq_track];',
             '    if(bb430_seq_track==BB430_TRACK_DR){bb52_render(px,sy);return;}\n'
             '    uint32_t r,c,s,x,y,t=(uint32_t)bb430_seq_track,edit=(uint32_t)bb440_seq_edit_step[bb430_seq_track];',
             'drum lane page renderer')
    src=change_function(src,'static void bb430_set_leds(void)',
             'fm1_led_key(FM1_BTN_OCT_UP,bb440_seq_mute[bb430_seq_track]);',
             'fm1_led_key(FM1_BTN_OCT_UP,bb430_seq_track==BB430_TRACK_DR\n'
             '            ?bb52_mute[bb52_selected_pad]:bb440_seq_mute[bb430_seq_track]);',
             'per-drum mute LED')
    # Independent drum row 4 spans y=137..153: BOTH strips 5 and 6 must refresh.
    # Old 0x0040 refreshed strip 6 only, causing half-cell LCD ghosts.
    src=once(src,'#define BB431_SEQ_ROW3_MASK 0x0040u',
             '#define BB431_SEQ_ROW3_MASK 0x0060u','fourth grid row crosses LCD strip boundary')

    # Prepared frame starvation: a new 96-PPQN mark may arrive while the DMA
    # buffer is waiting, causing the old path to keep dropping every frame.
    # For DR only, blit the prepared frame and KEEP the dirty bit for next pass.
    # Full-page switches still discard prepared content to avoid page ghosts.
    ui_sig='static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)'
    src=change_function(src,ui_sig,
        '    if (bb40_ui_dirty) { bb40_ui_dirty=0u; bb40_cursor_dirty=0u; bb903_mark_full(); }',
        '    if (bb40_ui_dirty) {\n'
        '        if(bb430_page==BB430_PAGE_SEQ && bb430_seq_track==BB430_TRACK_DR)bb903_prepared=0u;\n'
        '        bb40_ui_dirty=0u; bb40_cursor_dirty=0u; bb903_mark_full();\n'
        '    }',
        'page entry discards stale prepared DMA strip')
    src=change_function(src,ui_sig,
        '        if (bb903_dirty_mask&bit) {',
        '        if ((bb903_dirty_mask&bit) &&\n'
        '            !(bb430_page==BB430_PAGE_SEQ && bb430_seq_track==BB430_TRACK_DR)) {',
        'allow prepared DR sequencer strip to complete while keeping pending dirty')
    # Stopped key selection is deliberately one-click-before-step-write. Live
    # REC/OVR/WAIT still capture the FIRST played hit as performance dictates.
    src=change_function(src,'static void bb430_seq_keys(uint32_t notes)',
        'pad=(uint32_t)BB432_DRUM_KEY_TO_PAD[k]; bb52_select(pad);\n'
        '            bb52_pad_pending_velocity[pad]=127u;bb_sample_trigger(pad); bb440_handle_key_event(pad);',
        'pad=(uint32_t)BB432_DRUM_KEY_TO_PAD[k]; bb52_select(pad);\n'
        '            bb52_pad_pending_velocity[pad]=127u;bb_sample_trigger(pad);\n'
        '            if(!bb430_seq_running && bb440_rec_mode==BB440_REC_OFF){\n'
        '                if(bb52_step_armed)bb440_handle_key_event(pad);\n'
        '                else{bb52_step_armed=1u;bb431_seq_mark(BB440_INFO_MASK);}\n'
        '            }else bb440_handle_key_event(pad);',
        'first stopped tap selects/auditions, second tap adds selected drum step')
    # Re-entering DR SEQ always begins with a selection tap.
    src=change_function(src,'static void bb430_open_seq(uint32_t notes)',
        '        bb430_seq_return_page=bb430_page;',
        '        if(bb430_page==BB430_PAGE_DRUM)bb52_step_armed=0u;\n'
        '        bb430_seq_return_page=bb430_page;',
        'reset step-entry latch on re-entering DR sequencer')
    # For 1/32 x 4-bar drums, auto-follow playhead into the second 64-cell page.
    src=change_function(src,'static __attribute__((noinline,used)) void bb440_dispatch_tick(uint32_t tick)',
        '    if (newstep!=old) bb431_seq_mark_steps(old,newstep);',
        '    if (newstep!=old){\n'
        '        if(bb430_seq_track==BB430_TRACK_DR && (newstep/64u)!=(old/64u))\n'
        '            bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));\n'
        '        else bb431_seq_mark_steps(old,newstep);\n'
        '    }',
        'auto-follow extended drum-grid page when playhead changes half')
    validate_source(src)
    return src


def validate_source(src):
    expected=(
        '"BBOY STARTUP 955"','"SEQ DESKTOP PARITY 955"',
        '"FM PERFORMANCE CHORD ARP 955"','"FM VOICE PRIORITY CLEAR 955"',
        '"DRUM ULAW8 953"','"DRUM INDEPENDENT LANES 954"',
        '"DRUM KEY SELECTS LANE 954"','"DRUM UI STABLE SELECT 955"',
        'bb52_dispatch_tick(tick);','bb52_select(pad);',
        'bb52_pad_velocity[pad]','bb52_pad_pending_velocity[pad]','bb52_snapshot();','bb52_restore();',
        'if(bb52_step_armed)bb440_handle_key_event(pad);',
        '#define BB431_SEQ_ROW3_MASK 0x0060u',
        'bb903_dirty_mask&bit) &&',
        'bb52_half_double(tool);','bb52_quantize();',
        'bb52_step_entry(event);','bb52_record_event(event,bb440_transport_tick%bb52_period());',
    )
    missing=[x for x in expected if x not in src]
    if missing:raise SystemExit('STOP: 5.2 source routing/identity check: '+repr(missing))
    for marker in ('"DRUM INDEPENDENT LANES 954"','"DRUM KEY SELECTS LANE 954"',
                   '"BBOY STARTUP 955"'):
        if src.count(marker)!=1:raise SystemExit('STOP: duplicate/missing 5.2 marker '+marker)
    if 'FM-1_953' in src or '"BBOY STARTUP 953"' in src:
        raise SystemExit('STOP: 5.1 stale product identity in 5.2 source')
    # Legacy shared-mask dispatch is disabled, not merely overlaid with the
    # new dispatch (otherwise old patterns can trigger the same drum twice).
    if 'if (track==BB430_TRACK_DR) return bb430_seq_event[track][step]!=0u;' in src:
        raise SystemExit('STOP: old shared drum dispatcher remains active')
    if 'if (ev) for (p=0u;p<BB_SAMPLE_PAD_COUNT;p++) if (ev&(1u<<p)) bb_sample_trigger(p);' in src:
        raise SystemExit('STOP: duplicate drum audio dispatch remains active')
    # Compiler-order gate: inherited bb430_init is emitted before the injected
    # lane-engine definitions, so its bb52_init() call needs an EARLY prototype.
    proto='static void bb52_init(void);'
    initcall='    bb52_init();'
    if src.count(proto)!=1 or src.count(initcall)!=1 or src.index(proto)>src.index(initcall):
        raise SystemExit('STOP: bb52_init forward declaration must precede early boot init call')
    # The inherited loop variable becomes unused when the shared pad-mask
    # dispatch is disabled.  On the Mac toolchain this was a compiler warning.
    dispatch_start=src.index('static void bb440_dispatch_event(uint32_t track,uint32_t step,uint32_t abs_tick)')
    dispatch_open=src.index('{',dispatch_start)
    dispatch_end=base._find_matching_brace(src,dispatch_open)
    if 'uint32_t p;' in src[dispatch_open:dispatch_end] or 'uint32_t p,gate,dur;' in src[dispatch_open:dispatch_end]:
        raise SystemExit('STOP: obsolete legacy drum-mask loop variable survived')
    for marker in ('s0 = (int32_t)BB420_ULAW_DECODE[data[idx]];',
                   's1 = (int32_t)BB420_ULAW_DECODE[data[idx + 1u]];',
                   'BB420_SOURCE_A[BB_CHOP_BREAK_FRAMES]',
                   'BB420_SOURCE_B[BB_CHOP_BREAK_FRAMES]',
                   'BB420_SOURCE_C[BB_CHOP_BREAK_FRAMES]',
                   'bb50_priority_mask(bb49_perf_map(bb48_held_physical),bb48_seq_mask)',
                   'bb49_process_tick(tick);'):
        if marker not in src:raise SystemExit('STOP: 5.1 audio/sequence route changed '+marker)


_old_materialise52=base.SEED['materialise_beta43']
def materialise_beta52():
    hashes=_old_materialise52()  # exact full Beta 5.0 and 5.1 WAV/code gates
    path=base.GEN/'bboy_beta43.c'
    changed=patch_source(path.read_text())
    path.write_text(changed)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta52

# Promote only the required 5.1 linked 8-character ID guard, without
# weakening the inherited memory, flash/RAM or linker diagnostics.
_original_build52=base.SEED['build_app']
_code=_original_build52.__code__
_const=list(_code.co_consts)
_positions=[]
for i,v in enumerate(_const):
    if type(v) is bytes and v==b'FM-1_953':_positions.append((i,None))
    elif type(v) is tuple:
        _positions.extend((i,j) for j,a in enumerate(v) if type(a) is bytes and a==b'FM-1_953')
if len(_positions)!=1 or 'required_markers' not in _code.co_varnames:
    raise SystemExit('STOP: inherited Beta 5.1 linked product guard mismatch')
i,j=_positions[0]
if j is None:_const[i]=b'FM-1_955'
else:
    vals=list(_const[i]);vals[j]=b'FM-1_955';_const[i]=tuple(vals)
_modified=_code.replace(co_consts=tuple(_const))
if (_modified.co_code!=_code.co_code or _modified.co_names!=_code.co_names or
        _modified.co_varnames!=_code.co_varnames):
    raise SystemExit('STOP: attempted to modify inherited linked guard instructions')
_new_build=FunctionType(_modified,_original_build52.__globals__,
                       _original_build52.__name__,_original_build52.__defaults__,
                       _original_build52.__closure__)
_new_build.__kwdefaults__=_original_build52.__kwdefaults__
base.SEED['build_app']=_new_build


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args()
    stock=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(stock).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: official V15 stock reference SHA256 mismatch')
    b51.b47.b46.factory.validated_voices()
    if base.base.use_docker():
        r=subprocess.run(['docker','info'],capture_output=True)
        if r.returncode:raise SystemExit('STOP: Docker Desktop required for pinned toolchain')
    app,meta=base.SEED['build_app']()
    source=(base.GEN/'bboy_beta43.c').read_text()
    validate_source(source)
    if len(b51._drums51)!=8 or len(b51._encodings51)!=8:
        raise SystemExit('STOP: inherited 5.1 drum conversion was bypassed')
    for drum in b51._drums51:
        blob=b51._encodings51[drum['label']]
        if app.count(blob)!=1:raise SystemExit('STOP: original 5.1 drum audio payload changed '+drum['label'])
    for bank in base.SOURCE_BANK():
        if app.count(bank['encoded'])!=1:raise SystemExit('STOP: A/B/C bank modified '+bank['letter'])
    for voice in b51.b47.b46.factory.validated_voices():
        if app.count(voice)!=1:raise SystemExit('STOP: FM factory voice modified')
    markers=(b'BBOY STARTUP 955',b'SEQ DESKTOP PARITY 955',
             b'FM PERFORMANCE CHORD ARP 955',b'FM VOICE PRIORITY CLEAR 955',
             b'DRUM ULAW8 953',b'DRUM INDEPENDENT LANES 954',
             b'DRUM KEY SELECTS LANE 954',b'DRUM UI STABLE SELECT 955',
             b'96 PPQN TRANSPORT',
             b'FM TWO NOTE SEQ 949',b'FM RETRIGGER 9471')
    for m in markers:
        if app.count(m)!=1:raise SystemExit('STOP: linked functional marker missing/duplicated '+repr(m))
    for m in (b'BETA 4.3.2 FM-1_955',b'IDENTITY FM-1_955'):
        if app.count(m)!=1:raise SystemExit('STOP: linked firmware ID mismatch '+repr(m))
    if app.count(b'FM-1_955')!=2 or b'FM-1_953' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: stale or unsafe identity in compiled app')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:raise SystemExit('STOP: firmware app reserve below safe minimum')
    if meta['ram_data_bss']>98304 or meta['ram_text']>24576:
        raise SystemExit('STOP: RAM region exceeded')
    symbols=base.base.tc('common/bin/objdump','-t',base.BUILD/'bboy_beta43.elf')
    for sym in ('bb_sample_trigger','bb48_drive','bb49_process_tick',
                'bb50_priority_mask','bb430_seq_service','bb440_dispatch_tick'):
        if not re.search(r'\b'+re.escape(sym)+r'$',symbols,re.M):
            raise SystemExit('STOP: inherited essential linked symbol missing '+sym)
    package,pkg=base.base.patch_stock_fwsc(stock,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta521.fwsc'
    out.write_bytes(package)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
                        cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta521_Preflight.txt').write_text(pre.stdout)
    if pre.returncode:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: stock boot and protected flash preflight failed')
    report=[
        'FM-1 B-BOY BETA 5.2.1 - DRUM LANE UI STABILITY',
        '='*56,'',f'Candidate: {out}',f'Identity: {PRODUCT}',
        f'Package SHA256: {pkg["package_sha256"]}',f'Package bytes: {len(package)}',
        f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',f'Free app tail: {free}',
        f'RAM data+bss: {meta["ram_data_bss"]} / 98304',
        f'RAM flash code: {meta["ram_text"]} / 24576',
        f'Entry point: 0x{meta["entry"]:08X}',
        f'Stock SHA256: {pkg["stock_sha256"]}',
        f'SLOOP HAL: {meta["sloop_commit"]}',
        'INHERITED: all Beta 5.1 sample WAV/ULAW encoding safety tests executed',
        'AUDIO: byte-identical 8 compressed drums; 3 original sampler loops and 8 factory DX7 voices',
        'DRUM LANES: 8 x up to 128 sorted 96 PPQN tick events with independent velocity',
        'DRUM GROOVE: per-lane grid [1/8,1/16,1/32,1/8T,1/16T], swing 50-75',
        'DRUM PATTERN: shared 1-4 bars; multiple pads may trigger on same global tick',
        'DRUM UI: first stopped key tap selects + auditions; second tap step-enters; REC/OVR/WAIT immediate',
        'DRUM LCD: fourth-row strip boundary corrected; prepared frame finishes; second page follows playhead',
        'DRUM LCD CPU: occupancy mask built once per strip instead of scanning each event 64 times',
        'DRUM EDIT: stopped step entry, live REC/OVR/WAIT, quantise, step clear, mute',
        'DRUM TOOLS: half/double across all eight lanes with snapshot undo',
        'CHANGED AUDIO GAIN: per-hit velocity applies to existing drum mixer without changing decode',
        'PRESERVED: A/B/C sampler + FM sequencing + chord arp + global transport',
        'LIMIT: no persistent project/sample storage in this Beta; real hardware load test needed',
        'DO NOT FLASH before independently checking all three output files',
    ]
    (base.BUILD/'Beta521_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout)
    print('Candidate:',out)
    print('Upload firmware, Beta521_Build_Report.txt and Beta521_Preflight.txt before flashing')


if __name__=='__main__':main()
