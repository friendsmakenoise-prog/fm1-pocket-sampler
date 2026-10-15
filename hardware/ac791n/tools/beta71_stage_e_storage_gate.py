#!/usr/bin/env python3
"""Beta71 Stage E: read local FWSC metadata, establish NO storage permission.

OFFLINE ONLY. Never connects to an FM-1. Never writes any firmware file.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[3]
TOOLS=ROOT/'hardware/ac791n/tools'
BUILD=ROOT/'hardware/ac791n/build'
sys.path.insert(0,str(TOOLS))
import beta71_fwsc_format as f
FW_NAME='FM1_BBoy_Beta71_StageD_FM-1_999_CANDIDATE.fwsc'
FW_SHA='7bbb7179c472e18cbcfe58a3985d2e28de78c499f0e53613f33304125077231c'
SOURCE_SHA='c18ec21e2776f301e07952120612e5399c6fd04937e8dfe3d8eb4d37e7c68068'
BANK_SHA='d8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4'


def inspect():
    file=BUILD/FW_NAME
    if not file.is_file():raise RuntimeError('STOP: installed Stage D review candidate file not found at '+str(file))
    data=file.read_bytes()
    if hashlib.sha256(data).hexdigest()!=FW_SHA:
        raise RuntimeError('STOP: expected audited hardware-tested FM-1_999 FWSC SHA mismatch')
    f.BASELINE_ID='FM-1_999'
    entries,region,jlfs,app=f.parse(f.unwrap(data))
    assert len(entries['flash.bin']['data'])==0x93000
    vm=[r for r in jlfs if r[0]=='VM']
    if len(vm)!=1 or vm[0][1]!=0x93000 or vm[0][2]!=0x56000:
        raise RuntimeError('STOP: manufacturer VM definition changed')
    assert app.count(b'FM-1_999')==2
    # Directory offsets in JLFS are relative to 0x4000 flash filesystem root.
    vm_physical=0x4000+vm[0][1]
    vm_end=vm_physical+vm[0][2]
    assert (vm_physical,vm_end)==(0x97000,0xED000)
    gap_start=0x93000;gap_end=vm_physical
    assert gap_end-gap_start==0x4000
    source=BUILD/'beta43_src'/'bboy_beta43.c'
    source_sha=hashlib.sha256(source.read_bytes()).hexdigest() if source.is_file() else None
    if source_sha is not None and source_sha!=SOURCE_SHA:
        raise RuntimeError('STOP: compiled-source fingerprint not Stage D audited source')
    return {'identity':'FM-1_999','firmware_sha256':FW_SHA,'compiled_source_sha256':source_sha,
            'manufacturer_vm_physical':[hex(vm_physical),hex(vm_end)],
            'fwsc_flashbin_end':hex(gap_start),
            'between_flashbin_and_vm':[hex(gap_start),hex(gap_end)],
            'gap_capacity_bytes':gap_end-gap_start,'gap_ownership':'UNPROVEN',
            'gap_physical_contents':'NOT MEASURED', 'gap_update_survival':'UNPROVEN',
            'journal_two_slots_bytes':2*8192,'journal_record_cap_bytes':7936,
            'persistent_device_writes_authorised':0,'status':'BLOCKED — NO DEVICE WRITE/ERASE'}


def main():
    result=inspect()
    BUILD.mkdir(parents=True,exist_ok=True)
    report=BUILD/'Beta71_StageE_Persistence_Gate_Report.txt'
    lines=[
      'B-BOY BETA 7.1 STAGE E — PERSISTENT PROJECT-SAVING SAFETY GATE',
      '='*74,
      'STATUS: OFFLINE DESIGN AND HOST TESTS ONLY — ZERO FLASH WRITES',
      'Known-working version: FM-1_999',
      'Known-working firmware SHA256: '+FW_SHA,
      'Stage D compiled source SHA256: '+str(result['compiled_source_sha256']),
      'Protected existing A/B/C bank SHA256: '+BANK_SHA,
      'FWSC flash.bin archive covers physical 0x00000..0x93000 (exclusive).',
      'Stock JLFS VM starts at relative 0x93000 + root 0x4000 = physical 0x97000.',
      'Manufacturer VM reservation: physical 0x97000..0xED000.',
      'Potential gap: physical 0x93000..0x97000 = 4 x 4096-byte sectors.',
      'THIS GAP HAS NO VERIFIED STORAGE OWNERSHIP. Its actual flash bytes were not read.',
      'A future OTA, erase/update operation, or vendor storage mechanism may own it.',
      'Offline test layout: two separate 8192-byte slots, each 2 erase sectors.',
      'Each contains a <=7936-byte existing BBP1 project and a 256-byte metadata page.',
      'Commit marker is programmed LAST (only after record/metadata readback).',
      'Snapshots >7936 bytes MUST be refused, not truncated; Stage D RAM max is 8192.',
      'A sample-bank SHA mismatch forbids automatic recall.',
      'Never erase the only known-good slot; failed commit keeps previous saved slot.',
      'The host simulator exercises arbitrary interrupted writes, erases, CRC damage,',
      'mismatched sample banks, full slots and generation-counter rollover.',
      'Physical storage authorisation: 0 BYTES; hardware writer does not exist.',
      'Before ANY hardware write: validate ownership of address range with stock docs',
      'or another legitimate namespace; read-and-backup actual data, confirm updater',
      'erase ranges and recovery, simulate actual device flash driver operations,',
      'and independently review a bounded test plan. Do NOT use VM merely because FF.',
      'Before next firmware build: independently establish accepted post-FM-1_999',
      'installer identity scheme. Do not guess that FM-1_A00/1000 will be accepted.',
      'NO FWSC OUTPUT. DO NOT FLASH OR ERASE. FM-1_999 remains baseline.',
    ]
    report.write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))
    print('\nREPORT: '+str(report))
if __name__=='__main__':main()
