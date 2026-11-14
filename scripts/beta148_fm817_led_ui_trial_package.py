#!/usr/bin/env python3
"""Beta148 FM817 offline owner LED/UI trial packaging from exact Beta147 link.

Experimental development: owner accepts deferring rare power-cut testing.
No device access, no flash, no USB/MIDI, no firmware updater is invoked.
This script does NOT independently authorise a physical trial: retain the
working FM816 rollback and avoid using an irreplaceable project for first boot.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import stageaz_fwsc as fw
import stagebe_package as be
import beta126_fm816_drum_writer as fm816
import beta124_fm814_distinct_identity as fm814
import beta124_fm813_readonly_drum_bridge as parent812
import beta136_fm816_mpc_review as guard

OLD=b"FM-1_816"
NEW=b"FM-1_817"
B147_SOURCE="a03ca801dd61dc2cd4690f53ba93aa15fdff07b7372b05e8fe15535df39184bd"
B147_NATIVE="fdfe12a7946fc50a6973408b009f26c4a9badf86cbf3d34bb02993071e6b628c"
B147_BYTES=345864
B147_FREE_RAM=10928
B147_GAP=6104
IN_DIR=(ROOT/"hardware/ac791n/build/beta147_fm816_timer5_shared_inline_review/"
        "combined"/("source-"+B147_SOURCE))
OUTPUT=ROOT/"hardware/ac791n/build/beta148_fm817_led_ui_trial"
NATIVE_NAME="StageBK9_FM808_APP_LINK_ONLY.bin"
SOURCE_NAME="B147_FM816_combined_REVIEW_ONLY_DO_NOT_FLASH.c"
LINK_REPORT="Beta147_combined_Link_Review.json"
TRIAL_NAME="FM817_Beta148_LED_UI_OWNER_MANUAL_TRIAL_CANDIDATE.fwsc"


class Stop(RuntimeError):
    pass


def need(ok,why):
    if not ok:
        raise Stop("STOP B148 FM817 development trial: "+why)


def sha(data):
    return guard.sha(data)


def read_safe(path):
    path=Path(path)
    need(path.is_file() and not path.is_symlink(),"missing or unsafe input: "+str(path))
    return path.read_bytes()


def verify_link():
    paths=(IN_DIR,IN_DIR/SOURCE_NAME,IN_DIR/NATIVE_NAME,IN_DIR/LINK_REPORT)
    need(not any(p.is_symlink() for p in paths),"symlinked Beta147 review source")
    src=read_safe(paths[1])
    native=read_safe(paths[2])
    report=json.loads(read_safe(paths[3]).decode())
    need(sha(src)==B147_SOURCE and sha(native)==B147_NATIVE,
         "Beta147 combined C/native fingerprints do not match OWNER linked evidence")
    need(type(report) is dict and report.get("source_sha256")==B147_SOURCE and
         report.get("native_sha256")==B147_NATIVE and
         report.get("variant")=="combined" and report.get("identity")=="FM-1_816" and
         report.get("status")=="B147 JIELI LINK PASS; NOT SAFE TO FLASH; XIP/IRQ AUDIT OPEN",
         "Beta147 native provenance not reviewed")
    need(report.get("linked_native_bytes")==len(native)==B147_BYTES and
         report.get("free_static_ram")==B147_FREE_RAM and
         report.get("gap_to_BBD1")==B147_GAP and
         report.get("flash_approved") is False and
         report.get("device_access") is False and
         report.get("physical_writes") is False,
         "Beta147 link or memory reserve drift")
    need(native.count(b"FM-1_994")==2 and
         native.count(fm816.MARK)==1 and
         native.count(parent812.BRIDGE_MARK)==1,
         "linked app identity or original drum/USB services changed")
    return native,report


def bank_from_fm814(path):
    content=read_safe(path)
    _,items=fw.parse(content,"FM-1_814")
    plain=fw.decrypt_flash(items[0]["raw"])
    need(len(plain)>=fm816.BANK_END,
         "FM814 source flash cannot contain complete reviewed BBD1")
    bank=plain[fm816.BASE:fm816.BANK_END]
    need(len(bank)==fm816.BANK_END-fm816.BASE and
         sha(bank)==fm814.BBD1_SHA,
         "FM814 reviewed Kick01 BBD1 bank checksum does not match")
    return bank


def retag_fm816_fwsc(fm816_fwsc,linked):
    """Change ONLY the two 8-character native identity strings to FM817."""
    logical,items=fw.parse(fm816_fwsc,"FM-1_816")
    plain=fw.decrypt_flash(items[0]["raw"])
    before=plain[fm816.APP:fm816.APP+len(linked)]
    need(before.count(OLD)==2 and before.count(NEW)==0,
         "expected two FM816 identity anchors in packaged application")
    new_native=before.replace(OLD,NEW)
    need(len(new_native)==len(before) and new_native.count(NEW)==2,
         "FM817 identity rewrite not byte-for-byte length preserving")
    updated=bytearray(plain)
    updated[fm816.APP:fm816.APP+len(linked)]=new_native
    app=bytes(updated[fm816.APP:fm816.END])
    fw.set_jlfs_crc(updated,0x4020,app)
    fw.set_jlfs_crc(updated,0x4000,updated[0x4020:fm816.END+be.CFG_LEN])
    rewritten=bytes(updated)
    need(rewritten[fm816.BASE:fm816.BANK_END]==
         plain[fm816.BASE:fm816.BANK_END] and
         rewritten[fm816.END:]==plain[fm816.END:] and
         rewritten[:0x4000]==plain[:0x4000],
         "retag unexpectedly changed BBD1, boot, CFG or VM data")
    output=fw.rewrap(fm816_fwsc,logical,fw.encrypt_flash(rewritten),NEW.decode())
    _,new_items=fw.parse(output,NEW.decode())
    need(fw.decrypt_flash(new_items[0]["raw"])==rewritten and
         [i["raw"] for i in items[1:]]==
         [i["raw"] for i in new_items[1:]],
         "FM817 rewrap did not preserve encrypted or non-flash members")
    rr=be.section_rows(rewritten)
    need(fw.crc(rewritten[fm816.APP:fm816.END])==rr["app"]["data_crc"] and
         fw.crc(rewritten[0x4020:fm816.END+be.CFG_LEN])==rr["area"]["data_crc"],
         "FM817 JLFS CRC did not verify after identity rewrite")
    return output


def prepare(fm814_source):
    native,review=verify_link()
    bank=bank_from_fm814(fm814_source)
    parent=read_safe(ROOT/parent812.PARENT_FW)
    need(sha(parent)==parent812.PARENT_FW_SHA,
         "FM812 base firmware SHA mismatch")
    interim,original_info=fm816.package(parent,native,bank)
    candidate=retag_fm816_fwsc(interim,native)
    digest=sha(candidate)
    out=OUTPUT/("fwsc-"+digest)
    need(not any(p.is_symlink() for p in (OUTPUT,out,OUTPUT.parent)),
         "unsafe output folder")
    out.mkdir(parents=True,exist_ok=True)
    dest=out/TRIAL_NAME
    guard.safe_write(dest,candidate)
    info={
        "status":"B148 FM817 EXPERIMENTAL DEVELOPMENT FWSC; NOT AUTOMATICALLY FLASH APPROVED",
        "firmware_identity":"FM-1_817",
        "parent_fm812_sha256":parent812.PARENT_FW_SHA,
        "reviewed_fm814_bbd1_sha256":sha(bank),
        "exact_b147_source_sha256":B147_SOURCE,
        "exact_b147_native_sha256":B147_NATIVE,
        "exact_b147_native_bytes":B147_BYTES,
        "static_ram_free":B147_FREE_RAM,
        "gap_to_BBD1":B147_GAP,
        "firmware_sha256":digest,
        "firmware_bytes":len(candidate),
        "source":str(dest.relative_to(ROOT)),
        "physical_firmware_update_performed":False,
        "device_access":False,
        "flash_approved":False,
        "experimental_power_cut_recovery_test":"deferred by owner for development trials",
        "normal_runtime_led_irq_behavior":"requires short owner hardware test",
        "known_issue":"bar reduction followed by drum DOUBLE can corrupt project event order; do not test with unique song",
        "preserves_reviewed_fm816_ABC_DX7_Bass_drum_USB_bridge":True,
    }
    report=out/"Beta148_FM817_Manual_Trial_Review.json"
    guard.safe_write(report,(json.dumps(info,indent=2,sort_keys=True)+"\n").encode())
    print("PASS B148 FM817 OFFLINE DEVELOPMENT CANDIDATE BUILT")
    print("  native B147 SHA256:",B147_NATIVE)
    print("  firmware SHA256:",digest)
    print("  firmware:",dest.relative_to(ROOT))
    print("  review:",report.relative_to(ROOT))
    print("NO USB / NO MIDI / NO M-UPGRADE / NO NOR / NO DEVICE WRITES")
    print("DO NOT TEST WITH UNIQUE SONG; KEEP KNOWN-WORKING FM816 ROLLBACK")
    return info


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fm814",type=Path,
                        default=fm814.OUT/fm814.FILENAME,
                        help="existing reviewed FM814 firmware holding pinned custom BBD1")
    args=parser.parse_args(argv)
    try:
        prepare(args.fm814)
        return 0
    except (Stop,guard.Stop,fm816.Stop,ValueError,OSError,KeyError,
            RuntimeError,ImportError) as e:
        print("STOP:",str(e),file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
