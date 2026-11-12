#!/usr/bin/env python3
"""Independent FM816 0x05 drum-writer UFW/JLFS review-only preflight.

Uses the exact owner-tested FM814 manual trial FWSC, NOT the output of
the FM816 packager as its own reference. Validates the real Mac JieLi
link, all 16 original immutable ROM fallback drums, the exact current
custom-Kick BBD1 bank, JLFS app/area CRCs and unchanged boot, CFG, VM,
A/B/C, DX7+Bass and auxiliary UFW members. No MIDI, USB, M-UPGRADE,
firmware flash or NOR write. PASS is file-integrity only: it does NOT
establish power-cut recovery or running-XIP flash-write safety.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import stageaz_fwsc as fw
import stagebe_package as be
import beta124_fm814_prepare_manual_trial as trial
import beta124_fm814_distinct_identity as fm814
import beta124_fm813_readonly_drum_bridge as fm813
import beta126_fm816_drum_writer as builder
import bboy_beta124_drum_bank as drums

APP=0x4120
END=0x920DC
BANK_START=0x5A000
BANK_END=0x92000
MAX_LINKED=BANK_START-APP-4096
ROOT_OUT=ROOT/builder.OUTPUT

class Stop(RuntimeError):
    pass

def need(ok,reason):
    if not ok:
        raise Stop("STOP independent FM816 writer preflight: "+reason)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def audit_bytes(working_fw,candidate_fw,linked,report,rom,bank_sha):
    """Independently reconstruct/check complete 8-member UFW, pure bytes."""
    need(isinstance(linked,bytes) and isinstance(report,dict) and
         0<len(linked)<=MAX_LINKED and len(linked)%4==0 and
         linked[:4]==bytes.fromhex("04818000"),
         "real native JieLi app missing, oversized or misaligned")
    need(linked.count(b"FM-1_994")==2 and
         linked.count(fm813.BRIDGE_MARK)==1 and
         linked.count(builder.MARK)==1 and
         linked.count(b"FM-1_816")==0,
         "distinct identity or read-only/USB05 bridge marker absent")
    need(report.get("status")==
         "FM816 WRITER PACKAGE PASS — REVIEW ONLY / DO NOT FLASH" and
         report.get("firmware_identity")=="FM-1_816" and
         report.get("fm816_review_only_fwsc_sha256")==sha(candidate_fw) and
         report.get("native_sha256")==sha(linked) and
         report.get("native_app_bytes")==len(linked),
         "review report does not fingerprint exact real FWSC/native app")
    margin=BANK_START-APP-len(linked)
    need(report.get("firmware_app_gap_bytes")==margin and margin>=4096 and
         report.get("ram_remaining",0)>=3072,
         "native code/RAM/bank margin below enforced physical limits")
    need(report.get("bank_same_as_physical_fm814") is True and
         report.get("fixed_jlfs_and_boot_cfg_vm_unchanged") is True and
         report.get("write_capable_usb05_adapter_included") is True and
         report.get("flash_approved") is False and
         report.get("device_access") is False and
         report.get("bootloader_power_cut_recovery_proven") is False and
         report.get("app_write_interruption_can_break_boot") is True,
         "unsafe physical permission or source provenance report")
    _,original_items=fw.parse(working_fw,"FM-1_814")
    _,new_items=fw.parse(candidate_fw,"FM-1_816")
    need(len(working_fw)==len(candidate_fw) and
         len(original_items)==len(new_items)==8 and
         [m["raw"] for m in original_items[1:]]==
         [m["raw"] for m in new_items[1:]],
         "vendor UFW members, machine boot assets or package shape modified")
    original=fw.decrypt_flash(original_items[0]["raw"])
    new=fw.decrypt_flash(new_items[0]["raw"])
    need(len(original)==len(new)==fw.FLASH==0x93000 and
         original[:0x4000]==new[:0x4000] and
         original[END:]==new[END:],
         "manufacturer boot / CONFIG / VM / external sound NOR changed")
    before=be.section_rows(original)
    after=be.section_rows(new)
    need(before.keys()==after.keys() and
         all(before[k][field]==after[k][field]
             for k in before for field in ("name","offset","length","attr")) and
         (be.APP,be.CFG,be.APP_LEN)==(APP,END,END-APP) and
         before["app"]["offset"]==APP-0x4000 and
         before["app"]["length"]==END-APP and
         before["vm"]["offset"]==0x93000,
         "JLFS app or OEM VM geometry drift")
    for image,rows in ((original,before),(new,after)):
        need(fw.crc(image[APP:END])==rows["app"]["data_crc"] and
             fw.crc(image[0x4020:END+be.CFG_LEN])==
             rows["area"]["data_crc"],
             "app.bin/app_area CRC16 invalid")
    need(len(rom.samples)==16 and
         new[BANK_START:BANK_END]==original[BANK_START:BANK_END] and
         len(new[BANK_START:BANK_END])==229376 and
         sha(new[BANK_START:BANK_END])==bank_sha==fm814.BBD1_SHA==
         report.get("bank_sha256"),
         "exact owner-tested FM814 16-drum custom Kick BBD1 modified")
    bank=new[BANK_START:BANK_END]
    decoded=drums.inspect_image(bank)
    need(len(decoded["pads"])==16 and
         [i for i,p in enumerate(decoded["pads"])
          if p["sha256"]!=sha(rom.samples[i])]==[drums.KEY_TO_VOICE[0]],
         "original 15 factory drums and just custom Kick01 not preserved")
    for i,audio in enumerate(rom.samples):
        need(linked.count(audio)==1,
             "immutable linked ROM fallback absent/duplicated for voice "+str(i))
    expected=linked.replace(b"FM-1_994",b"FM-1_816")
    need(new[APP:APP+len(linked)]==expected and
         new[APP+len(linked):BANK_START]==b"\xff"*margin and
         new[BANK_END:END]==b"\xff"*(END-BANK_END),
         "packed firmware differs from native app, overlaps BBD1 or FF slack drift")
    allowed={0x4000,0x4001,0x4002,0x4003,
             0x4020,0x4021,0x4022,0x4023}
    need(all(i in allowed or APP<=i<END
             for i,(a,b) in enumerate(zip(original,new)) if a!=b),
         "non-app JLFS/header/private flash byte changed")
    return {
        "candidate_fm816_sha256":sha(candidate_fw),
        "working_fm814_sha256":sha(working_fw),
        "linked_app_sha256":sha(linked),
        "linked_app_bytes":len(linked),
        "ram_remaining":report["ram_remaining"],
        "app_to_BBD1_gap_bytes":margin,
        "unchanged_custom_kick_BBD1_sha256":sha(bank),
        "all_16_fallback_ROM_sounds_preserved":True,
        "all_8_UFW_members_valid":True,
        "protected_boot_CFG_VM_and_sound_regions_unchanged":True,
        "both_JLFS_CRCs_valid":True,
        "hardware_writer_verified":False,
        "flash_approved":False
    }

def check(root=ROOT):
    root=Path(root).resolve()
    output=root/builder.OUTPUT
    files=(output/builder.FIRMWARE,output/builder.REPORT,
           output/builder.LINKED,output/builder.SOURCE,
           root/trial.DEST/trial.FW_FILE)
    for file in files:
        need(file.is_file() and not file.is_symlink(),
             "missing, symlinked or changed trial file: "+str(file))
    firmware,report_file,native,source,known=files
    raw_ref=known.read_bytes()
    need(sha(raw_ref)==trial.VERIFIED_FM814_SHA,
         "owner-installed known-good FM814 fingerprint differs")
    report=json.loads(report_file.read_text(encoding="utf-8"))
    need(sha(source.read_bytes())==report.get("source_sha256") and
         sha(source.read_bytes())==
         sha(builder.build_source(fm813.verified_parent(root)).encode("utf-8")),
         "generated FM816 source changed since exact pinned FM812 parent")
    for path,field in (("beta126_drum_firmware.c","source_c_bridge_sha256"),
                       ("beta126_drum_wire_core.h","wire_core_sha256")):
        need(sha((root/"hardware/ac791n/project"/path).read_bytes())==
             report.get(field),
             "source flash adapter / transport core changed since link: "+path)
    # Independently pin the ACTUAL JLFS app_area CRC length. A 32B
    # overrun here can appear harmless in test images but is still wrong.
    adapter=(root/"hardware/ac791n/project/beta126_drum_firmware.c").read_text()
    need(adapter.count("b126_app_crc_window(0x4020u,582203u)")==2 and
         "b126_app_crc_window(0x4020u,582235u)" not in adapter and
         END+be.CFG_LEN-0x4020==582203,
         "firmware JLFS app_area CRC window differs from real layout")
    need(sha(native.read_bytes())==report.get("native_sha256"),
         "Mac native app differs from review report")
    rom=drums.canonical_samples(
        root/"hardware/ac791n/reference/FM793_verified_source.c")
    result=audit_bytes(raw_ref,firmware.read_bytes(),native.read_bytes(),
                       report,rom,fm814.BBD1_SHA)
    print("PASS INDEPENDENT FM816 DRUM-WRITER UFW/JLFS/ROM PACKAGE PREFLIGHT")
    print("Working physical FM814 SHA256:",result["working_fm814_sha256"])
    print("FM816 REVIEW ONLY FWSC SHA256:",result["candidate_fm816_sha256"])
    print("Mac native app bytes:",result["linked_app_bytes"],
          "| RAM free:",result["ram_remaining"],
          "| gap to drum bank:",result["app_to_BBD1_gap_bytes"])
    print("Exact physical FM814 custom kick bank:",result["unchanged_custom_kick_BBD1_sha256"])
    print("All original ROM drum fallbacks, UFW and protected regions retained")
    print("NOT VERIFIED ON HARDWARE; INTERRUPTED APP WRITE CAN PREVENT BOOT")
    print("NO USB / NO NOR / NO M-UPGRADE / NOT APPROVED TO FLASH")
    return result

def main():
    try:
        check()
        return 0
    except (Stop,OSError,RuntimeError,ValueError,KeyError,ImportError) as e:
        print("STOP FM816 independent preflight:",e,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
