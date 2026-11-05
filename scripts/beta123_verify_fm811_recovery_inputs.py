#!/usr/bin/env python3
"""OFFLINE ONLY: verify exact FM811 recovery firmware and all four NOR backups.

This does not connect to FM-1, run M-UPGRADE, flash, send MIDI, or reprogram
any sound. A passing result proves that recovery *inputs* are intact, not
that firmware installation will preserve or restore NOR user banks.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
FW=ROOT/'hardware/ac791n/build/beta110_fm811_review/BBOY_Beta_1_1_0_FM-1_811_ABC_DX7_REVIEW_ONLY_DO_NOT_FLASH.fwsc'
BACKUP=Path.home()/'Documents/FM1 B-Boy/FM811_PreLean_NOR_Backups/FM811_NOR_20261104T225040644528Z'
FW_SHA='76a5887add7338bda10ae44e6bc902cbc97fb832e4bbaaeb1e1114c53fc2d78c'
EXPECTED={
 'A.ulaw':(76800,'2696fb8933034962953a8fc309eea8c37f3a6888386c6aa3c1d064c34d4eb53e'),
 'B.ulaw':(76800,'5a31df512f2eb42c872e1b1ff1f56ab0260a9e9bb543a01e9447681453bdd134'),
 'C.ulaw':(76800,'a2f9407af719bd21e7107421b03ff032059803e72bcfd3e473bea6e316db6399'),
 'dx7_bank.bin':(8192,'1ba92fc8a97a44a0cf1bb29aafeef7f8f01270c4596117ce58c23a6c417b76d3')}

def sha(data):return hashlib.sha256(data).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError('STOP FM811 recovery input check: '+msg)

def check(firmware=FW,backup=BACKUP):
    firmware,backup=Path(firmware).expanduser(),Path(backup).expanduser()
    require(firmware.is_file() and not firmware.is_symlink(),'original FM811 recovery file absent or symlink')
    require(backup.is_dir() and not backup.is_symlink(),'pre-FM812 backup folder absent or symlink')
    raw=firmware.read_bytes()
    require(sha(raw)==FW_SHA,'FM811 firmware SHA-256 not verified; do not flash this file')
    sys.path.insert(0,str(ROOT/'scripts'))
    import stageaz_fwsc as fw
    _,members=fw.parse(raw,'FM-1_811')
    require(members[0]['name']=='flash.bin' and
            members[0]['length']==0x93000,'FM811 flash member length changed')
    manifest_path=backup/'manifest.json'
    require(manifest_path.is_file() and not manifest_path.is_symlink(),'NOR backup manifest unavailable')
    meta=json.loads(manifest_path.read_text())
    require(meta.get('schema')=='BBOY-FM811-PRELEAN-NOR-BACKUP-V1' and
            meta.get('firmware')=='FM-1_811' and
            meta.get('read_only') is True and
            meta.get('physical_double_read_verified') is True and
            meta.get('device_modified') is False and
            set(meta.get('content',{}))==set(EXPECTED),
            'NOR backup manifest provenance unexpected')
    for name,(n,digest) in EXPECTED.items():
        p=backup/name
        require(p.is_file() and not p.is_symlink(),'missing NOR backup '+name)
        filebytes=p.read_bytes()
        require(len(filebytes)==n and sha(filebytes)==digest,'NOR backup corrupted '+name)
        require(meta['content'][name].get('sha256')==digest and
                meta['content'][name].get('bytes')==n,
                'manifest hash/length mismatch '+name)
    print('PASS: exact FM-1_811 rollback FWSC verified SHA-256',FW_SHA)
    print('PASS: complete double-read FM811 NOR archive verified')
    for name,(n,digest) in EXPECTED.items():
        print(' ',name,n,'bytes',digest)
    print('FWSC flash.bin member spans 0x00000..0x92FFF;')
    print('user A/B/C and DX7 NOR banks are at 0xA0000..0xDAFFF')
    print('NOTICE: firmware package layout does NOT prove M-UPGRADE preserves those NOR banks.')
    print('RECOVERY INPUTS VALIDATED OFFLINE ONLY — NO DEVICE/USB/NOR WRITES')
    return True

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--fw',type=Path,default=FW)
    p.add_argument('--backup',type=Path,default=BACKUP)
    a=p.parse_args()
    try:
        check(a.fw,a.backup)
        return 0
    except (OSError,ValueError,RuntimeError,ImportError) as e:
        print('STOP FM811 recovery input check:',e,file=sys.stderr)
        return 1

if __name__=='__main__':
    raise SystemExit(main())
