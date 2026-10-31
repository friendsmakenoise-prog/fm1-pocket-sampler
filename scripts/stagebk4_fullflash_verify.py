#!/usr/bin/env python3
"""Stage BK4: offline verify TWO independently captured full NOR dumps.

NEVER opens MIDI, firmware tools, flash, a serial port, or the device. Does not
run a subprocess or updater. Emits a small JSON report, not sensitive dumps.
This is a BACKUP INTEGRITY test; it does not prove M-UPGRADE's erase policy,
NOR XIP correctness, ISR timing, or future safe firmware installation.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

FLASH_BYTES=0x100000
SLOT_A=0xA0000
SLOT_BYTES=0x13000
AUDIO_OFFSET=0x400
AUDIO_SIZE=76800
RATE=14400
SLOT_A_END=SLOT_A+SLOT_BYTES
SAVE_BEGIN=0x97000
SAVE_END=0x9B000
FIRMWARE_END=0x93000
AUDIO_SHA='45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6'
AUDIO_CRC=0xd807b786
BASE_DIR=Path.home()/'Documents/FM1 B-Boy/Full Flash Backup'
DEFAULT_FIRST=BASE_DIR/'flash-read-1.bin'
DEFAULT_SECOND=BASE_DIR/'flash-read-2.bin'
ROOT=Path(__file__).resolve().parents[1]
DEFAULT_REPORT=ROOT/'hardware/ac791n/build/stagebk4_backup/StageBK4_FullFlash_Backup_Review.json'
EXPECTED_IMAGE_SHA='c86f0922cf2b9e2818580c6dab29a1c56b2c987ffa8eac59b152e309fb976622'


def sha(blob:bytes)->str:
    return hashlib.sha256(blob).hexdigest()


def check(cond:bool,msg:str)->None:
    if not cond:
        raise ValueError('STOP Stage BK4: '+msg)


def verify_dump_pair(a:bytes,b:bytes,ref:bytes,*,package_flash:bytes|None=None)->dict:
    """Return data-minimised report; reject any contradiction, no repairs."""
    check(len(a)==FLASH_BYTES and len(b)==FLASH_BYTES,
          'each independent dump must be EXACTLY 1,048,576 bytes')
    check(a==b,'two full-flash dumps differ; no backup accepted')
    check(len(ref)==AUDIO_SIZE and sha(ref)==AUDIO_SHA and (zlib.crc32(ref)&0xffffffff)==AUDIO_CRC,
          'local original Sample A not pinned to Stage BJ')
    hdr=a[SLOT_A:SLOT_A+28]
    check(hdr[:4]==b'BBF1','Slot A committed BBF1 header not found in physical dump')
    ver,slot,rate,length,a_crc,h_crc=struct.unpack('<6I',hdr[4:28])
    check((ver,slot,rate,length)==(1,0,RATE,AUDIO_SIZE),
          'Slot A BBF1 header metadata invalid')
    check((zlib.crc32(hdr[4:24])&0xffffffff)==h_crc,
          'BBF1 header CRC32 mismatch')
    sound=a[SLOT_A+AUDIO_OFFSET:SLOT_A+AUDIO_OFFSET+AUDIO_SIZE]
    check(len(sound)==AUDIO_SIZE and (zlib.crc32(sound)&0xffffffff)==a_crc==AUDIO_CRC,
          'Slot A physical audio CRC32 mismatch')
    check(sound==ref and sha(sound)==AUDIO_SHA,
          'Slot A physical audio does not byte-match pinned prepared sample')
    result={
        'result':'PASS TWO FULL NOR DUMPS + COMMITTED SLOT A VERIFIED — UPDATE NOT APPROVED',
        'capture_count':2,
        'dump_bytes_each':FLASH_BYTES,
        'double_read_byte_equal':True,
        'full_flash_sha256':sha(a),
        'slot_A':{'address':hex(SLOT_A),'end_exclusive':hex(SLOT_A_END),
                  'audio_address':hex(SLOT_A+AUDIO_OFFSET),'audio_bytes':AUDIO_SIZE,
                  'bbf1_header_version':ver,'rate_hz':rate,
                  'bbf1_header_crc_valid':True,
                  'audio_crc32':f'{a_crc:08x}','audio_sha256':sha(sound),
                  'exact_match_to_prepared_A':True},
        'preserved_region_snapshots':{
            'project_journal_97000_9afff_sha256':sha(a[SAVE_BEGIN:SAVE_END]),
            'manufacturer_vm_93000_e8fff_sha256':sha(a[0x93000:0xE9000]),
            'boot_00000_03fff_sha256':sha(a[:0x4000])},
        'fm805_firmware_package_region_match':None,
        'fm805_package_comparison_note':'Not supplied; package comparison unverified',
        'no_midi_or_hardware_access':True,
        'no_firmware_install_or_flash_write':True,
        'M_UPGRADE_preservation_proven':False,
        'plain_NOR_XIP_or_realtime_playback_proven':False,
        'hardware_flash_approved':False,
        'next_step':'Keep both full dumps private and independently stored. Audit updater erase policy, then an isolated XIP diagnostic.'
    }
    if package_flash is not None:
        check(len(package_flash)==FIRMWARE_END,'pinned FM805 package flash member size drift')
        match=(a[0x4000:FIRMWARE_END]==package_flash[0x4000:FIRMWARE_END])
        result['fm805_firmware_package_region_match']=match
        result['fm805_package_comparison_note']=(
            'Physical firmware region matches pinned FM805 packaged flash bytes'
            if match else 'Physical firmware region differs from pinned FM805 package; investigate, do not flash'
        )
        if not match:
            result['result']='REVIEW FULL NOR + A VERIFIED; INSTALLED FIRMWARE DIFFERS FROM PINNED IMAGE'
    return result


def compare_reference_fwsc(path:Path)->bytes:
    check(path.is_file(),'pinned FM805 image missing: '+str(path))
    data=path.read_bytes()
    check(sha(data)==EXPECTED_IMAGE_SHA,'pinned FM805 FWSC SHA256 mismatch')
    sys.path.insert(0,str(ROOT/'scripts'))
    import stageaz_fwsc
    _logical,entries=stageaz_fwsc.parse(data,'FM-1_805')
    check(len(entries[0]['raw'])==FIRMWARE_END,'wrong FM805 flash.bin physical size')
    return entries[0]['raw']


def compile_report(first:Path,second:Path,reference:Path,fwsc:Path|None)->dict:
    base={
        'stage':'BK4','purpose':'OFFLINE FULL FLASH DOUBLE-BACKUP AND BBF1 SLOT A AUDIT',
        'backup_first_exists':first.is_file(),
        'backup_second_exists':second.is_file(),
        'hardware_flash_approved':False,
        'no_hardware_or_midi_access':True,
        'full_dumps_should_NOT_be_uploaded':True,
        'note':'M-Flasher is an independent third-party tool. This verifier NEVER invokes it. ROM/download mode entry is a separate manual decision.'
    }
    if not(first.is_file() and second.is_file()):
        base.update(result='WAITING_FOR_TWO_INDEPENDENT_FULL_FLASH_DUMPS',
            required_each_bytes=FLASH_BYTES,
            next_step='Capture two separate READ/BACKUP-only 1 MiB dumps, or specify --first and --second. Never run RESTORE, INSTALL or ERASE.')
        return base
    check(first.resolve()!=second.resolve(),'first and second path are the same file')
    check(first.stat().st_size==FLASH_BYTES and second.stat().st_size==FLASH_BYTES,
          'full flash backup has wrong length')
    check(reference.is_file(),'prepared A.ulaw missing')
    raw1=first.read_bytes();raw2=second.read_bytes();prepared=reference.read_bytes()
    package=compare_reference_fwsc(fwsc) if fwsc is not None else None
    base.update(verify_dump_pair(raw1,raw2,prepared,package_flash=package))
    return base


def main(argv=None)->int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--first',type=Path,default=DEFAULT_FIRST)
    ap.add_argument('--second',type=Path,default=DEFAULT_SECOND)
    ap.add_argument('--reference',type=Path,default=Path.home()/'Documents/FM1 B-Boy/Prepared Samples/A.ulaw')
    ap.add_argument('--fm805-fwsc',type=Path,default=ROOT/'hardware/ac791n/build/stagebi_provisioner/FM1_BBoy_StageBI_FM-1_805_PROVISION_REVIEW_ONLY.fwsc')
    ap.add_argument('--no-firmware-package-comparison',action='store_true',help='Do not compare physical firmware bytes; report unverified')
    ap.add_argument('--output',type=Path,default=DEFAULT_REPORT)
    args=ap.parse_args(argv)
    try:
        result=compile_report(args.first,args.second,args.reference,
            None if args.no_firmware_package_comparison else args.fm805_fwsc)
    except (ValueError,FileNotFoundError,PermissionError,OSError) as e:
        result={'stage':'BK4','result':'STOP','reason':str(e),'hardware_flash_approved':False,
                'no_hardware_or_midi_access':True,'full_dumps_should_NOT_be_uploaded':True}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print('STAGE BK4 — FULL FLASH DOUBLE-BACKUP VERIFIER — OFFLINE / READ ONLY')
    print('RESULT:',result['result'])
    if 'reason' in result:print(result['reason'])
    if 'slot_A' in result:print('AUDIO SHA256:',result['slot_A']['audio_sha256'])
    print('REPORT:',args.output)
    print('NO FLASH COMMANDS, NO USB CONNECTION AND NO SAMPLE WRITES.')
    return 2 if result['result']=='STOP' else 0


if __name__=='__main__':
    raise SystemExit(main())
