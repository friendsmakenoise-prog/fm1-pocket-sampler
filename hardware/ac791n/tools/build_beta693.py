#!/usr/bin/env python3
"""Beta 6.9.3 FM-1_990: manual slice live UI/split/merge + custom bank preserved.

The pinned 6.9.1 source validation chain runs first; the custom A/B/C 6.9.2
bank is inserted only after the freshly compiled source app is verified.
This creates a REVIEW candidate ONLY. Hardware flash requires independent audit.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,subprocess,sys
from pathlib import Path
from types import FunctionType
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PARENT=HERE/'build_beta691.py'
if not PARENT.is_file():raise SystemExit('STOP: require original Beta691 build wrapper')
spec=importlib.util.spec_from_file_location('bboy_beta691_manual_parent',PARENT)
b691=importlib.util.module_from_spec(spec);spec.loader.exec_module(b691)
import beta693_manual_slice as dp
import beta692_bank_replace as bank692
base=b691.base
SAMPLE_DIR=ROOT/'sample_banks'/'experiment_001'
PRODUCT=dp.PRODUCT
LABELS=(*b691.dp.prev.prev.LABELS,'BASS TEN PATCH SOFT ATTACK',
        'SHARED FM BASS ENV ADSR','FM BASS OPERATOR EDIT')

_oldmat=base.SEED['materialise_beta43']
def materialise_beta693():
    hashes=_oldmat() # complete inherited Beta691 safety source materialisation
    p=base.GEN/'bboy_beta43.c'
    src=p.read_text()
    b691.dp.validate(src)
    src=dp.promote(dp.patch(src),LABELS)
    p.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta693

# Update only the inherited build_app's unique expected 8-byte product ID;
# keep its bytecode/closure/integrity checks otherwise unchanged.
_old=base.SEED['build_app'];co=_old.__code__;cs=list(co.co_consts);hits=[]
for i,c in enumerate(cs):
    if type(c) is bytes and c==dp.BASE.encode():hits.append((i,None))
    elif type(c) is tuple:
        hits.extend((i,j) for j,x in enumerate(c) if type(x) is bytes and x==dp.BASE.encode())
if len(hits)!=1 or 'required_markers' not in co.co_varnames:
    raise SystemExit('STOP: inherited linked identity gate ambiguous')
i,j=hits[0]
if j is None:cs[i]=PRODUCT.encode()
else:
    t=list(cs[i]);t[j]=PRODUCT.encode();cs[i]=tuple(t)
newco=co.replace(co_consts=tuple(cs))
if newco.co_code!=co.co_code or newco.co_names!=co.co_names or newco.co_varnames!=co.co_varnames:
    raise SystemExit('STOP: original build gate altered')
fn=FunctionType(newco,_old.__globals__,_old.__name__,_old.__defaults__,_old.__closure__)
fn.__kwdefaults__=_old.__kwdefaults__
base.SEED['build_app']=fn


def check_linked(app:bytes,src:str):
    dp.validate(src,promoted=True)
    if app.count(PRODUCT.encode())!=2 or dp.BASE.encode() in app:
        raise SystemExit('STOP: linked custom firmware identity absent/ambiguous')
    if app.count(dp.FEATURE.encode())!=1:
        raise SystemExit('STOP: new manual slice feature dropped by linker')
    for label in LABELS:
        if app.count((label+' 990').encode())!=1:
            raise SystemExit('STOP: inherited firmware marker changed '+label)
    # Read-only, ephemeral linked-app view with equivalent old marker names,
    # so the complete previously proven Beta691 linked-bank/voice checks run.
    reference=app.replace(PRODUCT.encode(),dp.BASE.encode())
    previous=src.replace(PRODUCT,dp.BASE)
    for label in LABELS:
        reference=reference.replace((label+' 990').encode(),(label+' 988').encode())
        previous=previous.replace(label+' 990',label+' 988')
    b691.check_linked(reference,previous)
    for mark in (b'BETA 4.3.2 FM-1_990',b'IDENTITY FM-1_990'):
        if app.count(mark)!=1:raise SystemExit('STOP: current firmware identity fields missing')
    if any(x in app for x in (b'FM-1_989',b'FM-1_987',b'usb_update_mode')):
        raise SystemExit('STOP: old identity / recovery token contamination')


def custom_bank(app:bytes)->tuple[bytes,dict[str,int],dict]:
    manifest,replacements=bank692.read_prepared(SAMPLE_DIR)
    original={record['letter']:record['encoded'] for record in base.SOURCE_BANK()}
    if app.count(PRODUCT.encode())!=2:raise SystemExit('STOP: 990 identity not in ROM')
    # Reuse proven Beta692 exact byte-difference guard with a read-only view.
    shadow=app.replace(PRODUCT.encode(),bank692.OLD_ID)
    modified,offsets=bank692.replace(shadow,original,replacements)
    new=modified.replace(bank692.NEW_ID,PRODUCT.encode())
    if len(new)!=len(app) or new.count(PRODUCT.encode())!=2:
        raise SystemExit('STOP: custom bank identity rewrite failed')
    allowed=bytearray(len(app))
    for off in offsets.values():allowed[off:off+bank692.SLOT]=b'\x01'*bank692.SLOT
    if any(a!=b and not ok for a,b,ok in zip(app,new,allowed)):
        raise SystemExit('STOP: non-sample firmware code changed postlink')
    for ch in 'ABC':
        if new[offsets[ch]:offsets[ch]+bank692.SLOT]!=replacements[ch]:
            raise SystemExit('STOP: custom track payload mismatch '+ch)
    return new,offsets,manifest


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    a=ap.parse_args();stock=a.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(stock).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: pinned official V15 firmware required')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: JieLi toolchain unavailable')
    app,meta=base.SEED['build_app']()
    app=b691.b690.b689.b688.b687.b686.b685.b684.b683.b682.b67.bb67_fix_legacy_poly_caption(app)
    src=(base.GEN/'bboy_beta43.c').read_text();check_linked(app,src)
    app=b691.b690.b689.b688.b687.b686.b685.b684.b683.b682.dp.hide_fm_caption(app)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for token in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if token not in core:raise SystemExit('STOP: inherited FM saturation guard missing')
    patched,offsets,manifest=custom_bank(app)
    limit=b691.b690.b689.b688.b687.b686.b685.b684.b683.b682.b67
    free=base.base.STOCK_APP_SLOT-len(patched)
    if free<limit.MIN_FREE_APP:raise SystemExit('STOP: application headroom low')
    if meta['ram_data_bss']>limit.MAX_RAM_DATA or meta['ram_text']>limit.MAX_RAM_FAST:
        raise SystemExit('STOP: static RAM budget exceeded')
    pkg,info=base.base.patch_stock_fwsc(stock,patched,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta693.fwsc';out.write_bytes(pkg)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
                       cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta693_Preflight.txt').write_text(pre.stdout)
    if pre.returncode or 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pre.stdout:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: protected boot/flash preflight rejected')
    report=[
        'B-BOY BETA 6.9.3 -- MANUAL SLICE LIVE UI, SPLIT + MERGE',
        '='*72,'',f'Candidate: {out}',f'Identity: {PRODUCT}',
        f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(pkg)}',
        f'App bytes: {len(patched)} / {base.base.STOCK_APP_SLOT}',
        f'Free app tail: {free}',
        f'RAM data+bss: {meta["ram_data_bss"]} / {limit.MAX_RAM_DATA}',
        f'RAM flash code: {meta["ram_text"]} / {limit.MAX_RAM_FAST}',
        f'Entry point: 0x{meta["entry"]:08X}',
        f'Stock SHA256: {info["stock_sha256"]}',f'SLOOP HAL: {meta["sloop_commit"]}',
        f'CUSTOM BANK SHA256: {manifest["total_payload_sha256"]}',
        *[f'ROM sample {ch} @ 0x{offsets[ch]:X}, 76800 bytes' for ch in 'ABC'],
        'MANUAL: S01 starts, each next key adds boundary and a playable last tail',
        'VISUAL: active playhead/cut counter, gated redraw without waveform recompute',
        'EDIT: stopped 8/16/24/MAN OCT+ splits selected chop; OCT- merges with next',
        'EDIT: last chop merges backward; equal-grid edit becomes custom MAN boundaries',
        'LINK: GLO toggles in all sampler modes; FX remains available for future effects',
        'SAFETY: octave edits commit on solitary release; dual-OCT recovery chord cancels',
        'CAUTION: splitting/merging renumbers keys; existing recorded chop numbers may need updating',
        'PRESERVED: identical three custom sample assets, original drums/FM, engine/clock',
        'PRESERVED: inherited stock UBOOT/OTA/recovery/flash geometry',
        'SOURCE ONLY: built on Mac; independently audit firmware+reports before flashing',
    ]
    (base.BUILD/'Beta693_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout);print('CANDIDATE ONLY:',out)
    print('UPLOAD .fwsc + Beta693_Build_Report.txt + Beta693_Preflight.txt BEFORE FLASH')
if __name__=='__main__':main()
