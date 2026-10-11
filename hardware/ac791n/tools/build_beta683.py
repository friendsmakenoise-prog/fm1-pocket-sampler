#!/usr/bin/env python3
"""FM-1 B-Boy hardware Beta 6.8.3 (FM-1_980): unified sequencer displays.

Builder overlay on Mac-compiled Beta 6.8 FIX2C. Compiles through the SAME
pinned JieLi toolchain; inherits baseline build gates, source bank guards,
stock-image repacker, resource ceilings and USB/recovery checks.
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, subprocess, sys
from pathlib import Path
from types import FunctionType

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PARENT=HERE/'build_beta682.py'
if not PARENT.is_file():raise SystemExit('STOP: Beta683 requires physically tested FIX2C builder')
spec=importlib.util.spec_from_file_location('bb683_parent_fix2c',PARENT)
b682=importlib.util.module_from_spec(spec);spec.loader.exec_module(b682)
import beta683_seq_parity_patch as dp
base=b682.base

_previous=base.SEED['materialise_beta43']
def materialise_beta683():
    hashes=_previous()
    path=base.GEN/'bboy_beta43.c'
    if not path.is_file():raise SystemExit('STOP: Beta683 generated app C missing')
    src=dp.patch(path.read_text())
    path.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta683

# This changes exactly one byte-literal in the upstream required-markers tuple.
# No executable linker/build logic, symbol checks or safety gates change.
_old=base.SEED['build_app'];co=_old.__code__;cs=list(co.co_consts);matches=[]
for i,c in enumerate(cs):
    if type(c) is bytes and c==dp.BASE.encode():matches.append((i,None))
    elif type(c) is tuple:
        matches.extend((i,j) for j,x in enumerate(c) if type(x) is bytes and x==dp.BASE.encode())
if len(matches)!=1 or 'required_markers' not in co.co_varnames:
    raise SystemExit('STOP: Beta683 unexpected 979 linker identity guard')
i,j=matches[0]
if j is None:cs[i]=dp.PRODUCT.encode()
else:
    copied=list(cs[i]);copied[j]=dp.PRODUCT.encode();cs[i]=tuple(copied)
code=co.replace(co_consts=tuple(cs))
if code.co_code!=co.co_code or code.co_names!=co.co_names or code.co_varnames!=co.co_varnames:
    raise SystemExit('STOP: Beta683 changed linker guard executable code')
fn=FunctionType(code,_old.__globals__,_old.__name__,_old.__defaults__,_old.__closure__)
fn.__kwdefaults__=_old.__kwdefaults__
base.SEED['build_app']=fn


def check_linked(app:bytes,src:str)->None:
    dp.validate(src)
    for label in (*dp.LABELS,'DR PAD NAV','FM CAPTION HIDDEN','ALL SEQ SCREEN PARITY'):
        expected=(label+' 980').encode()
        if app.count(expected)!=1:
            raise SystemExit('STOP: Beta683 linked feature marker mismatch '+repr(expected))
    for literal in (b'BETA 4.3.2 FM-1_980',b'IDENTITY FM-1_980'):
        if app.count(literal)!=1:raise SystemExit('STOP: Beta683 linked ID missing '+repr(literal))
    if app.count(dp.PRODUCT.encode())!=2 or any(x in app for x in (
            b'FM-1_979',b'FM-1_978',b'FM-1_977',b'FM-1_976',b'FM-1_975',b'usb_update_mode')):
        raise SystemExit('STOP: Beta683 stale firmware identity/recovery token')
    # No compressed/dynamic sample or preset bank may disappear or change.
    b643=b682.b68.b643
    bank=b643.b.b63.b59.b56.b54._verified54
    if bank is None or app.count(bank)!=1:
        raise SystemExit('STOP: Beta683 DX factory bank payload changed')
    drum_data=b643.b.b63.b59.b56.b53._encoded53
    if len(drum_data)!=16:raise SystemExit('STOP: Beta683 expected 16 drum sounds')
    for d in drum_data:
        if app.count(d['coded'])!=1:raise SystemExit('STOP: Beta683 drum sound changed '+d['file'])
    for sample in base.SOURCE_BANK():
        if app.count(sample['encoded'])!=1:raise SystemExit('STOP: Beta683 sampler sound changed '+sample['letter'])
    for voice in b643.b.b63.b59.b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(voice)!=1:raise SystemExit('STOP: Beta683 preset voice changed')


def main()->None:
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    raw=ap.parse_args().stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: Beta683 requires official pinned V15 base')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: Beta683 JieLi toolchain/Docker unavailable')
    app,meta=base.SEED['build_app']()
    app=b682.b67.bb67_fix_legacy_poly_caption(app)
    src=(base.GEN/'bboy_beta43.c').read_text()
    check_linked(app,src)
    # Inherited proven UI-caption fix removes only the obsolete standalone
    # POLY 6 NOTES linked string; not part of our three renderer changes.
    app=b682.dp.hide_fm_caption(app)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for token in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if token not in core:raise SystemExit('STOP: Beta683 FM saturation gate lost')
    reserve=base.base.STOCK_APP_SLOT-len(app)
    if reserve<b682.b67.MIN_FREE_APP:raise SystemExit('STOP: Beta683 insufficient flash headroom')
    if meta['ram_data_bss']>b682.b67.MAX_RAM_DATA or meta['ram_text']>b682.b67.MAX_RAM_FAST:
        raise SystemExit('STOP: Beta683 RAM resource ceiling exceeded')
    package,info=base.base.patch_stock_fwsc(raw,app,dp.PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta683.fwsc';out.write_bytes(package)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
                       cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta683_Preflight.txt').write_text(pre.stdout)
    if pre.returncode or 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pre.stdout:
        out.unlink(missing_ok=True);raise SystemExit('STOP: Beta683 boot/recovery preflight failed')
    report=['B-BOY BETA 6.8.3 -- UNIFIED SIX SEQUENCER PAGE INFORMATION',
        '='*66,'',f'Candidate: {out}',f'Identity: {dp.PRODUCT}',
        f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(package)}',
        f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',f'Free app tail: {reserve}',
        f'RAM data+bss: {meta["ram_data_bss"]} / {b682.b67.MAX_RAM_DATA}',
        f'RAM flash code: {meta["ram_text"]} / {b682.b67.MAX_RAM_FAST}',
        f'Entry point: 0x{meta["entry"]:08X}',f'Stock SHA256: {info["stock_sha256"]}',
        f'SLOOP HAL: {meta["sloop_commit"]}',
        'A/B/C/FM: original Sample A reference renderer remains unchanged',
        'DR PAD: independent lanes receive click subdivision, count-in, QNT timing,',
        '        pad HIT count, pad LEVEL, BAR, swing, mute and matching knob/help rows',
        'BASS: moved BPM/transport clear of BASS title; expanded knob legend + global help',
        'RETAINED: BAR/STEP/E navigation on all lanes, two-strip STEP17 display correction',
        'RETAINED: all sequencers, FM/Bass/Drum/Sample DSP, banks and recovery',
        'NOT INCLUDED: new FX, saving, file transfer or extra Bass presets',
        'LIMIT: real LCD layout and full-speed multi-track playback untested',
        'CANDIDATE ONLY: independently audit FWSC+report+preflight before flash']
    (base.BUILD/'Beta683_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout);print('Candidate:',out)
    print('UPLOAD FWSC, REPORT AND PREFLIGHT BEFORE FLASH')

if __name__=='__main__':main()
