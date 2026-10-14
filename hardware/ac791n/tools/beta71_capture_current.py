#!/usr/bin/env python3
"""Read-only Beta 7.1 evidence capture. Never compiles, flashes or edits inputs.

Package the exact generated source and newest matching Companion build artifact
for OFFLINE mapping to RAM-only project save hooks. Not firmware validation.
"""
from __future__ import annotations
import argparse
import hashlib
import os
import re
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve()
DEFAULT_ROOT = HERE.parents[3]
FIRMWARE_NAME = re.compile(r'^FM1_BBoy_CustomROM_FM-1_(\d{3})_ABC\.fwsc$')
SOURCE_NAME = 'hardware/ac791n/build/beta43_src/bboy_beta43.c'
MAX_SOURCE = 6 * 1024 * 1024
MAX_FW = 3 * 1024 * 1024
STATE_FAMILIES = ('bb430_', 'bb410_', 'bb65_', 'bb46_', 'bb40_', 'bb_fm_', 'bb69_', 'bb7')


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda: f.read(65536), b''):
            h.update(block)
    return h.hexdigest()


def find_candidates(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted((p for p in folder.iterdir() if p.is_file() and FIRMWARE_NAME.fullmatch(p.name)),
                  key=lambda p: (p.stat().st_mtime_ns, p.name), reverse=True)


def declaration_lines(src: str) -> list[str]:
    lines = src.splitlines()
    decls = []
    # This is an evidence index, NOT a C AST or proven serializer mapping.
    pattern = re.compile(r'^\s*static\s+(?:const\s+)?(?:unsigned\s+|signed\s+)?'
                         r'(?:[\w*]+\s+){0,5}\**\s*(bb[A-Za-z0-9_]+)\s*'
                         r'(?:\[[^\n;]*\]\s*)*(?:=\s*[^\n;]*)?;\s*$')
    for n,line in enumerate(lines,1):
        if len(line)>800 or 'static' not in line or 'bb' not in line:
            continue
        m = pattern.match(line)
        if m and m.group(1).startswith(STATE_FAMILIES):
            decls.append(f'{n}: {line.strip()}')
    return decls[:1200]


def run(root: Path, firmware: Path|None, out: Path, require_fw: bool=True) -> Path:
    source = root / SOURCE_NAME
    if not source.is_file():
        raise ValueError(f'generated source missing: {source}\nRun the existing hardware build first; do NOT substitute an older downloaded source.')
    if not (100_000 < source.stat().st_size <= MAX_SOURCE):
        raise ValueError(f'generated source size unexpected: {source.stat().st_size} bytes')
    raw = source.read_bytes()
    src = raw.decode('utf-8', errors='replace')
    if 'bb430_seq_event' not in src or 'bb430_bpm' not in src or 'bb65_' not in src:
        raise ValueError('source does not contain expected current sequencer anchors')
    if 'FL_RANGE_OK(off, n)' not in src or '0x000E0000u' not in src or '0x000E5000u' not in src:
        raise ValueError('original OTA-only write-gate anchor missing: STOP')
    versions = sorted(set(re.findall(r'FM-1_\d{3}', src)))
    if versions != ['FM-1_994']:
        # Version changes in the future should be reviewed, not silently rejected.
        print('NOTE: source identity differs from previous inventory:',versions)
    fw_folder = Path.home()/'Documents'/'FM1 B-Boy'/'Firmware Updates'
    options = find_candidates(fw_folder)
    if firmware is None:
        firmware = options[0] if options else None
    if require_fw and firmware is None:
        raise ValueError(f'no Companion FWSC found at {fw_folder}; specify --firmware PATH')
    if firmware is not None:
        firmware = firmware.expanduser().resolve()
        if not firmware.is_file() or not (400_000 < firmware.stat().st_size < MAX_FW):
            raise ValueError(f'FWSC missing or size unexpected: {firmware}')
        if not FIRMWARE_NAME.fullmatch(firmware.name):
            raise ValueError('FWSC filename is not a Companion v0.13 verified build; specify exact installed candidate')
    out.parent.mkdir(parents=True,exist_ok=True)
    out = out.resolve()
    report = [
        'B-BOY BETA 7.1 — SOURCE / INSTALLED-FIRMWARE RECONCILIATION INPUT',
        'STAGE B: READ-ONLY OFFLINE CAPTURE. NOT A FIRMWARE CANDIDATE.',
        'NO FLASH WRITE / ERASE / USB ACCESS / COMPILER / REBUILD.',
        '',
        f'Generated source: {source}',
        f'Source SHA256: {hashlib.sha256(raw).hexdigest()}',
        f'Source bytes: {len(raw)}',
        f'Source identity markers: {versions}',
        f'Companion firmware folder: {fw_folder}',
        'Candidate files in that folder (NEWEST FIRST; these are NOT proof of what was flashed):',
    ]
    report += [f'  {i+1}. {p.name} SHA256={sha256(p)}' for i,p in enumerate(options[:20])]
    if firmware is not None:
        report += ['',f'SELECTED FWSC: {firmware}',f'FWSC SHA256: {sha256(firmware)}',
                   f'FWSC bytes: {firmware.stat().st_size}',
                   f'Filename version: FM-1_{FIRMWARE_NAME.fullmatch(firmware.name).group(1)}',
                   'CRITICAL: Please confirm the installed FM-1 VERSION displayed on the hardware.',
                   'The newest BUILT file may not be the latest INSTALLED file.']
    else:
        report.append('SELECTED FWSC: NONE — mapping can start but firmware integration remains blocked.')
    report += ['', 'SOURCE ANCHORS / COUNTS (occurrences, not a full schema):']
    for key in ('bb430_seq_event','bb430_bpm','bb410_track_state','bb65_','bb_fm_',
                'bb430_seq_running','bb_chop_current','ota_fread','FL_RANGE_OK'):
        report.append(f' {key}: {src.count(key)}')
    report += ['', 'POTENTIAL FILE-SCOPE STATE DECLARATIONS (CANDIDATES, NOT VERIFIED):']
    report.extend(declaration_lines(src))
    report += ['', 'EVIDENCE GATE: serialise ONLY stable musical state; exclude active voice/output heads,',
               'timers, USB buffers, playback pointers, thread/IRQ state and transient caches.',
               'STAGE B HAS NOT ALTERED THE BUILD OR ENABLED SAVE ON HARDWARE.',
               'Do NOT commit this output ZIP: it contains your sample-bank firmware.']
    report_txt = '\n'.join(report)+'\n'
    if out.exists():
        raise ValueError(f'output already exists, will not overwrite: {out}')
    fd,temp = tempfile.mkstemp(prefix='bb71_capture_',suffix='.zip',dir=out.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(temp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            z.writestr('Beta71_StageB_Source_Map.txt',report_txt)
            z.write(source,'bboy_beta43.c')
            if firmware is not None:
                z.write(firmware,firmware.name)
        with zipfile.ZipFile(temp,'r') as z:
            bad=z.testzip()
            if bad: raise ValueError('ZIP integrity failure: '+bad)
            assert 'bboy_beta43.c' in z.namelist()
        os.replace(temp,out)
    finally:
        if os.path.exists(temp):os.unlink(temp)
    out.with_suffix('.txt').write_text(report_txt,encoding='utf-8')
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=DEFAULT_ROOT)
    parser.add_argument('--firmware',type=Path,help='exact previously installed Companion firmware; omit to select newest BUILT candidate')
    parser.add_argument('--output',type=Path,help='output ZIP (default repo build/Beta71_StageB_Source_And_Firmware.zip)')
    args=parser.parse_args()
    out=args.output or (args.root/'hardware/ac791n/build/Beta71_StageB_Source_And_Firmware.zip')
    try:p=run(args.root.resolve(),args.firmware,out)
    except (OSError,ValueError,AssertionError) as exc:
        print('STOP:',exc,file=sys.stderr);sys.exit(1)
    print('STAGE B CAPTURE PASS:',p)
    print('Report:',p.with_suffix('.txt'))
    print('UPLOAD the ZIP in this chat; confirm the FM-1 firmware version visible on the unit.')
    print('ZERO firmware changes, ZERO flash writes, ZERO USB access.')


if __name__=='__main__':main()
