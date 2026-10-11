#!/usr/bin/env python3
"""Beta 6.9.1 / FM-1_988: non-destructive six-op Synth and Bass EDIT pages.

Strict successor to audited Beta 6.9.0. Mac JieLi build remains a candidate
until independent binary audit before hardware flashing.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,subprocess,sys
from pathlib import Path
from types import FunctionType
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PARENT=HERE/'build_beta690.py'
if not PARENT.is_file():raise SystemExit('STOP: Beta691 requires build_beta690.py')
spec=importlib.util.spec_from_file_location('bboy_beta690_guarded_parent',PARENT)
b690=importlib.util.module_from_spec(spec);spec.loader.exec_module(b690)
import beta691_operator_edit as dp
base=b690.base

_oldmat=base.SEED['materialise_beta43']
def materialise_beta691():
    hashes=_oldmat()
    p=base.GEN/'bboy_beta43.c'
    if not p.is_file():raise SystemExit('STOP: generated C missing')
    src=dp.patch(p.read_text());p.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta691

_old=base.SEED['build_app'];co=_old.__code__;cs=list(co.co_consts);hits=[]
for i,c in enumerate(cs):
    if type(c) is bytes and c==dp.BASE.encode():hits.append((i,None))
    elif type(c) is tuple:
        hits.extend((i,j) for j,x in enumerate(c) if type(x) is bytes and x==dp.BASE.encode())
if len(hits)!=1 or 'required_markers' not in co.co_varnames:
    raise SystemExit('STOP: Beta691 inherited linker identity missing or ambiguous')
i,j=hits[0]
if j is None:cs[i]=dp.PRODUCT.encode()
else:
    t=list(cs[i]);t[j]=dp.PRODUCT.encode();cs[i]=tuple(t)
newco=co.replace(co_consts=tuple(cs))
if newco.co_code!=co.co_code or newco.co_names!=co.co_names or newco.co_varnames!=co.co_varnames:
    raise SystemExit('STOP: unrelated inherited safety-link code altered')
fn=FunctionType(newco,_old.__globals__,_old.__name__,_old.__defaults__,_old.__closure__)
fn.__kwdefaults__=_old.__kwdefaults__
base.SEED['build_app']=fn


def check_linked(app:bytes,src:str)->None:
    dp.validate(src)
    required=(*dp.prev.prev.LABELS,'BASS TEN PATCH SOFT ATTACK',
              'SHARED FM BASS ENV ADSR','FM BASS OPERATOR EDIT')
    for label in required:
        marker=(label+' 988').encode()
        if app.count(marker)!=1:
            raise SystemExit('STOP: linked Beta691 marker missing/nonunique '+repr(marker))
    for x in (b'BETA 4.3.2 FM-1_988',b'IDENTITY FM-1_988'):
        if app.count(x)!=1:
            raise SystemExit('STOP: linked Beta691 identity missing '+repr(x))
    if app.count(b'FM-1_988')!=2 or any(x in app for x in (
        b'FM-1_987',b'FM-1_986',b'FM-1_985',b'FM-1_984',b'FM-1_983',
        b'FM-1_982',b'FM-1_981',b'FM-1_980',b'usb_update_mode',
        b'2-VOICE RETRIGGER 4.7.1')):
        raise SystemExit('STOP: linked Beta691 identity contamination')
    if app.count(b'FM RETRIGGER 9471')!=1:
        raise SystemExit('STOP: FM retrigger engine absent')
    # Independently hold all assets exactly as in the predecessor family.
    b684=b690.b689.b688.b687.b686.b685.b684
    bank=b684.b683.b682.b68.b643.b.b63.b59.b56.b54._verified54
    if bank is None or app.count(bank)!=1:raise SystemExit('STOP: original FM bank altered')
    drums=b684.b683.b682.b68.b643.b.b63.b59.b56.b53._encoded53
    if len(drums)!=16:raise SystemExit('STOP: drum bank missing')
    for d in drums:
        if app.count(d['coded'])!=1:raise SystemExit('STOP: drum altered '+d['file'])
    for sample in base.SOURCE_BANK():
        if app.count(sample['encoded'])!=1:raise SystemExit('STOP: source sample changed '+sample['letter'])
    voices=b684.b683.b682.b68.b643.b.b63.b59.b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices()
    for voice in voices:
        if app.count(voice)!=1:raise SystemExit('STOP: original synth voice changed')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    raw=ap.parse_args().stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: official pinned FM-1 V15 stock mismatch')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: JieLi toolchain unavailable')
    app,meta=base.SEED['build_app']()
    app=b690.b689.b688.b687.b686.b685.b684.b683.b682.b67.bb67_fix_legacy_poly_caption(app)
    src=(base.GEN/'bboy_beta43.c').read_text();check_linked(app,src)
    app=b690.b689.b688.b687.b686.b685.b684.b683.b682.dp.hide_fm_caption(app)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for x in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if x not in core:raise SystemExit('STOP: MSFA kernel saturation guard missing')
    limit=b690.b689.b688.b687.b686.b685.b684.b683.b682.b67
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<limit.MIN_FREE_APP:raise SystemExit('STOP: insufficient application headroom')
    if meta['ram_data_bss']>limit.MAX_RAM_DATA or meta['ram_text']>limit.MAX_RAM_FAST:
        raise SystemExit('STOP: RAM budget exceeded')
    package,info=base.base.patch_stock_fwsc(raw,app,dp.PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta691.fwsc';out.write_bytes(package)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
        cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta691_Preflight.txt').write_text(pre.stdout)
    if pre.returncode or 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pre.stdout:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: protected boot/recovery preflight failed')
    report=[
        'B-BOY BETA 6.9.1 -- SYNTH + BASS 6-OPERATOR EDIT',
        '='*70,'',f'Candidate: {out}',f'Identity: {dp.PRODUCT}',
        f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(package)}',
        f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',f'Free app tail: {free}',
        f'RAM data+bss: {meta["ram_data_bss"]} / {limit.MAX_RAM_DATA}',
        f'RAM flash code: {meta["ram_text"]} / {limit.MAX_RAM_FAST}',
        f'Entry point: 0x{meta["entry"]:08X}',
        f'Stock SHA256: {info["stock_sha256"]}',f'SLOOP HAL: {meta["sloop_commit"]}',
        'NEW: EDIT toggle from Synth/Bass home, SELECT OP1..OP6 / GLOBAL',
        'NEW: operator output level, coarse, fine, detune and global algorithm/feedback',
        'STORAGE: sparse RAM overrides for 128 Synth + 10 Bass presets; no flash writes',
        'RETAINED: stock 128 FM factory voices byte-for-byte, next-note only changes',
        'RETAINED: Beta690 ENV, two LFOs, Bass tick ARP, FM gain, A/B/C and drums',
        'UNCHANGED: MSFA DSP kernel, clock, allocator, recovery and stock assets',
        'CANDIDATE ONLY: full JieLi build/audit and physical test pending',
    ]
    (base.BUILD/'Beta691_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout);print('Candidate:',out)
    print('UPLOAD firmware, report and preflight for independent audit BEFORE flashing')
if __name__=='__main__':main()
