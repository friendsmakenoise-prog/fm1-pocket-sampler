#!/usr/bin/env python3
"""FM816 experimental LIVE-DRUM-WRITER native review build.

This is one COMPLETE FM812-derived firmware build preserving original
ABC, DX7+Bass, projects, FX, ROM fallback, sequencer and BBD1 custom Kick.
New 0x05 USB service is write-capable *if the owner later flashes it*.
NEVER run M-UPGRADE from this script; output is REVIEW_ONLY_DO_NOT_FLASH.
Separate approval is required for any physical trial or NOR operations.

IMPORTANT: BN25 neutralises final CRC only. Mid-transaction power-cut
can invalidate app.bin and a complete stock-bootloader recovery is
UNPROVEN. Do not confuse 'build succeeds' with 'safe to flash'.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import stageaz_fwsc as fw
import stagebe_package as be
import beta124_fm813_readonly_drum_bridge as previous
import beta124_fm814_distinct_identity as fm814
import bboy_beta124_drum_bank as drums

VERSION="FM-1_816"
OUTPUT=Path("hardware/ac791n/build/beta126_fm816_live_drum_review")
SOURCE="BBOY_Beta126_FM816_Drum_Transport_Source.c"
FIRMWARE="BBOY_Beta126_FM-1_816_DRUM_WRITER_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
REPORT="Beta126_FM816_Experimental_Drum_Writer_Review.json"
LINKED="StageBK9_FM808_APP_LINK_ONLY.bin"
APP=0x4120
END=0x920DC
BASE=0x5A000
BANK_END=0x92000
LINK_GAP=4096
MAX_LINKED=BASE-APP-LINK_GAP
MARK=b"B126-FM816-USB05-DRUM-SECTOR-CRC-CHORD-REVIEW"

class Stop(RuntimeError):
    pass

def need(ok,why):
    if not ok:raise Stop("STOP FM816 drum writer: "+why)
def sha(blob):
    return hashlib.sha256(blob).hexdigest()
def once(s,a,b,why):
    need(s.count(a)==1,why+" expected exactly one anchor, found "+str(s.count(a)))
    return s.replace(a,b,1)

def build_source(parent):
    old=previous.transform(parent)
    need(old.count("bk11j_usb_service()")==1,
         "existing DX7 USB service call changed")
    # Preserve every previous service. This is an additional 0x05 frame
    # handler; it only consumes frames in its own namespace.
    old=once(old,"bk11j_usb_service()",
             "(b126_usb_service() || bk11j_usb_service())",
             "DX7 0x04 dispatch anchor")
    # Place after established HAL/audio globals and before all service calls.
    old=once(old,'#include "beta101_abc_swap_service.c"',
             '#include "beta126_drum_firmware.c"\n'
             '#include "beta101_abc_swap_service.c"',
             "existing A/B/C 0x03 adapter include")
    old=once(old,
        "        b124_drum_boot_mount(); /* valid BBD1 or original ROM drums */",
        "        b126_capture_rom(); /* save immutable ROM fallbacks BEFORE bank mount */\n"
        "        b124_drum_boot_mount(); /* valid BBD1 or original ROM drums */",
        "boot original 16 ROM capture")
    need(old.count("b126_capture_rom();")==1 and
         old.count("b126_usb_service()")==1 and
         old.count('#include "beta126_drum_firmware.c"')==1 and
         old.count('b124_drum_boot_mount();')==1 and
         old.count("bk11j_usb_service()")==1 and
         old.count("stagebi_usb_service()")==1 and
         old.count("bk11k_boot_mount();")==1,
         "lost, duplicated or moved existing boot/USB services")
    return old

def package(parent,linked,bank):
    """Build exact fixed-length JLFS new application from pinned FM812."""
    need(isinstance(linked,bytes) and 0<len(linked)<=MAX_LINKED and
         len(linked)%4==0 and linked[:4]==bytes.fromhex("04818000") and
         linked.count(b"FM-1_994")==2 and
         linked.count(previous.BRIDGE_MARK)==1 and linked.count(MARK)==1,
         "native link/identity/DRUM05 markers invalid or over limit")
    need(len(bank)==drums.TOTAL_BYTES and
         sha(bank)==fm814.BBD1_SHA,"must carry EXACT physical FM814 Kick01 image")
    drums.inspect_image(bank)
    need(len(parent)>0 and sha(parent)==previous.PARENT_FW_SHA,
         "not authenticated FM812 owner firmware package")
    logical,items=fw.parse(parent,"FM-1_812")
    old=fw.decrypt_flash(items[0]["raw"])
    rows=be.section_rows(old)
    need((be.APP,be.CFG,be.APP_LEN)==(APP,END,END-APP) and
         rows["app"]["length"]==END-APP and
         rows["app"]["offset"]==APP-0x4000 and
         rows["cfg"]["offset"]==END-0x4000 and
         rows["vm"]["offset"]==0x93000 and
         rows["vm"]["length"]==0x56000 and
         fw.crc(old[APP:END])==rows["app"]["data_crc"],
         "parent JLFS firmware geometry or CRC changed")
    native=linked.replace(b"FM-1_994",VERSION.encode())
    app=(native+b"\xff"*(BASE-APP-len(native))+
         bank+b"\xff"*(END-BANK_END))
    need(len(app)==END-APP and
         BASE-APP-len(native)>=LINK_GAP and
         app[BASE-APP:BANK_END-APP]==bank,
         "firmware overlaps static drum image")
    changed=bytearray(old)
    changed[APP:END]=app
    fw.set_jlfs_crc(changed,0x4020,app)
    fw.set_jlfs_crc(changed,0x4000,changed[0x4020:END+be.CFG_LEN])
    new=bytes(changed)
    rr=be.section_rows(new)
    need(all(rows[k][field]==rr[k][field]
             for k in rows for field in ("name","offset","length","attr")) and
         fw.crc(new[APP:END])==rr["app"]["data_crc"] and
         fw.crc(new[0x4020:END+be.CFG_LEN])==rr["area"]["data_crc"] and
         new[:0x4000]==old[:0x4000] and new[END:]==old[END:],
         "new JLFS or protected boot/CFG/VM unexpectedly modified")
    fwsc=fw.rewrap(parent,logical,fw.encrypt_flash(new),VERSION)
    _,repacked=fw.parse(fwsc,VERSION)
    need(fw.decrypt_flash(repacked[0]["raw"])==new and
         [i["raw"] for i in items[1:]]==
         [i["raw"] for i in repacked[1:]],
         "encrypted firmware or non-flash UFW members changed")
    return fwsc,{
        "firmware_identity":VERSION,
        "parent_fm812_fwsc_sha256":sha(parent),
        "fm816_review_only_fwsc_sha256":sha(fwsc),
        "native_sha256":sha(linked),
        "native_app_bytes":len(linked),
        "bank_sha256":sha(bank),
        "bank_same_as_physical_fm814":True,
        "fixed_jlfs_and_boot_cfg_vm_unchanged":True,
        "firmware_app_gap_bytes":BASE-APP-len(native),
        "write_capable_usb05_adapter_included":True,
        "bootloader_power_cut_recovery_proven":False,
        "flash_approved":False,
        "device_access":False
    }

def build(root=ROOT,link=False,package_review=False,kit=None):
    root=Path(root).resolve()
    src=build_source(previous.verified_parent(root))
    output=root/OUTPUT
    need(not output.is_symlink(),"unsafe output symlink")
    output.mkdir(parents=True,exist_ok=True)
    source=output/SOURCE
    need(not source.is_symlink(),"source path symlink")
    if source.is_file():
        need(source.read_text(encoding="utf-8")==src,
             "generated native source changed; refusing overwrite")
    else:source.write_text(src,encoding="utf-8")
    validator_sha=previous.stage_fm812_validator(root,output,src)
    report={
        "stage":"BETA126-FM816-DRUM-USB05-WRITER",
        "firmware_identity":VERSION,
        "status":"SOURCE ONLY; NOT FLASH APPROVED",
        "source_sha256":sha(src.encode()),
        "source_c_bridge_sha256":sha((root/"hardware/ac791n/project/beta126_drum_firmware.c").read_bytes()),
        "wire_core_sha256":sha((root/"hardware/ac791n/project/beta126_drum_wire_core.h").read_bytes()),
        "source_original_fm812_sha256":previous.PARENT_SOURCE_SHA,
        "DX7_Bass_validator_sha256":validator_sha,
        "current_physical_fm814_unchanged":True,
        "flash_approved":False,"device_access":False,
        "requires_separate_owner_specific_trial_approval":True,
        "app_write_interruption_can_break_boot":True
    }
    if link:
        import stagebk9_factory_free as bk9
        m={}
        bk9.actual_link(root,output,source,m)
        need(m.get("result")=="JIELI LINK PASS — REVIEW ONLY — NO FLASH",
             "actual JieLi Mac link failed")
        binary=(output/LINKED).read_bytes()
        gap=BASE-APP-len(binary)
        need(0<len(binary)<=MAX_LINKED and len(binary)%4==0 and
             m.get("ram_remaining",0)>=3072 and
             binary.count(b"FM-1_994")==2 and
             binary.count(previous.BRIDGE_MARK)==1 and
             binary.count(MARK)==1 and gap>=4096,
             "linked writer app RAM/space/markers failed; DO NOT PACKAGE")
        report.update(status="MAC JIELI LINK PASS; WRITER REVIEW ONLY",
                      native_app_bytes=len(binary),
                      firmware_app_gap_bytes=gap,
                      ram_remaining=m["ram_remaining"],
                      native_sha256=sha(binary))
    if package_review:
        need(kit is not None,"--package-review-only requires pinned Kick01 .bbdk")
        bank=drums.image_from_kit(drums.Kit.load(kit))
        reference=(root/previous.PARENT_FW).read_bytes()
        firmware,detail=package(reference,binary,bank)
        dest=output/FIRMWARE
        need(not dest.is_symlink(),"firmware path symlink")
        if dest.is_file():
            need(dest.read_bytes()==firmware,
                 "old review-only FWSC changed; do not overwrite")
        else:dest.write_bytes(firmware)
        report.update(detail)
        report.update(status="FM816 WRITER PACKAGE PASS — REVIEW ONLY / DO NOT FLASH",
                      file=str(dest))
    (output/REPORT).write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print("PASS:",report["status"])
    if link:
        print("Native bytes:",report["native_app_bytes"],
              "RAM free:",report["ram_remaining"],
              "Gap to BBD1:",report["firmware_app_gap_bytes"])
    if package_review:
        print("FWSC REVIEW ONLY:",report["file"])
    print("NO MIDI / NO NOR / NO M-UPGRADE / NOT APPROVED TO FLASH")
    return report

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source-only",action="store_true")
    mode.add_argument("--link-review",action="store_true")
    mode.add_argument("--package-review-only",action="store_true")
    p.add_argument("--kit",type=Path)
    p.add_argument("--repo",type=Path,default=ROOT)
    a=p.parse_args(argv)
    try:
        need(a.package_review_only or a.kit is None,
             "--kit only allowed for package-review-only")
        build(a.repo,a.link_review or a.package_review_only,
              a.package_review_only,a.kit)
        return 0
    except (Stop,RuntimeError,ValueError,OSError,KeyError,ImportError) as e:
        print("STOP FM816:",e,file=sys.stderr)
        return 1
if __name__=="__main__":
    raise SystemExit(main())
