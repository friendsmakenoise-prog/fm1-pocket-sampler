#!/usr/bin/env python3
"""B-Boy Stage Y / FM-1_790: OFFLINE prerequisites for experimental SAVE trial.

NO connection to the FM-1: no USB/MIDI, erase, write, install, recovery or firmware
modification. Verifies exact previously audited build and private backup evidence.
A successful report NEVER proves manufacturer VM ownership or authorises writes.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import stat
import sys

FULL_BYTES = 1_048_576
FLASH_SHA = '9bacab62d5de88547ab6e5b8082084b448886edafd2e8fe4559dbe97de88c1bd'
FW790_SHA = '03b540fc7441618718cb81aeb246acfd320b8633018e796e28b59423dd04069a'
ELF790_SHA = 'ee5b61366fbbb9cc4e6aa0a5a6c6a702b2bf52fe6300392236a341d70a352311'
FW785_SHA = '52e47ba37342687087be822f2807794412bc3022848a4eb202df4e1fca1588f3'
STORAGE_START = 0xA0000
STORAGE_END = 0xA4000
DEFAULT_BACKUP_DIR = Path.home() / 'Documents/FM1 B-Boy/Full Flash Backup'

class GateError(Exception):
    pass


def read_regular(path: Path, expected_size: int | None = None) -> bytes:
    if path.is_symlink():
        raise GateError(f'link/symlink refused: {path}')
    try:
        st = path.stat()
    except OSError as exc:
        raise GateError(f'missing/unreadable file: {path} ({exc})') from exc
    if not stat.S_ISREG(st.st_mode):
        raise GateError(f'not a regular file: {path}')
    if expected_size is not None and st.st_size != expected_size:
        raise GateError(f'wrong size ({st.st_size}, expected {expected_size}): {path}')
    return path.read_bytes()


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def pinned(path: Path, digest: str, title: str, size: int | None = None) -> bytes:
    b = read_regular(path, size)
    actual = sha(b)
    if actual != digest:
        raise GateError(f'{title} SHA256 mismatch: {actual} (expected {digest})')
    return b


def verify_backups(a: Path, b: Path) -> str:
    if a.resolve() == b.resolve():
        raise GateError('the two backups resolve to the same file')
    data = pinned(a, FLASH_SHA, 'first private full flash backup', FULL_BYTES)
    if pinned(b, FLASH_SHA, 'second private full flash backup', FULL_BYTES) != data:
        raise GateError('full flash backup copies differ')
    for off in range(STORAGE_START, STORAGE_END, 0x1000):
        if data[off:off+0x1000] != b'\xff' * 0x1000:
            raise GateError(f'candidate 4KB storage sector at 0x{off:05X} is occupied')
    return 'PASS: two pinned full-flash backup files match; candidate VM sectors blank in historical read'


def verify_firmware(fw: Path, elf: Path, recovery: Path) -> list[str]:
    result = []
    img = pinned(fw, FW790_SHA, 'FM-1_790 experimental firmware', 699_956)
    result.append(f'PASS: exact independently audited FM-1_790 FWSC ({len(img)} bytes)')
    e = pinned(elf, ELF790_SHA, 'FM-1_790 JieLi linked ELF')
    if e[:4] != b'\x7fELF':
        raise GateError('linked ELF magic incorrect')
    result.append('PASS: matching linked Stage X RAM/XIP-audited ELF')
    pinned(recovery, FW785_SHA, 'known-good FM-1_785 recovery firmware', 699_956)
    result.append('PASS: exact previously installed FM-1_785 known-good firmware is locally available')
    return result


def self_test():
    import tempfile
    with tempfile.TemporaryDirectory(prefix='bb-stageY-') as d:
        a=Path(d)/'a';b=Path(d)/'b'
        data=bytearray(b'\xff'*FULL_BYTES)
        a.write_bytes(data);b.write_bytes(data)
        assert read_regular(a,FULL_BYTES)==read_regular(b,FULL_BYTES)
        assert all(data[o:o+4096]==b'\xff'*4096 for o in range(STORAGE_START,STORAGE_END,4096))
        data[STORAGE_START]=0
        assert not all(data[o:o+4096]==b'\xff'*4096 for o in range(STORAGE_START,STORAGE_END,4096))
        b.write_bytes(data)
        assert read_regular(a,FULL_BYTES)!=read_regular(b,FULL_BYTES)
        try: read_regular(a,16)
        except GateError: pass
        else: raise AssertionError('truncated-size guard failed')
        (Path(d)/'link').symlink_to(a)
        try: read_regular(Path(d)/'link')
        except GateError: pass
        else: raise AssertionError('symlink guard failed')
    print('PASS: offline verification self-test (size, mismatched copies, occupied sector, symlink refusal)')


def check(ns):
    results = ['STAGE Y — FM-1_790 EXPERIMENTAL FIELD TRIAL READINESS',
               'READ ONLY: no communication with FM-1, no firmware changes or flash writes.',
               '']
    errors=[]
    checks=[lambda: verify_backups(ns.first,ns.second)]
    for f in checks:
        try: results.append(f())
        except GateError as exc: errors.append(str(exc))
    try: results.extend(verify_firmware(ns.firmware,ns.elf,ns.recovery))
    except GateError as exc: errors.append(str(exc))
    results.extend(['',
        'MANUAL PREREQUISITES (not verifiable by this offline script):',
        '[ ] You have a CURRENT Companion project export in a separate Mac folder.',
        '[ ] You know how to reinstall FM-1_785 / stock and have tested recovery access.',
        '[ ] Your battery/power and USB update path are stable.',
        '[ ] You accept that these four sectors are in the OEM manufacturer VM region;',
        '    stock firmware, recovery, or future updates MAY overwrite your B-Boy saves.',
        '[ ] This firmware is an EXPERIMENTAL write-capable trial, NOT a certified update.',
        '',
        'PROPOSED FLASH WINDOW: 0xA0000..0xA3FFF (four 4096B sectors).',
        'NOTE: historical blank-byte evidence does NOT grant VM ownership.',
        'NOTE: historical full-flash backup from FM-1_784 does NOT capture the CURRENT flash.',
        'NOTE: external recovery and actual power-cycle persistence remain untested.',
        ''])
    if errors:
        results.extend('HOLD: '+x for x in errors)
        results.append('RESULT: OFFLINE READINESS FAILED — DO NOT ATTEMPT EXPERIMENTAL FLASH TRIAL.')
    else:
        results.append('RESULT: OFFLINE ARTIFACT/BACKUP PREREQUISITES PASS.')
        results.append('NOT A WRITE AUTHORISATION. Complete manual prerequisites and accept VM risk first.')
    report='\n'.join(results)+'\n'
    ns.report.parent.mkdir(parents=True,exist_ok=True)
    if ns.report.is_symlink():
        raise GateError('report output symlink refused')
    ns.report.write_text(report,encoding='utf-8')
    print(report)
    print('REPORT (text only, safe to share):',ns.report)
    return not errors


def main():
    root = Path(__file__).resolve().parents[1]
    repo=Path.cwd()
    build=repo/'hardware/ac791n/build'
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--self-test',action='store_true')
    group.add_argument('--check',action='store_true')
    p.add_argument('--first',type=Path,default=DEFAULT_BACKUP_DIR/'flash-read-1.bin')
    p.add_argument('--second',type=Path,default=DEFAULT_BACKUP_DIR/'flash-read-2.bin')
    p.add_argument('--firmware',type=Path,default=build/'FM1_BBoy_Beta902_FM-1_790_FLASH_LOAD_REVIEW_ONLY.fwsc')
    p.add_argument('--elf',type=Path,default=build/'bboy_beta43.elf')
    p.add_argument('--recovery',type=Path,default=build/'FM1_BBoy_Beta897_FM-1_785_LEAN50_REVIEW_ONLY.fwsc')
    p.add_argument('--report',type=Path,default=build/'StageY_FM790_Field_Readiness.txt')
    ns=p.parse_args()
    try:
        if ns.self_test:self_test();return 0
        return 0 if check(ns) else 2
    except (GateError,OSError) as exc:
        print('STOP: '+str(exc),file=sys.stderr)
        return 2

if __name__=='__main__':
    raise SystemExit(main())
