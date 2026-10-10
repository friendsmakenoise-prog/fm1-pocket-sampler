#!/usr/bin/env python3
'''B-Boy Beta 6.1A / FM-1_966: conservative octave-control pilot.

Synth / Synth Performance OCT +/-2 octaves. FM sequence captures octave
metadata per note and restores it at playback. This pilot deliberately does
NOT change the inherited 27-bit note identities/chord clipping behaviour.
It is not a true extended-chord fix. Strictly preserves DSP, drum, LCD, USB.
'''
from __future__ import annotations
import argparse, hashlib, importlib.util, re, subprocess, sys
from pathlib import Path
from types import FunctionType
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
P60=HERE/'build_beta60.py'
if not P60.exists():raise SystemExit('STOP: inherited hardware-tested Beta60 builder missing')
spec=importlib.util.spec_from_file_location('bboy_beta60_octave_parent',P60)
b60=importlib.util.module_from_spec(spec);spec.loader.exec_module(b60)
b591=b60.b591
b59=b60.b59
b58=b60.b58
base=b60.base
PRODUCT='FM-1_966'
MIN_FREE_APP=b60.MIN_FREE_APP
MAX_RAM_DATA=b60.MAX_RAM_DATA
MAX_RAM_FAST=b60.MAX_RAM_FAST
if len(PRODUCT)!=8:raise SystemExit('STOP: product identity length invalid')

PROMOTE=(
 ('"BBOY STARTUP 965"','"BBOY STARTUP 966"'),
 ('"SEQ DESKTOP PARITY 965"','"SEQ DESKTOP PARITY 966"'),
 ('"FM PERFORMANCE CHORD ARP 965"','"FM PERFORMANCE CHORD ARP 966"'),
 ('"FM VOICE PRIORITY CLEAR 965"','"FM VOICE PRIORITY CLEAR 966"'),
 ('"FM SIX VOICE SAFE DSP 965"','"FM SIX VOICE SAFE DSP 966"'),
 ('"FM USER CHORD SIX 965"','"FM USER CHORD SIX 966"'),
 ('"DRUM LANE REC SAFE 965"','"DRUM LANE REC SAFE 966"'),
 ('"FM SIX VOICE CPU TEST 965"','"FM SIX VOICE CPU TEST 966"'),
 ('"FM SIX VOICE PEAK 965"','"FM SIX VOICE PEAK 966"'),
 ('"FM DIAG LCD IDLE 965"','"FM DIAG LCD IDLE 966"'),
 ('"FM SIX NOTE CHORD SEQ 965"','"FM SIX NOTE CHORD SEQ 966"'),
)

POLY=b58.ALLOC_SIG
PRIMARY='static __attribute__((noinline,used)) void bb_fm_start_now(uint32_t key)'
LEGACY_ON='static __attribute__((noinline,used)) void bb_fm_note_on(uint32_t key)'
OFF_KEY='static __attribute__((noinline,used)) void bb_fm_note_off_key(uint32_t key)'
STEP=b60.STEP_PLAY
STORAGE=b60.STORAGE
BUTTON='static void bb430_handle_buttons(uint32_t notes)'
CLEAR=b60.DR_CLEAR
UNDO_SAVE=b60.UNDO_SAVE
UNDO_RESTORE=b60.UNDO_RESTORE
SEQ_CLEAR=b60.SEQ_CLEAR
QUANT=b60.QUANTISE
LENGTH=b60.LENGTH
INIT=b60.SEQ_INIT
SYNTH_UI='static void bb430_render_synth(uint16_t *px,uint32_t sy)'
PERF_UI=b60.PERF_UI

STATE=r'''/* Beta 6.1A: page-scoped octave pilot; retain 27 legacy note IDs. */
static const char BB61_MARKER[] __attribute__((used))="FM OCTAVE LIVE MIDI 966";
static uint32_t bb48_seq_mask; /* matching later tentative definition */
static int8_t bb61_live_octave;
static int8_t bb61_seq_octave[6u][64u];
static int8_t bb61_undo_octave[6u][64u];
static int8_t bb61_q_octave[6u][64u];
static int8_t bb61_seq_key_octave[27u];
static uint8_t bb61_key_midi[27u];
static uint8_t bb61_note_on_pitch(uint32_t k)
{
    int32_t octave,midi;
    if(k>=27u)return 60u;
    octave=(bb48_seq_mask&(1u<<k)) ? (int32_t)bb61_seq_key_octave[k]
                                       : (int32_t)bb61_live_octave;
    midi=53+(int32_t)k+12*octave;
    if(midi<0)midi=0;
    if(midi>127)midi=127;
    bb61_key_midi[k]=(uint8_t)midi;
    return (uint8_t)midi;
}
static const char *bb61_oct_label(void)
{
    static const char *const names[5]={"OCT DN2","OCT DN1","OCT 0","OCT UP1","OCT UP2"};
    return names[(uint32_t)((int32_t)bb61_live_octave+2)];
}
'''

# Append the octave metadata after the two-note inherited store has assigned
# which of the six slots owns this key. This uses note indexes as identities:
# a duplicate physical index in another octave in ONE step is not supported.
STORE_HELPER=r'''static void bb61_capture_octave(uint32_t step,uint32_t key)
{
    uint32_t i;
    if(step>=BB430_SEQ_STEPS||key>=27u)return;
    for(i=0u;i<BB60_SEQ_VOICES;i++)if(bb60_note_at(step,i)==key){
        bb61_seq_octave[i][step]=bb61_live_octave;return;
    }
}
'''


def func(src,sig):return b60.func(src,sig)
def edit(src,sig,old,new,label):return b60.edit(src,sig,old,new,'Beta61 '+label)
def once(src,old,new,label):return b60.once(src,old,new,'Beta61 '+label)

def append_func(src,sig,body,label):
    old=func(src,sig)
    if not old.endswith('}') or '}' not in old:raise SystemExit('STOP: Beta61 '+label+' malformed function')
    return once(src,old,old[:-1]+'\n'+body+'\n}',label)

def patch_source(src:str)->str:
    b60.validate_source(src)
    if 'FM OCTAVE LIVE MIDI 966' in src or PRODUCT in src:raise SystemExit('STOP: Beta61 source already patched')
    # Protect all audio render, DMA, boot, FM allocator priority and DRUM
    # functions, ensuring any differences are confined to note pitch and UI.
    protect=(b58.RENDER_SIG,b58.PRIOR_SIG,b58.AUDIO_STOP,
             'static __attribute__((noinline,used)) void bb_audio_service(void)',
             'static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)',
             b58.DRUM_TAKE,b58.DRUM_WAIT,b58.DRUM_DISPATCH,
             'static __attribute__((noinline,used)) void bb430_seq_stop(void)',
             b60.ARP_DRIVE,b60.PERF_MAP,b60.CHORD_RECORD)
    keep={sig:func(src,sig) for sig in protect}
    # State and pitch helper must exist BEFORE earliest poly/mono note-on.
    src=once(src,'static bb_msfa_voice_t bb_voice;',
             'static bb_msfa_voice_t bb_voice;\n'+STATE.rstrip(), 'early octave and per-note metadata')
    # Live and recorded starts share precisely the same MIDI conversion.
    src=edit(src,POLY,'if(pick==0u)bb_fm_start_now(k);',
             'bb61_note_on_pitch(k);\n        if(pick==0u)bb_fm_start_now(k);',
             'each allocated voice takes a stable MIDI pitch')
    src=edit(src,POLY,'(uint8_t)(53u+k),100u','bb61_key_midi[k],100u',
             'additional FM voices use snapped MIDI pitch')
    src=edit(src,PRIMARY,'(uint8_t)(53u + key)', 'bb61_key_midi[key]',
             'primary FM voice uses snapped MIDI pitch')
    src=edit(src,OFF_KEY,'(uint8_t)(53u + key)','bb61_key_midi[key]',
             'primary note-off compares against note-on pitch')
    # Legacy mono path, used by older routes, must also start with a coherent
    # pitch snapshot. Do not leave its off-check dependent on a zeroed byte.
    src=edit(src,LEGACY_ON,'    if (key >= 27u) return;',
             '    if (key >= 27u) return;\n    bb61_note_on_pitch(key);',
             'legacy note-on tracks its pitch')
    # In the original beta3 source this function can still call msfa directly.
    # If it has a literal 53+key, substitute the same stable MIDI snapshot.
    legacy=func(src,LEGACY_ON)
    if '(uint8_t)(53u + key)' in legacy:
        src=edit(src,LEGACY_ON,'(uint8_t)(53u + key)','bb61_key_midi[key]',
                 'legacy actual MSFA initializer')
    # The per-step metadata travels alongside the existing six-note sidecars.
    src=once(src,'static void bb440_store_event(uint32_t track,uint32_t step,uint32_t event,uint32_t local,uint32_t free_timing)',
             STORE_HELPER+'\nstatic void bb440_store_event(uint32_t track,uint32_t step,uint32_t event,uint32_t local,uint32_t free_timing)',
             'early 6-slot octave capture helper')
    src=edit(src,STORAGE,'if(track==BB430_TRACK_FM){if(!bb60_store_note(step,event))return;}',
             'if(track==BB430_TRACK_FM){if(!bb60_store_note(step,event))return;bb61_capture_octave(step,event);}',
             'record octave per note event')
    # Snap octave to active sequencer note BEFORE setting its active mask.
    src=edit(src,STEP,'bb48_seq_off_tick[k]=abs_tick+d;',
             'bb61_seq_key_octave[k]=bb61_seq_octave[n][step];\n        bb48_seq_off_tick[k]=abs_tick+d;',
             'replay exact recorded MIDI octave')
    # The only four supported mode controls on SYNTH now share octave offset.
    new_buttons=r'''    if(bb430_page==BB430_PAGE_SYNTH){
        int32_t change=0;
        if(p&(1u<<BB40_BTN_OCT_DOWN))change=-1;
        if(p&(1u<<FM1_BTN_OCT_UP))change=1;
        if(change){
            int32_t next=(int32_t)bb61_live_octave+change;
            fm1_in.pressed&=~((1u<<BB40_BTN_OCT_DOWN)|(1u<<FM1_BTN_OCT_UP));
            if(next < -2)next=-2;
            if(next > 2)next=2;
            if(next!=(int32_t)bb61_live_octave){
                bb61_live_octave=(int8_t)next;
                if(!bb430_seq_running && !bb440_countin_active){
                    bb47_poly_all_off(0u);
                    bb48_drive(notes&BB49_MASK);
                }
                bb430_mark_page();
            }
        }
    }
'''
    src=edit(src,BUTTON,'    if(bb430_page==BB430_PAGE_SYNTH){',new_buttons+'    if(bb430_page==BB430_PAGE_SYNTH){',
             'Synth and Performance octave buttons (never alter SEQ controls)')
    # Add metadata to existing operations. No alternative sequence logic.
    src=edit(src,CLEAR,'if(track==BB430_TRACK_FM)bb49_print_clear();',
             'if(track==BB430_TRACK_FM){bb49_print_clear();\n'
             '        for(uint32_t s=0u;s<BB430_SEQ_STEPS;s++)for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_seq_octave[k][s]=0;\n'
             '    }','clear octave metadata with FM track')
    # Store 6 metadata slots just after the two-note undo gate snapshot.
    src=edit(src,UNDO_SAVE,
             'bb48_undo_note2[s]=bb48_note2[s];bb48_undo_gate2[s]=bb48_gate2[s];',
             'bb48_undo_note2[s]=bb48_note2[s];bb48_undo_gate2[s]=bb48_gate2[s];\n'
             '            for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_undo_octave[k][s]=bb61_seq_octave[k][s];',
             'undo snapshot octave values')
    src=edit(src,UNDO_RESTORE,
             'bb48_note2[s]=bb48_undo_note2[s];bb48_gate2[s]=bb48_undo_gate2[s];',
             'bb48_note2[s]=bb48_undo_note2[s];bb48_gate2[s]=bb48_undo_gate2[s];\n'
             '            for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_seq_octave[k][s]=bb61_undo_octave[k][s];',
             'undo restores octave values')
    src=edit(src,SEQ_CLEAR,
             'bb48_note2[step]=BB48_NONE;bb48_gate2[step]=75u;',
             'bb48_note2[step]=BB48_NONE;bb48_gate2[step]=75u;\n'
             '        for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_seq_octave[k][step]=0;',
             'clear selected FM step octave values')
    src=edit(src,QUANT,
             'qnote[s]=BB48_NONE;qgate[s]=75u;qbest[s]=0xFFFFu;',
             'qnote[s]=BB48_NONE;qgate[s]=75u;qbest[s]=0xFFFFu;\n'
             '            for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_q_octave[k][s]=0;',
             'quantize clear octave scratch')
    src=edit(src,QUANT,
             'qbest[q]=(uint16_t)dist;qnote[q]=bb48_note2[s];qgate[q]=bb48_gate2[s];',
             'qbest[q]=(uint16_t)dist;qnote[q]=bb48_note2[s];qgate[q]=bb48_gate2[s];\n'
             '                for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_q_octave[k][q]=bb61_seq_octave[k][s];',
             'quantize chord snapshots octave values')
    src=edit(src,QUANT,
             'bb48_note2[s]=bb48_q_note2[s];bb48_gate2[s]=bb48_q_gate2[s];',
             'bb48_note2[s]=bb48_q_note2[s];bb48_gate2[s]=bb48_q_gate2[s];\n'
             '            for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_seq_octave[k][s]=bb61_q_octave[k][s];',
             'quantize commits octave values')
    src=edit(src,LENGTH,
             'bb48_note2[s]=BB48_NONE;bb48_gate2[s]=75u;',
             'bb48_note2[s]=BB48_NONE;bb48_gate2[s]=75u;\n'
             '                for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_seq_octave[k][s]=0;',
             'halve truncates octave data')
    src=edit(src,LENGTH,
             'bb48_note2[len+s]=bb48_note2[s];bb48_gate2[len+s]=bb48_gate2[s];',
             'bb48_note2[len+s]=bb48_note2[s];bb48_gate2[len+s]=bb48_gate2[s];\n'
             '                for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_seq_octave[k][len+s]=bb61_seq_octave[k][s];',
             'double duplicates recorded octave data')
    src=edit(src,INIT,
             'bb48_note2[s]=BB48_NONE;bb48_gate2[s]=75u;',
             'bb48_note2[s]=BB48_NONE;bb48_gate2[s]=75u;\n'
             '        for(uint32_t k=0u;k<BB60_SEQ_VOICES;k++)bb61_seq_octave[k][s]=0;',
             'initialise octave sidecars')
    src=append_func(src,SYNTH_UI,
             '    bb903_text(px,sy,8u,206u,bb61_oct_label(),BB_GREEN,1);',
             'Synth octave status')
    src=edit(src,PERF_UI,
             'bb903_text(px,sy,151u,143u,count,BB_GREEN,1);',
             'bb903_text(px,sy,151u,143u,count,BB_GREEN,1);\n'
             '    bb903_text(px,sy,174u,143u,bb61_oct_label(),BB_GREEN,1);',
             'Synth Performance octave status')
    for old,new in PROMOTE:src=once(src,old,new,'identity marker promotion')
    n=src.count('FM-1_965')
    if n<1 or PRODUCT in src:raise SystemExit('STOP: Beta61 malformed identity baseline')
    src=src.replace('FM-1_965',PRODUCT)
    if src.count(PRODUCT)!=n:raise SystemExit('STOP: Beta61 identity count changed')
    for sig,old in keep.items():
        if func(src,sig)!=old:raise SystemExit('STOP: Beta61 changed protected function '+sig)
    validate_source(src)
    return src


def validate_source(src):
    for old,new in PROMOTE:
        if old in src or src.count(new)!=1:raise SystemExit('STOP: Beta61 inconsistent '+new)
    if src.count('"FM OCTAVE LIVE MIDI 966"')!=1 or src.count(PRODUCT)<1 or 'FM-1_965' in src:
        raise SystemExit('STOP: Beta61 marker or product ID missing')
    for need in ('bb61_note_on_pitch(k);','bb61_seq_key_octave[k]=bb61_seq_octave[n][step];',
                 'bb61_capture_octave(step,event);','bb61_live_octave=(int8_t)next;',
                 'bb61_seq_octave[k][len+s]=bb61_seq_octave[k][s];',
                 'bb61_seq_octave[k][s]=bb61_undo_octave[k][s];',
                 'bb61_seq_octave[k][s]=bb61_q_octave[k][s];',
                 'bb61_oct_label()', '"VPEK"','"HPEK"','"FMUS"'):
        if need not in src:raise SystemExit('STOP: Beta61 missing '+need)
    b591.require_current_lcd_guard(src)
_previous_materialise=base.SEED['materialise_beta43']
def materialise_beta61():
    hashes=_previous_materialise() # full Beta591 chain, incl bank/seed safety
    path=base.GEN/'bboy_beta43.c'
    src=patch_source(path.read_text());path.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta61

# Change expected product in inherited post-link gate; do not alter opcodes,
# architecture/resource checks, or permitted flash-write geometry.
_original_build=base.SEED['build_app']
code=_original_build.__code__;const=list(code.co_consts);hits=[]
for i,v in enumerate(const):
    if type(v) is bytes and v==b'FM-1_965':hits.append((i,None))
    elif type(v) is tuple:
        hits.extend((i,j) for j,x in enumerate(v) if type(x) is bytes and x==b'FM-1_965')
if len(hits)!=1 or 'required_markers' not in code.co_varnames:
    raise SystemExit('STOP: Beta61 inherited product-link gate mismatch')
i,j=hits[0]
if j is None:const[i]=b'FM-1_966'
else:
    a=list(const[i]);a[j]=b'FM-1_966';const[i]=tuple(a)
newcode=code.replace(co_consts=tuple(const))
if (newcode.co_code!=code.co_code or newcode.co_names!=code.co_names or
    newcode.co_varnames!=code.co_varnames):
    raise SystemExit('STOP: Beta61 changed inherited link validation opcodes')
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
    required=(b'BBOY STARTUP 966',b'SEQ DESKTOP PARITY 966',
              b'FM PERFORMANCE CHORD ARP 966',b'FM VOICE PRIORITY CLEAR 966',
              b'FM SIX VOICE SAFE DSP 966',b'FM USER CHORD SIX 966',
              b'DRUM LANE REC SAFE 966',b'FM SIX VOICE CPU TEST 966',
              b'FM SIX VOICE PEAK 966',b'FM DIAG LCD IDLE 966',
              b'FM SIX NOTE CHORD SEQ 966',b'FM OCTAVE LIVE MIDI 966',b'FM FACTORY 128 VOICES 958',
              b'FM MONO SEQ RULES 957',b'BB01 SIXTEEN DRUMS 956',
              b'MIXER REAL FIVE BUS 956')
    for tag in required:
        if app.count(tag)!=1:raise SystemExit('STOP: linked feature missing '+repr(tag))
    for tag in (b'BETA 4.3.2 FM-1_966',b'IDENTITY FM-1_966'):
        if app.count(tag)!=1:raise SystemExit('STOP: linked identity missing '+repr(tag))
    if app.count(b'FM-1_966')!=2 or b'FM-1_965' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: stale identity or unsafe boot mailbox')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:raise SystemExit('STOP: app slot reserve exceeded')
    if meta['ram_data_bss']>MAX_RAM_DATA or meta['ram_text']>MAX_RAM_FAST:
        raise SystemExit('STOP: Beta61 RAM resource budget exceeded')
    pkg,info=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta61A.fwsc';out.write_bytes(pkg)
    pf=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
                      capture_output=True,text=True,cwd=ROOT)
    (base.BUILD/'Beta61A_Preflight.txt').write_text(pf.stdout)
    if pf.returncode:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: Beta61 boot/flash preflight rejected')
    report=[
      'B-BOY BETA 6.1A -- SYNTH OCTAVES + RECORDED NOTE PITCH METADATA',
      '='*66,'',f'Candidate: {out}',f'Identity: {PRODUCT}',
      f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(pkg)}',
      f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',
      f'Free app tail: {free}',f'RAM data+bss: {meta["ram_data_bss"]} / {MAX_RAM_DATA}',
      f'RAM flash code: {meta["ram_text"]} / {MAX_RAM_FAST}',
      f'Entry point: 0x{meta["entry"]:08X}',
      f'Stock SHA256: {info["stock_sha256"]}',f'SLOOP HAL: {meta["sloop_commit"]}',
      'LIVE USER CHORD: inherited six-note CHORD (27-position range retained)',
      'OCTAVE BUTTONS: Synth and Synth Performance -2..+2, 12 semitone steps',
      'SYNTH NOTE-ON: actual MIDI pitch 53+key+12*octave, stable note-off snapshot',
      'FM SEQ: octave metadata copied through clear, undo, quantize, half, double',
      'FM SEQ: six events per step; independent recorded held-note gate lengths',
      'FM TOOLS: clear, undo, quantize, half, double retain all six note slots',
      'ARP FIX: held ARP suppresses stored chord, preserving Beta50 priority allocator',
      'ARP SWITCH: immediate voice reroute on K1 mode change, no pre-roll chord',
      'RETAINED: Beta591 six-voice DSP / CPU meters / LCD idle refresh',
      'RETAINED: Beta57 selected drum lane Replace, 16 pads, five-bus mixer',
      'RETAINED: stock bootloader, USB recovery, updater and flash partitions',
      'LIMITATION: high-root generated chord notes beyond 27 logical positions still clip',
      'LIMITATION: identical physical key at different octaves in the SAME step is one slot',
      'CAUTION: octave controls and MIDI metadata NOT YET HARDWARE VERIFIED',
      'CANDIDATE ONLY: independent binary+report audit required BEFORE FLASH',
    ]
    (base.BUILD/'Beta61A_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pf.stdout);print('Candidate:',out)
    print('Upload firmware + Beta61A_Build_Report.txt + Beta61A_Preflight.txt BEFORE FLASH')

if __name__=='__main__':main()
