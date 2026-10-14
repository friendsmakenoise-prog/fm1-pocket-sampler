#!/usr/bin/env python3
"""REVIEW-ONLY: compile Stage D RAM-only candidate from pinned original chain.

Reference is exact previously audited and hardware-confirmed FM-1_998; samples
must match byte-for-byte. Independent audit required BEFORE any hardware flash.
"""
from __future__ import annotations
import argparse,hashlib,shutil,subprocess,sys,zipfile
from pathlib import Path
import build_beta699 as b699
import beta71_stage_d_controls as ctl
import beta71_stage_d_finalize as final
ROOT=Path(__file__).resolve().parents[3]
HW=ROOT/'hardware'/'ac791n';BUILD=HW/'build';PROJECT=HW/'project'
GENERATED=b699.base.GEN
ORIG_MATERIALISE=b699.base.SEED['materialise_beta43']

def patched_materialise():
    hashes=ORIG_MATERIALISE()
    src=GENERATED/'bboy_beta43.c'
    text=src.read_text()
    if hashlib.sha256(text.encode()).hexdigest()!=ctl.PINNED_SOURCE_SHA:
        raise SystemExit('STOP: regenerated source differs from pinned Stage B evidence')
    text=ctl.patch(text)
    src.write_text(text)
    for f in ['bb71_project_format.c','bb71_project_format.h','bb71_stage_d.c']:
        shutil.copyfile(PROJECT/f,GENERATED/f)
    hashes['bboy_beta43.c']=hashlib.sha256(src.read_bytes()).hexdigest()
    return hashes

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--stock',type=Path,required=True);parser.add_argument('--reference',type=Path,required=True)
    a=parser.parse_args()
    ref=a.reference.expanduser().resolve()
    if not ref.exists() or hashlib.sha256(ref.read_bytes()).hexdigest()!=ctl.PINNED_997_FW_SHA:
        raise SystemExit('STOP: exact hardware-confirmed FM-1_998 reference firmware required')
    candidate=BUILD/'FM1_BBoy_Beta71_StageD_FM-1_999_CANDIDATE.fwsc'
    for f in [candidate, BUILD/'Beta71_StageD_Build_Report.txt', BUILD/'Beta71_StageD_Preflight.txt',BUILD/'Beta71_StageD_Review_Bundle.zip']:
        f.unlink(missing_ok=True)
    b699.base.SEED['materialise_beta43']=patched_materialise
    saved=sys.argv
    try:
        sys.argv=[str(Path(__file__)),'--stock',str(a.stock)]
        b699.main()
    finally:sys.argv=saved
    compiled=BUILD/'FM1_BBoy_Hardware_Beta699.fwsc'
    blob,info=final.package(compiled.read_bytes(),ref.read_bytes())
    candidate.write_bytes(blob)
    pre=subprocess.run([sys.executable,str(HW/'tools'/'preflight.py'),str(candidate)],cwd=ROOT,text=True,capture_output=True)
    (BUILD/'Beta71_StageD_Preflight.txt').write_text(pre.stdout+pre.stderr)
    if pre.returncode or 'RESULT: OUTER/BOOT PREFLIGHT PASS' not in pre.stdout:
        candidate.unlink(missing_ok=True)
        raise SystemExit('STOP: protected candidate preflight failed\n'+pre.stdout+pre.stderr)
    report=['B-BOY BETA 7.1 STAGE D: MUSICAL-STATE RAM SNAPSHOT -- REVIEW ONLY',
        'Product: FM-1_999', 'Reference: hardware-tested FM-1_998 '+info['reference_sha256'],
        'Candidate SHA256: '+info['sha256'], 'Candidate bytes: '+str(info['size']),
        'Compiled intermediate SHA256: '+info['compiled_sha256'],
        'ROM A/B/C SHA256 (unchanged): '+info['bank_sha256'],
        'Generated source SHA256: '+hashlib.sha256((GENERATED/'bboy_beta43.c').read_bytes()).hexdigest(),
        'Legacy audio offsets: '+str(info['compiled_offsets']),
        'HOME tap REC saves / hold REC >=900ms restores (while transport stopped)',
        'Snapshot: 5-lane 64-step events plus timing/velocity, six FM voices, bass,',
        'A/B/C chop maps and trim, up to 512 total drum hits across 16 pads,',
        'active FM-preset operator overrides, ten bass overrides, envelopes,',
        'mixer levels/mutes, pad levels, simple LFO settings, BPM.',
        'LIMIT: not all 128 FM preset edits retained, not all FX state,',
        'not all printed arp data, RAM-only, no power-cycle persistence.',
        'CAPACITY: 8192 byte RAM project record, max 512 drum hits; oversized saves refuse.',
        'FLASH: zero new flash-write or erase operations; original OTA-only write gate.',
        'NO AUTOFLASH. Independent audit REQUIRED before any hardware test.']
    (BUILD/'Beta71_StageD_Build_Report.txt').write_text('\n'.join(report)+'\n')
    with zipfile.ZipFile(BUILD/'Beta71_StageD_Review_Bundle.zip','w',zipfile.ZIP_DEFLATED) as z:
        for f in [candidate,compiled,BUILD/'Beta71_StageD_Build_Report.txt',BUILD/'Beta71_StageD_Preflight.txt',BUILD/'Beta699_Build_Report.txt',BUILD/'Beta699_Preflight.txt',GENERATED/'bboy_beta43.c',GENERATED/'bb71_stage_d.c']:
            if not f.is_file():raise SystemExit('STOP: absent review artifact: '+str(f))
            z.write(f,f.name)
    print(pre.stdout)
    print('REVIEW ONLY - DO NOT FLASH:',candidate)
    print('UPLOAD: hardware/ac791n/build/Beta71_StageD_Review_Bundle.zip')
if __name__=='__main__':main()
