#!/usr/bin/env python3
"""B153: independently package the owner-linked B152 app into exact FM818 FWSC.

OFFLINE ONLY: no USB, MIDI, NOR, M-UPGRADE or flash writes. The working
FM817 owner package is the authenticated parent. Read-only SHA-256, JLFS and
BBD1 assertions prevent corrupting original sounds or bootloader geometry.

This produces a separately named DEVELOPMENT CANDIDATE and review manifest.
It does NOT authorise flashing: full FM818 Companion interoperability must
first be prepared with the resulting unique candidate FWSC SHA-256.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import stageaz_fwsc as fw
import stagebe_package as be
import beta148_fm817_led_ui_trial_package as parent
import beta152_fm818_seq_led_dim_lab as b152
import beta126_fm816_drum_writer as original
import beta124_fm814_distinct_identity as fm814
import beta124_fm813_readonly_drum_bridge as bridge
import beta136_fm816_mpc_review as guard

OLD_ID=b"FM-1_817"
NEW_ID=b"FM-1_818"
UNLINKED_ID=b"FM-1_994"
OLD_FWSC_SHA="d6b9f2ea38d4061d6c703129841b036af50c7f70017f826018e48864dcbd1b19"
OLD_FWSC_BYTES=699956
B152_SOURCE_SHA="907e1a2f837506766b9ee709693666407b9f26213a0790aa5ffa9763c9758080"
B152_NATIVE_BYTES=345920
B152_RAM_FREE=10896
B152_GAP=6048
NEW_IDENTITY="FM-1_818"
SOURCE_DIR=b152.DEST/("source-"+B152_SOURCE_SHA)
SOURCE_PATH=SOURCE_DIR/b152.SOURCE_NAME
LINK_PATH=SOURCE_DIR/original.LINKED
LINK_REPORT=SOURCE_DIR/"Beta152_Seq_LED_DIM_Link_Review.json"
OLD_FWSC=parent.OUTPUT/("fwsc-"+OLD_FWSC_SHA)/parent.TRIAL_NAME
DEST=ROOT/"hardware/ac791n/build/beta153_fm818_reviewed_package"
TRIAL_NAME="FM818_Beta153_Seq_Text_LED_Dim_MANUAL_TRIAL_CANDIDATE.fwsc"
REPORT_NAME="Beta153_FM818_Reviewed_Package.json"


class Stop(RuntimeError):
    pass


def need(ok,why):
    if not ok:
        raise Stop("STOP B153 FM818 reviewed package: "+why)


def sha(data):
    return guard.sha(data)


def read(path):
    path=Path(path)
    need(path.is_file() and not path.is_symlink(),
         "unsafe or missing independently reviewed file: "+str(path))
    return path.read_bytes()


def linked_b152():
    need(not any(p.is_symlink() for p in
                 (b152.DEST,SOURCE_DIR,SOURCE_PATH,LINK_PATH,LINK_REPORT)),
         "review source path contains a symlink")
    source=read(SOURCE_PATH)
    native=read(LINK_PATH)
    meta=json.loads(read(LINK_REPORT).decode("utf-8"))
    need(sha(source)==B152_SOURCE_SHA and
         type(meta) is dict and
         meta.get("source_sha256")==B152_SOURCE_SHA and
         meta.get("parent_b147_source_sha256")==parent.B147_SOURCE and
         meta.get("parent_b147_native_sha256")==parent.B147_NATIVE and
         meta.get("format")=="B152 FM818 SEQUENCER GLYPH + DIM LED NATIVE REVIEW" and
         meta.get("status")=="JIELI LINK PASS; EXPERIMENTAL HW TRIAL NOT AUTOMATICALLY APPROVED",
         "linked source provenance or status differs from owner's Mac review")
    need(len(native)==B152_NATIVE_BYTES and
         meta.get("native_app_bytes")==B152_NATIVE_BYTES and
         meta.get("native_sha256")==sha(native) and
         meta.get("free_static_ram")==B152_RAM_FREE and
         meta.get("gap_to_BBD1")==B152_GAP and
         meta.get("delta_native_vs_verified_B147")==56 and
         meta.get("delta_ram_vs_verified_B147")==-32 and
         meta.get("delta_gap_vs_verified_B147")==-56 and
         meta.get("dim_irq_symbol_section") in (".bss",".data") and
         meta.get("flash_approved") is False and
         meta.get("device_access") is False and
         meta.get("physical_writes") is False and
         meta.get("lcd_strip_rows")==16 and
         meta.get("drum_navigation_y")==29 and
         meta.get("timer5_stable_single_scanner") is True,
         "linked native identity, RAM, bank gap or IRQ/LED checks changed")
    need(native[:4]==bytes.fromhex("04818000") and len(native)%4==0 and
         native.count(UNLINKED_ID)==2 and
         native.count(OLD_ID)==0 and native.count(NEW_ID)==0 and
         native.count(original.MARK)==1 and
         native.count(bridge.BRIDGE_MARK)==1 and
         len(native)<=original.MAX_LINKED and
         original.BASE-original.APP-len(native)==B152_GAP,
         "linked executable lost app entry, protected writer marker or bank reserve")
    return source,native,meta


def existing_fm817():
    """Exact package already flashed and tested by owner, no rebuild."""
    need(OLD_FWSC_SHA==parent.OLD_FWSC_SHA if hasattr(parent,"OLD_FWSC_SHA")
         else True,"parent firmware SHA drift")
    raw=read(OLD_FWSC)
    need(len(raw)==OLD_FWSC_BYTES and sha(raw)==OLD_FWSC_SHA,
         "working FM817 owner firmware SHA/byte count differs")
    _,parts=fw.parse(raw,OLD_ID.decode())
    need(len(parts)==8 and len(parts[0]["raw"])==fw.FLASH,
         "FM817 UFW member geometry changed")
    plain=fw.decrypt_flash(parts[0]["raw"])
    original_native,original_report=parent.verify_link()
    need(sha(original_native)==parent.B147_NATIVE and
         len(original_native)==parent.B147_BYTES,
         "original proven FM817 B147 native no longer matches parent")
    expected=original_native.replace(UNLINKED_ID,OLD_ID)
    need(expected!=original_native and
         original_native.count(UNLINKED_ID)==2 and
         plain[original.APP:original.APP+len(expected)]==expected,
         "actual FM817 encrypted parent does NOT contain exact known-good app")
    need(plain[original.APP+len(expected):original.BASE]==
         b"\xff"*(original.BASE-original.APP-len(expected)),
         "working FM817 free app gap is not virgin 0xff padding")
    need(sha(plain[original.BASE:original.BANK_END])==fm814.BBD1_SHA,
         "working FM817 BBD1 drum bank was modified")
    rows=be.section_rows(plain)
    need(rows["app"]["offset"]==original.APP-0x4000 and
         rows["app"]["length"]==original.END-original.APP and
         rows["cfg"]["offset"]==original.END-0x4000 and
         rows["vm"]["offset"]==0x93000 and
         rows["vm"]["length"]==0x56000 and
         fw.crc(plain[original.APP:original.END])==rows["app"]["data_crc"],
         "working FM817 JLFS app/area/CFG/VM geometry or CRC drift")
    return raw,parts,plain,rows


def splice_plain(plain,old_native,new_native):
    """Only replace app code and FF gap, NEVER carry over old project data.

    Testable with a synthetic flash image: all other original byte ranges
    including ROM/CFG/VM, A/B/C, DX7/Bass and entire BBD1 bank are preserved.
    JLFS CRC is updated by the package/rewrap layer after this pure edit.
    """
    need(len(plain)==fw.FLASH,
         "parent plaintext flash image has changed shape")
    need(old_native.count(UNLINKED_ID)==2 and
         new_native.count(UNLINKED_ID)==2 and
         old_native.count(OLD_ID)==new_native.count(NEW_ID)==0,
         "native old/new identity marker precondition")
    need(len(old_native)==parent.B147_BYTES and
         len(new_native)==B152_NATIVE_BYTES and
         original.APP+len(new_native)<=original.BASE-original.LINK_GAP,
         "linked application or 4KiB BBD1 protection gap exceeded")
    before=old_native.replace(UNLINKED_ID,OLD_ID)
    replacement=new_native.replace(UNLINKED_ID,NEW_ID)
    need(plain[original.APP:original.APP+len(before)]==before and
         plain[original.APP+len(before):original.BASE]==
            b"\xff"*(original.BASE-original.APP-len(before)),
         "old FM817 app cannot be proved byte-for-byte before replacement")
    changed=bytearray(plain)
    changed[original.APP:original.BASE]=(
        replacement+b"\xff"*(original.BASE-original.APP-len(replacement)))
    need(len(changed)==len(plain) and
         changed[:original.APP]==plain[:original.APP] and
         changed[original.BASE:]==plain[original.BASE:] and
         changed[original.APP:original.APP+len(replacement)]==replacement and
         changed[original.APP+len(replacement):original.BASE]==
           b"\xff"*(original.BASE-original.APP-len(replacement)),
         "native splice escaped reviewed app-code region")
    return bytes(changed)


def package(old_fwsc,old_parts,old_plain,old_rows,old_native,new_native):
    new_plain=bytearray(splice_plain(old_plain,old_native,new_native))
    fw.set_jlfs_crc(new_plain,0x4020,new_plain[original.APP:original.END])
    fw.set_jlfs_crc(new_plain,0x4000,
                    new_plain[0x4020:original.END+be.CFG_LEN])
    modified=bytes(new_plain)
    rr=be.section_rows(modified)
    need(all(old_rows[key][field]==rr[key][field]
             for key in ("area","app","cfg","vm")
             for field in ("offset","length")) and
         fw.crc(modified[original.APP:original.END])==rr["app"]["data_crc"] and
         fw.crc(modified[0x4020:original.END+be.CFG_LEN])==rr["area"]["data_crc"] and
         modified[:0x4000]==old_plain[:0x4000] and
         modified[0x4040:original.APP]==old_plain[0x4040:original.APP] and
         modified[original.BASE:]==old_plain[original.BASE:],
         "JLFS checksum/geometry or protected drum and filesystem bytes changed")
    logical,_=fw.parse(old_fwsc,OLD_ID.decode())
    final=fw.rewrap(old_fwsc,logical,fw.encrypt_flash(modified),
                    NEW_ID.decode())
    _,members=fw.parse(final,NEW_ID.decode())
    restored=fw.decrypt_flash(members[0]["raw"])
    need(restored==modified and
         [x["raw"] for x in members[1:]]==
         [x["raw"] for x in old_parts[1:]] and
         len(final)==len(old_fwsc)==OLD_FWSC_BYTES and
         sha(restored[original.BASE:original.BANK_END])==fm814.BBD1_SHA,
         "FM818 UFW encryption, boot members, BBD1 bank or package length drift")
    return final


def build():
    source,native,linked=linked_b152()
    old,old_parts,plain,rows=existing_fm817()
    old_native=read(parent.IN_DIR/parent.NATIVE_NAME)
    need(sha(old_native)==parent.B147_NATIVE,
         "known-good B147 original native SHA differs")
    candidate=package(old,old_parts,plain,rows,old_native,native)
    digest=sha(candidate)
    output=DEST/("fwsc-"+digest)
    need(not any(p.is_symlink() for p in (DEST,DEST.parent,output)),
         "unsafe package output folder")
    output.mkdir(parents=True,exist_ok=True)
    target=output/TRIAL_NAME
    guard.safe_write(target,candidate)
    report={
      "format":"B153 FM818 OFFLINE DEVELOPMENT PACKAGE; NOT AUTOMATICALLY FLASH APPROVED",
      "status":"SHA/CRC VERIFIED; FM818 FULL COMPANION NOT YET VERIFIED",
      "identity":NEW_IDENTITY,
      "parent_fm817_firmware_sha256":OLD_FWSC_SHA,
      "parent_b147_native_sha256":parent.B147_NATIVE,
      "b152_source_sha256":B152_SOURCE_SHA,
      "b152_native_sha256":sha(native),
      "b152_native_app_bytes":len(native),
      "b152_free_static_ram":linked["free_static_ram"],
      "b152_gap_to_BBD1":linked["gap_to_BBD1"],
      "preserved_bbd1_bank_sha256":fm814.BBD1_SHA,
      "firmware_sha256":digest,
      "firmware_bytes":len(candidate),
      "candidate_fwsc":str(target.relative_to(ROOT)),
      "companion_identity_required":NEW_IDENTITY,
      "companion_FWSC_sha256_required":digest,
      "must_update_complete_companion_before_trial":True,
      "rollback_firmware_sha256":OLD_FWSC_SHA,
      "owner_confirmed_original_fm817_flicker_free":True,
      "flash_approved":False,
      "device_access":False,"physical_writes":False,
      "experimental_power_cut_recovery_stress":"deferred by owner",
      "first_on_device_test":"only after complete FM818 Companion is installed and rollback preserved",
    }
    guard.safe_write(output/REPORT_NAME,
                    (json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
    print("PASS B153 FM818 OFFLINE PACKAGE, NOT FLASH APPROVED")
    print("  Parent FM817 SHA256:",OLD_FWSC_SHA)
    print("  Reviewed B152 native SHA256:",sha(native))
    print("  Candidate FM818 SHA256:",digest)
    print("  FWSC:",target.relative_to(ROOT))
    print("  Review:",(output/REPORT_NAME).relative_to(ROOT))
    print("HOLD FLASH: COMPLETE FM818 COMPANION + BACKUP/ROLLBACK MUST BE READY FIRST")
    print("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO FLASH")
    return report


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--package",action="store_true",
                   help="read only verified inputs and stage isolated candidate")
    args=p.parse_args(argv)
    if not args.package:
        p.error("explicit --package required; source/link review alone is not firmware packaging")
    try:
        build()
        return 0
    except (Stop,guard.Stop,parent.Stop,original.Stop,ValueError,
            OSError,KeyError,RuntimeError,ImportError,TypeError) as e:
        print("STOP:",e,file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
