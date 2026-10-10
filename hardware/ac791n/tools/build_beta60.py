#!/usr/bin/env python3
"""B-Boy Beta 6.0 / FM-1_965: six-note USER chord and six-note FM SEQ.

Strict source overlay on hardware-confirmed Beta 5.9.1. Do not modify
six-voice DSP, the audio deadline instrumentation, LCD-DMA scheduler,
16-drum recording route, stock firmware layout, or recovery partitions.
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, subprocess, sys
from pathlib import Path
from types import FunctionType

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
P591=HERE/'build_beta591.py'
if not P591.is_file(): raise SystemExit('STOP: Beta591 inherited builder missing')
spec=importlib.util.spec_from_file_location('bboy_beta591_sixnote_parent',P591)
b591=importlib.util.module_from_spec(spec);spec.loader.exec_module(b591)
b59=b591.b59
b58=b591.b58
base=b591.base
PRODUCT='FM-1_965'
MIN_FREE_APP=b591.MIN_FREE_APP
MAX_RAM_DATA=b591.MAX_RAM_DATA
MAX_RAM_FAST=b591.MAX_RAM_FAST
assert len(PRODUCT)==8

PROMOTE=(
 ('"BBOY STARTUP 964"','"BBOY STARTUP 965"'),
 ('"SEQ DESKTOP PARITY 964"','"SEQ DESKTOP PARITY 965"'),
 ('"FM PERFORMANCE CHORD ARP 964"','"FM PERFORMANCE CHORD ARP 965"'),
 ('"FM VOICE PRIORITY CLEAR 964"','"FM VOICE PRIORITY CLEAR 965"'),
 ('"FM SIX VOICE SAFE DSP 964"','"FM SIX VOICE SAFE DSP 965"'),
 ('"FM USER CHORD FOUR 964"','"FM USER CHORD SIX 965"'),
 ('"DRUM LANE REC SAFE 964"','"DRUM LANE REC SAFE 965"'),
 ('"FM SIX VOICE CPU TEST 964"','"FM SIX VOICE CPU TEST 965"'),
 ('"FM SIX VOICE PEAK 964"','"FM SIX VOICE PEAK 965"'),
 ('"FM DIAG LCD IDLE 964"','"FM DIAG LCD IDLE 965"'),
)

PERF_MAP=b58.CHORD_SIG
ARP_DRIVE='static __attribute__((noinline,used)) void bb48_drive(uint32_t notes)'
ARP_CONTROLS=b58.PERF_CONTROLS
CHORD_RECORD=b58.FM_REC
CAPTURE='static void bb49_capture_chord(uint32_t physical)'
PERF_UI=b58.PERF_RENDER
VOICE_RENDER=b58.RENDER_SIG
DR_CLEAR=b58.DRUM_CLEAR
STORAGE='static void bb440_store_event(uint32_t track,uint32_t step,uint32_t event,uint32_t local,uint32_t free_timing)'
STEP_PLAY='static __attribute__((noinline,used)) void bb48_step_play(uint32_t step,uint32_t abs_tick)'
RECORD_FINISH='static void bb48_record_finish(uint32_t idx)'
RECORD_RELEASE='static void bb48_record_release(uint32_t physical)'
RECORD_PRESS='static __attribute__((noinline,used)) void bb48_record_press(uint32_t note)'
RECORD_CANCEL='static void bb48_record_cancel(void)'
UNDO_SAVE='static void bb440_capture_undo(uint32_t track)'
UNDO_RESTORE='static __attribute__((noinline,used)) void bb440_undo(void)'
SEQ_CLEAR='static __attribute__((noinline,used)) void bb431_seq_clear_current(void)'
QUANTISE='static __attribute__((noinline,used)) void bb440_quantize_current(void)'
LENGTH='static void bb440_half_double(uint32_t tool)'
SEQ_INIT='static void bb430_init(void)'
SEQ_DISPLAY='static void bb430_render_seq(uint16_t *px,uint32_t sy)'

# These globals are defined before the first use in the original early
# sequencer block (the existing BB48 note2 scratch declaration lives here).
# Four new slots (numbers 3..6) complement the inherited note1 and note2.
EXTRA_STATE=r'''/* Beta 6.0: bounded FM SEQ six-note expansion, no heap. */
static const char BB60_MARKER[] __attribute__((used))="FM SIX NOTE CHORD SEQ 965";
_Static_assert(BB60_SEQ_VOICES==BB55_POLY_VOICES,"FM sequence/live voice capacity differs");
static uint8_t bb60_note[BB60_EXTRA_SLOTS][BB430_SEQ_STEPS];
static uint16_t bb60_gate[BB60_EXTRA_SLOTS][BB430_SEQ_STEPS];
static uint8_t bb60_undo_note[BB60_EXTRA_SLOTS][BB430_SEQ_STEPS];
static uint16_t bb60_undo_gate[BB60_EXTRA_SLOTS][BB430_SEQ_STEPS];
static uint8_t bb60_q_note[BB60_EXTRA_SLOTS][BB430_SEQ_STEPS];
static uint16_t bb60_q_gate[BB60_EXTRA_SLOTS][BB430_SEQ_STEPS];
static uint32_t bb60_note_at(uint32_t step,uint32_t slot)
{
    if(step>=BB430_SEQ_STEPS)return BB48_NONE;
    if(slot==0u)return (uint32_t)bb430_seq_event[BB430_TRACK_FM][step];
    if(slot==1u)return (uint32_t)bb48_note2[step];
    return slot<BB60_SEQ_VOICES?(uint32_t)bb60_note[slot-2u][step]:BB48_NONE;
}
static uint32_t bb60_gate_at(uint32_t step,uint32_t slot)
{
    if(step>=BB430_SEQ_STEPS)return 75u;
    if(slot==0u)return (uint32_t)bb440_fm_gate[step];
    if(slot==1u)return (uint32_t)bb48_gate2[step];
    return slot<BB60_SEQ_VOICES?(uint32_t)bb60_gate[slot-2u][step]:75u;
}
static void bb60_gate_set(uint32_t step,uint32_t slot,uint32_t gate)
{
    if(step>=BB430_SEQ_STEPS || slot>=BB60_SEQ_VOICES)return;
    if(gate<10u)gate=10u;if(gate>6400u)gate=6400u;
    if(slot==0u)bb440_fm_gate[step]=(uint16_t)gate;
    else if(slot==1u)bb48_gate2[step]=(uint16_t)gate;
    else bb60_gate[slot-2u][step]=(uint16_t)gate;
}
static uint32_t bb60_store_note(uint32_t step,uint32_t note)
{
    uint32_t slot,j;
    if(step>=BB430_SEQ_STEPS || note>=27u)return 0u;
    if(bb430_seq_event[BB430_TRACK_FM][step]==BB430_EVENT_EMPTY){
        bb430_seq_event[BB430_TRACK_FM][step]=(uint8_t)note;
        bb48_note2[step]=BB48_NONE;bb48_gate2[step]=75u;
        for(j=0u;j<BB60_EXTRA_SLOTS;j++){
            bb60_note[j][step]=BB48_NONE;bb60_gate[j][step]=75u;
        }
        return 1u;
    }
    for(slot=0u;slot<BB60_SEQ_VOICES;slot++)
        if(bb60_note_at(step,slot)==note)return 1u;
    if(bb48_note2[step]==BB48_NONE){
        bb48_note2[step]=(uint8_t)note;bb48_gate2[step]=75u;return 1u;
    }
    for(j=0u;j<BB60_EXTRA_SLOTS;j++)if(bb60_note[j][step]==BB48_NONE){
        bb60_note[j][step]=(uint8_t)note;bb60_gate[j][step]=75u;return 1u;
    }
    return 0u; /* full: don't overwrite an earlier held note */
}
static uint32_t bb60_six_lowest(uint32_t mask)
{
    uint32_t k,result=0u,count=0u;
    for(k=0u;k<27u;k++)if(mask&(1u<<k)){
        result|=1u<<k;if(++count==BB60_SEQ_VOICES)break;
    }
    return result;
}
'''

STEP_PLAY_C=r'''static __attribute__((noinline,used)) void bb48_step_play(uint32_t step,uint32_t abs_tick)
{
    uint32_t k,n,g,d,seen=0u;
    if(step>=BB430_SEQ_STEPS)return;
    for(n=0u;n<BB60_SEQ_VOICES;n++){
        k=bb60_note_at(step,n);
        if(k>=27u || (seen&(1u<<k)))continue;
        seen|=1u<<k;
        g=bb60_gate_at(step,n);if(g<10u)g=10u;
        d=(bb440_grid_ticks(bb440_seq_grid[BB430_TRACK_FM])*g+99u)/100u;
        if(!d)d=1u;
        /* Retrigger a repeated pitch without stealing other sounding pitches. */
        if(bb48_seq_mask&(1u<<k)){
            bb48_seq_mask&=~(1u<<k);bb48_drive(bb48_held_physical);
        }
        bb48_seq_off_tick[k]=abs_tick+d;
        bb48_seq_mask|=1u<<k;
    }
    bb48_drive(bb48_held_physical);
}
'''

FINISH_C=r'''static void bb48_record_finish(uint32_t idx)
{
    uint32_t step,g,dt,pitch,slot;
    if(idx>=BB60_SEQ_VOICES || !bb48_record_active[idx])return;
    bb48_record_active[idx]=0u;
    if(!bb440_recording_active || !bb430_seq_running || bb440_record_track!=BB430_TRACK_FM)return;
    step=(uint32_t)bb48_record_step[idx];pitch=(uint32_t)bb48_record_note[idx];
    slot=(uint32_t)bb48_record_slot[idx];
    if(step>=BB430_SEQ_STEPS || slot>=BB60_SEQ_VOICES || bb60_note_at(step,slot)!=pitch)return;
    dt=bb440_transport_tick-bb48_record_begin[idx];if(!dt)dt=1u;
    g=bb440_grid_ticks(bb440_seq_grid[BB430_TRACK_FM]);
    dt=(dt*100u+g/2u)/g;if(dt<10u)dt=10u;if(dt>6400u)dt=6400u;
    bb60_gate_set(step,slot,dt);
    bb431_seq_mark(BB440_INFO_MASK);
}
'''

PRESS_C=r'''static __attribute__((noinline,used)) void bb48_record_press(uint32_t note)
{
    uint32_t step,i,slot;
    if(note>=27u || !bb440_recording_active || !bb430_seq_running ||
       bb440_record_track!=BB430_TRACK_FM)return;
    step=(uint32_t)bb440_seq_edit_step[BB430_TRACK_FM];
    if(step>=BB430_SEQ_STEPS)return;
    for(slot=0u;slot<BB60_SEQ_VOICES;slot++)
        if(bb60_note_at(step,slot)==note)break;
    if(slot>=BB60_SEQ_VOICES)return;
    for(i=0u;i<BB60_SEQ_VOICES;i++)if(bb48_record_active[i] &&
       bb48_record_note[i]==note)bb48_record_finish(i);
    for(i=0u;i<BB60_SEQ_VOICES;i++)if(!bb48_record_active[i])break;
    if(i>=BB60_SEQ_VOICES)return;
    bb48_record_active[i]=1u;bb48_record_note[i]=(uint8_t)note;
    bb48_record_step[i]=(uint8_t)step;bb48_record_slot[i]=(uint8_t)slot;
    bb48_record_begin[i]=bb440_transport_tick;
    bb60_gate_set(step,slot,75u);
}
'''

CANCEL_C=r'''static void bb48_record_cancel(void)
{
    uint32_t i;for(i=0u;i<BB60_SEQ_VOICES;i++)bb48_record_active[i]=0u;
}
'''

# ARP note isolation now lives in the inherited priority function.
# Keep the proven bb48_drive route and its call ordering unchanged.


def func(src,sig):return b59.func(src,sig)
def edit(src,sig,old,new,label):return b59.edit(src,sig,old,new,'Beta60 '+label)
def once(src,old,new,label):return b59.once(src,old,new,'Beta60 '+label)

def replace_body(src,sig,new,label):
    old=func(src,sig)
    if old.count(sig)!=1 or not new.startswith(sig):
        raise SystemExit('STOP: Beta60 incorrect body replacement '+label)
    return once(src,old,new.rstrip(),label)

def patch_source(src):
    b591.validate_source(src)
    if PRODUCT in src or 'FM SIX NOTE CHORD SEQ 965' in src:
        raise SystemExit('STOP: Beta60 already patched')
    # All real-time/boot/drum paths MUST remain byte-identical.
    protected=(VOICE_RENDER,b58.ALLOC_SIG,b58.OFF_SIG,b58.AUDIO_STOP,
               'static __attribute__((noinline,used)) void bb_audio_service(void)',
               'static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)',
               b58.DRUM_TAKE,b58.DRUM_WAIT,b58.DRUM_DISPATCH,
               'static __attribute__((noinline,used)) void bb430_seq_stop(void)')
    before={s:func(src,s) for s in protected}
    old_drive=func(src,ARP_DRIVE)
    old_perf_controls=func(src,ARP_CONTROLS)
    old_perf_ui=func(src,PERF_UI)
    # Beta 5.0 introduced bounded voice priority; never bypass or replace it.
    # FIX3: retain exactly the inherited drive route; apply the ARP takeover guard
    # inside the already-verified bounded priority function instead.
    old_priority=func(src,b58.PRIOR_SIG)
    # The inherited validator established the audio route before this overlay.
    # Keep the drive function byte-for-byte instead of reinterpreting its form.
    allowed_priority_assignments=(
        'uint32_t requested=(physical|sequenced)&0x07FFFFFFu;',
        'uint32_t requested=(physical|sequenced);',
    )
    found=[x for x in allowed_priority_assignments if old_priority.count(x)==1]
    if len(found)!=1:
        raise SystemExit('STOP: Beta60 unexpected inherited voice-priority accumulator')
    original_request=found[0]
    guarded_request=original_request.replace('(physical|sequenced)',
        '(physical|((bb49_mode==3u && bb49_physical)?0u:sequenced))')
    if old_perf_controls.count('bb49_mode=(uint8_t)(n%4);bb49_perf_reset();')!=1:
        raise SystemExit('STOP: Beta60 unexpected ARP K1 mode transition')
    if src.count('static uint8_t bb48_q_note2[BB430_SEQ_STEPS];static uint16_t bb48_q_gate2[BB430_SEQ_STEPS];')!=1:
        raise SystemExit('STOP: Beta60 early sequencer globals absent')
    src=once(src,
        'static uint8_t bb48_q_note2[BB430_SEQ_STEPS];static uint16_t bb48_q_gate2[BB430_SEQ_STEPS];',
        'static uint8_t bb48_q_note2[BB430_SEQ_STEPS];static uint16_t bb48_q_gate2[BB430_SEQ_STEPS];\n'
        '#define BB60_SEQ_VOICES 6u\n#define BB60_EXTRA_SLOTS 4u\n'+EXTRA_STATE.rstrip(),
        'early 4-slot sequence storage and helpers')
    src=once(src,
        'static uint8_t bb48_record_active[2],bb48_record_note[2],bb48_record_step[2],bb48_record_slot[2];',
        'static uint8_t bb48_record_active[BB60_SEQ_VOICES],bb48_record_note[BB60_SEQ_VOICES],bb48_record_step[BB60_SEQ_VOICES],bb48_record_slot[BB60_SEQ_VOICES];',
        'six live held-note record trackers (capacity declared before first use)')
    src=once(src,'static uint32_t bb48_record_begin[2];',
        'static uint32_t bb48_record_begin[BB60_SEQ_VOICES];','six independent note-on timestamps')
    # Live six-note USER chords. Capture retains all six root-relative pitches.
    src=edit(src,PERF_MAP,'bb56_four_lowest(bb49_chord_pool(physical))',
             'bb60_six_lowest(bb49_chord_pool(physical))','six-note live mode mapper')
    src=edit(src,CAPTURE,'if(count<4u)bb49_user_intervals[count++]=(int8_t)(i-root);',
             'if(count<6u)bb49_user_intervals[count++]=(int8_t)(i-root);',
             'six-note USER capture')
    src=edit(src,CHORD_RECORD,'bb49_two_lowest(bb49_chord_pool(physical))',
             'bb60_six_lowest(bb49_chord_pool(physical))','six-note recorded CHORD expansion')
    # Stop the already sequenced full chord from bleeding into held live ARP.
    # Only the priority accumulator is changed. bb48_drive is untouched.
    src=edit(src,b58.PRIOR_SIG,original_request,guarded_request,
             'ARP while keys are held suppresses sequenced notes')
    # Re-route immediately when K1 changes mode; the 96-PPQN ARP tick still
    # controls when the first arp note starts. Other transports are preserved.
    src=edit(src,ARP_CONTROLS,
             'bb49_mode=(uint8_t)(n%4);bb49_perf_reset();',
             'bb49_mode=(uint8_t)(n%4);bb49_perf_reset();bb48_drive(fm1_in.notes&BB49_MASK);',
             'release previous mode voices immediately on K1 ARP transition')
    src=edit(src,PERF_UI,'"HOLD 2-4 KEYS + SEL USER"',
             '"HOLD 2-6 KEYS + SEL USER"','performance capture instructions')
    # The old 4-note capability label ceased to exist in Beta5.8. Beta5.9
    # replaced the entire bottom strip with VPEK / HPEK / FMUS diagnostics.
    # Preserve the inherited footer rather than trying to overwrite it.
    # Retain two inherited slots while appending the other four, preserving
    # each note's own gate duration and retrigger schedule.
    src=replace_body(src,STEP_PLAY,STEP_PLAY_C,'six-note step trigger')
    src=replace_body(src,RECORD_FINISH,FINISH_C,'six independent held-note releases')
    src=edit(src,RECORD_RELEASE,'for(i=0u;i<2u;i++)if(bb48_record_active[i]',
             'for(i=0u;i<BB60_SEQ_VOICES;i++)if(bb48_record_active[i]',
             'release checks include notes three through six')
    src=replace_body(src,RECORD_PRESS,PRESS_C,'six simultaneous note starts')
    src=replace_body(src,RECORD_CANCEL,CANCEL_C,'cancel six gates on stop')
    store=func(src,STORAGE)
    start=store.index('        if(track==BB430_TRACK_FM){')
    end=store.index('else bb430_seq_event[track][step]=(uint8_t)event;',start)+len('else bb430_seq_event[track][step]=(uint8_t)event;')
    old=store[start:end]
    if old.count('bb48_note2[step]')<2 or 'BB48_NONE' not in old:
        raise SystemExit('STOP: Beta60 inherited two-slot store behaviour changed')
    src=edit(src,STORAGE,old,
        '        if(track==BB430_TRACK_FM){if(!bb60_store_note(step,event))return;}\n'
        '        else bb430_seq_event[track][step]=(uint8_t)event;',
        'six-slot insert while protecting prior voices')
    # FM REC/WAIT clears: do not change drum lane-specific first-take logic.
    src=edit(src,DR_CLEAR,
       '        if (track==BB430_TRACK_FM) { bb440_fm_gate[s]=75u; bb48_note2[s]=BB48_NONE; bb48_gate2[s]=75u; }',
       '        if (track==BB430_TRACK_FM) { bb440_fm_gate[s]=75u; bb48_note2[s]=BB48_NONE; bb48_gate2[s]=75u;\n'
       '            for(uint32_t j=0u;j<BB60_EXTRA_SLOTS;j++){bb60_note[j][s]=BB48_NONE;bb60_gate[j][s]=75u;}\n'
       '        }', 'FM take-clear all six notes')
    # Undo snapshot and restore for notes 3..6.
    src=edit(src,UNDO_SAVE,
       'bb48_undo_note2[s]=bb48_note2[s];bb48_undo_gate2[s]=bb48_gate2[s];',
       'bb48_undo_note2[s]=bb48_note2[s];bb48_undo_gate2[s]=bb48_gate2[s];\n'
       '            for(uint32_t j=0u;j<BB60_EXTRA_SLOTS;j++){\n'
       '                bb60_undo_note[j][s]=bb60_note[j][s];bb60_undo_gate[j][s]=bb60_gate[j][s];\n'
       '            }', 'FM six-note undo snapshot')
    src=edit(src,UNDO_RESTORE,
       'bb48_note2[s]=bb48_undo_note2[s];bb48_gate2[s]=bb48_undo_gate2[s];',
       'bb48_note2[s]=bb48_undo_note2[s];bb48_gate2[s]=bb48_undo_gate2[s];\n'
       '            for(uint32_t j=0u;j<BB60_EXTRA_SLOTS;j++){\n'
       '                bb60_note[j][s]=bb60_undo_note[j][s];bb60_gate[j][s]=bb60_undo_gate[j][s];\n'
       '            }', 'FM undo restore six-note sidecars')
    src=edit(src,SEQ_CLEAR,
       'if(track==BB430_TRACK_FM){bb48_note2[step]=BB48_NONE;bb48_gate2[step]=75u;}',
       'if(track==BB430_TRACK_FM){bb48_note2[step]=BB48_NONE;bb48_gate2[step]=75u;\n'
       '        for(uint32_t j=0u;j<BB60_EXTRA_SLOTS;j++){bb60_note[j][step]=BB48_NONE;bb60_gate[j][step]=75u;}\n'
       '    }', 'clear all notes in selected FM step')
    # Existing nearest-grid winning-chord semantics apply to all six notes.
    src=edit(src,QUANTISE,
       'for(s=0u;s<BB430_SEQ_STEPS;s++){qnote[s]=BB48_NONE;qgate[s]=75u;qbest[s]=0xFFFFu;}',
       'for(s=0u;s<BB430_SEQ_STEPS;s++){\n'
       '            qnote[s]=BB48_NONE;qgate[s]=75u;qbest[s]=0xFFFFu;\n'
       '            for(uint32_t j=0u;j<BB60_EXTRA_SLOTS;j++){bb60_q_note[j][s]=BB48_NONE;bb60_q_gate[j][s]=75u;}\n'
       '        }', 'quantiser clear scratch for four extra note slots')
    src=edit(src,QUANTISE,
       'if(dist<qbest[q]){qbest[q]=(uint16_t)dist;qnote[q]=bb48_note2[s];qgate[q]=bb48_gate2[s];}',
       'if(dist<qbest[q]){\n'
       '                qbest[q]=(uint16_t)dist;qnote[q]=bb48_note2[s];qgate[q]=bb48_gate2[s];\n'
       '                for(uint32_t j=0u;j<BB60_EXTRA_SLOTS;j++){bb60_q_note[j][q]=bb60_note[j][s];bb60_q_gate[j][q]=bb60_gate[j][s];}\n'
       '            }', 'move whole six-note chord to nearest grid')
    src=edit(src,QUANTISE,
       'bb48_note2[s]=bb48_q_note2[s];bb48_gate2[s]=bb48_q_gate2[s];',
       'bb48_note2[s]=bb48_q_note2[s];bb48_gate2[s]=bb48_q_gate2[s];\n'
       '            for(uint32_t j=0u;j<BB60_EXTRA_SLOTS;j++){bb60_note[j][s]=bb60_q_note[j][s];bb60_gate[j][s]=bb60_q_gate[j][s];}',
       'commit quantized six-note chord')
    src=edit(src,LENGTH,
       'if(t==BB430_TRACK_FM){bb48_note2[s]=BB48_NONE;bb48_gate2[s]=75u;}',
       'if(t==BB430_TRACK_FM){bb48_note2[s]=BB48_NONE;bb48_gate2[s]=75u;\n'
       '                for(uint32_t j=0u;j<BB60_EXTRA_SLOTS;j++){bb60_note[j][s]=BB48_NONE;bb60_gate[j][s]=75u;}\n'
       '            }', 'halve truncates all FM note slots')
    src=edit(src,LENGTH,
       'if (t==BB430_TRACK_FM){bb440_fm_gate[len+s]=bb440_fm_gate[s];bb48_note2[len+s]=bb48_note2[s];bb48_gate2[len+s]=bb48_gate2[s];}',
       'if (t==BB430_TRACK_FM){bb440_fm_gate[len+s]=bb440_fm_gate[s];bb48_note2[len+s]=bb48_note2[s];bb48_gate2[len+s]=bb48_gate2[s];\n'
       '                for(uint32_t j=0u;j<BB60_EXTRA_SLOTS;j++){bb60_note[j][len+s]=bb60_note[j][s];bb60_gate[j][len+s]=bb60_gate[j][s];}\n'
       '            }', 'double duplicates all six note slots')
    src=edit(src,SEQ_INIT,
       'bb48_note2[s]=BB48_NONE;bb48_gate2[s]=75u;',
       'bb48_note2[s]=BB48_NONE;bb48_gate2[s]=75u;\n'
       '        for(uint32_t j=0u;j<BB60_EXTRA_SLOTS;j++){bb60_note[j][s]=BB48_NONE;bb60_gate[j][s]=75u;}',
       'startup sentinel initialization')
    src=edit(src,SEQ_DISPLAY,'"FM POLY2"','"FM POLY6"','FM sequence polyphony label')
    for old,new in PROMOTE:src=once(src,old,new,'feature identity')
    n=src.count('FM-1_964')
    if n<1 or PRODUCT in src:raise SystemExit('STOP: Beta60 wrong inherited product marker')
    src=src.replace('FM-1_964',PRODUCT)
    if src.count(PRODUCT)!=n:raise SystemExit('STOP: Beta60 incomplete product identity promotion')
    for sig,old in before.items():
        if func(src,sig)!=old:raise SystemExit('STOP: Beta60 protected DSP/drum/LCD function changed '+sig)
    # Changing only the capture legend MUST NOT erase VPEK/HPEK/FMUS.
    if func(src,PERF_UI)!=old_perf_ui.replace('"HOLD 2-4 KEYS + SEL USER"',
                                                '"HOLD 2-6 KEYS + SEL USER"',1):
        raise SystemExit('STOP: Beta60 changed the inherited performance diagnostics footer')
    if func(src,ARP_DRIVE)!=old_drive or \
       func(src,b58.PRIOR_SIG)!=old_priority.replace(original_request,guarded_request,1) or \
       func(src,ARP_CONTROLS)!=old_perf_controls.replace(
           'bb49_mode=(uint8_t)(n%4);bb49_perf_reset();',
           'bb49_mode=(uint8_t)(n%4);bb49_perf_reset();bb48_drive(fm1_in.notes&BB49_MASK);',1):
        raise SystemExit('STOP: Beta60 unexpected ARP behaviour change')
    if not (src.index('#define BB60_SEQ_VOICES 6u') <
            src.index('_Static_assert(BB60_SEQ_VOICES==BB55_POLY_VOICES') and
            src.index('#define BB60_SEQ_VOICES 6u') <
            src.index('static uint8_t bb48_record_active[BB60_SEQ_VOICES]') <
            src.index('static uint32_t bb48_record_begin[BB60_SEQ_VOICES]')):
        raise SystemExit('STOP: Beta60 C declaration ordering regressed')
    validate_source(src)
    return src


def validate_source(src):
    if src.count('"FM SIX NOTE CHORD SEQ 965"')!=1 or src.count(PRODUCT)<1 or 'FM-1_964' in src:
        raise SystemExit('STOP: Beta60 feature or product identity missing')
    for old,new in PROMOTE:
        if old in src or src.count(new)!=1:raise SystemExit('STOP: Beta60 marker promotion '+new)
    for x in ('#define BB60_SEQ_VOICES 6u', '_Static_assert(BB60_SEQ_VOICES==BB55_POLY_VOICES',
              'if(count<6u)bb49_user_intervals[count++]=(int8_t)(i-root);',
              'bb60_six_lowest(bb49_chord_pool(physical))',
              '"HOLD 2-6 KEYS + SEL USER"','"FM POLY6"',
              'bb60_store_note(step,event)', 'bb60_gate_set(step,slot,dt)',
              'bb60_note_at(step,n)','for(n=0u;n<BB60_SEQ_VOICES;n++)',
              'bb60_undo_note[j][s]=bb60_note[j][s]',
              'bb60_note[j][s]=bb60_undo_note[j][s]',
              'bb60_q_note[j][q]=bb60_note[j][s]',
              'bb60_note[j][s]=bb60_q_note[j][s]',
              'physical|((bb49_mode==3u && bb49_physical)?0u:sequenced)',
              'bb48_drive(fm1_in.notes&BB49_MASK);'):
        if x not in src:raise SystemExit('STOP: Beta60 new FM six-note feature missing '+x)
    if func(src,PERF_MAP).count('bb60_six_lowest(bb49_chord_pool(physical))')!=1 or \
       func(src,CHORD_RECORD).count('bb60_six_lowest(bb49_chord_pool(physical))')!=1:
        raise SystemExit('STOP: Beta60 live and recorded CHORD routing differs')
    if func(src,RECORD_PRESS).count('bb60_note_at(step,slot)')!=1:
        raise SystemExit('STOP: Beta60 independent record-slot lookup missing')
    if func(src,RECORD_FINISH).count('bb60_gate_set(step,slot,dt);')!=1:
        raise SystemExit('STOP: Beta60 independent note gate recording missing')
    if 'bb49_two_lowest(bb49_chord_pool(physical))' in func(src,CHORD_RECORD):
        raise SystemExit('STOP: Beta60 old 2-note recording cap still active')
    if 'bb56_four_lowest(bb49_chord_pool(physical))' in func(src,PERF_MAP):
        raise SystemExit('STOP: Beta60 old 4-note chord cap still active')
    ui=func(src,PERF_UI)
    for diagnostic in ('"VPEK"','"HPEK"','"FMUS"',
                       'bb591_drawn_active=bb59_peak_active;',
                       'bb591_drawn_held=bb59_peak_held;',
                       'bb591_drawn_us=bb_fm_peak_us;'):
        if ui.count(diagnostic)!=1:
            raise SystemExit('STOP: Beta60 inherited six-voice diagnostic footer altered '+diagnostic)
    if '"CHORD 4 VOICE / SEQ REC 2"' in ui:
        raise SystemExit('STOP: Beta60 obsolete performance capability label was restored')
    b591.require_current_lcd_guard(src)

_previous_materialise=base.SEED['materialise_beta43']
def materialise_beta60():
    hashes=_previous_materialise() # full Beta591 chain, incl bank/seed safety
    path=base.GEN/'bboy_beta43.c'
    src=patch_source(path.read_text());path.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta60

# Change expected product in inherited post-link gate; do not alter opcodes,
# architecture/resource checks, or permitted flash-write geometry.
_original_build=base.SEED['build_app']
code=_original_build.__code__;const=list(code.co_consts);hits=[]
for i,v in enumerate(const):
    if type(v) is bytes and v==b'FM-1_964':hits.append((i,None))
    elif type(v) is tuple:
        hits.extend((i,j) for j,x in enumerate(v) if type(x) is bytes and x==b'FM-1_964')
if len(hits)!=1 or 'required_markers' not in code.co_varnames:
    raise SystemExit('STOP: Beta60 inherited product-link gate mismatch')
i,j=hits[0]
if j is None:const[i]=b'FM-1_965'
else:
    a=list(const[i]);a[j]=b'FM-1_965';const[i]=tuple(a)
newcode=code.replace(co_consts=tuple(const))
if (newcode.co_code!=code.co_code or newcode.co_names!=code.co_names or
    newcode.co_varnames!=code.co_varnames):
    raise SystemExit('STOP: Beta60 changed inherited link validation opcodes')
fn=FunctionType(newcode,_original_build.__globals__,_original_build.__name__,
                _original_build.__defaults__,_original_build.__closure__)
fn.__kwdefaults__=_original_build.__kwdefaults__
base.SEED['build_app']=fn

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args();raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: wrong official pinned V15 firmware')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: pinned JieLi cross-toolchain unavailable')
    app,meta=base.SEED['build_app']()
    src=(base.GEN/'bboy_beta43.c').read_text();validate_source(src)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for guard in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if guard not in core:raise SystemExit('STOP: inherited MSFA DSP guard missing '+guard)
    if b59.b56.b54._verified54 is None or app.count(b59.b56.b54._verified54)!=1:
        raise SystemExit('STOP: original 128 FM preset bank corrupted')
    if len(b59.b56.b53._encoded53)!=16:
        raise SystemExit('STOP: original 16-sample drum bank invalid')
    for x in b59.b56.b53._encoded53:
        if app.count(x['coded'])!=1:raise SystemExit('STOP: drum bank changed '+x['file'])
    for x in base.SOURCE_BANK():
        if app.count(x['encoded'])!=1:raise SystemExit('STOP: A/B/C sample changed '+x['letter'])
    for voice in b59.b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(voice)!=1:raise SystemExit('STOP: FM preset changed')
    required=(b'BBOY STARTUP 965',b'SEQ DESKTOP PARITY 965',
              b'FM PERFORMANCE CHORD ARP 965',b'FM VOICE PRIORITY CLEAR 965',
              b'FM SIX VOICE SAFE DSP 965',b'FM USER CHORD SIX 965',
              b'DRUM LANE REC SAFE 965',b'FM SIX VOICE CPU TEST 965',
              b'FM SIX VOICE PEAK 965',b'FM DIAG LCD IDLE 965',
              b'FM SIX NOTE CHORD SEQ 965',b'FM FACTORY 128 VOICES 958',
              b'FM MONO SEQ RULES 957',b'BB01 SIXTEEN DRUMS 956',
              b'MIXER REAL FIVE BUS 956')
    for tag in required:
        if app.count(tag)!=1:raise SystemExit('STOP: linked feature missing '+repr(tag))
    for tag in (b'BETA 4.3.2 FM-1_965',b'IDENTITY FM-1_965'):
        if app.count(tag)!=1:raise SystemExit('STOP: linked identity missing '+repr(tag))
    if app.count(b'FM-1_965')!=2 or b'FM-1_964' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: stale identity or unsafe boot mailbox')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:raise SystemExit('STOP: app slot reserve exceeded')
    if meta['ram_data_bss']>MAX_RAM_DATA or meta['ram_text']>MAX_RAM_FAST:
        raise SystemExit('STOP: Beta60 RAM resource budget exceeded')
    pkg,info=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta60.fwsc';out.write_bytes(pkg)
    pf=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
                      capture_output=True,text=True,cwd=ROOT)
    (base.BUILD/'Beta60_Preflight.txt').write_text(pf.stdout)
    if pf.returncode:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: Beta60 boot/flash preflight rejected')
    report=[
      'B-BOY BETA 6.0 -- SIX-NOTE USER CHORD + SIX-NOTE FM SEQUENCER',
      '='*66,'',f'Candidate: {out}',f'Identity: {PRODUCT}',
      f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(pkg)}',
      f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',
      f'Free app tail: {free}',f'RAM data+bss: {meta["ram_data_bss"]} / {MAX_RAM_DATA}',
      f'RAM flash code: {meta["ram_text"]} / {MAX_RAM_FAST}',
      f'Entry point: 0x{meta["entry"]:08X}',
      f'Stock SHA256: {info["stock_sha256"]}',f'SLOOP HAL: {meta["sloop_commit"]}',
      'LIVE USER CHORD: capture/play up to six distinct pitches',
      'FM SEQ: six events per step; independent recorded held-note gate lengths',
      'FM TOOLS: clear, undo, quantize, half, double retain all six note slots',
      'ARP FIX: held ARP suppresses stored chord, preserving Beta50 priority allocator',
      'ARP SWITCH: immediate voice reroute on K1 mode change, no pre-roll chord',
      'RETAINED: Beta591 six-voice DSP / CPU meters / LCD idle refresh',
      'RETAINED: Beta57 selected drum lane Replace, 16 pads, five-bus mixer',
      'RETAINED: stock bootloader, USB recovery, updater and flash partitions',
      'CAUTION: six-note seq and USER chords NOT YET HARDWARE VERIFIED',
      'CANDIDATE ONLY: independent binary+report audit required BEFORE FLASH',
    ]
    (base.BUILD/'Beta60_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pf.stdout);print('Candidate:',out)
    print('Upload firmware + Beta60_Build_Report.txt + Beta60_Preflight.txt BEFORE FLASH')

if __name__=='__main__':main()
