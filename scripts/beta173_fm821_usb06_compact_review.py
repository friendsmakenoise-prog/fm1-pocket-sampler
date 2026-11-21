#!/usr/bin/env python3
"""B173: USB06 compact receiver; exact B164/FM821 native SIZE REVIEW ONLY.

Adds one shadow auth receiver to B172, changes NO NOR adapter, DSP, Timer5,
storage allocation or companion app. Preserves physical ARM and USB06 wire
semantics. Shares the verified B170/B171 real Mac PI32V2 linker, SHA-locked
FM821 source, and unchanged >=3072 B RAM and >=4096 B BBD1 hard limits.
NO FWSC, no hardware access, no flashing.
"""
from __future__ import annotations
import argparse
import io
import json
from pathlib import Path
import sys
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta172_fm821_restore_lease_reply_review as b172
import beta171_fm821_restore_lease_size_review as b171
import beta170_fm821_restore_lease_native_review as b170
import beta136_fm816_mpc_review as base

DEST=ROOT/"hardware/ac791n/build/beta173_fm821_usb06_compact_review"
SOURCE_NAME="B173_FM821_USB06_COMPACT_NATIVE_REVIEW_ONLY_DO_NOT_FLASH.c"
MARK=b"B173-USB06-RESTORE-LEASE-COMPACT-REVIEW"
USB06="beta173_restore_auth_service.c"

def need(ok,why):
    if not ok:raise base.Stop("STOP B173 USB06 review: "+why)

def included_core_guards():
    # First independently audit the ORIGINAL untouched B172 adapter/core
    # and USB06 source. B172 remains the comparison and rollback parent.
    b172.included_core_guards()
    p=ROOT/"hardware/ac791n/project"
    old=(p/b172.USB06).read_text()
    new=(p/USB06).read_text()
    need((p/USB06).is_file() and not (p/USB06).is_symlink(),
         "unsafe or missing shadow receiver")
    marker=b172.MARK.decode()
    need(old.count(marker)==1 and new.count(MARK.decode())==1,
         "unique restore marker or provenance missing")
    old=old.replace(marker,MARK.decode(),1)
    anchor="static __attribute__((noinline,used)) uint32_t b170_usb_service(void){"
    need(old.count(anchor)==1 and new.count(anchor)==1,
         "USB06 original/proposed receiver anchor drift")
    need(old.split(anchor)[0]==new.split(anchor)[0],
         "USB06 physical ARM, idle, keys, shared protocol or HAL changed")
    body=new.split(anchor,1)[1]
    for key in (
        "frame[0]!=0x7du","frame[3]!=0x06u",
        "n>=12u&&n<=36u&&count<=12u",
        "n==12u+(uint32_t)count*2u",
        "frame[8]==0u&&frame[9]==0u",
        "if(frame[i]>127u)break",
        "if(hi>15u||lo>15u)break",
        "if(i==n&&(sum&127u)==127u)",
        "case B170_CAPS:","case B170_STATUS:","case B170_START:",
        "case B170_ITEM:","case B170_ARM:","case B170_NEXT:",
        "case B170_ABORT:",
        "b170_start(&b170_restore_lease","b170_append(&b170_restore_lease",
        "b170_arm(&b170_restore_lease","b170_next(&b170_restore_lease",
        "b170_physical_chord()","b170_revoke(&b170_restore_lease)",
        "b170_expired(&b170_restore_lease",
        "ota_frame_done();","ota_wire_send(out,15u);",
    ):
        need(key in body,"USB06 protocol/physical validation missing: "+key)
    for denied in ("fl_erase(","fl_program(","ota_fwrite(","malloc(","memcpy(",
                   "send_firmware(","mido.open_output("):
        need(denied not in new,"unsafe receiver function: "+denied)

def configure():
    # B172 C modules remain the same; ONLY shadow USB06 is selected.
    b171.CORE=b172.CORE
    b171.SHARED=b172.SHARED
    b171.USB06=USB06
    b171.NEW_ADAPTERS=b172.ADAPTERS
    b171.MARK=MARK
    b171.DEST=DEST
    b171.SOURCE_NAME=SOURCE_NAME
    b171.included_core_guards=included_core_guards
    b171.configure()

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    m=ap.add_mutually_exclusive_group(required=True)
    m.add_argument("--source-only",action="store_true")
    m.add_argument("--link-review",action="store_true")
    args=ap.parse_args(argv)
    configure()
    try:
        report,original_receipt=b170.build(link=args.link_review)
        report.update({
            "format":"B173 FM821 USB06 COMPACT REVIEW ONLY",
            "change":"receiver only; ALL B172 NOR adapters byte-exact",
            "parent_native_app_bytes_B172":348752,
            "parent_bank_gap_B172":3216,
            "hard_BBD1_gap_bytes":4096,
            "shadow_usb06":USB06,
            "flash_approved":False,"hardware_access":False,
            "physical_writes":False,"fwsc_generated":False,
        })
        out=original_receipt.parent
        receipt=out/("Beta173_USB06_"+("Native" if args.link_review else "Source")+
                     "_Review.json")
        base.safe_write(receipt,
            (json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
        if args.link_review:
            import beta126_fm816_drum_writer as origin
            files=(out/SOURCE_NAME,out/origin.LINKED,
                   out/"StageBK9_FM808_REVIEW_ONLY.elf",receipt)
        else:files=(out/SOURCE_NAME,receipt)
        bundle=out/("Beta173_FM821_USB06_"+
                    ("Native_Link" if args.link_review else "Source")+
                    "_REVIEW_ONLY.zip")
        buff=io.BytesIO()
        with zipfile.ZipFile(buff,"w",zipfile.ZIP_DEFLATED) as z:
            for f in files:
                need(f.is_file() and not f.is_symlink(),
                     "missing or unsafe output "+f.name)
                z.writestr(f.name,f.read_bytes())
        base.safe_write(bundle,buff.getvalue())
        with zipfile.ZipFile(io.BytesIO(bundle.getvalue())) as z:
            need(z.namelist()==[f.name for f in files] and
                 all(z.read(f.name)==f.read_bytes() for f in files),
                 "review archive self-validation failed")
        print("PASS B173",report["status"])
        print("UPLOAD READ-ONLY REVIEW:",bundle.relative_to(ROOT))
        print("NO FWSC / NO DEVICE / NO FLASH / NO USB / NO MIDI / NO NOR")
        return 0
    except (base.Stop,OSError,ValueError,TypeError,RuntimeError,
            KeyError,ImportError,zipfile.BadZipFile) as e:
        print("STOP:",e,file=sys.stderr)
        print("NO FWSC / NO FLASH / NO DEVICE")
        return 1
if __name__=="__main__":
    raise SystemExit(main())
