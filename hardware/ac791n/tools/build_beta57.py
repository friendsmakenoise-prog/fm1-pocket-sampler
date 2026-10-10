#!/usr/bin/env python3
"""B-Boy Beta 5.7: lane-only first-pass DRUM Replace recording.

Build on device-proven Beta 5.6 FIX1 (FM-1_960). Inherit its entire materialise,
source, bank, linked-payload and preflight safety chain, then change exactly
2 Replace take-entry paths for DR. Explicit CLEAR TRACK still clears ALL drums.
New product identity and candidate files keep the working 5.6 rollback intact.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,subprocess,sys
from pathlib import Path
from types import FunctionType

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
P56=HERE/'build_beta56.py'
if not P56.is_file():raise SystemExit('STOP: hardware-tested Beta 5.6 FIX1 builder missing')
spec=importlib.util.spec_from_file_location('bboy_beta56_proven_lane_source',P56)
b56=importlib.util.module_from_spec(spec);spec.loader.exec_module(b56)
base=b56.base
PRODUCT='FM-1_961'
if len(PRODUCT)!=8:raise SystemExit('STOP: incorrect 5.7 device identity')

# No new playback buffers, per-step structures or DSP. The 16-pad lane engine
# (not the obsolete shared drum event mask) owns the actual stored note counts.
DRUM_CLEAR_HELPER=r'''/* B-Boy 5.7: REPLACE takes erase selected DRUM lane only.
 * Clear Track stays global and undo continues to snapshot all lanes. */
static const char BB57_MARKER[] __attribute__((used))="DRUM LANE REC SAFE 961";
static void bb57_clear_selected_drum(void)
{
    uint32_t p=(uint32_t)bb52_selected_pad;
    if(p>=BB52_PADS)return;
    bb52_count[p]=0u;
}
'''

# Identity tags are promoted on final generated source AFTER every 5.6
# source/bank/safety gate has passed. Historical lower-version labels stay.
PROMOTE=(
  ('"BBOY STARTUP 960"','"BBOY STARTUP 961"'),
  ('"SEQ DESKTOP PARITY 960"','"SEQ DESKTOP PARITY 961"'),
  ('"FM PERFORMANCE CHORD ARP 960"','"FM PERFORMANCE CHORD ARP 961"'),
  ('"FM VOICE PRIORITY CLEAR 960"','"FM VOICE PRIORITY CLEAR 961"'),
  ('"FM FOUR VOICE SAFE DSP 960"','"FM FOUR VOICE SAFE DSP 961"'),
  ('"FM USER CHORD FOUR 960"','"FM USER CHORD FOUR 961"'),
)

BEGIN_SIG='static void bb440_begin_take(uint32_t now)'
WAIT_SIG='static void bb440_handle_key_event(uint32_t event)'
CLEAR_SIG='static void bb440_clear_track(uint32_t track)'
UNDO_SIG='static void bb440_capture_undo(uint32_t track)'
DRUM_SIG='static void bb52_dispatch_tick(uint32_t tick)'
MIX_SIG='static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)'
VOICE_SIG='static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes)'


def once(src,old,new,label):
    if src.count(old)!=1:raise SystemExit(f'STOP: 5.7 {label} anchor count {src.count(old)} != 1')
    return src.replace(old,new,1)


def get_func(src,sig):
    return b56._c_function(src,sig)


def patch_lane_take(src):
    # The older Beta52 builder specifically wired all-lane clear to generic
    # bb440_clear_track(). Keep that function for explicit CLEAR TRACK; only
    # the two *record-start* call sites change. Fail closed on unexpected code.
    b56.validate_source(src)
    if 'DRUM LANE REC SAFE 961' in src or 'FM-1_961' in src:
        raise SystemExit('STOP: Beta 5.7 already patched')
    preserve={sig:get_func(src,sig) for sig in (CLEAR_SIG,UNDO_SIG,DRUM_SIG,MIX_SIG,VOICE_SIG)}
    original=get_func(src,CLEAR_SIG)
    if 'if(track==BB430_TRACK_DR)bb52_clear_all();' not in original:
        raise SystemExit('STOP: original explicit ALL-DRUM clear semantics changed')
    if src.count('static uint8_t bb52_bars,bb52_undo_bars,bb52_selected_pad;')!=1:
        raise SystemExit('STOP: selected DRUM pad storage layout changed')
    # Place after lane definitions and before first recording take call.
    start,end=b56.definition_bounds(src,BEGIN_SIG)
    src=src[:start]+DRUM_CLEAR_HELPER+'\n'+src[start:]
    src=b56.edit_c_function(src,BEGIN_SIG,
        '    if (bb440_rec_mode==BB440_REC_REC) bb440_clear_track(track);',
        '    if (bb440_rec_mode==BB440_REC_REC) {\n'
        '        if(track==BB430_TRACK_DR)bb57_clear_selected_drum();\n'
        '        else bb440_clear_track(track);\n'
        '    }',
        'first-pass/after-count-in REPLACE scoped to selected DRUM lane')
    src=b56.edit_c_function(src,WAIT_SIG,
        '        bb440_capture_undo(track); bb440_clear_track(track);',
        '        bb440_capture_undo(track);\n'
        '        if(track==BB430_TRACK_DR)bb57_clear_selected_drum();\n'
        '        else bb440_clear_track(track);',
        'WAIT first-hit REPLACE scoped to selected DRUM lane')
    for old,new in PROMOTE:src=once(src,old,new,'identity/feature marker promotion')
    previous=src.count('FM-1_960')
    if previous<1:raise SystemExit('STOP: generated Beta56 product marker absent')
    src=src.replace('FM-1_960',PRODUCT)
    if src.count(PRODUCT)!=previous or 'FM-1_960' in src:
        raise SystemExit('STOP: Beta57 product marker count mismatch')
    for sig,original in preserve.items():
        if get_func(src,sig)!=original:
            raise SystemExit('STOP: 5.7 unexpectedly changed '+sig)
    validate_source(src)
    return src


def validate_source(src):
    if src.count('"DRUM LANE REC SAFE 961"')!=1:
        raise SystemExit('STOP: missing/duplicate Beta57 drum clear identity')
    if src.count('static void bb57_clear_selected_drum(void)')!=1:
        raise SystemExit('STOP: ambiguous Beta57 selected lane helper')
    helper=get_func(src,'static void bb57_clear_selected_drum(void)')
    if 'if(p>=BB52_PADS)return;' not in helper or 'bb52_count[p]=0u;' not in helper or 'bb52_clear_all' in helper:
        raise SystemExit('STOP: Beta57 selected lane clear not bounded')
    begin=get_func(src,BEGIN_SIG)
    wait=get_func(src,WAIT_SIG)
    if begin.count('if(track==BB430_TRACK_DR)bb57_clear_selected_drum();')!=1 or \
       begin.count('else bb440_clear_track(track);')!=1:
        raise SystemExit('STOP: first pass still clears full DRUM track')
    if wait.count('if(track==BB430_TRACK_DR)bb57_clear_selected_drum();')!=1 or \
       wait.count('else bb440_clear_track(track);')!=1:
        raise SystemExit('STOP: WAIT still clears full DRUM track')
    if begin.index('bb440_capture_undo(track);')>begin.index('bb57_clear_selected_drum();') or \
       wait.index('bb440_capture_undo(track);')>wait.index('bb57_clear_selected_drum();'):
        raise SystemExit('STOP: DRUM undo snapshot occurs after erase')
    # Explicit CLEAR TRACK still uses bb52_clear_all, and any other track still
    # uses its original bb440_clear_track implementation. Inherited source
    # validator receives only a disposable, version-normalised source copy.
    if 'if(track==BB430_TRACK_DR)bb52_clear_all();' not in get_func(src,CLEAR_SIG):
        raise SystemExit('STOP: explicit ALL-DRUM CLEAR TRACK semantics changed')
    if src.count(PRODUCT)<1 or 'FM-1_960' in src:
        raise SystemExit('STOP: Beta57 new identity invalid')
    for old,new in PROMOTE:
        if src.count(new)!=1 or old in src:
            raise SystemExit('STOP: Beta57 marker promotion broken')
    legacy=src.replace(PRODUCT,'FM-1_960').replace(
        '"DRUM LANE REC SAFE 961"','"DRUM LANE REC SAFE 960"')
    for old,new in PROMOTE:legacy=legacy.replace(new,old)
    # The inherited 5.6 validator checks its live chord, DSP and audio bus
    # invariants. No stock/sample/linked validators are bypassed.
    b56.validate_source(legacy)


_previous_materialise=base.SEED['materialise_beta43']
def materialise_beta57():
    hashes=_previous_materialise() # full prior 5.6/5.5 builder chain
    path=base.GEN/'bboy_beta43.c'
    src=patch_lane_take(path.read_text())
    path.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta57

# Adapt only the inherited single expected linked identity constant. The
# embedded stock/ELF symbol and flash-layout validation instructions remain
# byte-identical to 5.6.
_original=base.SEED['build_app']
code=_original.__code__;const=list(code.co_consts);hits=[]
for i,v in enumerate(const):
    if type(v) is bytes and v==b'FM-1_960':hits.append((i,None))
    elif type(v) is tuple:
        hits.extend((i,j) for j,x in enumerate(v) if type(x) is bytes and x==b'FM-1_960')
if len(hits)!=1 or 'required_markers' not in code.co_varnames:
    raise SystemExit('STOP: 5.7 inherited link checker identity gate missing')
i,j=hits[0]
if j is None:const[i]=b'FM-1_961'
else:
    vv=list(const[i]);vv[j]=b'FM-1_961';const[i]=tuple(vv)
newcode=code.replace(co_consts=tuple(const))
if newcode.co_code!=code.co_code or newcode.co_names!=code.co_names or newcode.co_varnames!=code.co_varnames:
    raise SystemExit('STOP: inherited 5.6 linker gate instructions unexpectedly changed')
fn=FunctionType(newcode,_original.__globals__,_original.__name__,_original.__defaults__,_original.__closure__)
fn.__kwdefaults__=_original.__kwdefaults__
base.SEED['build_app']=fn


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args();raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: official pinned V15 stock firmware hash mismatch')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: pinned JieLi cross toolchain unavailable')
    app,meta=base.SEED['build_app']()
    src=(base.GEN/'bboy_beta43.c').read_text()
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    validate_source(src)
    for s in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if s not in core:raise SystemExit('STOP: Beta57 inherited DSP overflow guard missing '+s)
    if b56.b54._verified54 is None or app.count(b56.b54._verified54)!=1:
        raise SystemExit('STOP: Beta57 original 128 FM presets missing/changed')
    if len(b56.b53._encoded53)!=16:
        raise SystemExit('STOP: Beta57 original drum bank not encoded')
    for x in b56.b53._encoded53:
        if app.count(x['coded'])!=1:raise SystemExit('STOP: original drum sample missing/changed '+x['file'])
    for x in base.SOURCE_BANK():
        if app.count(x['encoded'])!=1:raise SystemExit('STOP: original A/B/C sample payload missing '+x['letter'])
    for voice in b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(voice)!=1:raise SystemExit('STOP: inherited original FM diagnostic voice changed')
    tags=(b'BBOY STARTUP 961',b'SEQ DESKTOP PARITY 961',
          b'FM PERFORMANCE CHORD ARP 961',b'FM VOICE PRIORITY CLEAR 961',
          b'FM FOUR VOICE SAFE DSP 961',b'FM USER CHORD FOUR 961',
          b'DRUM LANE REC SAFE 961',b'FM FACTORY 128 VOICES 958',
          b'FM MONO SEQ RULES 957',b'BB01 SIXTEEN DRUMS 956',
          b'MIXER REAL FIVE BUS 956')
    for tag in tags:
        if app.count(tag)!=1:
            raise SystemExit('STOP: Beta57 linked marker missing/duplicated '+repr(tag))
    for tag in (b'BETA 4.3.2 FM-1_961',b'IDENTITY FM-1_961'):
        if app.count(tag)!=1:raise SystemExit('STOP: Beta57 linked ID wrong '+repr(tag))
    if app.count(b'FM-1_961')!=2 or b'FM-1_960' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: Beta57 stale or unsafe boot/product ID')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<b56.MIN_FREE_APP:raise SystemExit(f'STOP: Beta57 application safety reserve low: {free}')
    if meta['ram_data_bss']>b56.MAX_RAM_DATA or meta['ram_text']>b56.MAX_RAM_FAST:
        raise SystemExit('STOP: Beta57 RAM resource budget exceeded')
    pkg,info=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta57.fwsc';out.write_bytes(pkg)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],capture_output=True,text=True,cwd=ROOT)
    (base.BUILD/'Beta57_Preflight.txt').write_text(pre.stdout)
    if pre.returncode:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: Beta57 protected boot/storage preflight rejected')
    report=[
        'B-BOY BETA 5.7 -- SELECTED DRUM LANE REPLACE RECORDING','='*63,'',
        f'Candidate: {out}',f'Identity: {PRODUCT}',
        f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(pkg)}',
        f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',f'Free app tail: {free}',
        f'RAM data+bss: {meta["ram_data_bss"]} / {b56.MAX_RAM_DATA}',
        f'RAM flash code: {meta["ram_text"]} / {b56.MAX_RAM_FAST}',
        f'Entry point: 0x{meta["entry"]:08X}',
        f'Stock SHA256: {info["stock_sha256"]}',f'SLOOP HAL: {meta["sloop_commit"]}',
        'REPLACE REC: initial DR take clears ONLY currently selected pad lane',
        'WAIT REC: first DR event clears ONLY the selected/hit pad lane',
        'OVR: preserves all existing drum notes, as before',
        'CLEAR TRACK: explicit tool still clears all 16 drum lanes',
        'UNDO: inherited full-lane snapshot is taken before any REC clearing',
        'PRESERVED: Beta5.6 4-note chords, Beta5.5 four-voice FM/DSP renderer,',
        '           128 FM presets, 16 drums, A/B/C, 2-note FM sequence, boot/recovery',
        'CANDIDATE ONLY: upload firmware and two reports for independent audit BEFORE flashing',
    ]
    (base.BUILD/'Beta57_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout);print('Candidate:',out)
    print('Upload FWSC + Beta57_Build_Report.txt + Beta57_Preflight.txt BEFORE flashing.')

if __name__=='__main__':main()
