#!/usr/bin/env python3
"""FM-1 B-Boy Beta 6.8 FIX2C (FM-1_979): drum pad nav / FM caption UI.

Source-only overlay of Mac-compiled Beta 6.8 FIX1. Inherited compiler, safety
and recovery checks remain active. No effect on sequencing, sound or storage.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,subprocess,sys
from pathlib import Path
from types import FunctionType

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PARENT=HERE/'build_beta68.py'
if not PARENT.is_file():raise SystemExit('STOP: FIX2 requires Beta68 FIX1 parent')
spec=importlib.util.spec_from_file_location('bb682_parent_beta68',PARENT)
b68=importlib.util.module_from_spec(spec);spec.loader.exec_module(b68)
import beta682_display_patch as dp
base=b68.base
b67=b68.b67

_prev=base.SEED['materialise_beta43']
def materialise_beta682():
    hashes=_prev()
    path=base.GEN/'bboy_beta43.c'
    if not path.is_file():raise SystemExit('STOP: FIX2 generated C missing')
    src=dp.patch(path.read_text())
    path.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta682

# Promote just the one link-guard target identity constant to FM-1_979.
_old=base.SEED['build_app']
co=_old.__code__;cs=list(co.co_consts);matches=[]
for i,v in enumerate(cs):
    if type(v) is bytes and v==dp.BASE.encode():matches.append((i,None))
    elif type(v) is tuple:
        matches.extend((i,j) for j,x in enumerate(v) if type(x) is bytes and x==dp.BASE.encode())
if len(matches)!=1 or 'required_markers' not in co.co_varnames:
    raise SystemExit('STOP: FIX2 inherited linker identity not unique')
i,j=matches[0]
if j is None:cs[i]=dp.IDENTITY.encode()
else:
    t=list(cs[i]);t[j]=dp.IDENTITY.encode();cs[i]=tuple(t)
code=co.replace(co_consts=tuple(cs))
if code.co_code!=co.co_code or code.co_names!=co.co_names or code.co_varnames!=co.co_varnames:
    raise SystemExit('STOP: FIX2 legacy linked check unexpectedly altered')
fn=FunctionType(code,_old.__globals__,_old.__name__,_old.__defaults__,_old.__closure__)
fn.__kwdefaults__=_old.__kwdefaults__
base.SEED['build_app']=fn


def check_linked(app: bytes,src: str) -> None:
    dp.validate(src)
    markers=dp.LABELS+('DR PAD NAV','FM CAPTION HIDDEN')
    for m in markers:
        label=(m+' 979').encode()
        if app.count(label)!=1:
            raise SystemExit('STOP: FIX2 missing/duplicate linked feature '+repr(label))
    for m in (b'BETA 4.3.2 FM-1_979',b'IDENTITY FM-1_979'):
        if app.count(m)!=1:raise SystemExit('STOP: FIX2 required linked identity '+repr(m))
    if app.count(dp.IDENTITY.encode())!=2 or any(x in app for x in (
        dp.BASE.encode(),b'FM-1_977',b'FM-1_976',b'FM-1_975',b'usb_update_mode')):
        raise SystemExit('STOP: FIX2 stale identity or forbidden recovery token')
    # Re-use the parent 6.8 precise bank and payload checks without edits.
    b643=b68.b643
    bank=b643.b.b63.b59.b56.b54._verified54
    if bank is None or app.count(bank)!=1:raise SystemExit('STOP: FIX2 factory voice bank changed')
    drums=b643.b.b63.b59.b56.b53._encoded53
    if len(drums)!=16:raise SystemExit('STOP: FIX2 drum bank count changed')
    for d in drums:
        if app.count(d['coded'])!=1:raise SystemExit('STOP: FIX2 drum payload changed '+d['file'])
    for x in base.SOURCE_BANK():
        if app.count(x['encoded'])!=1:raise SystemExit('STOP: FIX2 sampler payload changed '+x['letter'])
    for v in b643.b.b63.b59.b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(v)!=1:raise SystemExit('STOP: FIX2 DX7 voice payload changed')


def main() -> None:
    parser=argparse.ArgumentParser()
    parser.add_argument('--stock',type=Path,required=True)
    args=parser.parse_args()
    raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: FIX2 unpinned official V15 stock firmware')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: FIX2 missing JieLi compiler')
    app,meta=base.SEED['build_app']()
    # Preserve the inherited caption correction and THEN suppress the retired
    # overlapping caption. Exactly one bounded UI-data string can be cleared.
    app=b67.bb67_fix_legacy_poly_caption(app)
    src=(base.GEN/'bboy_beta43.c').read_text()
    check_linked(app,src)
    app=dp.hide_fm_caption(app)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for token in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if token not in core:raise SystemExit('STOP: FIX2 FM saturation gate missing')
    reserve=base.base.STOCK_APP_SLOT-len(app)
    if reserve<b67.MIN_FREE_APP:raise SystemExit('STOP: FIX2 insufficient app reserve')
    if meta['ram_data_bss']>b67.MAX_RAM_DATA or meta['ram_text']>b67.MAX_RAM_FAST:
        raise SystemExit('STOP: FIX2 RAM/resource ceiling exceeded')
    pkg,info=base.base.patch_stock_fwsc(raw,app,dp.IDENTITY)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta682.fwsc';out.write_bytes(pkg)
    pf=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta682_Preflight.txt').write_text(pf.stdout)
    if pf.returncode or 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pf.stdout:
        out.unlink(missing_ok=True);raise SystemExit('STOP: FIX2 outer/boot preflight failed')
    report=['B-BOY BETA 6.8 FIX2C -- DRUM PAD NAV / OBSOLETE FM CAPTION',
        '='*63,'',f'Candidate: {out}',f'Identity: {dp.IDENTITY}',
        f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(pkg)}',
        f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',
        f'Free app tail: {reserve}',
        f'RAM data+bss: {meta["ram_data_bss"]} / {b67.MAX_RAM_DATA}',
        f'RAM flash code: {meta["ram_text"]} / {b67.MAX_RAM_FAST}',
        f'Entry point: 0x{meta["entry"]:08X}',
        f'Stock SHA256: {info["stock_sha256"]}',
        f'SLOOP HAL: {meta["sloop_commit"]}',
        'DR PAD: all eight independent voices use live BAR / STEP / EDIT header',
        'DR PAD: step count 001-128; selected pad label preserved; REC / PLAY / BPM retained',
        'SYNTH: removed old POLY 6 NOTES caption via unique NUL-terminated UI-only string suppression',
        'RETAINED: Beta68 FIX1 two-strip header refresh and Bass step-17 fix',
        'FIX2C: entire original drum renderer preserved except top header and BAR/STEP display insertion',
        'RETAINED: clock, drums, FM/Bass DSP, sample/voice banks, boot/recovery',
        'NOT INCLUDED: new FX / saving / sample transfer',
        'LIMIT: UI behaviour and audio stress still require real FM-1 testing',
        'CANDIDATE ONLY: upload FWSC+report+preflight for independent audit before flash']
    (base.BUILD/'Beta682_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pf.stdout);print('Candidate:',out)
    print('UPLOAD FWSC, REPORT AND PREFLIGHT BEFORE FLASH')

if __name__=='__main__':main()
