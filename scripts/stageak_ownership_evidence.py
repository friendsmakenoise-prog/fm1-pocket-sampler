#!/usr/bin/env python3
"""Stage AK: safe, offline evidence inventory of flash ownership and updater handling.

This tool DOES NOT prove flash ownership. No hardware access, SDK build, flashing,
USB/MIDI connection, source execution, system commands, or NOR writing is performed.
Only the named plain-text report is written. Repository sources are read as data.
"""
from __future__ import annotations
import argparse
from collections import defaultdict
import hashlib
import os
from pathlib import Path
import re
import sys
import zipfile

BUNDLE_SHA='df1da95f0ce6f9060ecb8d583b9c2d10f4de4b5773d013ed8384882440826380'
FWSC='FM1_BBoy_Beta905_FM-1_793_AudioRoute_REVIEW_ONLY.fwsc'
JOURNAL='bbu_flash_adapter.c'
TARGET_REPORT='StageAK_Ownership_Evidence_Report.txt'
SECTOR=4096
APP_CARRIED=(0x00000,0x93000)
OEM_VM=(0x93000,0xE9000)
UNKNOWN_GAP=(0xE9000,0xFF000)
KEY_MAC=(0xFF000,0x100000)  # legacy preflight claim, NOT independently validated by Stage AJ
JOURNAL_RANGE=(0xA0000,0xA4000)
SAMPLE_RANGE=(0x1B296,0x53696)
SAMPLE_BYTES=3*76800
SEARCH_EXT={'.c','.h','.py','.ld','.lds','.s','.S','.mk','.ini','.cfg','.conf','.json','.txt','.sh','.yaml','.yml','.xml','.csv'}
KEY_SOURCE=re.compile(r'(?i)(flash|ota|updat|partition|jlfs|sloop|storage|boot|loader|fm1|bbu|chip|nor|link|vm|ufw|usr|btif|config|key_mac)')
PATTERNS={
 'vendor_layout': re.compile(r'(?i)(?:\b(?:VM|BTIF|USR|key_mac|JLFS|flash_size|flash_capacity)\b|0x0*93000\b|0x0*e9000\b|0x0*ff000\b|0x0*56000\b|partition|layout|flash[_ ]?(?:size|map))'),
 'updater_scope': re.compile(r'(?i)(?:\bFL_RANGE_OK\b|fl_erase4k_ram|fl_prog_ram|ota_fread|chip[_ ]?erase|erase.{0,25}(?:all|range|sector|area)|updat.{0,30}(?:erase|flash|preserv)|flash.{0,25}(?:writ|eras|address|offset)|\bUFW\b)'),
 'journal_authority': re.compile(r'(?i)(?:BBU_BASE|BBU_END|BBU_EXPERIMENTAL_VM_WRITE|write_approved|bbu_hal_erase|bbu_hal_prog|0x0*A0000\b|0x0*A4000\b)'),
}
MAX_FILES=6000
MAX_MATCHES=30

def check(cond, reason):
    if not cond: raise ValueError('STOP: '+reason)

def overlap(a,b):
    return max(a[0],b[0]) < min(a[1],b[1])

def size(a): return a[1]-a[0]

def hexfmt(a): return f'0x{a[0]:05X}..0x{a[1]-1:05X}'

def sha(b): return hashlib.sha256(b).hexdigest()

def offline_controls():
    checks=[
        ('4-KiB sector geometry', SECTOR==4096),
        ('Sample bank size', size(SAMPLE_RANGE)==SAMPLE_BYTES),
        ('Audio occupies firmware carried area',APP_CARRIED[0]<=SAMPLE_RANGE[0]<SAMPLE_RANGE[1]<=APP_CARRIED[1]),
        ('Sample is not aligned to erase sectors',SAMPLE_RANGE[0]%SECTOR!=0 and SAMPLE_RANGE[1]%SECTOR!=0),
        ('OEM VM overlaps experimental B-Boy journal', overlap(OEM_VM,JOURNAL_RANGE)),
        ('Post-VM / pre-key_mac gap insufficient for current phrase bank',size(UNKNOWN_GAP)<SAMPLE_BYTES),
    ]
    check(all(ok for _,ok in checks),'Internal geometry control failed')
    return checks

def allowed_source(path, root):
    if path.suffix not in SEARCH_EXT:return False
    return bool(KEY_SOURCE.search(path.relative_to(root).as_posix()))

def source_paths(root):
    count=0
    for folder, dirs, files in os.walk(root):
        dirs[:]=sorted(d for d in dirs if d not in {'.git','node_modules','.venv','venv','__pycache__','.tox','.pytest_cache','.mypy_cache','.DS_Store'})
        for name in sorted(files):
            p=Path(folder)/name
            if not allowed_source(p,root):continue
            try:
                sz=p.stat().st_size
            except OSError: continue
            if sz>2_500_000 or sz==0:continue
            count+=1
            if count>MAX_FILES: raise ValueError('STOP: source search exceeded bound of 6000 files')
            yield p

def scan_sources(root):
    hits=defaultdict(list); scanned=0; hitfiles=set()
    for p in source_paths(root):
        scanned+=1
        try:
            lines=p.read_text(encoding='utf-8',errors='replace').splitlines()
        except OSError:continue
        rel=p.relative_to(root).as_posix()
        for i,line in enumerate(lines,1):
            for tag,regex in PATTERNS.items():
                if regex.search(line):
                    hitfiles.add(rel)
                    if len(hits[tag])<MAX_MATCHES:
                        snippet=' '.join(line.strip().split())[:200]
                        hits[tag].append((rel,i,snippet))
    return scanned,len(hitfiles),hits

def verify_bundle(path):
    check(path.is_file(),'review ZIP missing')
    with zipfile.ZipFile(path,'r') as z:
        names=z.namelist()
        check(len(names)==len(set(names)),'duplicate ZIP member')
        check(all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in names),'unsafe ZIP name')
        check(z.testzip() is None,'ZIP CRC mismatch')
        check(FWSC in names and JOURNAL in names,'missing required bundled evidence')
        fwsc=z.read(FWSC)
        adapter=z.read(JOURNAL).decode('utf-8',errors='replace')
        check(sha(fwsc)==BUNDLE_SHA,'FWSC differs from pinned FM-1_793')
        check(re.search(r'io\.write_approved\s*=\s*1\b',adapter) is not None,
              'Expected inherited write capability not found: re-evaluate the adapter')
        check('BBU_BASE' in adapter and 'BBU_END' in adapter,'Project journal bounds missing')
        check('0xA0000' in adapter and 'VM' in adapter,'Project journal VM warning missing')
        return len(fwsc),sha(fwsc)

def run(repo,bundle):
    checks=offline_controls()
    fwlen,fwhash=verify_bundle(bundle)
    check(repo.is_dir(),'repository directory missing')
    scanned,hitfiles,hits=scan_sources(repo)
    candidates=[
        'hardware/ac791n/.deps/sloop-fm1/firmware/hal/fm1_flash.h',
        'hardware/ac791n/.deps/sloop-fm1/firmware/hal/fm1_flash.c',
    ]
    out=[
        'STAGE AK — READ-ONLY FLASH OWNERSHIP / UPDATER EVIDENCE INVENTORY',
        'LOCAL EVIDENCE COLLECTION: PASS (if the inputs and source scan completed)',
        'FLASHING / NOR-WRITE APPROVAL: NO — flash ownership and OTA preservation remain unproven',
        '',
        f'Pinned FM-1_793 FWSC SHA-256: {fwhash}',
        f'FWSC member bytes: {fwlen}',
        f'Geometry controls: {len(checks)}/{len(checks)} PASS',
    ]
    out += ['  PASS — '+name for name,_ in checks]
    out += [
        '', 'FLASH REGION ACCOUNTING (endpoints inclusive in displays)',
        f'  Firmware carried flash {hexfmt(APP_CARRIED)} ({size(APP_CARRIED):,} bytes): IMAGE OCCUPIED / not a replacement partition',
        f'  OEM VM descriptor {hexfmt(OEM_VM)} ({size(OEM_VM):,} bytes): OEM OWNED',
        f'  Experimental project journal {hexfmt(JOURNAL_RANGE)} ({size(JOURNAL_RANGE):,} bytes): INSIDE OEM VM — CONFLICT',
        f'  Post-VM/pre-key_mac area {hexfmt(UNKNOWN_GAP)} ({size(UNKNOWN_GAP):,} bytes): OWNERSHIP UNKNOWN',
        f'  Legacy-reported key_mac {hexfmt(KEY_MAC)}: UNCONFIRMED in this stage (prior preflight only)',
        f'  Current A/B/C embedded bank {hexfmt(SAMPLE_RANGE)} ({SAMPLE_BYTES:,} bytes): inside app firmware',
        f'  Erase sectors overlapping A/B/C: 0x{SAMPLE_RANGE[0] & ~4095:05X}..0x{((SAMPLE_RANGE[1]+4095)&~4095)-1:05X}',
        '  Stage AJ previously verified 17,580 FF tail bytes inside app.bin (not re-decoded in this script).',
        f'  Capacity mismatch: {size(UNKNOWN_GAP):,} known-address gap bytes < {SAMPLE_BYTES:,} current sample bytes.',
        '  The gap is NOT certified free and no address in it is authorised for writing.',
        '', 'SDK FILE PRESENCE (file existence does not certify permission)',
    ]
    for p in candidates:out.append(f'  {p}: {"PRESENT" if (repo/p).is_file() else "NOT FOUND"}')
    out += ['',f'Local text files scanned: {scanned}; files with matches: {hitfiles}',
            'Matching lines below are leads for manual review, NOT proof of ownership or OTA retention.']
    for tag in PATTERNS:
        out += ['',f'{tag.upper()} — first {len(hits[tag])} matches (max {MAX_MATCHES})']
        if not hits[tag]:out.append('  No matching source lines found.')
        else:
            out += [f'  {rel}:{lineno}: {line}' for rel,lineno,line in hits[tag]]
    out += ['', 'INDEPENDENT EVIDENCE REQUIRED BEFORE WRITES',
            '1. Confirm whole-chip 1MiB geometry and actual chip identity via safe documentation/read-only device data.',
            '2. Determine physical ownership of BTIF, USR, VM, key_mac and any unallocated sectors.',
            '3. Trace stock/updater erase/replace behaviour, including whether partitions outside flash.bin are preserved.',
            '4. Replace/disable BBU project journal in OEM VM; prove any proposed new location is owned.',
            '5. Design repartition/relink of the embedded 230,400-byte sample bank if a safe owned area cannot be found.',
            '6. Only after independent proof: implement write guards + interruption recovery and separately authorise hardware trials.',
            'NO hardware I/O was attempted. The script only read local source/ZIP and wrote this TXT report.',
            'VERDICT: HOLD — DO NOT FLASH FM-1_793 OR ENABLE SAMPLE/PROJECT NOR WRITES.','']
    return '\n'.join(out)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path('.'))
    p.add_argument('--bundle',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    # Constrain output to the expected report basename to prevent accidental firmware overwrite.
    if a.out.name!=TARGET_REPORT or a.out.suffix!='.txt':
        print('STOP: output must be named '+TARGET_REPORT,file=sys.stderr);return 2
    try:
        result=run(a.repo.resolve(),a.bundle.resolve())
        a.out.parent.mkdir(parents=True,exist_ok=True)
        a.out.write_text(result,encoding='utf-8')
        print(result)
        return 0
    except Exception as exc:
        result='STAGE AK — STOP / INCOMPLETE\n'+str(exc)+'\nNO FLASH / WRITE APPROVAL\n'
        try:
            a.out.parent.mkdir(parents=True,exist_ok=True)
            a.out.write_text(result,encoding='utf-8')
        except OSError: pass
        print(result,file=sys.stderr)
        return 2

if __name__=='__main__':sys.exit(main())
