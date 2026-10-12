#!/usr/bin/env python3
"""Beta6.9.2 / FM-1_989 first custom A/B/C bank, no firmware code changes.

Build the untouched Beta6.9.1 fully validated app with the same pinned Mac
JieLi compiler and all inherited gates. Replace only 3 x 76800 ROM sample
payload bytes and 2 x 8-byte firmware identity strings in that linked image.
Stock package/UBOOT/recovery is written only using inherited verified repacker.
This produces a candidate; independent byte/CRC audit is mandatory before flash.
"""
from __future__ import annotations
import argparse,hashlib,importlib.util,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PARENT=HERE/'build_beta691.py'
if not PARENT.is_file():raise SystemExit('STOP: original Beta691 build chain missing')
spec=importlib.util.spec_from_file_location('bboy_beta691_reference_build',PARENT)
b691=importlib.util.module_from_spec(spec);spec.loader.exec_module(b691)
import beta692_bank_replace as bank692
base=b691.base
SAMPLE_DIR=ROOT/'sample_banks'/'experiment_001'
PRODUCT=bank692.NEW_ID.decode('ascii')


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args()
    stock=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(stock).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: original pinned FM-1 stock image not verified')
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: JieLi toolchain unavailable')
    manifest,replacements=bank692.read_prepared(SAMPLE_DIR)

    # Make *the exact previously hardware-tested* app, including its original
    # samples. Parent inherits the whole 6.9.0 + 6.8.x + recovery validation.
    app,meta=base.SEED['build_app']()
    app=b691.b690.b689.b688.b687.b686.b685.b684.b683.b682.b67.bb67_fix_legacy_poly_caption(app)
    src=(base.GEN/'bboy_beta43.c').read_text()
    b691.check_linked(app,src)
    app=b691.b690.b689.b688.b687.b686.b685.b684.b683.b682.dp.hide_fm_caption(app)
    core=(base.GEN/'bboy_msfa_core.c').read_text()
    for token in ('bb55_sat_add','(int64_t)y0+(int64_t)y','(uint32_t)phase+(uint32_t)input[i]'):
        if token not in core:raise SystemExit('STOP: MSFA code safety check missing')
    old_source={record['letter']:record['encoded'] for record in base.SOURCE_BANK()}
    patched,offsets=bank692.replace(app,old_source,replacements)
    limit=b691.b690.b689.b688.b687.b686.b685.b684.b683.b682.b67
    if base.base.STOCK_APP_SLOT-len(patched)<limit.MIN_FREE_APP:
        raise SystemExit('STOP: insufficient application free space')
    if meta['ram_data_bss']>limit.MAX_RAM_DATA or meta['ram_text']>limit.MAX_RAM_FAST:
        raise SystemExit('STOP: insufficient RAM/headroom')

    # Original SLOOP OTA/recovery and stock flash layout retained; differences
    # are *only* these 3 payloads, product ID and app/outer CRCs.
    package,info=base.base.patch_stock_fwsc(stock,patched,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta692.fwsc'
    out.write_bytes(package)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],
        cwd=ROOT,capture_output=True,text=True)
    (base.BUILD/'Beta692_Preflight.txt').write_text(pre.stdout)
    if pre.returncode or 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pre.stdout:
        out.unlink(missing_ok=True)
        raise SystemExit('STOP: protected recovery/boot area preflight failed')
    report=[
        'B-BOY BETA 6.9.2 -- FIRST CUSTOM A/B/C SAMPLE BANK / EXPERIMENT 001',
        '='*76,'',f'Candidate: {out}',f'Identity: {PRODUCT}',
        f'Package SHA256: {info["package_sha256"]}',f'Package bytes: {len(package)}',
        f'App bytes: {len(patched)} / {base.base.STOCK_APP_SLOT}',
        f'Free app tail: {base.base.STOCK_APP_SLOT-len(patched)}',
        f'RAM data+bss: {meta["ram_data_bss"]} / {limit.MAX_RAM_DATA}',
        f'RAM flash code: {meta["ram_text"]} / {limit.MAX_RAM_FAST}',
        f'Entry point: 0x{meta["entry"]:08X}',
        f'Stock SHA256: {info["stock_sha256"]}',
        f'SLOOP HAL: {meta["sloop_commit"]}',
        f'BASELINE APP SHA256 (with original sources): {bank692.sha(app)}',
        f'CUSTOM APP SHA256: {bank692.sha(patched)}',
        f'CUSTOM BANK SHA256: {manifest["total_payload_sha256"]}',
        *[f'ROM SOURCE {ch} offset: 0x{offsets[ch]:X}, len {bank692.SLOT}, SHA256 {bank692.sha(replacements[ch])}' for ch in 'ABC'],
        'POST-LINK SCOPE: only three original 76,800-byte A/B/C sample arrays and two FM-1_988 to FM-1_989 identity strings',
        'INHERITED: Beta691 full validated native code, six-operator Synth/Bass EDIT + ENV + LFO + sequencers + factory bank',
        'MIXING: A ~90 BPM, B 110 BPM; these are different tempos and do not sync automatically',
        'B/C: each padded with silence to 5.333s; manually trim if looping',
        'NO FILE TRANSFER OR SAVE: firmware bank replacement only; no flash writes except standard OTA install',
        'CANDIDATE ONLY: submit .fwsc + report + preflight for INDEPENDENT binary audit before flashing'
    ]
    (base.BUILD/'Beta692_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout)
    print('CUSTOM BANK SAMPLE-ONLY CANDIDATE:',out)
    print('UPLOAD .fwsc + Beta692_Build_Report.txt + Beta692_Preflight.txt BEFORE FLASH')
if __name__=='__main__':main()
