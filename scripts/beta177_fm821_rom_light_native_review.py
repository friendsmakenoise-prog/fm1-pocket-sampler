#!/usr/bin/env python3
"""B177 FM821 ROM-light source/native SIZE REVIEW ONLY; NO FWSC/FLASH.

Strictly derived from the genuine owner B176 linked source by removing only
the SHA-pinned 16 factory u-law arrays, inserting two neutral 127u frames,
and setting 16 safe fallback lengths to 2. Actual BBD1 bank remains at its
ORIGINAL fixed offset and existing physical NOR protocol. Boot CRC power-loss
safety is UNPROVEN. This build must NEVER be installed on the FM-1.
"""
from __future__ import annotations
import argparse
import io
import json
import sys
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta176_fm821_snapshot_cold_minsize_review as b176
import beta170_fm821_restore_lease_native_review as b170
import beta136_fm816_mpc_review as base
import beta177_fm821_rom_light_core as rom

DEST=ROOT/"hardware/ac791n/build/beta177_fm821_rom_light_review"
SOURCE_NAME="B177_FM821_ROM_LIGHT_REVIEW_ONLY_DO_NOT_FLASH.c"
# Populated deterministically in configure/build; not persistent between runs.
BASE_CANDIDATE=None
BASE_RESTORE=None
BASE_INCLUDED=None
B176_LINKED_SOURCE=None
ROM_LIGHT_SOURCE=None

def need(ok,why):
    if not ok:raise base.Stop("STOP B177 ROM-light: "+why)

def candidate_source(original):
    global B176_LINKED_SOURCE,ROM_LIGHT_SOURCE
    # While the B176 builder performs its own original protected reverse
    # check, temporarily restore the ACTUAL original B176 reverse function,
    # not B177's wrapper, to avoid reference/permission bypasses.
    b170.restore_original=BASE_RESTORE
    try:
        parent=BASE_CANDIDATE(original)
    finally:
        b170.restore_original=restore_original
    need(base.sha(parent.encode())==rom.PARENT_B176_SHA,
         "owner actual linked B176 source ancestry changed")
    B176_LINKED_SOURCE=parent
    changed=rom.transform(parent)
    ROM_LIGHT_SOURCE=changed
    need(rom.restore(changed,parent)==parent,
         "ROM deletion cannot be recovered exactly")
    # Original B170 checks protected Timer5, FM, LCD, boot/startup, USB,
    # physical lease and exact original FM821 source reversibility.
    b170.guards(original,changed)
    return changed

def restore_original(candidate):
    need(B176_LINKED_SOURCE is not None,"no verified original linked B176 source")
    if candidate==B176_LINKED_SOURCE:
        return BASE_RESTORE(candidate)
    return BASE_RESTORE(rom.restore(candidate,B176_LINKED_SOURCE))

def included_core_guards():
    BASE_INCLUDED()
    need(B176_LINKED_SOURCE is not None and ROM_LIGHT_SOURCE is not None,
         "B177 source candidate was not generated and checked")
    audit=rom.scan(B176_LINKED_SOURCE)
    need(audit.bytes_rom==188498 and audit.pad_count==16,
         "actual owner's 16 factory samples have not been authenticated")
    need(rom.transform(B176_LINKED_SOURCE)==ROM_LIGHT_SOURCE,
         "new C firmware differs from strict ROM-light transform")
    need((b170.MIN_STATIC_RAM,b170.MIN_BANK_GAP)==(3072,4096),
         "original memory hard limits were altered")
    # Keep the full original app-tail BBD1 mount, actual ROM capture,
    # known-value 2-frame fallback and native identity checks.
    for symbol in (
        "b126_capture_rom();","b124_drum_boot_mount();",
        'static const uint8_t bb177_silent_sample[2] = {127u,127u};',
        "static uint32_t BB_SAMPLE_LENGTH[BB_SAMPLE_PAD_COUNT] = {",
        "b126_usb_service()","b170_usb_service()",
    ):
        need(symbol in ROM_LIGHT_SOURCE,
             "original protected BBD1/audio system is missing: "+symbol)
    need(ROM_LIGHT_SOURCE.count(rom.MARK)==1,
         "missing or duplicated ROM-light source-only marker")

def configure():
    global BASE_CANDIDATE,BASE_RESTORE,BASE_INCLUDED,B176_LINKED_SOURCE,ROM_LIGHT_SOURCE
    b176.configure()
    BASE_CANDIDATE=b170.candidate_source
    BASE_RESTORE=b170.restore_original
    BASE_INCLUDED=b170.included_core_guards
    B176_LINKED_SOURCE=None
    ROM_LIGHT_SOURCE=None
    b170.candidate_source=candidate_source
    b170.restore_original=restore_original
    b170.included_core_guards=included_core_guards
    b170.DEST=DEST
    b170.SOURCE_NAME=SOURCE_NAME

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source-only",action="store_true")
    mode.add_argument("--link-review",action="store_true")
    a=parser.parse_args(argv)
    configure()
    try:
        report,orig_receipt=b170.build(link=a.link_review)
        need(B176_LINKED_SOURCE is not None,"owner B176 source absent")
        report.update({
            "format":"B177 ROM-LIGHT DRUMS — READ-ONLY SOURCE/LINK LAB",
            "B176_owner_native_app_bytes":347152,
            "B176_owner_gap_to_BBD1_bytes":4816,
            "raw_rom_bytes_removed_from_source":188498,
            "romless_source_delta_bytes":len(B176_LINKED_SOURCE)-len(ROM_LIGHT_SOURCE),
            "source_only_compiler_size_is_NOT_known":not a.link_review,
            "original_factory_bbdk_required_for_future_recovery":True,
            "BBD1_flash_offset_changed":False,
            "original_BBD1_bootloader_app_CRC_powerloss_safe":False,
            "silent_if_missing_or_invalid_BBD1":True,
            "BBD1_and_user_kit_preservation_in_fw_update_proven":False,
            "native_binary_functional_hardware_tested":False,
            "flash_approved":False,"fwsc_generated":False,
            "hardware_access":False,"physical_writes":False,
            "status_note":"REVIEW ONLY; no firmware package; no device trials permitted"
        })
        out=orig_receipt.parent
        review=out/("Beta177_ROM_Light_"+
                    ("Native" if a.link_review else "Source")+"_Review.json")
        base.safe_write(review,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
        if a.link_review:
            import beta126_fm816_drum_writer as origin
            files=(out/SOURCE_NAME,out/origin.LINKED,
                   out/"StageBK9_FM808_REVIEW_ONLY.elf",review)
        else:
            files=(out/SOURCE_NAME,review)
        bundle=out/("Beta177_FM821_ROM_Light_"+
                    ("Native_Link" if a.link_review else "Source")+
                    "_REVIEW_ONLY_DO_NOT_FLASH.zip")
        encoded=io.BytesIO()
        with zipfile.ZipFile(encoded,"w",zipfile.ZIP_DEFLATED) as z:
            for f in files:
                need(f.is_file() and not f.is_symlink(),
                     "missing/symlinked review artifact: "+f.name)
                z.writestr(f.name,f.read_bytes())
        base.safe_write(bundle,encoded.getvalue())
        with zipfile.ZipFile(io.BytesIO(bundle.read_bytes())) as z:
            need(z.namelist()==[f.name for f in files] and
                 all(z.read(f.name)==f.read_bytes() for f in files),
                 "review bundle byte readback mismatch")
        print("PASS B177:",report["status"])
        print("UPLOAD REVIEW ONLY:",bundle.relative_to(ROOT))
        print("NO FWSC / NO FLASH / NO DEVICE / NO USB / NO MIDI / NO NOR")
        return 0
    except (base.Stop,rom.Stop,OSError,ValueError,RuntimeError,TypeError,
            KeyError,ImportError,zipfile.BadZipFile) as e:
        print("STOP:",e,file=sys.stderr)
        print("NO FWSC / DO NOT FLASH / NO DEVICE")
        return 1

if __name__=="__main__":
    raise SystemExit(main())
