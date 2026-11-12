#!/usr/bin/env python3
"""FM815: native-linkable READ-ONLY BN25-capable drum-bank bridge.

The already hardware-proven FM814 contains exactly one static custom kick.
Build a DIFFERENT firmware identity with an extended BBD1 reader; do not
enable runtime writes. Nothing in this script talks to the FM-1. All sources,
backups, BBD1 geometry, program/RAM limits and package integrity are checked.
Output firmware is REVIEW_ONLY_DO_NOT_FLASH until a separate approval.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta124_fm813_readonly_drum_bridge as fm813
import beta124_fm814_distinct_identity as fm814
import bboy_beta124_drum_bank as drums
import stageaz_fwsc as fw
import stagebe_package as be

VERSION="FM-1_815"
OUTPUT=Path("hardware/ac791n/build/beta125_fm815_bn25_readonly")
SOURCE="BBOY_Beta125_FM815_BN25_READONLY_SOURCE.c"
FIRMWARE="BBOY_Beta125_FM-1_815_BN25_READONLY_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
REPORT="Beta125_FM815_BN25_Readonly_Link_Review.json"
BRIDGE_SOURCE="hardware/ac791n/project/beta124_drum_image.c"
MARKER="BN25"
APP=fm813.APP_START
END=fm813.APP_END
START=fm813.BBD1_BASE
BANK_END=fm813.BBD1_END

class Stop(RuntimeError):
    pass

def need(ok,msg):
    if not ok:
        raise Stop("STOP FM815 BN25 review: "+msg)

def sha(blob):
    return hashlib.sha256(blob).hexdigest()

def verify_reader_source(root):
    parser=root/BRIDGE_SOURCE
    need(parser.is_file() and not parser.is_symlink(),
         "BN25 C parser source missing")
    text=parser.read_text(encoding="utf-8")
    required=("b124_meta_crc", "b124_drum_validate",
              "src[B124_SECTOR+36u]=='B'",
              "i>=28u && i<36u",
              "b124_meta_crc(src+B124_SECTOR)")
    need(all(text.count(v)>=1 for v in required),
         "physical firmware parser lacks double-metadata/CRC validation")
    need("RAMFN" not in text and "erase4k" not in text and
         "fl_wren" not in text and "ota_wire_send" not in text,
         "read-only parser unexpectedly contains a flash/USB writer")
    bridge=(root/"hardware/ac791n/project/beta124_app_drum_bridge.c")
    need(bridge.is_file() and not bridge.is_symlink() and
         '#include "beta124_drum_image.c"' in bridge.read_text() and
         "B124_READONLY_APP_DRUM_BRIDGE" in bridge.read_text(),
         "FM815 link must include the existing read-only drum bridge")
    return sha(parser.read_bytes())

def rename_linked_app_only(app,linked_length):
    """Change two FM813 identities without altering executable audio data."""
    need(isinstance(app,(bytes,bytearray)) and len(app)==END-APP and
         0<linked_length<=fm813.MAX_LINKED and linked_length%4==0,
         "wrong app.bin shape or native linked program length")
    linked=bytes(app[:linked_length])
    old=b"FM-1_813"
    new=VERSION.encode()
    need(linked.count(old)==2 and linked.count(new)==0 and
         bytes(app[START-APP:BANK_END-APP]).__len__()==drums.TOTAL_BYTES,
         "old native identities or BBD1 geometry changed")
    changed=linked.replace(old,new)
    result=changed+bytes(app[linked_length:])
    need(len(result)==len(app) and
         result[START-APP:BANK_END-APP]==app[START-APP:BANK_END-APP] and
         result[linked_length:]==app[linked_length:] and
         sum(a!=b for a,b in zip(app,result))==2,
         "distinct firmware identity changed bank, gap or non-identity code")
    return result

def distinct_package(parent_fm813,linked):
    """Reopen independently packaged FM813; retag to FM815 without replaying
    or changing ANY NOR samples or C instructions beyond two identity bytes.
    """
    need(len(linked)<=fm813.MAX_LINKED and linked[:4]==bytes.fromhex("04818000"),
         "Mac JieLi link missing or overflows the guarded app")
    logical,old_items=fw.parse(parent_fm813,"FM-1_813")
    plain=fw.decrypt_flash(old_items[0]["raw"])
    rows=be.section_rows(plain)
    need(rows["app"]["length"]==END-APP and
         rows["cfg"]["offset"]==END-0x4000 and
         fw.crc(plain[APP:END])==rows["app"]["data_crc"] and
         fw.crc(plain[0x4020:END+be.CFG_LEN])==rows["area"]["data_crc"],
         "FM813 package JLFS invalid")
    updated=bytearray(plain)
    changed_app=rename_linked_app_only(plain[APP:END],len(linked))
    updated[APP:END]=changed_app
    fw.set_jlfs_crc(updated,0x4020,changed_app)
    fw.set_jlfs_crc(updated,0x4000,updated[0x4020:END+be.CFG_LEN])
    after=bytes(updated)
    need(after[:0x4000]==plain[:0x4000] and
         after[END:]==plain[END:] and
         after[START:BANK_END]==plain[START:BANK_END] and
         fw.crc(after[APP:END])==be.section_rows(after)["app"]["data_crc"] and
         fw.crc(after[0x4020:END+be.CFG_LEN])==
         be.section_rows(after)["area"]["data_crc"],
         "FM815 changed protected flash bytes or broke JLFS checksums")
    permitted={0x4000,0x4001,0x4002,0x4003,
               0x4020,0x4021,0x4022,0x4023}
    diff=[i for i,(a,b) in enumerate(zip(plain,after)) if a!=b]
    need(all(i in permitted or APP<=i<APP+len(linked) for i in diff) and
         after[APP:APP+len(linked)]==
         linked.replace(b"FM-1_994",VERSION.encode()),
         "modified native code beyond the two identity strings")
    fwsc=fw.rewrap(parent_fm813,logical,fw.encrypt_flash(after),VERSION)
    _,new_items=fw.parse(fwsc,VERSION)
    need(fw.decrypt_flash(new_items[0]["raw"])==after and
         [x["raw"] for x in old_items[1:]]==
         [x["raw"] for x in new_items[1:]],
         "FM815 decrypt/UFW readback or protected non-flash member mismatch")
    return fwsc,{
        "firmware_identity":VERSION,
        "fm813_transient_parent_sha256":sha(parent_fm813),
        "candidate_fm815_sha256":sha(fwsc),
        "linked_app_bytes":len(linked),
        "linked_native_app_sha256":sha(linked),
        "static_current_kick_bbd1_sha256":sha(after[START:BANK_END]),
        "boot_cfg_vm_abc_dx7_unchanged":True,
        "same_bbd1_bytes_as_fm814":sha(after[START:BANK_END])==fm814.BBD1_SHA,
        "only_two_linked_identity_bytes_changed_after_native_build":True,
        "bn25_reader_native_linked":True,
        "physical_writer_enabled":False,
        "flash_approved":False,
        "device_access":False
    }

def build(root=ROOT,link=False,package=False,kit_path=None):
    root=Path(root).resolve()
    parser_sha=verify_reader_source(root)
    fm813.boundaries()
    orig=fm813.verified_parent(root)
    transformed=fm813.transform(orig)
    out=root/OUTPUT
    need(not out.is_symlink(),"unsafe output directory symlink")
    out.mkdir(parents=True,exist_ok=True)
    src=out/SOURCE
    need(not src.is_symlink(),"unsafe native source symlink")
    if src.exists():
        need(src.read_text(encoding="utf-8")==transformed,
             "existing FM815 generated source changed; do not overwrite")
    else:
        src.write_text(transformed,encoding="utf-8")
    validator_sha=fm813.stage_fm812_validator(root,out,transformed)
    report={
        "stage":"BETA125-FM815-BN25-READONLY",
        "status":"SOURCE ONLY, NO DEVICE ACTION",
        "parent_fm812_source_sha256":fm813.PARENT_SOURCE_SHA,
        "generated_source_sha256":sha(transformed.encode()),
        "bn25_reader_source_sha256":parser_sha,
        "staged_dx7_bass_validator_sha256":validator_sha,
        "current_fm814_unchanged":True,
        "runtime_nor_writer_enabled":False,
        "physical_device_access":False,
        "flash_approved":False
    }
    if link:
        import stagebk9_factory_free as bk9
        metrics={}
        bk9.actual_link(root,out,src,metrics)
        need(metrics.get("result")=="JIELI LINK PASS — REVIEW ONLY — NO FLASH",
             "native JieLi compilation/link failed")
        native=(out/"StageBK9_FM808_APP_LINK_ONLY.bin").read_bytes()
        need(native.count(b"FM-1_994")==2 and
             native.count(fm813.BRIDGE_MARK)==1 and
             0<len(native)<=fm813.MAX_LINKED and
             metrics.get("ram_remaining",0)>=3072,
             "native app drift / insufficient code gap or free RAM")
        report.update(status="NATIVE JIELI LINK PASS; NOT FLASH APPROVED",
                      linked_app_bytes=len(native),
                      free_ram_bytes=metrics["ram_remaining"],
                      app_to_bank_gap_bytes=START-APP-len(native),
                      native_sha256=sha(native))
    if package:
        need(kit_path is not None,"--package-review-only requires original current Kick .bbdk")
        image=drums.image_from_kit(drums.Kit.load(kit_path))
        need(sha(image)==fm814.BBD1_SHA,
             "must package the exact owner-proven FM814 static custom Kick bank")
        transient,transient_report=fm813.package_parent(root,native,image)
        firmware,detail=distinct_package(transient,native)
        need(detail["same_bbd1_bytes_as_fm814"],
             "FM815 must preserve exact real FM814 custom drum image")
        dest=out/FIRMWARE
        need(not dest.is_symlink(),"unsafe firmware output symlink")
        if dest.exists():
            need(dest.read_bytes()==firmware,
                 "old review firmware differs; never overwrite")
        else:
            dest.write_bytes(firmware)
        report.update(detail)
        report.update(status="FM815 REVIEW PACKAGE INTEGRITY PASS — DO NOT FLASH",
                      output=str(dest),
                      fm812_source_fw_sha256=transient_report["parent_fm812_sha256"])
    path=out/REPORT
    need(not path.is_symlink(),"unsafe build report symlink")
    path.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("PASS:",report["status"])
    if link:
        print("Native app:",report["linked_app_bytes"],
              "| RAM free:",report["free_ram_bytes"],
              "| app/BBD1 gap:",report["app_to_bank_gap_bytes"])
    if package:
        print("REVIEW ONLY:",report["output"])
    print("NO MIDI / NO NOR WRITER / NO M-UPGRADE / NOT FLASH APPROVED")
    return report

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source-only",action="store_true")
    mode.add_argument("--link-review",action="store_true")
    mode.add_argument("--package-review-only",action="store_true")
    parser.add_argument("--kit",type=Path)
    parser.add_argument("--repo",type=Path,default=ROOT)
    a=parser.parse_args(argv)
    try:
        need(not a.kit or a.package_review_only,
             "--kit is only valid with --package-review-only")
        build(a.repo,link=a.link_review or a.package_review_only,
              package=a.package_review_only,kit_path=a.kit)
        return 0
    except (Stop,RuntimeError,OSError,ValueError,ImportError,KeyError) as e:
        print("STOP FM815:",e,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
