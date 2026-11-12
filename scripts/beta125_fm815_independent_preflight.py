#!/usr/bin/env python3
"""INDEPENDENT FM815 BN25 read-only firmware integrity preflight.

Examine the complete independently-produced FWSC against the *physical*
FM814 custom-Kick firmware and original manufacturer/UFW/JLFS boundaries.
This auditor never runs the builder, Mac linker, M-UPGRADE, USB or NOR writes.
A PASS means REVIEW-ONLY file integrity, never hardware flashing approval.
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
import beta125_fm815_readonly_neutral_bridge as nextgen
import beta124_fm813_readonly_drum_bridge as baseline
import beta124_fm814_prepare_manual_trial as manual
import beta124_fm814_distinct_identity as fm814
import bboy_beta124_drum_bank as drums

BANK_START=0x5A000
BANK_END=0x92000
APP=0x4120
END=0x920dc
FIRMWARE_DIR=ROOT/nextgen.OUTPUT
CANDIDATE=FIRMWARE_DIR/nextgen.FIRMWARE
REPORT=FIRMWARE_DIR/nextgen.REPORT
NATIVE=FIRMWARE_DIR/"StageBK9_FM808_APP_LINK_ONLY.bin"
SOURCE=FIRMWARE_DIR/nextgen.SOURCE
KNOWN_GOOD=manual.DEST/manual.FW_FILE

class Stop(RuntimeError):
    pass

def need(ok,msg):
    if not ok:
        raise Stop("STOP FM815 independent package preflight: "+msg)

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def audit_bytes(good_fw,candidate_fw,linked,report,rom,expected_bank_sha):
    """Pure in-memory independent UFW/JLFS and ROM comparison for host tests."""
    need(isinstance(linked,bytes) and isinstance(report,dict) and
         0<len(linked)<=baseline.MAX_LINKED and len(linked)%4==0,
         "invalid JieLi link/manifest")
    need(linked[:4]==bytes.fromhex("04818000") and
         linked.count(b"FM-1_994")==2 and
         linked.count(b"FM-1_815")==0 and
         linked.count(baseline.BRIDGE_MARK)==1,
         "native code identity or BBD1 boot marker invalid")
    need(report.get("firmware_identity")==nextgen.VERSION and
         report.get("candidate_fm815_sha256")==sha(candidate_fw) and
         report.get("linked_native_app_sha256")==sha(linked) and
         report.get("linked_app_bytes")==len(linked) and
         report.get("native_sha256")==sha(linked) and
         report.get("status")=="FM815 REVIEW PACKAGE INTEGRITY PASS — DO NOT FLASH",
         "manifest does not pin candidate FWSC and actual native linked bytes")
    need(report.get("flash_approved") is False and
         report.get("device_access") is False and
         report.get("runtime_nor_writer_enabled") is False and
         report.get("physical_writer_enabled") is False and
         report.get("same_bbd1_bytes_as_fm814") is True and
         report.get("boot_cfg_vm_abc_dx7_unchanged") is True,
         "manifest fails review-only / sound preservation boundary")
    need(report.get("free_ram_bytes",0)>=3072 and
         report.get("app_to_bank_gap_bytes")==BANK_START-APP-len(linked) and
         report["app_to_bank_gap_bytes"]>=8192,
         "native RAM or app-to-bank margin below contract")
    old_logical,old_members=fw.parse(good_fw,"FM-1_814")
    new_logical,new_members=fw.parse(candidate_fw,"FM-1_815")
    need(len(good_fw)==len(candidate_fw) and
         len(old_members)==len(new_members)==8 and
         [m["raw"] for m in old_members[1:]]==
         [m["raw"] for m in new_members[1:]],
         "UFW envelope or vendor auxiliary payloads altered")
    old=fw.decrypt_flash(old_members[0]["raw"])
    new=fw.decrypt_flash(new_members[0]["raw"])
    need(len(old)==len(new)==fw.FLASH==0x93000 and
         old[:0x4000]==new[:0x4000] and
         old[END:]==new[END:],
         "manufacturer boot, CFG, VM or flash tail differs")
    original_rows=be.section_rows(old)
    new_rows=be.section_rows(new)
    need(original_rows.keys()==new_rows.keys() and
         all(original_rows[k][field]==new_rows[k][field]
             for k in original_rows
             for field in ("name","offset","length","attr")) and
         (be.APP,be.CFG,be.APP_LEN)==(APP,END,END-APP),
         "JLFS geometry/name/attributes changed")
    for content,rows in ((old,original_rows),(new,new_rows)):
        need(fw.crc(content[APP:END])==rows["app"]["data_crc"] and
             fw.crc(content[0x4020:END+be.CFG_LEN])==
             rows["area"]["data_crc"],
             "JLFS app.bin/app_area CRC16 invalid")
    b_old=old[BANK_START:BANK_END]
    b_new=new[BANK_START:BANK_END]
    need(b_old==b_new and len(b_new)==229376 and
         sha(b_new)==expected_bank_sha==
         report.get("static_current_kick_bbd1_sha256"),
         "original FM814 Kick drum bank not exactly preserved")
    info=drums.inspect_image(b_new)
    need(len(info["pads"])==16 and
         [i for i,p in enumerate(info["pads"])
          if p["sha256"]!=sha(rom.samples[i])]==[drums.KEY_TO_VOICE[0]],
         "not exactly the hardware-proven custom Kick plus 15 original drums")
    expected_native=linked.replace(b"FM-1_994",b"FM-1_815")
    need(new[APP:APP+len(linked)]==expected_native,
         "FM815 firmware does not contain exact JieLi linked app + identity")
    need(new[APP+len(linked):BANK_START]==
         b"\xff"*(BANK_START-APP-len(linked)) and
         new[BANK_END:END]==b"\xff"*(END-BANK_END),
         "app code overlaps BBD1 bank or unexpected non-FF trailing pad")
    for voice,data in enumerate(rom.samples):
        need(linked.count(data)==1,
             "native application missing/duplicated original ROM voice "+str(voice))
    # Any modification outside app.bin must be accounted for by the
    # eight descriptor CRC/header fields; factory regions are never targets.
    allowed={0x4000,0x4001,0x4002,0x4003,
             0x4020,0x4021,0x4022,0x4023}
    need(all(i in allowed or APP<=i<END
             for i,(a,b) in enumerate(zip(old,new)) if a!=b),
         "changed unrelated flash region or JLFS descriptor field")
    need(report.get("bn25_reader_native_linked") is True and
         report.get("only_two_linked_identity_bytes_changed_after_native_build") is True,
         "BN25 reader linkage/identity flags missing")
    return {"firmware_sha256":sha(candidate_fw),
            "original_fm814_sha256":sha(good_fw),
            "native_sha256":sha(linked),
            "native_bytes":len(linked),
            "free_ram_bytes":report["free_ram_bytes"],
            "bank_sha256":sha(b_new),
            "bank_preserved":True,
            "jlfs_both_valid":True,
            "original_16_rom_fallbacks":True,
            "flash_approved":False,
            "device_access":False}

def check(root=ROOT):
    root=Path(root).resolve()
    base=root/nextgen.OUTPUT
    paths=(base/nextgen.FIRMWARE,base/nextgen.REPORT,
           base/"StageBK9_FM808_APP_LINK_ONLY.bin",base/nextgen.SOURCE,
           root/"hardware/ac791n/build/beta124_fm814_manual_trial"/manual.FW_FILE)
    for path in paths:
        need(path.is_file() and not path.is_symlink(),
             "missing/symlinked physical checkpoint or generated file: "+str(path))
    fwsc,manifest,linked,source,old=paths
    report=json.loads(manifest.read_text(encoding="utf-8"))
    need(sha(old.read_bytes())==manual.VERIFIED_FM814_SHA,
         "real hardware-trial FM814 FWSC changed")
    need(sha(source.read_bytes())==report.get("generated_source_sha256") and
         sha(source.read_bytes())==sha(baseline.transform(
             baseline.verified_parent(root)).encode("utf-8")),
         "native source differs from pinned FM812 transformation")
    need(sha((root/nextgen.BRIDGE_SOURCE).read_bytes())==
         report.get("bn25_reader_source_sha256") and
         sha(linked.read_bytes())==report.get("native_sha256"),
         "BN25 validator or linked ELF changed after native Mac build")
    rom=drums.canonical_samples(
        root/"hardware/ac791n/reference/FM793_verified_source.c")
    result=audit_bytes(old.read_bytes(),fwsc.read_bytes(),linked.read_bytes(),
                       report,rom,fm814.BBD1_SHA)
    need(result["firmware_sha256"]==report["candidate_fm815_sha256"],
         "final firmware hash differs from build report")
    print("PASS INDEPENDENT FM815 BN25 READ-ONLY UFW/JLFS/ROM PACKAGE PREFLIGHT")
    print("FM814 hardware checkpoint SHA256:",result["original_fm814_sha256"])
    print("FM815 REVIEW ONLY FWSC SHA256:",result["firmware_sha256"])
    print("Native AC791N linked app:",result["native_bytes"],
          "| free RAM:",result["free_ram_bytes"])
    print("BBD1 static custom kick 16-voice bank SHA256:",result["bank_sha256"])
    print("All original ROM fallbacks and external protected UFW members preserved")
    print("NO USB / NO NOR WRITES / NO M-UPGRADE / NO FLASH APPROVAL")
    return result

def main():
    try:
        check()
        return 0
    except (Stop,RuntimeError,ValueError,KeyError,OSError,ImportError) as e:
        print("STOP FM815 independent preflight:",e,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
