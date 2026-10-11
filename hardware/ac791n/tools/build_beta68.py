#!/usr/bin/env python3
"""Hardware Beta 6.8 FIX1 - five-track navigation + Bass step-17 redraw fix.

Builds on validated Beta 6.7 FIX1, preserves its separate Bass lane, DSP and
transport unchanged. Mac JieLi compiler/official pinned FM-1 V15 required.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import FunctionType

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PARENT=HERE/'build_beta67.py'
if not PARENT.is_file(): raise SystemExit('STOP: Beta67 FIX1 parent builder missing')
spec=importlib.util.spec_from_file_location('bb68_parent_beta67',PARENT)
b67=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b67)
from beta68_header_patch import patch, validate, IDENTITY, BASE, FEATURE

base=b67.base
b643=b67.b643

# Parent source generation first executes every inherited Beta67 gate. Only
# after those pass do we patch native five-lane navigation and promote identity.
_prev=base.SEED['materialise_beta43']
def materialise_beta68():
    hashes=_prev()
    gen=base.GEN/'bboy_beta43.c'
    if not gen.is_file(): raise SystemExit('STOP: Beta68 generated C missing')
    src=patch(gen.read_text())
    gen.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(gen.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta68

# The existing app linker has a single 8-byte identity constant validated by
# all inherited link checks. Promote JUST that constant; never disable gates.
_orig=base.SEED['build_app']
co=_orig.__code__; consts=list(co.co_consts); hits=[]
for i,v in enumerate(consts):
    if type(v) is bytes and v==BASE.encode(): hits.append((i,None))
    elif type(v) is tuple:
        hits.extend((i,j) for j,x in enumerate(v) if type(x) is bytes and x==BASE.encode())
if len(hits)!=1 or 'required_markers' not in co.co_varnames:
    raise SystemExit('STOP: Beta68 linker identity constant changed or ambiguous')
i,j=hits[0]
if j is None: consts[i]=IDENTITY.encode()
else:
    t=list(consts[i]);t[j]=IDENTITY.encode();consts[i]=tuple(t)
nc=co.replace(co_consts=tuple(consts))
if nc.co_code!=co.co_code or nc.co_names!=co.co_names:
    raise SystemExit('STOP: Beta68 inherited linker safety logic changed')
fn=FunctionType(nc,_orig.__globals__,_orig.__name__,_orig.__defaults__,_orig.__closure__)
fn.__kwdefaults__=_orig.__kwdefaults__
base.SEED['build_app']=fn


LABELS=('BBOY STARTUP','SEQ DESKTOP PARITY',
    'FM PERFORMANCE CHORD ARP','FM VOICE PRIORITY CLEAR',
    'FM SIX VOICE SAFE DSP','FM USER CHORD SIX',
    'DRUM LANE REC SAFE','FM SIX VOICE CPU TEST',
    'FM SIX VOICE PEAK','FM DIAG LCD IDLE',
    'FM SIX NOTE CHORD SEQ','FM OCTAVE LIVE MIDI',
    'EXT FM PITCH LIVE DR RESIZE','DR GLO CLEAR UI CLEAN',
    'LED STABILITY BATTERY HOME','DR PAD LEVEL BAT RIGHT',
    'BASS SEVENTH VOICE','BASS K4 GAIN SAFE',
    'BASS MUSICAL SUSTAIN','BASS SEQ PARITY','BASS SEQ PLAYHEAD',
    'SEQ NAV HEADER')


def check_linked(app: bytes, src: str) -> None:
    validate(src)
    for label in LABELS:
        x=(label+' 978').encode()
        if app.count(x)!=1:
            raise SystemExit('STOP: Beta68 linked marker missing/duplicate '+repr(x))
    for x in (b'BETA 4.3.2 FM-1_978',b'IDENTITY FM-1_978'):
        if app.count(x)!=1:
            raise SystemExit('STOP: Beta68 linked identity missing '+repr(x))
    if app.count(IDENTITY.encode())!=2 or BASE.encode() in app \
           or b'FM-1_976' in app or b'FM-1_975' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: Beta68 stale/wrong linked identity')
    # Inherited Bass/FM/DR/ABC payload presence checks (no DSP/preset edits).
    if b643.b.b63.b59.b56.b54._verified54 is None \
            or app.count(b643.b.b63.b59.b56.b54._verified54)!=1:
        raise SystemExit('STOP: Beta68 inherited factory voice bank changed')
    drums=b643.b.b63.b59.b56.b53._encoded53
    if len(drums)!=16: raise SystemExit('STOP: Beta68 drum bank count changed')
    for x in drums:
        if app.count(x['coded'])!=1:
            raise SystemExit('STOP: Beta68 inherited drum bank changed '+x['file'])
    for x in base.SOURCE_BANK():
        if app.count(x['encoded'])!=1:
            raise SystemExit('STOP: Beta68 inherited sampler payload changed '+x['letter'])
    for v in b643.b.b63.b59.b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(v)!=1:raise SystemExit('STOP: Beta68 DX7 factory voice changed')


def main() -> None:
    ap=argparse.ArgumentParser()
    ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args()
    raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: Beta68 unpinned official V15 stock image')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: Beta68 JieLi toolchain absent')
    app,meta=base.SEED['build_app']()
    app=b67.bb67_fix_legacy_poly_caption(app)
    src=(base.GEN/'bboy_beta43.c').read_text()
    check_linked(app,src)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for x in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if x not in core:raise SystemExit('STOP: Beta68 FM saturation guard absent')
    reserve=base.base.STOCK_APP_SLOT-len(app)
    if reserve<b67.MIN_FREE_APP:raise SystemExit('STOP: Beta68 app reserve below threshold')
    if meta['ram_data_bss']>b67.MAX_RAM_DATA or meta['ram_text']>b67.MAX_RAM_FAST:
        raise SystemExit('STOP: Beta68 memory ceilings exceeded')
    pkg,info=base.base.patch_stock_fwsc(raw,app,IDENTITY)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta68.fwsc';out.write_bytes(pkg)
    pf=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
        cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta68_Preflight.txt').write_text(pf.stdout)
    if pf.returncode or 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pf.stdout:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: Beta68 package preflight failure')
    report=['B-BOY BETA 6.8 -- NATIVE FIVE-LANE SEQ BAR/STEP HEADER',
        '='*64,'',f'Candidate: {out}',f'Identity: {IDENTITY}',
        f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(pkg)}',
        f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',
        f'Free app tail: {reserve}',
        f'RAM data+bss: {meta["ram_data_bss"]} / {b67.MAX_RAM_DATA}',
        f'RAM flash code: {meta["ram_text"]} / {b67.MAX_RAM_FAST}',
        f'Entry point: 0x{meta["entry"]:08X}',
        f'Stock SHA256: {info["stock_sha256"]}',
        f'SLOOP HAL: {meta["sloop_commit"]}',
        'A/B/C/FM/DR: Bass-style BAR current/total, STEP current/total, edit cursor',
        'FIX1: header mask 0x0003 covers strips y0-23 and y24-47; Bass counter advances beyond STEP17',
        'LIVE UI: strip-zero refreshed on playback or edit step movement',
        'BASS: Beta67 sound, timing, controls retained; shared LCD dirty mask corrected',
        'RETAINED: all existing controls, sound, voice/sample/drum banks, clock and boot',
        'NOT INCLUDED: new Bass presets, FX, persistence, sample upload',
        'LIMIT: LCD appearance and extra UI refresh untested on real device',
        'CANDIDATE ONLY: upload firmware+report+preflight for audit BEFORE FLASH']
    (base.BUILD/'Beta68_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pf.stdout);print('Candidate:',out)
    print('UPLOAD THREE FILES for independent binary audit BEFORE FLASH')

if __name__=='__main__':main()
