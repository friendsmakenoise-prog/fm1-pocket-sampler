#!/usr/bin/env python3
"""Beta 7.1 Stage F: evidence gathering ONLY, NO FM-1/device I/O.

Extracts facts from a PINNED Stage D firmware and user-owned local files.
Never treats an unmeasured gap, a code reference, or 'FF' as writable.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import os
from pathlib import Path
import re

BASE_SHA = '7bbb7179c472e18cbcfe58a3985d2e28de78c499f0e53613f33304125077231c'
STOCK_SHA = 'db1642b2b6fa5c2cccb11ffd13878068bb28601678d3644049f99dc40e7edb8a'
SOURCE_SHA = 'c18ec21e2776f301e07952120612e5399c6fd04937e8dfe3d8eb4d37e7c68068'
FLASH_END = 0x93000
VM_START = 0x97000
VM_END = 0xED000
CAP = 7936
ROOT = Path(__file__).resolve().parents[3]
FILE_NAME = 'FM1_BBoy_Beta71_StageD_FM-1_999_CANDIDATE.fwsc'


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            h.update(chunk)
    return h.hexdigest()


def safe_source_lines(path, patterns, max_results=12):
    """Read-only: return named source line references, not full source or audio."""
    if not path.is_file() or path.stat().st_size>6_000_000:
        return []
    results=[]
    try:
        with path.open('r',encoding='utf-8',errors='replace') as f:
            for n,line in enumerate(f,1):
                if any(p in line for p in patterns):
                    # line number and trigger tokens only. File contents not copied.
                    tokens=sorted(p for p in patterns if p in line)
                    results.append((n,','.join(tokens)))
                    if len(results)==max_results:
                        break
    except OSError:
        return []
    return results


def optional_updater_evidence(path):
    if path is None:
        return ['Updater binary: NOT PROVIDED (set FM1_UPDATER_PATH to an existing M-UPGRADE binary or package if desired).',
                'Updater acceptance of post-999 identity: UNKNOWN; static FWSC fields cannot prove acceptance.']
    p=Path(path).expanduser()
    if not p.is_file() or p.is_symlink() or p.stat().st_size>300_000_000:
        return ['Updater evidence: FILE NOT READ (missing, symlink, or over 300 MB).',
                'Updater acceptance of post-999 identity: UNKNOWN.']
    head=p.open('rb').read(4)
    category='PE' if head[:2]==b'MZ' else ('Mach-O' if head in (bytes.fromhex('feedface'),bytes.fromhex('feedfacf'),bytes.fromhex('cafebabe'),bytes.fromhex('cffaedfe'),bytes.fromhex('cefaedfe')) else 'other')
    return [f'Updater filename: {p.name}', f'Updater size: {p.stat().st_size} bytes',
            f'Updater SHA256: {digest(p)}',f'Updater binary type (header only): {category}',
            'Updater acceptance of post-999 identity: UNKNOWN (hashing a binary cannot prove accepted versions).',
            'Do not upload proprietary installer binaries without checking permission.']


def evaluate_report(stage_e_text):
    keys = ('Physical storage authorisation: 0 BYTES',
            'Potential gap:', '0x93000..0x97000',
            'NO FWSC OUTPUT', 'FM-1_999')
    missing=[k for k in keys if k not in stage_e_text]
    if missing:
        raise ValueError('STOP: Stage E safety gate report not recognised: '+', '.join(missing))
    if ('hardware writer does not exist' not in stage_e_text or
        'THIS GAP HAS NO VERIFIED STORAGE OWNERSHIP' not in stage_e_text):
        raise ValueError('STOP: stage E ownership disclaimer missing')


def inspect(root=ROOT, updater_path=None):
    root=Path(root)
    build=root/'hardware/ac791n/build'
    fw=build/FILE_NAME
    if not fw.is_file():
        raise ValueError('STOP: hardware-tested FM-1_999 candidate missing: '+str(fw))
    if digest(fw)!=BASE_SHA:
        raise ValueError('STOP: FM-1_999 firmware does not match hardware-tested SHA256')
    gate=build/'Beta71_StageE_Persistence_Gate_Report.txt'
    if not gate.is_file():raise ValueError('STOP: Stage E report missing')
    evaluate_report(gate.read_text(encoding='utf-8'))
    source=build/'beta43_src/bboy_beta43.c'
    if not source.is_file() or digest(source)!=SOURCE_SHA:
        raise ValueError('STOP: expected Stage D compiled source not present or SHA mismatch')
    parser=root/'hardware/ac791n/tools/beta71_fwsc_format.py'
    if not parser.is_file():raise ValueError('STOP: pinned FWSC parser missing (Stage C prerequisite)')
    spec=importlib.util.spec_from_file_location('bb71stageFreader',parser)
    if spec is None or spec.loader is None:raise ValueError('STOP: FWSC parser unavailable')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.BASELINE_ID='FM-1_999'
    pkg=fw.read_bytes()
    entries,reg,jlfs,app=mod.parse(mod.unwrap(pkg))
    vm=[r for r in jlfs if r[0]=='VM']
    if len(entries['flash.bin']['data'])!=FLASH_END or len(vm)!=1:
        raise ValueError('STOP: FWSC flash region or VM unexpected')
    phys_vm=0x4000+vm[0][1]
    if (phys_vm,phys_vm+vm[0][2])!=(VM_START,VM_END):
        raise ValueError('STOP: stock VM allocation changed')
    if app.count(b'FM-1_999')!=2:
        raise ValueError('STOP: firmware identity ambiguous')
    lines=[
        'B-BOY BETA 7.1 STAGE F — STORAGE OWNERSHIP & VERSION EVIDENCE',
        '='*72,
        'STATUS: OFFLINE READ-ONLY EVIDENCE; NO DEVICE/USB ACCESS, NO FWSC OUTPUT',
        'Verified hardware-tested FM-1_999 SHA256: '+BASE_SHA,
        'Verified Stage D source SHA256: '+SOURCE_SHA,
        f'Archived flash.bin end: 0x{FLASH_END:05X} (archive coverage only)',
        f'JLFS VM reservation: 0x{VM_START:05X}..0x{VM_END:05X} (exclusive)',
        f'Unallocated-by-this-archive candidate gap: 0x{FLASH_END:05X}..0x{VM_START:05X} ({VM_START-FLASH_END} bytes)',
        'Flash physical bytes inside gap: UNKNOWN — this software DID NOT read them.',
        'Gap ownership: NOT VERIFIED. Firmware update erase behavior: NOT VERIFIED.',
        'Gap retention across M-UPGRADE/stock recovery: NOT VERIFIED.',
        'No stock/vendor grant or dedicated B-Boy namespace is provided by the Stage E report.',
        f'Provisional two-copy journal limit: {CAP} bytes per copy (Stage D RAM maximum 8192).',
        'Snapshot greater than 7936 bytes must be rejected, not truncated.',
        'FM-1_999 identity present twice in verified plaintext app.',
        'Identity field width is 8 bytes. That does NOT prove a post-999 version will install.',
        'FIRMWARE IDENTITY AFTER 999: BLOCKED pending real M-UPGRADE acceptance evidence.',
        '',
        'STOCK REFERENCE:',
    ]
    stock=root/'hardware/ac791n/reference/FM-1.fwsc'
    if stock.is_file():
        v=digest(stock)
        lines.extend([f'Local original V15 file SHA256: {v}',
                      'Original stock pinned: '+('PASS' if v==STOCK_SHA else 'FAIL — unexpected stock file')])
    else:
        lines.append('Stock reference not available locally (optional)')
    lines.extend(['', 'CURRENT FLASH-OPERATION SOURCE REFERENCES (not proof of storage ownership):'])
    pats=('FL_RANGE_OK(', '0x000E0000u', 'ota_fread(', 'fl_erase(', 'flash_erase(', 'norflash_erase(')
    matches=safe_source_lines(source,pats)
    lines.extend(f'  bboy_beta43.c:{number} : {tokens}' for number,tokens in matches)
    if not matches:lines.append('  No listed patterns found in compiled source')
    lines.extend(['', 'OPTIONAL M-UPGRADE EVIDENCE:'])
    lines.extend(optional_updater_evidence(updater_path))
    lines.extend(['','GATE DECISIONS:',
                  'Physical flash read/backup of 0x93000..0x97000: STILL REQUIRED',
                  'Legitimate ownership/namespace for those sectors: STILL REQUIRED',
                  'Actual firmware updater programmed-sector retention: STILL REQUIRED',
                  'Accepted post-FM-1_999 identity scheme: STILL REQUIRED',
                  'Project journal size and atomic commit on real driver: STILL REQUIRED',
                  'PERSISTENT HARDWARE WRITES AUTHORISED: ZERO BYTES',
                  'FM-1_999 remains the known-good hardware recovery baseline.',
                  'NO FLASH, NO ERASE, NO UPDATE, NO CHANGES TO USER PROJECT FILES.'])
    return '\n'.join(lines)+'\n'


def main():
    ap=argparse.ArgumentParser(description='Read-only Stage F evidence; no device I/O.')
    ap.add_argument('--repo',type=Path,default=ROOT)
    ap.add_argument('--updater',type=Path,default=os.environ.get('FM1_UPDATER_PATH'))
    args=ap.parse_args()
    try:
        report=inspect(args.repo,args.updater)
    except (ValueError,OSError,AssertionError) as e:
        raise SystemExit(str(e))
    output=args.repo/'hardware/ac791n/build/Beta71_StageF_Ownership_And_Version_Evidence.txt'
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(report,encoding='utf-8')
    print(report)
    print('REPORT:',output)
    print('STOP: NO DEVICE WRITES AUTHORISED; upload report for review.')

if __name__=='__main__':main()
