#!/usr/bin/env python3
"""Compile RAM-only Beta71 Stage C from pinned beta699 source; preserve 997 bank.

REVIEW CANDIDATE ONLY. NEVER AUTO-FLASH. Requires user's original stock V15
and separately hardware-tested FM-1_997 FWSC evidence from Companion.
"""
from __future__ import annotations
import argparse,hashlib,shutil,subprocess,sys,zipfile
from pathlib import Path
import build_beta699 as b699
import beta71_ram_controls as ctl
import beta71_finalize_candidate as final

ROOT=Path(__file__).resolve().parents[3]
HW=ROOT/'hardware'/'ac791n'
BUILD=HW/'build'
PROJECT=HW/'project'
GENERATED=b699.base.GEN
ORIG_MATERIALISE=b699.base.SEED['materialise_beta43']

def patched_materialise():
    hashes=ORIG_MATERIALISE()
    p=GENERATED/'bboy_beta43.c'
    source=p.read_text()
    if hashlib.sha256(source.encode()).hexdigest()!=ctl.PINNED_SOURCE_SHA:
        raise SystemExit('STOP: freshly generated source differs from pinned Stage B source; do not build')
    source=ctl.patch(source)
    p.write_text(source)
    for name in ('bb71_project_format.c','bb71_project_format.h'):
        shutil.copyfile(PROJECT/name,GENERATED/name)
    hashes['bboy_beta43.c']=hashlib.sha256(p.read_bytes()).hexdigest()
    return hashes


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True);ap.add_argument('--reference',type=Path,required=True)
    args=ap.parse_args()
    ref=args.reference.expanduser().resolve()
    if not ref.is_file() or hashlib.sha256(ref.read_bytes()).hexdigest()!=ctl.PINNED_997_FW_SHA:
        raise SystemExit('STOP: require exact FM-1_997 FWSC matching installed hardware')
    candidate=BUILD/'FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc'
    candidate.unlink(missing_ok=True)
    (BUILD/'Beta71_RAM_Build_Report.txt').unlink(missing_ok=True)
    (BUILD/'Beta71_RAM_Preflight.txt').unlink(missing_ok=True)
    (BUILD/'Beta71_RAM_Review_Bundle.zip').unlink(missing_ok=True)
    b699.base.SEED['materialise_beta43']=patched_materialise
    # Reuse full inherited source/link/stock/recovery gates without weakening them.
    argv=sys.argv
    try:
        sys.argv=[str(Path(__file__)),'--stock',str(args.stock)]
        b699.main()
    finally:sys.argv=argv
    b699_out=BUILD/'FM1_BBoy_Hardware_Beta699.fwsc'
    candidate=BUILD/'FM1_BBoy_Beta71_RAM_FM-1_998_CANDIDATE.fwsc'
    blob,info=final.package(b699_out.read_bytes(),ref.read_bytes())
    candidate.write_bytes(blob)
    pre=subprocess.run([sys.executable,str(HW/'tools'/'preflight.py'),str(candidate)],
        cwd=ROOT,text=True,capture_output=True)
    (BUILD/'Beta71_RAM_Preflight.txt').write_text(pre.stdout+pre.stderr)
    if pre.returncode or 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pre.stdout:
        candidate.unlink(missing_ok=True)
        raise SystemExit('STOP: protected candidate preflight failed\n'+pre.stdout+pre.stderr)
    report=[
        'B-BOY BETA 7.1 STAGE C RAM SNAPSHOT -- REVIEW CANDIDATE ONLY',
        'Product: FM-1_998',
        'Installed pinned input: FM-1_997 ('+info['reference_sha256']+')',
        'Candidate SHA256: '+info['sha256'],
        'Firmware bytes: '+str(info['size']),
        'Bank SHA256: '+info['bank_sha256'],
        'Generated source SHA256: '+hashlib.sha256((GENERATED/'bboy_beta43.c').read_bytes()).hexdigest(),
        'Verified original sample addresses: '+str(info['compiled_offsets']),
        'Delta from pinned Beta699 sample offsets: '+str(info['compiled_offset_delta']),
        'Stage C: HOME REC tap captures RAM snapshot; hold REC 900ms recalls',
        'Captures sequencer 5x64 base events, main lane lengths/grid/swing/mutes, bass note row/length, tempo.',
        'OMITS: pad-specific drum-hit grids, velocity/free/raw timings, FM multi-voice note data, sampler chops, synth patches and mixer/FX.',
        'RAM ONLY: Power off discards snapshot; no project flash writes or erases.',
        'TOO EARLY TO FLASH: independent binary audit REQUIRED.',
        'Protected boot/USB/VM/recovery areas retained by inherited build contract and packaging gate.',
    ]
    (BUILD/'Beta71_RAM_Build_Report.txt').write_text('\n'.join(report)+'\n')
    audit_files=[candidate,b699_out,BUILD/'Beta71_RAM_Build_Report.txt',
        BUILD/'Beta71_RAM_Preflight.txt',BUILD/'Beta699_Build_Report.txt',
        BUILD/'Beta699_Preflight.txt',GENERATED/'bboy_beta43.c']
    with zipfile.ZipFile(BUILD/'Beta71_RAM_Review_Bundle.zip','w',zipfile.ZIP_DEFLATED) as review:
        for item in audit_files:
            if not item.is_file():raise SystemExit('STOP: missing review artifact '+str(item))
            review.write(item,item.name)
    print(pre.stdout)
    print('REVIEW ONLY, DO NOT FLASH:',candidate)
    print('UPLOAD hardware/ac791n/build/Beta71_RAM_Review_Bundle.zip FOR INDEPENDENT AUDIT')

if __name__=='__main__':main()
