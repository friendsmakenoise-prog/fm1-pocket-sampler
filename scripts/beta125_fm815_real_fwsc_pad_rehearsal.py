#!/usr/bin/env python3
"""FM815 actual-FWSC in-memory one-pad rehearsal + interrupted-write risk audit.

Uses the owner-authenticated FM815 review-only package and the working FM814
rollback checkpoint. Changes a SINGLE existing u-law voice byte in memory,
computes BN25 CRC-neutral final image and checks encrypted physical flash
differences, erase requirements and intermediate whole-sector transaction CRCs.

There is intentionally NO output .fwsc, no MIDI, no NOR or flash writer,
no package rewrite, no firmware updater, and no authority to flash.
"""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import struct
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import stageaz_fwsc as fw
import stagebe_package as be
import bboy_beta124_drum_bank as drums
import beta125_crc_neutral_drum as neutral
import beta125_fm815_independent_preflight as preflight
import beta125_fm815_readonly_neutral_bridge as fm815
import beta124_fm814_prepare_manual_trial as manual

FM815_SHA="cfcb7d220af85241955b3ff475ecadbe1848c2e7b40c6075dc6275e2f2f968bd"
PREVIOUS=manual.DEST/manual.FW_FILE
CANDIDATE=ROOT/fm815.OUTPUT/fm815.FIRMWARE

class Stop(RuntimeError):
    pass

def need(ok,message):
    if not ok:
        raise Stop("STOP FM815 offline pad rehearsal: "+message)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def current_kit(image):
    """Reconstruct exact loaded BBD1 samples without touching disk."""
    details=neutral.inspect_compatible(image)
    offset=drums.HEADER_BYTES
    raw=[]
    for i,cap in enumerate(drums.CAPACITY):
        length=struct.unpack_from("<I",image,64+i*40+12)[0]
        need(0<length<=cap,"invalid source drum byte length")
        raw.append(image[offset:offset+length])
        offset+=cap
    need(offset==drums.TOTAL_BYTES,"16-pad layout size drift")
    return drums.Kit(tuple(raw),tuple(p["name"] for p in details["pads"]))

def rehearse(plain,key):
    """Pure in-memory physical-sector transaction model for one pad.

    The model tests complete 4K sector transitions. Real partial erases,
    page programs, flash timing, watchdog/interrupt/XIP safety and recovery
    are NOT modeled or proved.
    """
    need(isinstance(plain,bytes) and len(plain)==fw.FLASH,
         "full decrypted 0x93000-byte reviewed flash image required")
    need(type(key) is int and 1<=key<=16,"physical pad key 01..16 required")
    need((be.APP,be.CFG,be.APP_LEN)==(neutral.APP,neutral.APP_END,
                                     neutral.APP_END-neutral.APP),
         "original JLFS geometry drift")
    rows=be.section_rows(plain)
    original_app=plain[neutral.APP:neutral.APP_END]
    need(fw.crc(original_app)==rows["app"]["data_crc"] and
         fw.crc(plain[0x4020:neutral.APP_END+be.CFG_LEN])==
         rows["area"]["data_crc"],"original JLFS checksums invalid")
    source=plain[neutral.BASE:neutral.END]
    need(len(source)==drums.TOTAL_BYTES and
         digest(source)==neutral.BBD1_SHA,
         "must start from exact working FM814 custom Kick01 static bank")
    kit=current_kit(source)
    voice=drums.KEY_TO_VOICE[key-1]
    chosen=kit.samples[voice]
    # An intentionally UNMUSICAL, one-byte synthetic change: verifies
    # infrastructure without needing a user WAV or producing playable assets.
    modified=bytes((chosen[0]^1,))+chosen[1:]
    nextkit=kit.replace_key(key,modified)
    updated_app,proof=neutral.make_crc_neutral(original_app,nextkit,key)
    nextflash=plain[:neutral.APP]+updated_app+plain[neutral.APP_END:]
    need(fw.crc(nextflash[neutral.APP:neutral.APP_END])==
         rows["app"]["data_crc"] and
         fw.crc(nextflash[0x4020:neutral.APP_END+be.CFG_LEN])==
         rows["area"]["data_crc"],
         "both nested original JLFS CRC16 values must survive")
    need(nextflash[:neutral.BASE]==plain[:neutral.BASE] and
         nextflash[neutral.END:]==plain[neutral.END:],
         "any data outside guarded BBD1 app-tail changed")
    candidate_bank=nextflash[neutral.BASE:neutral.END]
    need(len(neutral.inspect_neutral(candidate_bank)["pads"])==16,
         "BN25 reader cannot validate final new drum bank")
    # Compare the ACTUAL encrypted flash representation: the existing
    # byte-oriented NOR HAL cannot write plaintext to the app XIP window.
    old_raw=fw.encrypt_flash(plain)
    new_raw=fw.encrypt_flash(nextflash)
    need(fw.decrypt_flash(new_raw)==nextflash,
         "encrypted 32B-offset LFSR roundtrip failed")
    changed=[addr for addr in range(neutral.BASE,neutral.END,4096)
             if old_raw[addr:addr+4096]!=new_raw[addr:addr+4096]]
    need(changed and len(changed)<=4 and
         all(neutral.BASE<=a<neutral.END for a in changed) and
         old_raw[:neutral.BASE]==new_raw[:neutral.BASE] and
         old_raw[neutral.END:]==new_raw[neutral.END:],
         "unexpected physical encrypted erase/program region")
    need(set(changed)>=set((neutral.BASE,neutral.BASE+4096)),
         "both independent metadata sectors must be updated")
    erase=[addr for addr in changed
           if any((x&y)!=y for x,y in zip(old_raw[addr:addr+4096],
                                           new_raw[addr:addr+4096]))]
    # Test every ordering of complete changed 4KiB sectors. This catches
    # transient invalid app CRC even when the FINAL CRC is neutral. It is
    # not a simulation of halfway-through-sector or halfway-through-page.
    bad_states=0
    total_states=0
    for order in itertools.permutations(changed):
        staged=bytearray(plain)
        for addr in order[:-1]:
            staged[addr:addr+4096]=nextflash[addr:addr+4096]
            total_states+=1
            if (fw.crc(staged[neutral.APP:neutral.APP_END])!=
                rows["app"]["data_crc"] or
                fw.crc(staged[0x4020:neutral.APP_END+be.CFG_LEN])!=
                rows["area"]["data_crc"]):
                bad_states+=1
    need(total_states>0 and bad_states>0,
         "cannot demonstrate interrupted-update invalid CRC exposure")
    return {
        "schema":"BBOY-FM815-BN25-REAL-FWSC-DRUM-REHEARSAL-V1",
        "firmware_identity":"FM-1_815",
        "physical_key":key,"internal_voice":voice,
        "test_edit":"single byte XOR 0x01; NO AUDIO/PLAYBACK TRANSFER",
        "old_bank_sha256":digest(source),
        "new_bank_sha256":digest(candidate_bank),
        "app_crc16_preserved":True,"area_crc16_preserved":True,
        "both_bn25_headers_valid":True,
        "all_other_15_drums_unchanged":True,
        "modified_physical_4k_sectors":[hex(a) for a in changed],
        "sectors_with_0_to_1_transitions_requiring_erase":[hex(a) for a in erase],
        "intermediate_complete_sector_states_tested":total_states,
        "intermediate_states_with_invalid_boot_crc":bad_states,
        "interrupt_during_sector_not_modeled":True,
        "manufacturer_bootloader_recovery_proven":False,
        "ram_executed_xip_flash_writes_proven":False,
        "runtime_transfer_implemented":False,
        "flash_approved":False,"device_access":False,
        "conclusion":"Final CRC-neutral image is valid; interrupted app.bin writes remain boot-risk."
    }

def check(root=ROOT,key=2):
    root=Path(root).resolve()
    # Independent whole-package authentication before any manipulation.
    preflight.check(root)
    fwsc=root/fm815.OUTPUT/fm815.FIRMWARE
    known=root/"hardware/ac791n/build/beta124_fm814_manual_trial"/manual.FW_FILE
    for file in (fwsc,known):
        need(file.is_file() and not file.is_symlink(),
             "missing/symlinked original or new review-only FWSC: "+str(file))
    need(digest(fwsc.read_bytes())==FM815_SHA,
         "FM815 SHA differs from owner's actual independent Mac preflight")
    need(digest(known.read_bytes())==manual.VERIFIED_FM814_SHA,
         "working physical FM814 parent checksum changed")
    _,parts=fw.parse(fwsc.read_bytes(),"FM-1_815")
    plain=fw.decrypt_flash(parts[0]["raw"])
    report=rehearse(plain,key)
    report.update({"fm815_review_fwsc_sha256":FM815_SHA,
                   "working_fm814_fwsc_sha256":manual.VERIFIED_FM814_SHA})
    print("PASS FM815 REAL FWSC OFFLINE CRC-NEUTRAL PAD REHEARSAL")
    print(json.dumps(report,indent=2))
    print("BLOCKED: interrupted update still threatens boot.")
    print("NO MIDI / NO NOR WRITE / NO M-UPGRADE / NO FLASH APPROVAL")
    return report

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--key",type=int,default=2,
                        help="Physical key 1-16; defaults to unmodified key 02")
    args=parser.parse_args(argv)
    try:
        check(ROOT,args.key)
        return 0
    except (Stop,neutral.Stop,drums.DrumError,ValueError,
            RuntimeError,KeyError,OSError,ImportError) as e:
        print("STOP FM815 offline rehearsal:",e,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
