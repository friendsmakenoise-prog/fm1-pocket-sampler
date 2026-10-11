#!/usr/bin/env python3
"""FM-1_985 / B-Boy Beta 6.8.8: FM mixer headroom + fine low-level control."""
from __future__ import annotations
import argparse,hashlib,importlib.util,subprocess,sys
from pathlib import Path
from types import FunctionType
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PARENT=HERE/'build_beta687.py'
if not PARENT.is_file():raise SystemExit('STOP: Beta688 needs installed build_beta687.py')
spec=importlib.util.spec_from_file_location('bb688_parent_984',PARENT)
b687=importlib.util.module_from_spec(spec);spec.loader.exec_module(b687)
import beta688_fm_gain as dp
base=b687.base

_previous=base.SEED['materialise_beta43']
def materialise_beta688():
    hashes=_previous()
    p=base.GEN/'bboy_beta43.c'
    if not p.is_file():raise SystemExit('STOP: generated C missing')
    src=dp.patch(p.read_text());p.write_text(src)
    hashes['bboy_beta43.c']=hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes
base.SEED['materialise_beta43']=materialise_beta688

# Change only the one protected inherited expected-ID literal, not its code.
_old=base.SEED['build_app'];co=_old.__code__;cs=list(co.co_consts);matches=[]
for i,c in enumerate(cs):
    if type(c) is bytes and c==dp.BASE.encode():matches.append((i,None))
    elif type(c) is tuple:
        matches.extend((i,j) for j,x in enumerate(c) if type(x) is bytes and x==dp.BASE.encode())
if len(matches)!=1 or 'required_markers' not in co.co_varnames:
    raise SystemExit('STOP: Beta688 inherited linker identity unexpected')
i,j=matches[0]
if j is None:cs[i]=dp.PRODUCT.encode()
else:
    tmp=list(cs[i]);tmp[j]=dp.PRODUCT.encode();cs[i]=tuple(tmp)
newco=co.replace(co_consts=tuple(cs))
if newco.co_code!=co.co_code or newco.co_names!=co.co_names or newco.co_varnames!=co.co_varnames:
    raise SystemExit('STOP: Beta688 altered linked guard code')
fn=FunctionType(newco,_old.__globals__,_old.__name__,_old.__defaults__,_old.__closure__)
fn.__kwdefaults__=_old.__kwdefaults__
base.SEED['build_app']=fn

def check_linked(app:bytes,src:str):
    dp.validate(src)
    for label in (*dp.LABELS, 'FM MIX HEADROOM 6DB CURVE'):
        token=(label+' 985').encode()
        if app.count(token)!=1:raise SystemExit('STOP: linked feature missing/nonunique '+repr(token))
    for x in (b'BETA 4.3.2 FM-1_985',b'IDENTITY FM-1_985'):
        if app.count(x)!=1:raise SystemExit('STOP: linked identity missing '+repr(x))
    if app.count(b'FM-1_985')!=2 or any(x in app for x in (
            b'FM-1_984',b'FM-1_983',b'FM-1_982',b'FM-1_981',b'FM-1_980',
            b'usb_update_mode',b'2-VOICE RETRIGGER 4.7.1')):
        raise SystemExit('STOP: Beta688 stale identity/unsafe caption')
    if app.count(b'FM RETRIGGER 9471')!=1:
        raise SystemExit('STOP: FM retrigger feature missing')
    # Retain all factory data, wave banks, and every prior feature validation.
    b684=b687.b686.b685.b684
    bank=b684.b683.b682.b68.b643.b.b63.b59.b56.b54._verified54
    if bank is None or app.count(bank)!=1:raise SystemExit('STOP: FM factory bank changed')
    drums=b684.b683.b682.b68.b643.b.b63.b59.b56.b53._encoded53
    if len(drums)!=16:raise SystemExit('STOP: drum bank incomplete')
    for d in drums:
        if app.count(d['coded'])!=1:raise SystemExit('STOP: drum PCM changed '+d['file'])
    for sample in base.SOURCE_BANK():
        if app.count(sample['encoded'])!=1:raise SystemExit('STOP: sample payload changed '+sample['letter'])
    for voice in b684.b683.b682.b68.b643.b.b63.b59.b56.b54.b531.b53.b521.b51.b47.b46.factory.validated_voices():
        if app.count(voice)!=1:raise SystemExit('STOP: factory voice changed')

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    raw=ap.parse_args().stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: pinned official FM-1 V15 required')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: JieLi toolchain unavailable')
    app,meta=base.SEED['build_app']()
    app=b687.b686.b685.b684.b683.b682.b67.bb67_fix_legacy_poly_caption(app)
    src=(base.GEN/'bboy_beta43.c').read_text()
    check_linked(app,src)
    app=b687.b686.b685.b684.b683.b682.dp.hide_fm_caption(app)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for token in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if token not in core:raise SystemExit('STOP: inherited FM saturation guards missing')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free < b687.b686.b685.b684.b683.b682.b67.MIN_FREE_APP:
        raise SystemExit('STOP: app headroom too small')
    if meta['ram_data_bss']>b687.b686.b685.b684.b683.b682.b67.MAX_RAM_DATA or \
       meta['ram_text']>b687.b686.b685.b684.b683.b682.b67.MAX_RAM_FAST:
        raise SystemExit('STOP: RAM budget exceeded')
    package,info=base.base.patch_stock_fwsc(raw,app,dp.PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta688.fwsc';out.write_bytes(package)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
        cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta688_Preflight.txt').write_text(pre.stdout)
    if pre.returncode or 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pre.stdout:
        out.unlink(missing_ok=True);raise SystemExit('STOP: outer boot preflight failed')
    report=['B-BOY BETA 6.8.8 -- FM SYNTH MIXER HEADROOM AND FADER TAPER',
        '='*67,'',f'Candidate: {out}',f'Identity: {dp.PRODUCT}',
        f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(package)}',
        f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',f'Free app tail: {free}',
        f'RAM data+bss: {meta["ram_data_bss"]} / {b687.b686.b685.b684.b683.b682.b67.MAX_RAM_DATA}',
        f'RAM flash code: {meta["ram_text"]} / {b687.b686.b685.b684.b683.b682.b67.MAX_RAM_FAST}',
        f'Entry point: 0x{meta["entry"]:08X}',f'Stock SHA256: {info["stock_sha256"]}',
        f'SLOOP HAL: {meta["sloop_commit"]}',
        'FM MIXER: synth output ceiling halved (-6.02 dB) BEFORE independent LFO modulation',
        'FM MIXER: squared 0..100 fader taper gives finer control over hot patches',
        'RETAINED: A/B/C, Bass mono+256-event ARP, FM factory voices, drums, two LFOs',
        'UNCHANGED: FM 6-op voice sound parameters, FM sequence/playback, master output',
        'CANDIDATE ONLY: physical-device balance/CPU check still required']
    (base.BUILD/'Beta688_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout);print('Candidate:',out)
    print('UPLOAD FWSC, REPORT & PREFLIGHT FOR INDEPENDENT AUDIT BEFORE FLASH')
if __name__=='__main__':main()
