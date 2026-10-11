#!/usr/bin/env python3
"""Beta 6.8.5 candidate FM-1_982: Bass sequencer status refresh, on hardware-tested 981.

Reuses the frozen V15 repack/preflight/resource/bank/boot gates through Beta684.
JieLi Mac build and independent binary audit are mandatory before flashing.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,subprocess,sys
from pathlib import Path
from types import FunctionType

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PARENT=HERE/'build_beta684.py'
if not PARENT.is_file():raise SystemExit('STOP: Beta685 missing hardware-tested Beta684 builder')
spec=importlib.util.spec_from_file_location('bb685_parent_981',PARENT)
b684=importlib.util.module_from_spec(spec);spec.loader.exec_module(b684)
import beta685_bass_status_refresh as dp
base=b684.base

_prev=base.SEED['materialise_beta43']
def materialise_beta685():
    hashes=_prev()
    path=base.GEN/'bboy_beta43.c'
    if not path.is_file():raise SystemExit('STOP: Beta685 generated C missing')
    source=dp.patch(path.read_text())
    path.write_text(source)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta685

# Promote only the upstream link marker's one 8-byte build-identity literal.
_old=base.SEED['build_app'];co=_old.__code__;cs=list(co.co_consts);matches=[]
for i,c in enumerate(cs):
    if type(c) is bytes and c==dp.BASE.encode():matches.append((i,None))
    elif type(c) is tuple:
        matches.extend((i,j) for j,x in enumerate(c) if type(x) is bytes and x==dp.BASE.encode())
if len(matches)!=1 or 'required_markers' not in co.co_varnames:
    raise SystemExit('STOP: Beta685 inherited linker guard unexpected')
i,j=matches[0]
if j is None:cs[i]=dp.PRODUCT.encode()
else:
    copied=list(cs[i]);copied[j]=dp.PRODUCT.encode();cs[i]=tuple(copied)
code=co.replace(co_consts=tuple(cs))
if code.co_code!=co.co_code or code.co_names!=co.co_names or code.co_varnames!=co.co_varnames:
    raise SystemExit('STOP: Beta685 modified linker checks')
fn=FunctionType(code,_old.__globals__,_old.__name__,_old.__defaults__,_old.__closure__)
fn.__kwdefaults__=_old.__kwdefaults__
base.SEED['build_app']=fn


def check_linked(app:bytes,src:str):
    dp.validate(src)
    for label in (*dp.LABELS,'BASS SEQ STATUS REFRESH'):
        mark=(label+' 982').encode()
        if app.count(mark)!=1:raise SystemExit('STOP: Beta685 linked marker missing/duplicate '+repr(mark))
    for marker in (b'BETA 4.3.2 FM-1_982',b'IDENTITY FM-1_982'):
        if app.count(marker)!=1:raise SystemExit('STOP: Beta685 linked identity mismatch '+repr(marker))
    if app.count(b'FM-1_982')!=2 or any(x in app for x in (
          b'FM-1_981',b'FM-1_980',b'FM-1_979',b'FM-1_978',b'FM-1_977',b'FM-1_976',
          b'FM-1_975',b'usb_update_mode',b'2-VOICE RETRIGGER 4.7.1')):
        raise SystemExit('STOP: Beta685 stale identity or UI caption survived')
    if app.count(b'FM RETRIGGER 9471')!=1:
        raise SystemExit('STOP: Beta685 retrigger fix marker absent')
    bank=b684.b683.b682.b68.b643.b.b63.b59.b56.b54._verified54
    if bank is None or app.count(bank)!=1:
        raise SystemExit('STOP: Beta685 FM factory patch bank changed')
    drums=b684.b683.b682.b68.b643.b.b63.b59.b56.b53._encoded53
    if len(drums)!=16:raise SystemExit('STOP: Beta685 expected sixteen drum samples')
    for d in drums:
        if app.count(d['coded'])!=1:raise SystemExit('STOP: Beta685 drum sample changed '+d['file'])
    for sample in base.SOURCE_BANK():
        if app.count(sample['encoded'])!=1:raise SystemExit('STOP: Beta685 A/B/C sample changed '+sample['letter'])
    b643=b684.b683.b682.b68.b643
    for voice in b643.b.b63.b59.b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(voice)!=1:raise SystemExit('STOP: Beta685 factory voice changed')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    raw=ap.parse_args().stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: Beta685 official pinned V15 stock image required')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: Beta685 pinned JieLi Docker/compiler unavailable')
    app,meta=base.SEED['build_app']()
    app=b684.b683.b682.b67.bb67_fix_legacy_poly_caption(app)
    source=(base.GEN/'bboy_beta43.c').read_text()
    check_linked(app,source)
    app=b684.b683.b682.dp.hide_fm_caption(app)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for marker in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if marker not in core:raise SystemExit('STOP: Beta685 FM overload saturation guard missing')
    reserve=base.base.STOCK_APP_SLOT-len(app)
    if reserve<b684.b683.b682.b67.MIN_FREE_APP:raise SystemExit('STOP: Beta685 app headroom insufficient')
    if meta['ram_data_bss']>b684.b683.b682.b67.MAX_RAM_DATA or meta['ram_text']>b684.b683.b682.b67.MAX_RAM_FAST:
        raise SystemExit('STOP: Beta685 RAM headroom exceeded')
    package,info=base.base.patch_stock_fwsc(raw,app,dp.PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta685.fwsc';out.write_bytes(package)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
           cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta685_Preflight.txt').write_text(pre.stdout)
    if pre.returncode or 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pre.stdout:
        out.unlink(missing_ok=True);raise SystemExit('STOP: Beta685 outer/boot preflight failed')
    report=['B-BOY BETA 6.8.5 -- BASS SEQUENCER LIVE CLICK/COUNT-IN STATUS',
       '='*67,'',f'Candidate: {out}',f'Identity: {dp.PRODUCT}',
       f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(package)}',
       f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',f'Free app tail: {reserve}',
       f'RAM data+bss: {meta["ram_data_bss"]} / {b684.b683.b682.b67.MAX_RAM_DATA}',
       f'RAM flash code: {meta["ram_text"]} / {b684.b683.b682.b67.MAX_RAM_FAST}',
       f'Entry point: 0x{meta["entry"]:08X}',f'Stock SHA256: {info["stock_sha256"]}',
       f'SLOOP HAL: {meta["sloop_commit"]}',
       'FIX: shared native-SEQ click/count-in helper marks BB430_PAGE_SEQ only;',
       '     Bass SEQ now marks the identical status strips on its own page',
       'RETAINED: Bass MONO/ARP panel, unified LEDs and all 981 screens',
       'RETAINED: FM six voices, Bass mono engine, drums, A/B/C samples',
       'RETAINED: all timing, step-grid, sequencer data and audio DSP',
       'NOT INCLUDED: 50 Bass sounds, anti-click smoothing, FX or storage',
       'LIMIT: live LCD responsiveness must be verified on physical hardware',
       'CANDIDATE ONLY: independent audit of firmware/report/preflight before flash']
    (base.BUILD/'Beta685_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout);print('Candidate:',out)
    print('UPLOAD FWSC, REPORT AND PREFLIGHT BEFORE FLASH')

if __name__=='__main__':main()
