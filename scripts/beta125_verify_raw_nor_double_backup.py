#!/usr/bin/env python3
"""FM815: verify two independently saved M-Flasher raw 1 MiB NOR backups.

READ ONLY. Verifies full 1 MiB size, byte-for-byte independent-file
agreement, exact working physical FM814 identity and JLFS CRC16, and
the exact owner-confirmed custom Kick01 BBD1 against pinned firmware.
Checks the full backup CONTAINS all sound-bank/storage addresses, but
does NOT pretend to validate A/B/C or DX7 sound contents without their
separate archived NOR readback receipts. No MIDI, SCSI or USB connections.
Never restores, erases, runs M-UPGRADE, installs a bootloader or writes files.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import stageaz_fwsc as fw
import stagebe_package as be
import beta124_fm814_prepare_manual_trial as trial
import beta124_fm814_distinct_identity as version
import bboy_beta124_drum_bank as drums

NOR_BYTES=0x100000
APP=0x4120
APP_END=0x920dc
BANK_START=0x5a000
BANK_END=0x92000
REFERENCE=trial.DEST/trial.FW_FILE
BACKUP_RANGES={
    "A":(0xa0000,0xb3000),
    "B":(0xb3000,0xc6000),
    "C":(0xc6000,0xd9000),
    "DX7_Bass":(0xd9000,0xdb000),
    "Projects":(0x97000,0x9b000)
}

class Stop(RuntimeError):
    pass

def need(ok,why):
    if not ok:
        raise Stop("STOP FM814 physical whole-NOR backup audit: "+why)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def verify_bytes(first,second,reference_fw,bank_sha):
    """Pure, testable raw-backup validation, no files or device calls."""
    need(len(first)==len(second)==NOR_BYTES,
         "both files must be exact raw 1,048,576-byte NOR images")
    need(first==second,"independent full-flash reads DISAGREE; no recovery proof")
    logical,items=fw.parse(reference_fw,"FM-1_814")
    expected_raw=items[0]["raw"]
    need(len(expected_raw)==fw.FLASH and
         len(first[:fw.FLASH])==fw.FLASH,
         "exact FM814 FWSC flash member is missing")
    # The authenticated app bank is XIP encrypted on physical flash.
    # Compare physical ciphertext to physical ciphertext, not to .bbdk.
    need(first[BANK_START:BANK_END]==expected_raw[BANK_START:BANK_END],
         "live NOR BBD1 ciphertext does not match known-good FM814 FWSC")
    physical=fw.decrypt_flash(first[:fw.FLASH])
    rows=be.section_rows(physical)
    need(rows["app"]["length"]==APP_END-APP and
         rows["app"]["offset"]==APP-0x4000 and
         fw.crc(physical[APP:APP_END])==rows["app"]["data_crc"] and
         fw.crc(physical[0x4020:APP_END+be.CFG_LEN])==
         rows["area"]["data_crc"],
         "physical JLFS app.bin or app_area CRC mismatch")
    need(physical[APP:APP+340128].count(b"FM-1_814")==2,
         "physical native app identity isn't exactly FM-1_814")
    bank=physical[BANK_START:BANK_END]
    need(len(bank)==drums.TOTAL_BYTES and
         sha(bank)==bank_sha and len(drums.inspect_image(bank)["pads"])==16,
         "physical mounted Kick01 drum bank differs")
    need(sha(bank)==version.BBD1_SHA,
         "expected FM814 pinned BBD1 hash drift")
    return {
        "status":"PASS RAW DOUBLE NOR READBACK MATCHED FM814",
        "flash_bytes":NOR_BYTES,
        "full_flash_double_file_byte_exact":True,
        "whole_chip_sha256":sha(first),
        "boot_area_sha256":sha(first[:0x4000]),
        "physical_firmware_identity":"FM-1_814",
        "app_and_area_crc16_valid":True,
        "custom_kick_bank_sha256":sha(bank),
        "physical_encrypted_bank_matches_known_good_fwsc":True,
        "backup_ranges_included":{
            n:{"start":hex(a),"end_exclusive":hex(b),
               "bytes":b-a,"sha256_of_raw_region":sha(first[a:b])}
            for n,(a,b) in BACKUP_RANGES.items()
        },
        "all_sound_banks_semantically_verified":False,
        "separate_ABC_DX7_receipt_validation_still_required":True,
        "new_bootloader_installed":False,
        "recovery_from_invalid_app_crc_physically_proven":False,
        "firmware_flash_approved":False,
        "device_access":False
    }

def safe_read(path):
    path=Path(path).expanduser()
    need(path.is_file() and not path.is_symlink() and
         path.stat().st_size==NOR_BYTES,
         "not a regular exact 1MiB backup file: "+str(path))
    data=path.read_bytes()
    need(len(data)==NOR_BYTES,"backup size changed while reading")
    return data

def check(first_path,second_path,firmware=REFERENCE):
    a=Path(first_path).expanduser()
    b=Path(second_path).expanduser()
    need(a.resolve()!=b.resolve(),
         "two separately saved backup FILES required, not same path")
    firmware=Path(firmware).expanduser()
    need(firmware.is_file() and not firmware.is_symlink(),
         "known-good FM814 FWSC unavailable")
    good=firmware.read_bytes()
    need(sha(good)==trial.VERIFIED_FM814_SHA,
         "physical owner-confirmed FM814 FWSC SHA changed")
    result=verify_bytes(safe_read(a),safe_read(b),good,version.BBD1_SHA)
    print("PASS: TWO COMPLETE RAW NOR BACKUPS IDENTICAL / FM814 VERIFIED")
    print("Entire 1MiB SHA-256:",result["whole_chip_sha256"])
    print("Boot area SHA-256:",result["boot_area_sha256"])
    print("Custom Kick01 BBD1:",result["custom_kick_bank_sha256"])
    print("A/B/C + DX7/Bass included as raw bytes; validate separate sound receipts.")
    print("Recovery from INVALID application CRC is NOT physically proven.")
    print("NO USB / NO MIDI / NO FIRMWARE FLASH / NO NOR WRITES / NO BOOTLOADER INSTALL")
    return result

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--first",required=True,type=Path,
                   help="First complete raw .bin backup saved by M-Flasher")
    p.add_argument("--second",required=True,type=Path,
                   help="Second independently read full raw .bin backup")
    args=p.parse_args(argv)
    try:
        check(args.first,args.second)
        return 0
    except (Stop,ValueError,RuntimeError,OSError,KeyError,ImportError) as e:
        print("STOP whole-NOR double backup:",e,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
