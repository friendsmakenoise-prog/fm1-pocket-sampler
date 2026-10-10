#!/usr/bin/env python3
"""B-Boy Beta 6.2: visible labels and safe GLO DRUM clear tools.
Overlay on hardware-tested Beta 6.1B FM-1_967. No DSP or audio/transport changes.
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, subprocess, sys
from pathlib import Path
from types import FunctionType
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
P62=HERE/'build_beta61b.py'
if not P62.is_file():raise SystemExit('STOP: require Beta61B source overlay')
spec=importlib.util.spec_from_file_location('bboy_beta61b_ui_parent',P62)
b62=importlib.util.module_from_spec(spec);spec.loader.exec_module(b62)
b61=b62.b61
b60=b62.b60
b59=b62.b59
b58=b62.b58
b591=b62.b591
base=b62.base
PRODUCT='FM-1_968'
MIN_FREE_APP=b62.MIN_FREE_APP
MAX_RAM_DATA=b62.MAX_RAM_DATA
MAX_RAM_FAST=b62.MAX_RAM_FAST
assert len(PRODUCT)==8
PROMOTE=tuple((old,old.replace('967"','968"')) for old in (
 '"BBOY STARTUP 967"','"SEQ DESKTOP PARITY 967"','"FM PERFORMANCE CHORD ARP 967"',
 '"FM VOICE PRIORITY CLEAR 967"','"FM SIX VOICE SAFE DSP 967"',
 '"FM USER CHORD SIX 967"','"DRUM LANE REC SAFE 967"',
 '"FM SIX VOICE CPU TEST 967"','"FM SIX VOICE PEAK 967"',
 '"FM DIAG LCD IDLE 967"','"FM SIX NOTE CHORD SEQ 967"',
 '"FM OCTAVE LIVE MIDI 967"','"EXT FM PITCH LIVE DR RESIZE 967"'))
SEQ_CONTROL='static void bb430_seq_controls(uint32_t notes)'
SEQ_BUTTON='static void bb430_handle_buttons(uint32_t notes)'
SEQ_TOOL='static void bb440_half_double(uint32_t tool)'
SEQ_STOP='static __attribute__((noinline,used)) void bb430_seq_stop(void)'
SEQ_TICK=b62.SEQ_TICK
DRUM_DISPATCH=b62.DRUM_DISPATCH
DRUM_UI='static void bb52_render(uint16_t *px,uint32_t sy)'
FM_SEQ_UI='static void bb430_render_seq(uint16_t *px,uint32_t sy)'
SYNTH_UI='static void bb430_render_synth(uint16_t *px,uint32_t sy)'
FM_UI=b62.b60.PERF_UI

def func(src,sig):return b62.func(src,sig)
def edit(src,sig,old,new,label):return b62.edit(src,sig,old,new,'Beta62 '+label)
def once(src,old,new,label):return b62.once(src,old,new,'Beta62 '+label)

CLEAR_STATE=r'''/* Beta 6.2: explicit GLO CLEAR PAD / CLEAR KIT, confirmation + bar commit. */
#define BB63_TOOL_CLEAR_KIT 2u /* early UI-safe alias of inherited BB50_TOOL_CLEAR */
#define BB63_TOOL_CLEAR_PAD 3u
static const char BB63_MARKER[] __attribute__((used))="DR GLO CLEAR UI CLEAN 968";
static uint8_t bb63_clear_confirm,bb63_confirm_pad;
static uint8_t bb63_clear_pending,bb63_clear_pending_pad; /* 1 pad, 2 kit */
static void bb63_apply_drum_clear(uint32_t tick);
static void bb63_drum_clear_now(uint32_t mode,uint32_t pad);
'''

CLEAR_HELPER=r'''static void bb63_drum_clear_now(uint32_t mode,uint32_t pad)
{
    if(mode<1u || mode>2u || pad>=BB52_PADS)return;
    bb440_capture_undo(BB430_TRACK_DR);
    if(mode==1u)bb52_count[pad]=0u; /* selected pad only */
    else bb440_clear_track(BB430_TRACK_DR); /* inherited all-lane clear */
    bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));
}
static void bb63_execute_tools(void)
{
    uint32_t t=(uint32_t)bb430_seq_track,tool=(uint32_t)bb440_tool;
    uint32_t clear=(tool==BB50_TOOL_CLEAR ||
       (t==BB430_TRACK_DR && tool==BB63_TOOL_CLEAR_PAD));
    if(!clear){
        bb63_clear_confirm=0u;bb63_clear_pending=0u;
        bb440_half_double(tool);return;
    }
    if(bb440_countin_active)return;
    if(!bb63_clear_confirm ||
       (t==BB430_TRACK_DR && bb63_confirm_pad!=bb52_selected_pad)){
        bb63_clear_confirm=1u;bb63_confirm_pad=bb52_selected_pad;
        bb431_seq_mark(BB440_INFO_MASK);return;
    }
    bb63_clear_confirm=0u;
    if(t!=BB430_TRACK_DR){
        if(bb440_recording_active)return;
        bb440_half_double(BB50_TOOL_CLEAR);return;
    }
    /* New drum clear owns the boundary; do not also apply old pending resize. */
    bb62_resize_pending=0u;
    if(bb430_seq_running){
        bb63_clear_pending=(uint8_t)(tool==BB63_TOOL_CLEAR_PAD?1u:2u);
        bb63_clear_pending_pad=bb52_selected_pad;
        bb440_tools_open=0u;
        bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));return;
    }
    bb63_drum_clear_now(tool==BB63_TOOL_CLEAR_PAD?1u:2u,bb52_selected_pad);
    bb440_tools_open=0u;
    bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));
}
'''

CLEAR_BAR=r'''static void bb63_apply_drum_clear(uint32_t tick)
{
    uint32_t pending=(uint32_t)bb63_clear_pending;
    if(!pending)return;
    if(!bb430_seq_running || bb440_countin_active){bb63_clear_pending=0u;return;}
    if((tick%BB52_TICKS_BAR)!=0u)return;
    bb63_clear_pending=0u;
    bb63_drum_clear_now(pending,(uint32_t)bb63_clear_pending_pad);
}
'''

def patch_source(src):
    b62.validate_source(src)
    if 'DR GLO CLEAR UI CLEAN 968' in src or PRODUCT in src:
        raise SystemExit('STOP: Beta62 duplicate source')
    keep=(b58.RENDER_SIG,b58.ALLOC_SIG,b58.PRIOR_SIG,b58.AUDIO_STOP,
       'static __attribute__((noinline,used)) void bb_audio_service(void)',
       'static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)',
       b58.DRUM_TAKE,b58.DRUM_WAIT,b58.DRUM_DISPATCH,b62.ARP_TICK,
       b62.CHORD_MAP,b62.CHORD_REC,b62.ARP_PICK,b62.STEP,b62.POLY,
       b62.NOTE_PITCH,b62.DR_CLEAR)
    protected={sig:func(src,sig) for sig in keep}
    src=once(src,'static uint8_t bb61_note_on_pitch(uint32_t k)',
        CLEAR_STATE.rstrip()+'\nstatic uint8_t bb61_note_on_pitch(uint32_t k)',
        'early confirm state before SEQ controls')
    # Beta50 already defined CLEAR TRACK as tool index 2. Its selection is
    # present, but the Beta52 drum screen hid it behind a DOUBLE caption.
    sel='if (sel) { v=(int32_t)bb440_tool+sel; while(v<0)v+=3; bb440_tool=(uint8_t)(v%3); bb431_seq_mark(BB440_INFO_MASK); }'
    selector="""if(t!=BB430_TRACK_DR && bb440_tool>BB50_TOOL_CLEAR)
            bb440_tool=BB440_TOOL_HALF;
        if (sel) {
            int32_t options=t==BB430_TRACK_DR?4:3;
            v=(int32_t)bb440_tool+sel;
            while(v<0)v+=options;
            bb440_tool=(uint8_t)(v%options);
            bb63_clear_confirm=0u;
            bb431_seq_mark(BB440_INFO_MASK);
        }"""
    src=edit(src,SEQ_CONTROL,sel,selector,'four drum options, three non-drum options')
    old_tool='if (bb440_tools_open) bb440_half_double((uint32_t)bb440_tool);'
    src=edit(src,SEQ_BUTTON,old_tool,
       'if (bb440_tools_open) bb63_execute_tools();',
       'confirm path for CLEAR PAD/CLEAR KIT/CLEAR TRACK')
    src=edit(src,SEQ_BUTTON,'bb440_tools_open^=1u; bb431_seq_mark(BB440_INFO_MASK);',
       'bb440_tools_open^=1u;bb63_clear_confirm=0u; bb431_seq_mark(BB440_INFO_MASK);',
       'leaving GLO cancels pending confirmation')
    src=edit(src,SEQ_BUTTON,'bb440_sel_long=1u; bb440_undo();',
       'bb440_sel_long=1u;bb63_clear_confirm=0u; bb440_undo();',
       'long SELECT cancels a half-confirmed clear')
    # Helpers go before the button definition, after drum-lane storage.
    button=func(src,SEQ_BUTTON)
    src=once(src,button,CLEAR_HELPER.rstrip()+'\n'+button,'tool wrapper implementation')
    # Commit all-lane or selected-pad clear at next bar, before any drum hit
    # at that tick. No mutation in audio ISR or partial lane traversal.
    dispatch=func(src,DRUM_DISPATCH)
    src=once(src,dispatch,CLEAR_BAR.rstrip()+'\n'+dispatch,'pre-dispatch drum clear definition')
    src=edit(src,SEQ_TICK,'    bb62_apply_drum_resize(tick);',
       '    bb63_apply_drum_clear(tick);\n    bb62_apply_drum_resize(tick);',
       'drum clear at bar downbeat')
    src=edit(src,SEQ_STOP,
       'bb62_resize_pending=0u; /* cancel pending request if transport stops */',
       'bb62_resize_pending=0u;bb63_clear_pending=0u;bb63_clear_confirm=0u; /* cancel queued GLO edits */',
       'stop cancels queued clear')
    # Drum page: 4 explicit operations rather than invisible destructive #3.
    src=edit(src,DRUM_UI,
       'bb440_tool==BB440_TOOL_HALF?"HALF":"DOUBLE"',
       'bb440_tool==BB440_TOOL_HALF?"HALF":(bb440_tool==BB440_TOOL_DOUBLE?"DOUBLE":'
       '(bb440_tool==BB63_TOOL_CLEAR_KIT?"CLEAR KIT":"CLEAR PAD"))',
       'GLO tool label matches executable option')
    src=edit(src,DRUM_UI,
       '"SELECT TO CHOOSE / SEL EXEC",BB_WHITE,1',
       'bb63_clear_confirm?"SEL AGAIN TO CLEAR":"TURN SELECT / PRESS SEL",'
       'bb63_clear_confirm?BB_YELLOW:BB_WHITE,1',
       'two-press clear prompt')
    src=edit(src,DRUM_UI,'"HOLD SEL UNDO",BB_DIM,1',
       'bb63_clear_pending?"CLEAR NEXT BAR":"HOLD SEL UNDO",BB_DIM,1',
       'drum clear queue feedback')
    src=edit(src,DRUM_UI,'"SEQ DR",BB_GREEN,2','"DR SEQ",BB_GREEN,2',
       'clear drum track title')
    src=edit(src,DRUM_UI,
       'bb62_resize_pending?"RESIZE NEXT BAR":"K1 BAR K2 STEP K3 BPM K4 VEL"',
       'bb63_clear_pending?"CLEAR NEXT BAR":(bb62_resize_pending?"RESIZE NEXT BAR":"K1 BAR K2 STEP K3 BPM K4 VEL")',
       'pending clear feedback while tool menu is closed')
    # Non-drum GLO already offers explicit CLEAR TRACK, but a confirming
    # SELECT is safer and the instructions should explain the extra press.
    src=edit(src,FM_SEQ_UI,'"SELECT CHOOSE  SEL EXEC"',
       'bb63_clear_confirm?"SEL AGAIN TO CLEAR":"TURN SEL / PRESS TO EXEC"',
       'sequencer tool confirmation guidance')
    src=edit(src,FM_SEQ_UI,'"FM POLY6"','"FM 6 NOTES"',
       'updated six-note FM step-edit label')
    src=edit(src,SYNTH_UI,'"128 PRESETS - 6 VOICE FM"',
       '"128 PRESETS / 6 FM VOICES"','Synth preset/voice label clarity')
    # This stale caption is present in the uploaded FM-1_967 binary, but may
    # be legacy unreachable rodata. Only change source when it is there.
    if src.count('"POLY 2 NOTES"')>1:
        raise SystemExit('STOP: duplicated obsolete polyphony caption')
    if src.count('"POLY 2 NOTES"')==1:
        src=once(src,'"POLY 2 NOTES"','"POLY 6 NOTES"',
             'historical user-facing poly caption')
    for old,new in PROMOTE:src=once(src,old,new,'promote linked identity')
    identities=src.count('FM-1_967')
    if identities<1 or PRODUCT in src:raise SystemExit('STOP: malformed Beta62 inherited identity')
    src=src.replace('FM-1_967',PRODUCT)
    if src.count(PRODUCT)!=identities:raise SystemExit('STOP: incomplete product identity update')
    for sig,saved in protected.items():
        if func(src,sig)!=saved:
            raise SystemExit('STOP: protected synthesiser/drum DSP changed '+sig)
    validate_source(src)
    return src

def validate_source(src):
    for old,new in PROMOTE:
        if old in src or src.count(new)!=1:raise SystemExit('STOP: Beta62 stale feature tag '+new)
    for key in ('"DR GLO CLEAR UI CLEAN 968"','"FM 6 NOTES"',
        '"128 PRESETS / 6 FM VOICES"','"CLEAR PAD"','"CLEAR KIT"',
        'bb63_apply_drum_clear(tick);','bb63_drum_clear_now(pending,',
        'bb63_clear_pending_pad=bb52_selected_pad;',
        'bb63_clear_confirm?"SEL AGAIN TO CLEAR":',
        'bb63_clear_confirm=0u;bb63_clear_pending=0u;',
        '#define BB63_TOOL_CLEAR_KIT 2u',
        'bb440_tool==BB63_TOOL_CLEAR_KIT?"CLEAR KIT"',
        'int32_t options=t==BB430_TRACK_DR?4:3;',
        'bb62_resize_pending=0u;bb63_clear_pending=0u;bb63_clear_confirm=0u;',
        '"VPEK"','"HPEK"','"FMUS"'):
        if key not in src:raise SystemExit('STOP: Beta62 missing implementation '+key)
    if '"POLY 2 NOTES"' in src:raise SystemExit('STOP: obsolete displayed two-note caption survived')
    if 'FM-1_967' in src or PRODUCT not in src:raise SystemExit('STOP: Beta62 product identity mismatch')
    b591.require_current_lcd_guard(src)
def fix_legacy_poly_caption(app:bytes)->bytes:
    """UI-data-only correction in linked app: replace exactly one ASCII '2' by '6'.

    Beta6.1B's generated program includes the old adjacent rodata strings
    MONO 1 NOTE / POLY 2 NOTES / SEQ TOOLS even after the active FM-page
    label was upgraded to POLY6. We must not silently claim the fix based on
    a source string alone. Reject unexpected linker output, and never touch
    any instructions, DSP, flash header, or adjacent bytes.
    """
    before=b'MONO 1 NOTE\x00POLY 2 NOTES\x00SEQ TOOLS'
    after=b'MONO 1 NOTE\x00POLY 6 NOTES\x00SEQ TOOLS'
    if len(before)!=len(after):raise SystemExit('STOP: non-length-preserving caption update')
    if app.count(before)==1 and app.count(after)==0:
        pos=app.index(before)
        old=bytearray(app);updated=bytearray(app);updated[pos:pos+len(before)]=after
        changes=[i for i in range(len(app)) if old[i]!=updated[i]]
        if len(changes)!=1 or old[changes[0]]!=ord('2') or updated[changes[0]]!=ord('6'):
            raise SystemExit('STOP: caption byte mutation exceeded one ASCII character')
        return bytes(updated)
    if app.count(before)==0 and app.count(after)==1:
        return app  # original source was successfully changed by the overlay
    raise SystemExit('STOP: unexpected legacy poly caption layout in linked app')

_previous_materialise=base.SEED['materialise_beta43']
def materialise_beta62():
    hashes=_previous_materialise()  # prior official stock and bank gates first
    path=base.GEN/'bboy_beta43.c';src=patch_source(path.read_text());path.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest();return hashes
base.SEED['materialise_beta43']=materialise_beta62
_original_build=base.SEED['build_app']
code=_original_build.__code__;const=list(code.co_consts);hits=[]
for i,v in enumerate(const):
    if type(v) is bytes and v==b'FM-1_967':hits.append((i,None))
    elif type(v) is tuple:
        hits.extend((i,j) for j,x in enumerate(v) if type(x) is bytes and x==b'FM-1_967')
if len(hits)!=1 or 'required_markers' not in code.co_varnames:
    raise SystemExit('STOP: Beta62 inherited product-link gate mismatch')
i,j=hits[0]
if j is None:const[i]=b'FM-1_968'
else:
    a=list(const[i]);a[j]=b'FM-1_968';const[i]=tuple(a)
newcode=code.replace(co_consts=tuple(const))
if(newcode.co_code!=code.co_code or newcode.co_names!=code.co_names or
   newcode.co_varnames!=code.co_varnames):
    raise SystemExit('STOP: Beta62 changed inherited link-check opcodes')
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
    app=fix_legacy_poly_caption(app)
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
    tags=(b'BBOY STARTUP 968',b'SEQ DESKTOP PARITY 968',
      b'FM PERFORMANCE CHORD ARP 968',b'FM VOICE PRIORITY CLEAR 968',
      b'FM SIX VOICE SAFE DSP 968',b'FM USER CHORD SIX 968',
      b'DRUM LANE REC SAFE 968',b'FM SIX VOICE CPU TEST 968',
      b'FM SIX VOICE PEAK 968',b'FM DIAG LCD IDLE 968',
      b'FM SIX NOTE CHORD SEQ 968',b'FM OCTAVE LIVE MIDI 968',
      b'EXT FM PITCH LIVE DR RESIZE 968',b'DR GLO CLEAR UI CLEAN 968',b'FM FACTORY 128 VOICES 958',
      b'FM MONO SEQ RULES 957',b'BB01 SIXTEEN DRUMS 956',b'MIXER REAL FIVE BUS 956')
    for tag in tags:
        if app.count(tag)!=1:raise SystemExit('STOP: feature marker absent/duplicated '+repr(tag))
    for tag in (b'BETA 4.3.2 FM-1_968',b'IDENTITY FM-1_968'):
        if app.count(tag)!=1:raise SystemExit('STOP: linked app identity missing '+repr(tag))
    if app.count(b'FM-1_968')!=2 or b'FM-1_967' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: linked app identity or boot mailbox unsafe')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:raise SystemExit('STOP: app reserve exceeded')
    if meta['ram_data_bss']>MAX_RAM_DATA or meta['ram_text']>MAX_RAM_FAST:
        raise SystemExit('STOP: static RAM or fast RAM budget exceeded')
    pkg,info=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta62.fwsc';out.write_bytes(pkg)
    pf=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
                      capture_output=True,text=True,cwd=ROOT)
    (base.BUILD/'Beta62_Preflight.txt').write_text(pf.stdout)
    if pf.returncode:
        out.unlink(missing_ok=True);raise SystemExit('STOP: boot/flash preflight rejected')
    report=[
     'B-BOY BETA 6.2 -- CLEAR PAD/KIT GLO + SIX-NOTE SCREEN LABELS',
     '='*74,'',f'Candidate: {out}',f'Identity: {PRODUCT}',
     f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(pkg)}',
     f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',f'Free app tail: {free}',
     f'RAM data+bss: {meta["ram_data_bss"]} / {MAX_RAM_DATA}',
     f'RAM flash code: {meta["ram_text"]} / {MAX_RAM_FAST}',
     f'Entry point: 0x{meta["entry"]:08X}',f'Stock SHA256: {info["stock_sha256"]}',
     f'SLOOP HAL: {meta["sloop_commit"]}',
     'EXTENDED CHORD: Beta61B tested live pitch engine is byte-identical',
     'ARP: high-root notes included, UP/DOWN order sorted by actual MIDI pitches',
     'SEQ: real MIDI pitch recorded for all 6 FM slots, preserved by clear/undo/quantize/length',
     'DRUM TOOLS: HALF / DOUBLE / CLEAR KIT / CLEAR PAD',
     'DRUM CLEAR: two SELECT presses confirm, apply at next bar during PLAY',
     'UI: legacy 2-note caption corrected via verified one-byte constant-only change',
     'DRUM: existing eight individual lanes and timing/velocity arrays preserved',
     'RETAINED: six-voice FM DSP, sampler, VPEK/HPEK/FMUS, LCD safety, stock recovery',
     'CAUTION: live CLEAR and captions NOT YET HARDWARE VERIFIED',
     'CANDIDATE ONLY: independent firmware/report audit REQUIRED before flashing',
    ]
    (base.BUILD/'Beta62_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pf.stdout);print('Candidate:',out)
    print('Upload firmware + Beta62_Build_Report.txt + Beta62_Preflight.txt BEFORE FLASH')
if __name__=='__main__':main()
