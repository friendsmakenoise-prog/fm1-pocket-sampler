#!/usr/bin/env python3
"""FM-1_991 Beta 6.9.4 CANDIDATE builder: USB read-only GET_CAPS ONLY.

Runs the entire inherited Beta6.9.3 code/source/build/known-bank checks first.
Adds a narrowly anchored read-only handler in the generated app source.
Preserves stock V15 boot/OTA/fwsc packing and write permission gate.
This script does NOT install or flash the candidate.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,subprocess,sys
from pathlib import Path
from types import FunctionType
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PARENT=HERE/'build_beta693.py'
if not PARENT.is_file():raise SystemExit('STOP: require independently reviewed Beta693 builder/source')
spec=importlib.util.spec_from_file_location('bboy_beta693_parent_readonly_caps',PARENT)
b693=importlib.util.module_from_spec(spec);spec.loader.exec_module(b693)
import beta694_readonly_caps as caps
base=b693.base
PRODUCT=caps.PRODUCT
PREVIOUS=caps.BASE
# Retain all 33 inherited linked marker names promoted from 990 -> 991.
LABELS=b693.LABELS

_oldmat=base.SEED['materialise_beta43']
def materialise_beta694():
    hashes=_oldmat()  # Beta691 checks + fully validated Beta693 patch first
    p=base.GEN/'bboy_beta43.c'
    src=p.read_text()
    b693.dp.validate(src,promoted=True)
    src=caps.patch(src,LABELS)
    p.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta694

# Keep the existing exact compiled-build identity gate bytecode, replacing only
# its one expected 8-byte identity constant (990 -> 991), nothing else.
_old=base.SEED['build_app'];co=_old.__code__;cs=list(co.co_consts);hits=[]
for i,c in enumerate(cs):
    if type(c) is bytes and c==PREVIOUS.encode():hits.append((i,None))
    elif type(c) is tuple:
        hits.extend((i,j) for j,x in enumerate(c) if type(x) is bytes and x==PREVIOUS.encode())
if len(hits)!=1 or 'required_markers' not in co.co_varnames:
    raise SystemExit('STOP: inherited binary identity build gate missing/ambiguous')
i,j=hits[0]
if j is None:cs[i]=PRODUCT.encode()
else:
    t=list(cs[i]);t[j]=PRODUCT.encode();cs[i]=tuple(t)
newco=co.replace(co_consts=tuple(cs))
if newco.co_code!=co.co_code or newco.co_names!=co.co_names or newco.co_varnames!=co.co_varnames:
    raise SystemExit('STOP: original builder code unexpectedly changed')
fn=FunctionType(newco,_old.__globals__,_old.__name__,_old.__defaults__,_old.__closure__)
fn.__kwdefaults__=_old.__kwdefaults__
base.SEED['build_app']=fn


def validate_linked(app:bytes,src:str)->None:
    caps.validate(src,LABELS)
    if app.count(PRODUCT.encode())!=2 or PREVIOUS.encode() in app:
        raise SystemExit('STOP: linked 991 app identity absent/ambiguous')
    if app.count(caps.FEATURE.encode())!=1:
        raise SystemExit('STOP: compiled GET_CAPS code marker absent/ambiguous')
    if app.count(b693.dp.FEATURE.encode())!=1:
        raise SystemExit('STOP: inherited manual-slicing feature disappeared')
    for label in LABELS:
        if app.count((label+' 991').encode())!=1:
            raise SystemExit('STOP: missing inherited linked feature '+label)
    # The entire inherited Beta693 linked gate is rerun against a temporary,
    # read-only identity/feature-name shadow, not a firmware rewrite.
    old_app=app.replace(PRODUCT.encode(),PREVIOUS.encode())
    old_src=src.replace(PRODUCT,PREVIOUS)
    for label in LABELS:
        old_app=old_app.replace((label+' 991').encode(),(label+' 990').encode())
        old_src=old_src.replace(label+' 991',label+' 990')
    b693.check_linked(old_app,old_src)
    for mark in (b'BETA 4.3.2 FM-1_991',b'IDENTITY FM-1_991'):
        if app.count(mark)!=1:
            raise SystemExit('STOP: boot/application UI identities not promoted')
    if any(s in app for s in (b'FM-1_989',b'FM-1_988',b'usb_update_mode')):
        raise SystemExit('STOP: stale identity or mask-ROM mailbox reference')


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',required=True,type=Path)
    args=ap.parse_args();stock=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(stock).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: pinned official V15 stock image required')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: JieLi toolchain unavailable')
    app,meta=base.SEED['build_app']()
    # Preserve inherited legacy poly caption and UI postlink guards.
    app=b693.b691.b690.b689.b688.b687.b686.b685.b684.b683.b682.b67.bb67_fix_legacy_poly_caption(app)
    src=(base.GEN/'bboy_beta43.c').read_text()
    validate_linked(app,src)
    app=b693.b691.b690.b689.b688.b687.b686.b685.b684.b683.b682.dp.hide_fm_caption(app)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for token in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if token not in core:raise SystemExit('STOP: inherited FM saturation guard missing')
    # Reuse the exact immutable three-track bank replacement validation of
    # 6.9.3 on an ephemeral 990 identity view; no samples from ZIP are modified.
    shadow_app=app.replace(PRODUCT.encode(),PREVIOUS.encode())
    modified_990,offsets,manifest=b693.custom_bank(shadow_app)
    patched=modified_990.replace(PREVIOUS.encode(),PRODUCT.encode())
    if len(patched)!=len(app) or patched.count(PRODUCT.encode())!=2:
        raise SystemExit('STOP: postlink sample-bank identity promotion invalid')
    allowed=bytearray(len(app))
    for off in offsets.values():allowed[off:off+76800]=b'\x01'*76800
    if any(x!=y and not ok for x,y,ok in zip(app,patched,allowed)):
        raise SystemExit('STOP: changing app code/metadata during bank replacement')
    limit=b693.b691.b690.b689.b688.b687.b686.b685.b684.b683.b682.b67
    free=base.base.STOCK_APP_SLOT-len(patched)
    if free<limit.MIN_FREE_APP:raise SystemExit('STOP: insufficient app headroom')
    if meta['ram_data_bss']>limit.MAX_RAM_DATA or meta['ram_text']>limit.MAX_RAM_FAST:
        raise SystemExit('STOP: static/fast RAM budget exceeded')
    pkg,info=base.base.patch_stock_fwsc(stock,patched,PRODUCT)
    output=base.BUILD/'FM1_BBoy_Hardware_Beta694.fwsc';output.write_bytes(pkg)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(output)],
                       cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta694_Preflight.txt').write_text(pre.stdout+pre.stderr)
    if pre.returncode or 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pre.stdout:
        output.unlink(missing_ok=True)
        raise SystemExit('STOP: original boot/firmware preflight did not pass')
    report=[
        'B-BOY BETA 6.9.4 -- USB READ-ONLY CAPABILITY QUERY', '='*70, '',
        f'Candidate: {output}',f'Identity: {PRODUCT}',
        f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(pkg)}',
        f'App bytes: {len(patched)} / {base.base.STOCK_APP_SLOT}',f'Free app tail: {free}',
        f'RAM data+bss: {meta["ram_data_bss"]} / {limit.MAX_RAM_DATA}',
        f'RAM flash code: {meta["ram_text"]} / {limit.MAX_RAM_FAST}',
        f'Entry point: 0x{meta["entry"]:08X}',
        f'Stock SHA256: {info["stock_sha256"]}',f'SLOOP HAL: {meta["sloop_commit"]}',
        f'CUSTOM BANK SHA256: {manifest["total_payload_sha256"]}',
        *[f'ROM sample {ch} @ 0x{offsets[ch]:X}, 76800 bytes' for ch in 'ABC'],
        'NEW: noncommercial SysEx GET_CAPS [7D 42 42 01 01 nonce2]',
        'REPORT: physical boot JEDEC match bool + DECLARED flash and stock VM region, ROM sample bytes',
        'WRITE: report 0 verified writable bytes (NOT a free-space measurement)',
        'NO: new flash reads, writes, erases, storage allocator, audio/ISR changes or OTA mode requests',
        'PRESERVED: every nonmatching SysEx dispatched to original OTA/identity handler',
        'PRESERVED: OTA-only flash-write gate 0xE0000..0xE5000',
        'PRESERVED: original A/B/C 3x76800 bytes, drum/FM/DSP, input/dual-OCT recovery',
        'CAUTION: V15 VM reservation occupies 0x97000..0xED000: no claimed free sectors',
        'CANDIDATE ONLY. DO NOT FLASH until independent binary audit of firmware+report+preflight.',
    ]
    (base.BUILD/'Beta694_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout);print('CANDIDATE ONLY:',output)
    print('UPLOAD .fwsc + Beta694_Build_Report.txt + Beta694_Preflight.txt BEFORE FLASH')
if __name__=='__main__':main()
