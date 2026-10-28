#!/usr/bin/env python3
"""Read-only, conservative *hypothetical* layout calculator. Not allocation approval."""
from pathlib import Path
import argparse,hashlib,zipfile

FLASH_APP_START=0x4120
USED_COMPILED_APP=563936  # FM792 Stage AF raw linked bboy_beta43.bin length
ROM_PHRASE_BYTES=76800*3
SECTOR=4096
POOL_START=0x56000
SLOT_SECTORS=19
POOL_END=POOL_START+3*SLOT_SECTORS*SECTOR
STOCK_APP_END=0x920DC
OEM_VM_START=0x93000
PROJECT_BEGIN=0xA0000
MIN_FW_GUARD=16384

def calculate(bundle:Path):
    with zipfile.ZipFile(bundle) as z:
        if z.testzip() is not None:raise ValueError('bad archive')
        img=z.read('bboy_beta43.bin')
        if len(img)!=USED_COMPILED_APP:raise ValueError('STOP: unexpected FM792 compiled length')
        fw=z.read('FM1_BBoy_Beta904_FM-1_792_VoiceDedup_REVIEW_ONLY.fwsc')
    sha=hashlib.sha256(fw).hexdigest()
    if sha!='57e822c8b2ad472d6ae26b7771d3aefb2b6cb0748a000e9b9cd5b8397c52f5fe':
        raise ValueError('STOP: not independently verified FM792 review FWSC')
    hypothetical_app_end=FLASH_APP_START+USED_COMPILED_APP-ROM_PHRASE_BYTES
    if not hypothetical_app_end < POOL_START:raise ValueError('STOP: insufficient hypothetical gap')
    if not POOL_END<=OEM_VM_START-MIN_FW_GUARD:raise ValueError('STOP: pool touches VM margin')
    if PROJECT_BEGIN < OEM_VM_START:raise ValueError('STOP: project overlap')
    lines=[
      'STAGE AH: FM-1_792 SINGLE-COPY AUDIO POOL GEOMETRY — HYPOTHETICAL, NOT FLASH APPROVED',
      'Independent FM792 FWSC SHA256: '+sha,
      f'Current compiled app: {USED_COMPILED_APP} bytes (not an asset-free application)',
      f'Embedded A/B/C phrase data: {ROM_PHRASE_BYTES} bytes',
      f'Naive lower-bound app end, ASSUMING ideal removal without link expansion: 0x{hypothetical_app_end:05X}',
      'THIS IS NOT A LINKER MEASUREMENT: code/data reordering and later linker growth unknown.',
      f'Proposed pool 0x{POOL_START:05X}..0x{POOL_END:05X} (exclusive), {POOL_END-POOL_START} bytes / 57 x 4KiB sectors',
      f'A 0x{POOL_START:05X}..0x{POOL_START+19*SECTOR:05X} (19 sectors, 76,800 bytes + 1,024 padding)',
      f'B 0x{POOL_START+19*SECTOR:05X}..0x{POOL_START+38*SECTOR:05X}',
      f'C 0x{POOL_START+38*SECTOR:05X}..0x{POOL_END:05X}',
      f'Projected ideal app-end -> pool-start gap: {POOL_START-hypothetical_app_end} bytes (NOT guaranteed)',
      f'Pool end -> manufacturer VM at 0x{OEM_VM_START:05X}: {OEM_VM_START-POOL_END} bytes',
      f'Existing app.bin FILE EXTENT still ends at 0x{STOCK_APP_END:05X} and its CRC covers proposed pool.',
      f'The app_area_head CRC likewise still covers proposed pool; this is a HARD STOP on enabling flash writes.',
      'Necessary future conditions: actually relink WITHOUT phrase arrays; measure highest occupied executable',
      '  flash byte and ELF XIP references; establish boot-validated filesystem/CRC boundary independent',
      '  of pool; prove updater will not erase/overwrite pool unexpectedly; review sector read/write safety',
      '  and rollbacks; independently audit source+FWSC. Do not use vendor VM as overflow.',
      'Current AUTHORISED pool: 0 bytes. Stage AH changes NO firmware partition tables.',
      'FM-1_791 hardware remains working baseline; FM-1_792 is auditable dev reference.',
    ]
    return '\n'.join(lines)+'\n'

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--bundle',required=True,type=Path);p.add_argument('--report',required=True,type=Path)
    a=p.parse_args();s=calculate(a.bundle);a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(s);print(s)
