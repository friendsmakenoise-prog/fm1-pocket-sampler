#!/usr/bin/env python3
"""Candidate-only Beta6.9.8 FM-1_993: bounded read-only VM page scanner.

Inherits entire Beta697 compile/protection/samples/boot chain. The new scan
uses ota_fread ONLY for a 256-byte page at three hardcoded VM slots; this
builder does not contact hardware and DOES NOT AUTHORISE FLASHING.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,subprocess,sys
from pathlib import Path
from types import FunctionType
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PARENT=HERE/'build_beta697.py'
if not PARENT.is_file():raise SystemExit('STOP: pinned Beta697 builder missing')
spec=importlib.util.spec_from_file_location('bboy_beta697_page_parent',PARENT)
b697=importlib.util.module_from_spec(spec);spec.loader.exec_module(b697)
import beta698_readonly_pages as probe
base=b697.base
PRODUCT=probe.PRODUCT
PREVIOUS=probe.BASE
old_mat=base.SEED['materialise_beta43']
def materialise_beta698():
    hashes=old_mat()
    p=base.GEN/'bboy_beta43.c'
    s=p.read_text()
    b697.probe.validate(s)
    s=probe.patch(s)
    p.write_text(s)
    hashes['bboy_beta43.c']=hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta698

# Identity string in inherited exact link contract changes only 992->993.
old_build=base.SEED['build_app'];co=old_build.__code__;cs=list(co.co_consts);hits=[]
for i,c in enumerate(cs):
    if type(c) is bytes and c==PREVIOUS.encode():hits.append((i,None))
    elif type(c) is tuple:
        hits.extend((i,j) for j,v in enumerate(c) if type(v) is bytes and v==PREVIOUS.encode())
if len(hits)!=1 or 'required_markers' not in co.co_varnames:
    raise SystemExit('STOP: inherited Beta697 identity compiler gate changed')
i,j=hits[0]
if j is None:cs[i]=PRODUCT.encode()
else:
    v=list(cs[i]);v[j]=PRODUCT.encode();cs[i]=tuple(v)
newco=co.replace(co_consts=tuple(cs))
if newco.co_code!=co.co_code or newco.co_names!=co.co_names or newco.co_varnames!=co.co_varnames:
    raise SystemExit('STOP: inherited build gate code modified')
fn=FunctionType(newco,old_build.__globals__,old_build.__name__,old_build.__defaults__,old_build.__closure__)
fn.__kwdefaults__=old_build.__kwdefaults__
base.SEED['build_app']=fn

def validate_linked(app:bytes,src:str):
    probe.validate(src)
    if app.count(PRODUCT.encode())!=2 or PREVIOUS.encode() in app:
        raise SystemExit('STOP: linked identity invalid')
    if app.count(probe.FEATURE.encode())!=1:
        raise SystemExit('STOP: linked 698 page-audit feature missing')
    # Inherited 6.9.7, 6.9.4 markers stay at 992 and 991; keep them all.
    shadow_app=app.replace(PRODUCT.encode(),PREVIOUS.encode())
    # Validate EVERY inherited Beta697 and Beta694 linked marker, USB/OTA contract.
    # Ephemeral checking view only: restore Beta697 USB dispatch, preserving
    # every original/fallback handler in the real compiled firmware.
    if src.count(probe.DISPATCH_NEW)!=1 or probe.DISPATCH_OLD in src:
        raise SystemExit('STOP: real candidate USB dispatch not uniquely gated')
    shadow_src=src.replace(PRODUCT,PREVIOUS).replace(probe.DISPATCH_NEW,probe.DISPATCH_OLD)
    b697.validate_linked(shadow_app,shadow_src)
    if any(x in app for x in (b'FM-1_990',b'FM-1_989',b'usb_update_mode')):
        raise SystemExit('STOP: obsolete firmware identity/recovery token')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',required=True,type=Path)
    args=ap.parse_args()
    stock=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(stock).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: pinned official stock firmware SHA mismatch')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: toolchain container unavailable')
    app,meta=base.SEED['build_app']()
    chain=b697.b694.b693.b691.b690.b689.b688.b687.b686.b685.b684.b683.b682.b67
    app=chain.bb67_fix_legacy_poly_caption(app)
    src=(base.GEN/'bboy_beta43.c').read_text()
    validate_linked(app,src)
    app=b697.b694.b693.b691.b690.b689.b688.b687.b686.b685.b684.b683.b682.dp.hide_fm_caption(app)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for token in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if token not in core:raise SystemExit('STOP: original synth DSP guard missing')
    # Inherited validated custom A/B/C bank, exact 3x76800 assets, no code changes postlink.
    shadow_990=app.replace(PRODUCT.encode(),b697.b694.b693.PRODUCT.encode())
    patched_990,offsets,manifest=b697.b694.b693.custom_bank(shadow_990)
    patched=patched_990.replace(b697.b694.b693.PRODUCT.encode(),PRODUCT.encode())
    if len(patched)!=len(app) or patched.count(PRODUCT.encode())!=2:
        raise SystemExit('STOP: post-link bank/identity mismatch')
    mask=bytearray(len(app))
    for off in offsets.values(): mask[off:off+76800]=b'\x01'*76800
    if any(a!=b and not ok for a,b,ok in zip(app,patched,mask)):
        raise SystemExit('STOP: source code altered during sample-bank replacement')
    free=base.base.STOCK_APP_SLOT-len(patched)
    if free<chain.MIN_FREE_APP or meta['ram_data_bss']>chain.MAX_RAM_DATA or meta['ram_text']>chain.MAX_RAM_FAST:
        raise SystemExit('STOP: memory/headroom constraints violated')
    pkg,info=base.base.patch_stock_fwsc(stock,patched,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta698.fwsc';out.write_bytes(pkg)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
                       cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta698_Preflight.txt').write_text(pre.stdout+pre.stderr)
    if pre.returncode or 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pre.stdout:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: original protected firmware preflight failed')
    report=[
        'B-BOY BETA 6.9.8 -- BOUNDED READ-ONLY VM PAGE SCAN (CANDIDATE)',
        '='*75,'',f'Candidate: {out}',f'Identity: {PRODUCT}',
        f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(pkg)}',
        f'App bytes: {len(patched)} / {base.base.STOCK_APP_SLOT}',
        f'Free app tail: {free}',
        f'RAM data+bss: {meta["ram_data_bss"]} / {chain.MAX_RAM_DATA}',
        f'RAM flash code: {meta["ram_text"]} / {chain.MAX_RAM_FAST}',
        f'Entry point: 0x{meta["entry"]:08X}',
        f'Stock SHA256: {info["stock_sha256"]}',f'SLOOP HAL: {meta["sloop_commit"]}',
        f'CUSTOM BANK SHA256: {manifest["total_payload_sha256"]}',
        *[f'ROM sample {ch} @ 0x{offsets[ch]:X}, 76800 bytes' for ch in 'ABC'],
        'NEW: SysEx page request [7D 42 42 01 03 nonceL nonceH slot pageL pageH]',
        'READ: 256 bytes / request, 320 bounded pages per slot, 3 slots, IDLE+JEDEC required',
        'READ: original ota_fread() inside irq_save/irq_restore, zero raw bytes returned',
        'REPORT: per-page FNV32 and FF/zero counts (960 requests for complete 240KiB)',
        'NO: new flash writes, erases, allocator or storage permissions',
        'PRESERVED: original OTA-only write gate 0xE0000..0xE5000',
        'PRESERVED: GET_CAPS, Beta697 three-site probe, OTA/identity fallback',
        'PRESERVED: stock UBOOT, recovery, A/B/C sample banks, DSP and sequencer',
        'IMPORTANT: even a complete erased-region scan CANNOT verify ownership/writability.',
        'IMPORTANT: STOP. DO NOT FLASH UNTIL INDEPENDENT BINARY AUDIT.',
    ]
    (base.BUILD/'Beta698_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout);print('CANDIDATE ONLY:',out)
    print('UPLOAD .fwsc + Beta698_Build_Report.txt + Beta698_Preflight.txt; DO NOT FLASH')
if __name__=='__main__':main()
