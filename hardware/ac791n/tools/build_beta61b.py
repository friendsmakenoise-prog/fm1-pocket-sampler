#!/usr/bin/env python3
'''B-Boy Beta 6.1B: extended CHORD/ARP MIDI pitches and live DR loop resize.
Conservative overlay on physically verified Beta61A (FM-1_966).
The 27-key physical scanner and six-voice DSP remain unchanged. Generated high
notes use unoccupied logical tokens with explicit MIDI note-on/note-off pitch
snapshots. Recorded chord steps carry actual MIDI pitch as metadata.
Drum HALF/DOUBLE queues to a 384-tick (bar) boundary while transport runs.
'''
from __future__ import annotations
import argparse, hashlib, importlib.util, subprocess, sys
from pathlib import Path
from types import FunctionType
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
P61=HERE/'build_beta61a.py'
if not P61.is_file():raise SystemExit('STOP: require Beta61A verified source overlay')
spec=importlib.util.spec_from_file_location('bboy_beta61a_ext_parent',P61)
b61=importlib.util.module_from_spec(spec);spec.loader.exec_module(b61)
b60=b61.b60
b59=b61.b59
b58=b61.b58
b591=b61.b591
base=b61.base
PRODUCT='FM-1_967'
MIN_FREE_APP=b61.MIN_FREE_APP
MAX_RAM_DATA=b61.MAX_RAM_DATA
MAX_RAM_FAST=b61.MAX_RAM_FAST
assert len(PRODUCT)==8
PROMOTE=tuple((old,old.replace('966"','967"')) for old in (
 '"BBOY STARTUP 966"','"SEQ DESKTOP PARITY 966"','"FM PERFORMANCE CHORD ARP 966"',
 '"FM VOICE PRIORITY CLEAR 966"','"FM SIX VOICE SAFE DSP 966"',
 '"FM USER CHORD SIX 966"','"DRUM LANE REC SAFE 966"','"FM SIX VOICE CPU TEST 966"',
 '"FM SIX VOICE PEAK 966"','"FM DIAG LCD IDLE 966"',
 '"FM SIX NOTE CHORD SEQ 966"','"FM OCTAVE LIVE MIDI 966"'))

CHORD_BITS='static uint32_t bb49_chord_bits(uint32_t root)'
CHORD_POOL='static uint32_t bb49_chord_pool(uint32_t physical)'
CHORD_MAP=b60.PERF_MAP
CHORD_REC=b60.CHORD_RECORD
ARP_TICK='static __attribute__((noinline,used)) void bb49_process_tick(uint32_t tick)'
ARP_LOCAL='static void bb49_service_local(uint32_t now)'
ARP_PICK='static uint32_t bb49_pick_arp(uint32_t pool)'
NOTE_PITCH='static uint8_t bb61_note_on_pitch(uint32_t k)'
OCT_CAPTURE='static void bb61_capture_octave(uint32_t step,uint32_t key)'
STEP=b60.STEP_PLAY
SEQ_TICK='static __attribute__((noinline,used)) void bb440_dispatch_tick(uint32_t tick)'
LENGTH=b60.LENGTH
DRUM_HALF='static void bb52_half_double(uint32_t tool)'
DRUM_DISPATCH='static void bb52_dispatch_tick(uint32_t tick)'
UNDO_SAVE=b60.UNDO_SAVE
UNDO_RESTORE=b60.UNDO_RESTORE
SEQ_CLEAR=b60.SEQ_CLEAR
QUANT=b60.QUANTISE
SEQ_INIT=b60.SEQ_INIT
DR_CLEAR=b60.DR_CLEAR
POLY=b58.ALLOC_SIG

STATE=r'''/* B-BOY 6.1B: 27 physical keys, SIX distinct MIDI pitches, no heap. */
static const char BB62_MARKER[] __attribute__((used))="EXT FM PITCH LIVE DR RESIZE 967";
static uint8_t bb49_mode; /* matches inherited Beta54 tentative declaration */
static uint32_t bb49_physical; /* matching later tentative definition */
static uint8_t bb62_virtual_midi[27u],bb62_seq_active_midi[27u];
static uint32_t bb62_virtual_mask,bb62_retrigger;
static uint8_t bb62_seq_midi[6u][64u];
static uint8_t bb62_undo_midi[6u][64u];
static uint8_t bb62_q_midi[6u][64u];
static uint8_t bb62_resize_pending; /* 0 none, 1 half, 2 double */
static uint8_t bb62_print_midi[256u],bb62_print_undo_midi[256u];
static void bb62_apply_drum_resize(uint32_t tick); /* defined beside BB52 engine */
static uint8_t bb62_clip_midi(int32_t m)
{
    if(m<1)return 1u;
    if(m>127)return 127u;
    return (uint8_t)m;
}
static uint8_t bb62_live_midi(uint32_t id)
{
    if(id>=27u)return 60u;
    if((bb49_mode==2u || bb49_mode==3u) &&
       (bb62_virtual_mask&(1u<<id)))return bb62_virtual_midi[id];
    return bb62_clip_midi(53+(int32_t)id+12*(int32_t)bb61_live_octave);
}
'''
# Matching tentative declarations are deliberately included: Beta61A inserts
# STATE near bb_voice, before the later Beta54 and Beta49 declarations.
# Beta61A itself defines bb61_live_octave before this insertion.

EXPAND=r'''/* Build six musical pitches, then map them to stable 0..26 voice tokens.
 * Note IDs are not pitches: overflowing tones get spare logical IDs, while
 * bb62_virtual_midi carries the true MIDI note for the existing DSP slots.
 * Physical roots are reserved to avoid a high chord stealing its own trigger.
 */
static uint32_t bb62_expand_chord(uint32_t physical)
{
    static const uint8_t counts[9]={1u,3u,3u,4u,4u,4u,3u,3u,2u};
    static const int8_t shapes[9][4]={{0,0,0,0},{0,4,7,0},{0,3,7,0},
      {0,4,7,10},{0,4,7,11},{0,3,7,10},{0,2,7,0},
      {0,5,7,0},{0,12,0,0}};
    int16_t tones[BB60_SEQ_VOICES],midi[BB60_SEQ_VOICES];
    uint8_t ids[BB60_SEQ_VOICES];
    uint32_t roots=physical&BB49_MASK,r,i,j,n=0u,result=0u,reserved=roots;
    uint32_t oldmask=bb62_virtual_mask;
    uint8_t oldmidi[27u];
    for(i=0u;i<27u;i++)oldmidi[i]=bb62_virtual_midi[i];
    for(r=0u;r<27u;r++)if(roots&(1u<<r)){
        uint32_t count=bb49_chord==9u?bb49_user_count:counts[bb49_chord%9u];
        for(i=0u;i<count;i++){
            int32_t t=(int32_t)r+(bb49_chord==9u?(int32_t)bb49_user_intervals[i]
                  :(int32_t)shapes[bb49_chord%9u][i]);
            int32_t m=53+t+12*(int32_t)bb61_live_octave;
            if(t<0 || m<1 || m>127)continue;
            for(j=0u;j<n;j++)if(midi[j]==m)break;
            if(j<n)continue;
            /* Maintain sorted lowest six musical pitches without a heap. */
            if(n==BB60_SEQ_VOICES && m>=midi[n-1u])continue;
            if(n<BB60_SEQ_VOICES)n++;
            for(j=n-1u;j>0u && midi[j-1u]>m;j--){midi[j]=midi[j-1u];tones[j]=tones[j-1u];}
            midi[j]=(int16_t)m;tones[j]=(int16_t)t;
        }
    }
    /* First allocate natural tokens; high pitches only receive UNUSED IDs. */
    for(i=0u;i<n;i++){
        int32_t t=tones[i];
        ids[i]=0xFFu;
        if(t<27 && !(result&(1u<<(uint32_t)t))){
            ids[i]=(uint8_t)t;result|=1u<<(uint32_t)t;
        }
    }
    for(i=0u;i<n;i++)if(ids[i]==0xFFu){
        for(j=0u;j<27u;j++)if(!(reserved&(1u<<j)) && !(result&(1u<<j)))break;
        if(j==27u)continue;
        ids[i]=(uint8_t)j;result|=1u<<j;
    }
    bb62_virtual_mask=0u;
    for(i=0u;i<n;i++)if(ids[i]<27u){
        uint32_t id=(uint32_t)ids[i];uint8_t target=(uint8_t)midi[i];
        /* Mark virtual notes AND remapped octaves, even for natural IDs. */
        bb62_virtual_mask|=1u<<id;
        if((oldmask&(1u<<id)) && oldmidi[id]!=target)bb62_retrigger|=1u<<id;
        bb62_virtual_midi[id]=target;
    }
    return result;
}
'''

RESIZE=r'''/* Queue during PLAY; commit exactly on the NEXT 384-tick bar boundary.
 * The drum PPQN dispatcher is called after this hook, so there are no
 * half-updated hit arrays or missing downbeats. A pending action is never
 * applied during count-in; PLAY stop cancels it on the next idle service.
 */
static void bb62_apply_drum_resize(uint32_t tick)
{
    uint32_t tool;
    if(!bb62_resize_pending)return;
    if(!bb430_seq_running || bb440_countin_active){bb62_resize_pending=0u;return;}
    if((tick%BB52_TICKS_BAR)!=0u)return;
    tool=bb62_resize_pending==1u?BB440_TOOL_HALF:BB440_TOOL_DOUBLE;
    bb62_resize_pending=0u;
    bb52_half_double(tool);
}
'''

def func(src,sig):return b61.func(src,sig)
def edit(src,sig,old,new,label):return b61.edit(src,sig,old,new,'6.1B '+label)
def once(src,old,new,label):return b61.once(src,old,new,'6.1B '+label)
def add_before(src,sig,insert,label):
    f=func(src,sig)
    return once(src,f,insert.rstrip()+'\n'+f,label)

def patch_source(src):
    b61.validate_source(src)
    if PRODUCT in src or 'EXT FM PITCH LIVE DR RESIZE 967' in src:
        raise SystemExit('STOP: Beta61B duplicate overlay')
    keep=(b58.RENDER_SIG,b58.AUDIO_STOP,b58.PRIOR_SIG,
          'static __attribute__((noinline,used)) void bb_audio_service(void)',
          'static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)',
          b58.DRUM_TAKE,b58.DRUM_WAIT,b58.DRUM_DISPATCH,
          b60.ARP_DRIVE)
    protected={sig:func(src,sig) for sig in keep}
    # State is located before bb61_note_on_pitch, but after Beta61A's
    # early bb49_mode tentative declaration. The helper only starts after
    # bb61_live_octave has been defined.
    src=once(src,NOTE_PITCH,STATE.rstrip()+'\n'+NOTE_PITCH,'early virtual pitch state')
    # Substitute the MIDI key snapshot, preserving the original allocator,
    # note-off matching and voice DSP. Sequenced MIDI snapshots win over live.
    src=edit(src,NOTE_PITCH,
        '    midi=53+(int32_t)k+12*octave;',
        '''    midi=53+(int32_t)k+12*octave;
    if((bb49_mode==2u || bb49_mode==3u) && bb49_physical &&
       (bb62_virtual_mask&(1u<<k)))midi=(int32_t)bb62_virtual_midi[k];
    else if((bb48_seq_mask&(1u<<k)) && bb62_seq_active_midi[k])
        midi=(int32_t)bb62_seq_active_midi[k];''',
        'true MIDI pitch for virtual live/recorded keys')
    src=add_before(src,CHORD_POOL,EXPAND,'bounded six-pitch chord expander')
    src=edit(src,CHORD_MAP,
             'bb60_six_lowest(bb49_chord_pool(physical))',
             'bb62_expand_chord(physical)','live extended chord notes')
    src=edit(src,CHORD_REC,
             'bb60_six_lowest(bb49_chord_pool(physical))',
             'bb62_expand_chord(physical)','record extended chord tones')
    src=edit(src,ARP_TICK,'pool=bb49_chord_pool(bb49_physical);',
             'pool=bb62_expand_chord(bb49_physical);',
             'ARP high notes generated before picking')
    src=edit(src,ARP_LOCAL,'pool=bb49_chord_pool(bb49_physical);',
             'pool=bb62_expand_chord(bb49_physical);',
             'stopped ARP includes high notes')
    # Original ARP iterates 27 logical tokens in ascending order. Sort tokens
    # by actual MIDI pitch, including virtual overflows, for musical UP/DOWN.
    src=edit(src,ARP_PICK,
        'for(k=0u;k<BB49_NOTES;k++)if(pool&(1u<<k))keys[count++]=k;',
        '''for(k=0u;k<BB49_NOTES;k++)if(pool&(1u<<k))keys[count++]=k;
    for(k=1u;k<count;k++){
        uint32_t v=keys[k],j=k;
        while(j>0u && bb62_live_midi(keys[j-1u])>bb62_live_midi(v)){
            keys[j]=keys[j-1u];j--;
        }
        keys[j]=v;
    }''','ARP sort by real pitch, not surrogate token')
    # When a held chord changes roots but reuses the same overflow token,
    # release and re-trigger that ONLY note. Do not voice-steal other notes.
    src=edit(src,POLY,
             'uint32_t i,k,press=notes&~bb47_poly_prev_notes;',
             '''uint32_t i,k,press,reroute=bb62_retrigger&notes;
    for(i=0u;i<BB55_POLY_VOICES;i++)if(bb55_key[i]<27u &&
       (reroute&(1u<<bb55_key[i]))){
        if(i==0u)bb_fm_note_off_key(bb55_key[i]);
        else bb_msfa_voice_keyup(bb55_voice[i]);
        bb55_key[i]=255u;bb55_release_epoch[i]=++bb55_epoch;
    }
    bb47_poly_prev_notes&=~reroute;
    bb62_retrigger=0u;
    press=notes&~bb47_poly_prev_notes;''',
             'retune virtual note token without stuck old pitch')
    # Capture the exact MIDI note alongside the inherited 6 note slots.
    src=edit(src,OCT_CAPTURE,
        'bb61_seq_octave[i][step]=bb61_live_octave;return;',
        '''bb61_seq_octave[i][step]=bb61_live_octave;
        bb62_seq_midi[i][step]=bb62_live_midi(key);return;''',
        'record true pitch sidecar')
    src=edit(src,STEP,
        'bb61_seq_key_octave[k]=bb61_seq_octave[n][step];',
        'bb61_seq_key_octave[k]=bb61_seq_octave[n][step];\n'
        '        bb62_seq_active_midi[k]=bb62_seq_midi[n][step];',
        'playback restores actual note pitch regardless of live octave')
    # Mirrors every inherited octave snapshot, quantiser, tool and clear.
    slots=(
      (DR_CLEAR,'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_seq_octave[k][s]=0;',
       'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_seq_octave[k][s]=0;bb62_seq_midi[k][s]=0;}','FM clear true pitch'),
      (UNDO_SAVE,'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_undo_octave[k][s]=bb61_seq_octave[k][s];',
       'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_undo_octave[k][s]=bb61_seq_octave[k][s];bb62_undo_midi[k][s]=bb62_seq_midi[k][s];}','undo captured MIDI'),
      (UNDO_RESTORE,'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_seq_octave[k][s]=bb61_undo_octave[k][s];',
       'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_seq_octave[k][s]=bb61_undo_octave[k][s];bb62_seq_midi[k][s]=bb62_undo_midi[k][s];}','undo restores MIDI'),
      (SEQ_CLEAR,'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_seq_octave[k][step]=0;',
       'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_seq_octave[k][step]=0;bb62_seq_midi[k][step]=0;}','clear FM step MIDI'),
      (QUANT,'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_q_octave[k][s]=0;',
       'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_q_octave[k][s]=0;bb62_q_midi[k][s]=0;}','quant scratch MIDI'),
      (QUANT,'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_q_octave[k][q]=bb61_seq_octave[k][s];',
       'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_q_octave[k][q]=bb61_seq_octave[k][s];bb62_q_midi[k][q]=bb62_seq_midi[k][s];}','quant relocate MIDI'),
      (QUANT,'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_seq_octave[k][s]=bb61_q_octave[k][s];',
       'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_seq_octave[k][s]=bb61_q_octave[k][s];bb62_seq_midi[k][s]=bb62_q_midi[k][s];}','quant commit MIDI'),
      (LENGTH,'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_seq_octave[k][s]=0;',
       'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_seq_octave[k][s]=0;bb62_seq_midi[k][s]=0;}','half FM notes MIDI'),
      (LENGTH,'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_seq_octave[k][len+s]=bb61_seq_octave[k][s];',
       'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_seq_octave[k][len+s]=bb61_seq_octave[k][s];bb62_seq_midi[k][len+s]=bb62_seq_midi[k][s];}','double FM notes MIDI'),
      (SEQ_INIT,'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_seq_octave[k][s]=0;',
       'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_seq_octave[k][s]=0;bb62_seq_midi[k][s]=0;}','init MIDI sidecars')
    )
    for sig,old,new,label in slots:src=edit(src,sig,old,new,label)
    # PRINTed ARP events have a separate 256-entry timestamp lane. Persist the
    # actual MIDI pitch alongside that lane, including step clear / length /
    # undo, so high printed ARP tones are not replayed as surrogate pitches.
    src=edit(src,'static void bb49_print_note(uint32_t tick,uint32_t key,uint32_t rate)',
        'bb49_print[i].key=(uint8_t)key;bb49_print[i].gate=(uint8_t)gate_ticks;return;',
        'bb49_print[i].key=(uint8_t)key;bb49_print[i].gate=(uint8_t)gate_ticks;'
        'bb62_print_midi[i]=bb62_live_midi(key);return;',
        'overwrite PRINT note records its high MIDI pitch')
    src=edit(src,'static void bb49_print_note(uint32_t tick,uint32_t key,uint32_t rate)',
        'bb49_print[bb49_print_count].key=(uint8_t)key;',
        'bb49_print[bb49_print_count].key=(uint8_t)key;'
        'bb62_print_midi[bb49_print_count]=bb62_live_midi(key);',
        'new PRINT note stores MIDI pitch')
    src=edit(src,ARP_TICK,
        'bb48_seq_mask|=1u<<key;\n            bb48_seq_off_tick[key]=tick+(uint32_t)bb49_print[i].gate;',
        'bb62_seq_active_midi[key]=bb62_print_midi[i];\n            bb48_seq_mask|=1u<<key;\n'
        '            bb48_seq_off_tick[key]=tick+(uint32_t)bb49_print[i].gate;',
        'printed arp playback pitch')
    src=edit(src,'static void bb49_print_capture_undo(void)',
        'for(i=0u;i<bb49_print_count;i++)bb49_print_undo[i]=bb49_print[i];',
        'for(i=0u;i<bb49_print_count;i++){bb49_print_undo[i]=bb49_print[i];'
        'bb62_print_undo_midi[i]=bb62_print_midi[i];}',
        'arp print undo pitch capture')
    src=edit(src,'static void bb49_print_restore_undo(void)',
        'for(i=0u;i<bb49_print_count;i++)bb49_print[i]=bb49_print_undo[i];',
        'for(i=0u;i<bb49_print_count;i++){bb49_print[i]=bb49_print_undo[i];'
        'bb62_print_midi[i]=bb62_print_undo_midi[i];}',
        'arp print undo pitch restore')
    src=edit(src,'static void bb49_print_step_clear(uint32_t step)',
        'if(delta>=duration)bb49_print[j++]=bb49_print[i];',
        'if(delta>=duration){bb49_print[j]=bb49_print[i];bb62_print_midi[j]=bb62_print_midi[i];j++;}',
        'arp print clear pitch compaction')
    src=edit(src,'static void bb49_print_resize(uint32_t old_period,uint32_t new_period,uint32_t doubling)',
        'bb49_print[original+i]=bb49_print[i];',
        'bb49_print[original+i]=bb49_print[i];bb62_print_midi[original+i]=bb62_print_midi[i];',
        'arp print double pitch copy')
    src=edit(src,'static void bb49_print_resize(uint32_t old_period,uint32_t new_period,uint32_t doubling)',
        'if(bb49_print[i].tick<new_period)bb49_print[j++]=bb49_print[i];',
        'if(bb49_print[i].tick<new_period){bb49_print[j]=bb49_print[i];'
        'bb62_print_midi[j]=bb62_print_midi[i];j++;}',
        'arp print half pitch copy')
    # GLO: accepted during PLAY even if REC/OVR is still active. Queue safely
    # for a BAR downbeat; never mutate BB52 timed lanes mid-PPQN dispatch.
    src=edit(src,LENGTH,
        '    if (t>=BB430_SEQ_TRACKS || bb440_recording_active || bb440_countin_active) return;',
        '''    if(t==BB430_TRACK_DR && bb430_seq_running && !bb440_countin_active &&
       (tool==BB440_TOOL_HALF || tool==BB440_TOOL_DOUBLE)){
        bb62_resize_pending=(uint8_t)(tool==BB440_TOOL_HALF?1u:2u);
        bb440_tools_open=0u;
        bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));return;
    }
    if (t>=BB430_SEQ_TRACKS || bb440_recording_active || bb440_countin_active) return;''',
        'defer playing drum length change to bar boundary')
    # clear pending request when global transport stops: existing note-offs untouched
    src=edit(src,'static __attribute__((noinline,used)) void bb430_seq_stop(void)',
             '    bb430_seq_running=0u;',
             '    bb62_resize_pending=0u; /* cancel pending request if transport stops */\n    bb430_seq_running=0u;',
             'cancel stale drum resize request at transport stop')
    src=edit(src,SEQ_TICK,'    bb52_dispatch_tick(tick);',
             '    bb62_apply_drum_resize(tick);\n    bb52_dispatch_tick(tick);',
             'execute deferred drum resize before tick dispatch')
    src=add_before(src,DRUM_DISPATCH,RESIZE,
                   'boundary dispatcher beside drum engine')
    src=edit(src,'static void bb52_render(uint16_t *px,uint32_t sy)',
             'bb903_text(px,sy,8,222,"K1 BAR K2 STEP K3 BPM K4 VEL",BB_DIM,1);',
             'bb903_text(px,sy,8,222,bb62_resize_pending?"RESIZE NEXT BAR"'
             ':"K1 BAR K2 STEP K3 BPM K4 VEL",'
             'bb62_resize_pending?BB_GREEN:BB_DIM,1);',
             'feedback pending drum resize without changing tools control')
    # The previously-safe prototype of bb62_apply_drum_resize resolves after
    # its definition; do not alter 96PPQN timebase or call it in audio IRQ.
    for old,new in PROMOTE:src=once(src,old,new,'feature identity promotion')
    count=src.count('FM-1_966')
    if count<1 or PRODUCT in src:raise SystemExit('STOP: Beta61B wrong product identity')
    src=src.replace('FM-1_966',PRODUCT)
    if src.count(PRODUCT)!=count:raise SystemExit('STOP: incomplete Beta61B product identity')
    for sig,old in protected.items():
        if func(src,sig)!=old:raise SystemExit('STOP: Beta61B protected DSP/boot/drive path changed '+sig)
    validate_source(src)
    return src


def validate_source(src):
    if src.count('"EXT FM PITCH LIVE DR RESIZE 967"')!=1 or 'FM-1_967' not in src or 'FM-1_966' in src:
        raise SystemExit('STOP: Beta61B missing feature or identity')
    for old,new in PROMOTE:
        if old in src or src.count(new)!=1:raise SystemExit('STOP: Beta61B identity marker mismatch '+new)
    gates=(
      'bb62_expand_chord(physical)', 'pool=bb62_expand_chord(bb49_physical);',
      'bb62_seq_active_midi[k]=bb62_seq_midi[n][step];',
      'bb62_seq_midi[i][step]=bb62_live_midi(key);',
      'bb62_undo_midi[k][s]=bb62_seq_midi[k][s]',
      'bb62_seq_midi[k][s]=bb62_undo_midi[k][s]',
      'bb62_q_midi[k][q]=bb62_seq_midi[k][s]',
      'bb62_seq_midi[k][s]=bb62_q_midi[k][s]',
      'bb62_resize_pending=(uint8_t)(tool==BB440_TOOL_HALF?1u:2u);',
      'bb62_apply_drum_resize(tick);',
      'bb52_half_double(tool);',
      '"VPEK"','"HPEK"','"FMUS"',
    )
    for v in gates:
        if v not in src:raise SystemExit('STOP: Beta61B missing '+v)
    # Every inserted second sidecar operation MUST be enclosed in the same
    # loop as its octave partner. This catches the 14 undeclared-k errors
    # observed in the first Beta61B Mac compile before running the toolchain.
    import re
    dangling=re.findall(
        r'for\s*\(\s*uint32_t\s+k\s*=\s*0u\s*;\s*k\s*<\s*BB60_SEQ_VOICES\s*;\s*k\+\+\s*\)\s*'
        r'bb61_\w+\[k\]\[[^]]+\]\s*=\s*[^;]+;\s*bb62_\w+\[k\]\[[^]]+\]',
        src)
    if dangling:
        raise SystemExit('STOP: Beta61B MIDI sidecar outside loop scope: '+dangling[0])
    paired=(
        'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_seq_octave[k][s]=0;bb62_seq_midi[k][s]=0;}',
        'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_undo_octave[k][s]=bb61_seq_octave[k][s];bb62_undo_midi[k][s]=bb62_seq_midi[k][s];}',
        'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_seq_octave[k][s]=bb61_undo_octave[k][s];bb62_seq_midi[k][s]=bb62_undo_midi[k][s];}',
        'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_seq_octave[k][step]=0;bb62_seq_midi[k][step]=0;}',
        'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_q_octave[k][s]=0;bb62_q_midi[k][s]=0;}',
        'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_q_octave[k][q]=bb61_seq_octave[k][s];bb62_q_midi[k][q]=bb62_seq_midi[k][s];}',
        'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_seq_octave[k][s]=bb61_q_octave[k][s];bb62_seq_midi[k][s]=bb62_q_midi[k][s];}',
        'for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++){bb61_seq_octave[k][len+s]=bb61_seq_octave[k][s];bb62_seq_midi[k][len+s]=bb62_seq_midi[k][s];}',
    )
    for item in paired:
        if item not in src:
            raise SystemExit('STOP: Beta61B missing braced metadata loop '+item)
    b591.require_current_lcd_guard(src)

_previous_materialise=base.SEED['materialise_beta43']
def materialise_beta61b():
    hashes=_previous_materialise()  # prior official stock and bank gates first
    path=base.GEN/'bboy_beta43.c';src=patch_source(path.read_text());path.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest();return hashes
base.SEED['materialise_beta43']=materialise_beta61b
_original_build=base.SEED['build_app']
code=_original_build.__code__;const=list(code.co_consts);hits=[]
for i,v in enumerate(const):
    if type(v) is bytes and v==b'FM-1_966':hits.append((i,None))
    elif type(v) is tuple:
        hits.extend((i,j) for j,x in enumerate(v) if type(x) is bytes and x==b'FM-1_966')
if len(hits)!=1 or 'required_markers' not in code.co_varnames:
    raise SystemExit('STOP: Beta61B inherited product-link gate mismatch')
i,j=hits[0]
if j is None:const[i]=b'FM-1_967'
else:
    a=list(const[i]);a[j]=b'FM-1_967';const[i]=tuple(a)
newcode=code.replace(co_consts=tuple(const))
if(newcode.co_code!=code.co_code or newcode.co_names!=code.co_names or
   newcode.co_varnames!=code.co_varnames):
    raise SystemExit('STOP: Beta61B changed inherited link-check opcodes')
fn=FunctionType(newcode,_original_build.__globals__,_original_build.__name__,
                _original_build.__defaults__,_original_build.__closure__)
fn.__kwdefaults__=_original_build.__kwdefaults__;base.SEED['build_app']=fn

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args();raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: expected pinned official V15 FM-1 firmware')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: pinned JieLi cross-toolchain unavailable')
    app,meta=base.SEED['build_app']()
    src=(base.GEN/'bboy_beta43.c').read_text();validate_source(src)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for tag in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if tag not in core:raise SystemExit('STOP: inherited FM DSP saturating guard changed')
    if b59.b56.b54._verified54 is None or app.count(b59.b56.b54._verified54)!=1:
        raise SystemExit('STOP: 128-preset FM bank corrupted')
    if len(b59.b56.b53._encoded53)!=16:raise SystemExit('STOP: 16-drum sample bank count changed')
    for x in b59.b56.b53._encoded53:
        if app.count(x['coded'])!=1:raise SystemExit('STOP: drum encoded payload '+x['file'])
    for x in base.SOURCE_BANK():
        if app.count(x['encoded'])!=1:raise SystemExit('STOP: A/B/C sample payload '+x['letter'])
    for voice in b59.b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(voice)!=1:raise SystemExit('STOP: factory preset content corrupted')
    tags=(b'BBOY STARTUP 967',b'SEQ DESKTOP PARITY 967',
      b'FM PERFORMANCE CHORD ARP 967',b'FM VOICE PRIORITY CLEAR 967',
      b'FM SIX VOICE SAFE DSP 967',b'FM USER CHORD SIX 967',
      b'DRUM LANE REC SAFE 967',b'FM SIX VOICE CPU TEST 967',
      b'FM SIX VOICE PEAK 967',b'FM DIAG LCD IDLE 967',
      b'FM SIX NOTE CHORD SEQ 967',b'FM OCTAVE LIVE MIDI 967',
      b'EXT FM PITCH LIVE DR RESIZE 967',b'FM FACTORY 128 VOICES 958',
      b'FM MONO SEQ RULES 957',b'BB01 SIXTEEN DRUMS 956',b'MIXER REAL FIVE BUS 956')
    for tag in tags:
        if app.count(tag)!=1:raise SystemExit('STOP: feature marker absent/duplicated '+repr(tag))
    for tag in (b'BETA 4.3.2 FM-1_967',b'IDENTITY FM-1_967'):
        if app.count(tag)!=1:raise SystemExit('STOP: linked app identity missing '+repr(tag))
    if app.count(b'FM-1_967')!=2 or b'FM-1_966' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: linked app identity or boot mailbox unsafe')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:raise SystemExit('STOP: app reserve exceeded')
    if meta['ram_data_bss']>MAX_RAM_DATA or meta['ram_text']>MAX_RAM_FAST:
        raise SystemExit('STOP: static RAM or fast RAM budget exceeded')
    pkg,info=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta61B.fwsc';out.write_bytes(pkg)
    pf=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
                      capture_output=True,text=True,cwd=ROOT)
    (base.BUILD/'Beta61B_Preflight.txt').write_text(pf.stdout)
    if pf.returncode:
        out.unlink(missing_ok=True);raise SystemExit('STOP: boot/flash preflight rejected')
    report=[
     'B-BOY BETA 6.1B -- EXTENDED CHORD/ARP MIDI PITCH + LIVE DRUM BAR RESIZE',
     '='*74,'',f'Candidate: {out}',f'Identity: {PRODUCT}',
     f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(pkg)}',
     f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',f'Free app tail: {free}',
     f'RAM data+bss: {meta["ram_data_bss"]} / {MAX_RAM_DATA}',
     f'RAM flash code: {meta["ram_text"]} / {MAX_RAM_FAST}',
     f'Entry point: 0x{meta["entry"]:08X}',f'Stock SHA256: {info["stock_sha256"]}',
     f'SLOOP HAL: {meta["sloop_commit"]}',
     'EXTENDED CHORD: 27 physical keys, six virtual sound identities with actual MIDI pitch',
     'ARP: high-root notes included, UP/DOWN order sorted by actual MIDI pitches',
     'SEQ: real MIDI pitch recorded for all 6 FM slots, preserved by clear/undo/quantize/length',
     'DRUM TOOLS: during PLAY, GLO HALF/DOUBLE queued and applied at next bar',
     'DRUM: existing eight individual lanes and timing/velocity arrays preserved',
     'RETAINED: six-voice FM DSP, sampler, VPEK/HPEK/FMUS, LCD safety, stock recovery',
     'CAUTION: extended pitch, ARP and live DRUM resize NOT YET HARDWARE VERIFIED',
     'CANDIDATE ONLY: independent firmware/report audit REQUIRED before flashing',
    ]
    (base.BUILD/'Beta61B_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pf.stdout);print('Candidate:',out)
    print('Upload firmware + Beta61B_Build_Report.txt + Beta61B_Preflight.txt BEFORE FLASH')
if __name__=='__main__':main()
