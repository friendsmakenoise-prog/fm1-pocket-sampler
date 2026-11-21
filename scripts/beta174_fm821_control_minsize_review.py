#!/usr/bin/env python3
"""B174 — per-function MIN-SIZE restore-control experiment; REVIEW ONLY.

Use B172's SMALLER actual native linked code as baseline, preserving its
USB03/04/05 transfer protocol, checksum, physical consent, NOR HAL, audio,
Timer5, source provenance and 4,096 B drum-bank safety reserve.
ONLY add Clang `minsize` function attributes in shadow C modules.
NO FWSC, no firmware update, no MIDI, no device writes.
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

DEST=ROOT/"hardware/ac791n/build/beta174_fm821_control_minsize_review"
SOURCE_NAME="B174_FM821_CONTROL_MINSIZE_NATIVE_REVIEW_ONLY_DO_NOT_FLASH.c"
MARK=b"B174-USB06-MINSIZE-RESTORE-LEASE-REVIEW"
CORE="beta174_restore_lease_core.h"
BEGIN="beta174_begin_shared.h"
SHARED="beta174_restore_shared.h"
USB06="beta174_restore_auth_service.c"
ADAPTERS=("beta174_drum_restore_service.c",
          "beta174_abc_restore_service.c",
          "beta174_dx7_restore_service.c")
ORIGINAL_CORE="beta171_restore_lease_core.h"
ORIGINAL_BEGIN="beta171_restore_shared.h"
ORIGINAL_SHARED="beta172_restore_shared.h"
ORIGINAL_AUTH="beta172_restore_auth_service.c"
ORIGINAL_ADAPTERS=b172.ADAPTERS
PROTECTED_NAMES=(
    "b170_crc32","b170_u32","b170_expired","b170_item_ok",
    "b170_order_ok","b170_start","b170_append","b170_arm",
    "b170_probe","b170_accepted","b170_activity",
    "b170_observe_commit","b170_observe_readback",
    "b170_drum_read_progress","b170_next",
)

def need(ok,reason):
    if not ok:raise base.Stop("STOP B174 minsize: "+reason)

def undo_minsize(source):
    return source.replace("static __attribute__((minsize)) ","static ").replace(
        "__attribute__((noinline,used,minsize))","__attribute__((noinline,used))").replace(
        "__attribute__((noinline,minsize))","__attribute__((noinline))")

def included_core_guards():
    # First call B172's independent original/physical NOR/HAL guards.
    b172.included_core_guards()
    p=ROOT/"hardware/ac791n/project"
    for f in (CORE,BEGIN,SHARED,USB06,*ADAPTERS):
        need((p/f).is_file() and not (p/f).is_symlink(),
             "missing or symlinked shadow minsize source: "+f)
    c=(p/CORE).read_text()
    before=(p/ORIGINAL_CORE).read_text()
    normal=undo_minsize(c).replace("B174_RESTORE_LEASE_CORE_H",
                                   "B171_RESTORE_LEASE_CORE_H")
    need(normal==before,"lease state machine changed beyond attributes")
    need(c.count("static __attribute__((minsize)) ")==len(PROTECTED_NAMES),
         "minsize core function count mismatch")
    for name in PROTECTED_NAMES:
        need(c.count(name+"(")>=1,
             "missing size-marked core function: "+name)
    need("static __attribute__((noinline,minsize)) void b170_revoke" in c,
         "shared revoke changed or attribute missing")

    begin=(p/BEGIN).read_text()
    orig_begin=(p/ORIGINAL_BEGIN).read_text()
    normal=undo_minsize(begin).replace("B174_BEGIN_SHARED_H","B171_RESTORE_SHARED_H")
    need(normal==orig_begin,"BEGIN checksum and physical consent changed")

    shared=(p/SHARED).read_text()
    normal=undo_minsize(shared).replace(
        '#include "'+BEGIN+'"','#include "'+ORIGINAL_BEGIN+'"').replace(
        "B174_RESTORE_SHARED_H","B172_RESTORE_SHARED_H")
    need(normal==(p/ORIGINAL_SHARED).read_text(),
         "post-write ACK/CRC/readback safety observer changed")

    auth=(p/USB06).read_text()
    normal=undo_minsize(auth).replace(
        '#include "'+CORE+'"','#include "'+ORIGINAL_CORE+'"').replace(
        '#include "'+SHARED+'"','#include "'+ORIGINAL_SHARED+'"').replace(
        MARK.decode(),b172.MARK.decode())
    need(normal==(p/ORIGINAL_AUTH).read_text(),
         "USB06 protocol, frame validation, HAL or physical ARM changed")
    need(auth.count("static __attribute__((noinline,used,minsize)) uint32_t b170_usb_service")==1,
         "USB06 function minsize attribute missing")
    for previous,proposed,function in zip(
        ORIGINAL_ADAPTERS,ADAPTERS,
        ("b126_usb_service","stagebi_usb_service","bk11j_usb_service")
    ):
        original=(p/previous).read_text()
        new=(p/proposed).read_text()
        need(undo_minsize(new)==original,
             proposed+": flash/backups/verification differ from B172")
        need(new.count("static __attribute__((noinline,used,minsize)) uint32_t "+function)==1,
             proposed+": control receiver not minsize")
    for f in (CORE,BEGIN,SHARED,USB06,*ADAPTERS):
        need("malloc(" not in (p/f).read_text(),
             "new allocation forbidden in "+f)

def configure():
    b171.CORE=CORE
    b171.SHARED=SHARED
    b171.USB06=USB06
    b171.NEW_ADAPTERS=ADAPTERS
    b171.MARK=MARK
    b171.DEST=DEST
    b171.SOURCE_NAME=SOURCE_NAME
    b171.included_core_guards=included_core_guards
    b171.configure()

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    modes=p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--source-only",action="store_true")
    modes.add_argument("--link-review",action="store_true")
    args=p.parse_args(argv)
    configure()
    try:
        report,original_receipt=b170.build(link=args.link_review)
        report.update({
            "format":"B174 FM821 CONTROL-ONLY MINSIZE EXPERIMENT — REVIEW ONLY",
            "baseline_linked_B172_app_bytes":348752,
            "baseline_B172_bank_gap_bytes":3216,
            "hard_bank_gap_bytes":b170.MIN_BANK_GAP,
            "hard_min_RAM_bytes":b170.MIN_STATIC_RAM,
            "no_audio_nor_assembly_or_state_logic_changes":True,
            "shadow_control_files":[CORE,BEGIN,SHARED,USB06,*ADAPTERS],
            "flash_approved":False,"physical_writes":False,
            "firmware_package_generated":False,
        })
        out=original_receipt.parent
        receipt=out/("Beta174_Control_Minsize_"+
                     ("Native" if args.link_review else "Source")+"_Review.json")
        base.safe_write(receipt,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
        if args.link_review:
            import beta126_fm816_drum_writer as origin
            files=(out/SOURCE_NAME,out/origin.LINKED,
                   out/"StageBK9_FM808_REVIEW_ONLY.elf",receipt)
        else:files=(out/SOURCE_NAME,receipt)
        path=out/("Beta174_FM821_Control_Minsize_"+
                  ("Native_Link" if args.link_review else "Source")+
                  "_REVIEW_ONLY.zip")
        buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,"w",zipfile.ZIP_DEFLATED) as z:
            for f in files:
                need(f.is_file() and not f.is_symlink(),
                     "unsafe or absent receipt "+str(f))
                z.writestr(f.name,f.read_bytes())
        base.safe_write(path,buffer.getvalue())
        with zipfile.ZipFile(io.BytesIO(path.read_bytes())) as z:
            need(z.namelist()==[f.name for f in files] and
                 all(z.read(f.name)==f.read_bytes() for f in files),
                 "ZIP self-audit failed")
        print("PASS B174",report["status"])
        print("UPLOAD REVIEW ONLY:",path.relative_to(ROOT))
        print("NO FWSC / NO FLASH / NO DEVICE / NO USB / NO MIDI / NO NOR")
        return 0
    except (base.Stop,OSError,ValueError,TypeError,RuntimeError,KeyError,
            ImportError,zipfile.BadZipFile) as e:
        print("STOP:",e,file=sys.stderr)
        print("NO FWSC / DO NOT FLASH / NO DEVICE")
        return 1

if __name__=="__main__":
    raise SystemExit(main())
