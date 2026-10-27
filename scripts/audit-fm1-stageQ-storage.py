#!/usr/bin/env python3
"""PRIVATE-FLASH, READ-ONLY FM-1 AC791N VM ownership/capacity scout.

NEVER writes/modifies any input. Emits only occupancy, VM-sector marker
positions and go/no-go conclusions; raw bytes and secrets remain on the Mac.
The original pinned double read is required. An erased VM sector is NOT free.
"""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path
import sys

SIZE = 0x100000
SHA = '9bacab62d5de88547ab6e5b8082084b448886edafd2e8fe4559dbe97de88c1bd'
SECTOR = 4096
ROOT = Path.home() / 'Documents/FM1 B-Boy/Full Flash Backup'
DEFAULT_OUTPUT = Path('hardware/ac791n/build/StageQ_Physical_VM_ReadOnly_Audit.txt')
RANGES = (
    ('Boot and vendor head',0x00000,0x04000),
    ('Firmware / JLFS application',0x04000,0x93000),
    ('Manufacturer VM / syscfg',0x93000,0xE9000),
    ('Manufacturer BTIF',0xE9000,0xEA000),
    ('Manufacturer USR / patch space',0xEA000,0xFC000),
    ('Manufacturer tail/key_mac vicinity',0xFC000,0x100000),
)
VM_MAGIC = (0x55AAAA54,0xDDEEAA54)

def stop(message: str) -> None:
    raise ValueError('STOP: '+message)

def read_verified(path: Path) -> bytes:
    if not path.is_file() or not path.stat().st_size == SIZE:
        stop(f'required 1 MiB read-only backup is missing/wrong size: {path}')
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=SHA:
        stop(f'backup SHA256 differs from Stage M verified reference: {path}')
    return data

def scan_flash(flash: bytes)->str:
    if len(flash)!=SIZE or hashlib.sha256(flash).hexdigest()!=SHA:
        stop('unverified full device backup')
    lines = [
      'B-BOY STAGE Q — PRIVATE FULL-FLASH STORAGE/OWNERSHIP AUDIT',
      'READ-ONLY; neither script nor reports contain flash payload bytes.',
      'Pinned Stage M double-read SHA256: '+SHA,
      'Device size: 1,048,576 bytes; VM partition boundaries derived from FM-1_786 JLFS.',
      '',
      'SECTION OCCUPANCY (FF means EMPTY BYTES, NOT ALLOCATED STORAGE):',
    ]
    for name,lo,hi in RANGES:
        data=flash[lo:hi]
        live=sum(x!=0xff for x in data)
        sectors=sum(any(c!=0xff for c in flash[p:p+SECTOR]) for p in range(lo,hi,SECTOR))
        lines.append(f'{name}: 0x{lo:05X}..0x{hi:05X}  non-FF={live}/{len(data)}  occupied 4K={sectors}/{(hi-lo)//SECTOR}')
    lines+=['','VENDOR VM SIGNATURE SCAN (not an ID parser):']
    count=0
    for addr in range(0x93000,0xE9000,SECTOR):
        word=int.from_bytes(flash[addr:addr+4],'little')
        if word in VM_MAGIC:
            lines.append(f'JieLi VM sector header at 0x{addr:05X}: '+('ACTIVE/FRESH (inferred)' if word==VM_MAGIC[0] else 'RETIRED (inferred)'))
            count+=1
    if count==0:lines.append('No known JieLi VM sector magic at aligned sector boundaries (layout/version unknown).')
    lines += [
      '',
      'OWNERSHIP / UPDATE / CAPACITY GATE:',
      'BLOCK: 0x93000..0xE9000 is vendor VM regardless of FF occupancy.',
      'BLOCK: 0x99000..0x9D000 is not B-Boy owned just because blank.',
      'BLOCK: 0xE0000..0xE5000 overlaps vendor VM despite inherited OTA-only gate.',
      'BLOCK: BTIF, USR and tail are also vendor-managed; no raw writes.',
      'OPEN: app-specific user VM IDs 1..59 must be proven unused by stock FM-1.',
      'OPEN: active VM quota must support two 7616B BBP1 copies plus KV overhead and GC.',
      'OPEN: vendor syscfg read/write callback symbol + error semantics must be confirmed in linked toolchain.',
      'OPEN: firmware update must preserve new VM keys (retention/migration test).',
      'OPEN: known power-loss and VM garbage-collection guarantee on FM-1 must be verified.',
      'RESULT: READ-ONLY AUDIT COMPLETE; NO VM ID OR NOR SECTOR AUTHORISED FOR PROJECT WRITES.',
    ]
    return '\n'.join(lines)+'\n'

def main()->int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--read1',type=Path,default=ROOT/'flash-read-1.bin')
    ap.add_argument('--read2',type=Path,default=ROOT/'flash-read-2.bin')
    ap.add_argument('--out',type=Path,default=DEFAULT_OUTPUT)
    a=ap.parse_args()
    if a.read1.resolve()==a.read2.resolve():stop('two independent paths required')
    first=read_verified(a.read1.expanduser())
    second=read_verified(a.read2.expanduser())
    if first!=second:stop('backups differ; no storage analysis published')
    text=scan_flash(first)
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(text,encoding='utf-8')
    print(text)
    print('UPLOAD REPORT ONLY:',a.out)
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except (OSError,ValueError) as exc:
        print(str(exc),file=sys.stderr);sys.exit(2)
