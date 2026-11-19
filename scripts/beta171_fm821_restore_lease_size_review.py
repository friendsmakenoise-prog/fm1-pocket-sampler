#!/usr/bin/env python3
"""B171 — size-refactored FM821/B170 restore lease; SOURCE/NATIVE REVIEW ONLY.

Reuses B170's proven real Mac JieLi linker, ELF parser, parent SHA pin,
Timer5/voice/source guards, and hard >=3072B RAM / >=4096B BBD1 reserves.
Changes only the *included* restore adapters, core and USB06 code.
Does not package FWSC, connect to hardware or write NOR.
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
import beta170_fm821_restore_lease_native_review as b170
import beta138_fm816_led_lcd_audit as audit
import beta136_fm816_mpc_review as base

DEST=ROOT/"hardware/ac791n/build/beta171_fm821_restore_size_review"
SOURCE_NAME="B171_FM821_RESTORE_SIZE_NATIVE_REVIEW_ONLY_DO_NOT_FLASH.c"
MARK=b"B171-USB06-RESTORE-LEASE-SIZE-RECOVERY-REVIEW"
CORE="beta171_restore_lease_core.h"
USB06="beta171_restore_auth_service.c"
SHARED="beta171_restore_shared.h"
OLD_ADAPTERS=b170.NEW_ADAPTERS
NEW_ADAPTERS=(
    "beta171_drum_restore_service.c",
    "beta171_abc_restore_service.c",
    "beta171_dx7_restore_service.c",
)
ORIGINAL={
    "CORE":b170.CORE,"USB06":b170.USB06,
    "NEW_ADAPTERS":b170.NEW_ADAPTERS,
    "MARK":b170.MARK,"DEST":b170.DEST,
    "SOURCE_NAME":b170.SOURCE_NAME,
    "candidate_source":b170.candidate_source,
    "restore_original":b170.restore_original,
    "included_core_guards":b170.included_core_guards,
}

def need(ok,reason):
    if not ok:
        raise base.Stop("STOP B171 restore size: "+reason)

def once(s,old,new,label):
    need(s.count(old)==1,label+": source anchor missing/duplicate")
    return s.replace(old,new,1)

def candidate_source(source):
    need(base.sha(source.encode())==b170.PARENT_C_SHA,
         "real FM821/B164 source SHA drift")
    old=source
    source=once(source,
        '#include "beta126_drum_firmware.c"',
        '#include "'+USB06+'"\n#include "'+NEW_ADAPTERS[0]+'"',
        "USB06/drum replacement")
    source=once(source,
        '#include "beta101_abc_swap_service.c"',
        '#include "'+NEW_ADAPTERS[1]+'"',"ABC replacement")
    source=once(source,
        '#include "bk11k_firmware_service.c"',
        '#include "'+NEW_ADAPTERS[2]+'"',"DX7 replacement")
    source=once(source,
        "if (!(b126_usb_service() || bk11j_usb_service())",
        "if (!(b170_usb_service() || b126_usb_service() || bk11j_usb_service())",
        "USB dispatch")
    b170.guards(old,source) # Includes exact reversible FM821 audio/Timer5 checks
    return source

def restore_original(source):
    source=once(source,
        '#include "'+USB06+'"\n#include "'+NEW_ADAPTERS[0]+'"',
        '#include "beta126_drum_firmware.c"',"reverse USB06/drum")
    source=once(source,'#include "'+NEW_ADAPTERS[1]+'"',
        '#include "beta101_abc_swap_service.c"',"reverse ABC")
    source=once(source,'#include "'+NEW_ADAPTERS[2]+'"',
        '#include "bk11k_firmware_service.c"',"reverse DX7")
    source=once(source,
        "if (!(b170_usb_service() || b126_usb_service() || bk11j_usb_service())",
        "if (!(b126_usb_service() || bk11j_usb_service())",
        "reverse dispatch")
    need(base.sha(source.encode())==b170.PARENT_C_SHA,
         "B171 cannot byte-reverse to authentic FM821")
    return source

def included_core_guards():
    project=ROOT/"hardware/ac791n/project"
    # Independently verify that original B170 implementation is still intact.
    saved=(b170.CORE,b170.USB06,b170.NEW_ADAPTERS)
    try:
        b170.CORE=ORIGINAL["CORE"]
        b170.USB06=ORIGINAL["USB06"]
        b170.NEW_ADAPTERS=OLD_ADAPTERS
        ORIGINAL["included_core_guards"]()
    finally:
        b170.CORE,b170.USB06,b170.NEW_ADAPTERS=saved

    for f in (CORE,USB06,SHARED,*NEW_ADAPTERS):
        p=project/f
        need(p.is_file() and not p.is_symlink(),
             "missing/symlinked B171 adapter: "+f)
    oldcore=(project/ORIGINAL["CORE"]).read_text()
    core=(project/CORE).read_text()
    expected=oldcore.replace("B170_RESTORE_LEASE_CORE_H",
                             "B171_RESTORE_LEASE_CORE_H").replace(
          "static void b170_revoke(b170_lease*r){",
          "static __attribute__((noinline)) void b170_revoke(b170_lease*r){")
    need(core==expected,"B171 core changed more than out-of-line revoke")
    auth=(project/USB06).read_text()
    oldauth=(project/ORIGINAL["USB06"]).read_text()
    expected_auth=oldauth.replace(
        '#include "beta170_restore_lease_core.h"',
        '#include "'+CORE+'"').replace(
        "B170-USB06-RESTORE-LEASE-PHYSICAL-CHORD-BOUND-REVIEW",
        MARK.decode()).replace(
        "/* Same nibble encoding as existing USB03/04/05 replies.",
        '#include "'+SHARED+'"\n/* Same nibble encoding as existing USB03/04/05 replies.')
    need(auth==expected_auth,"USB06 protocol/real chord unexpectedly changed")
    sh=(project/SHARED).read_text()
    for invariant in (
        "b170_probe(&b170_restore_lease","b170_revoke(&b170_restore_lease)",
        "B170_ARMED","B170_PREPARE","B170_VERIFIED",
        "return legacy_chord","static __attribute__((noinline))",
        "p[11]","p[18]"):
        need(invariant in sh,"shared lease validation absent: "+invariant)
    for new,old,required in (
        (NEW_ADAPTERS[0],OLD_ADAPTERS[0],
         ("b126_receive(&b126_live,&f,idle,confirmed",
          "b126_current_bank(","b126_final_bank(","b126_app_crc_window(")),
        (NEW_ADAPTERS[1],OLD_ADAPTERS[1],
         ("bg_receive(&stagebi_usb_receiver,&store,&perm",
          "beta101_slot_state(&store,slot)",
          "beta100_backed_up_on_wire[slot]")),
        (NEW_ADAPTERS[2],OLD_ADAPTERS[2],
         ("bk11j_receive(&bk11j_runtime,&f,&permission",
          "bk11k_region_state()","bk11j_runtime.backup_proven")),
    ):
        after=(project/new).read_text()
        before=(project/old).read_text()
        for m in (*required,"b171_begin_crc(frame)",
                  "b171_begin_permission(","b170_accepted(&b170_restore_lease",
                  "b170_observe_commit(&b170_restore_lease",
                  "b170_revoke(&b170_restore_lease"):
            need(m in after,new+": protected operation missing: "+m)
        for unchanged in (
            "b126_current_bank","b126_final_bank","b126_flash_erase",
            "b126_flash_read","beta100_dismount","beta101_hal_erase",
        ):
            if unchanged+"(" in before and unchanged+"(" in after:
                need(audit.function_source(before,unchanged)==
                     audit.function_source(after,unchanged),
                     new+": protected HAL changed: "+unchanged)
        # No other compiler or memory allocations may be introduced here.
        need("malloc(" not in after and "free(" not in after,
             new+": dynamic allocation forbidden")

def configure():
    b170.CORE=CORE
    b170.USB06=USB06
    b170.NEW_ADAPTERS=NEW_ADAPTERS
    b170.MARK=MARK
    b170.DEST=DEST
    b170.SOURCE_NAME=SOURCE_NAME
    b170.candidate_source=candidate_source
    b170.restore_original=restore_original
    b170.included_core_guards=included_core_guards

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    modes=p.add_mutually_exclusive_group(required=True)
    modes.add_argument("--source-only",action="store_true")
    modes.add_argument("--link-review",action="store_true")
    args=p.parse_args(argv)
    configure()
    try:
        report,receipt=b170.build(link=args.link_review)
        # B170's original safety-checking runner owns the native output
        # and will STOP without a firmware if either reserve fails.
        report.update({
            "format":"B171 FM821 RESTORE LEASE SIZE EXPERIMENT — REVIEW ONLY",
            "parent_experiment":"B170 source/link, unchanged safety gates",
            "b171_shadow_adapters":list(NEW_ADAPTERS),
            "optimized_core":CORE,"optimized_usb06":USB06,
            "shared_helpers":SHARED,
            "flash_approved":False,"hardware_access":False,
            "physical_writes":False,
        })
        out=receipt.parent
        new_report=out/("Beta171_Restore_"+
                        ("Native" if args.link_review else "Source")+
                        "_Review.json")
        base.safe_write(new_report,
           (json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
        if args.link_review:
            import beta126_fm816_drum_writer as origin
            files=(out/SOURCE_NAME,out/origin.LINKED,
                   out/"StageBK9_FM808_REVIEW_ONLY.elf",new_report)
        else:
            files=(out/SOURCE_NAME,new_report)
        bundle=out/("Beta171_FM821_Restore_Size_"+
                    ("Native_Link" if args.link_review else "Source")+
                    "_REVIEW_ONLY.zip")
        buff=io.BytesIO()
        with zipfile.ZipFile(buff,"w",zipfile.ZIP_DEFLATED) as z:
            for item in files:
                need(item.is_file() and not item.is_symlink(),
                     "missing output "+item.name)
                z.writestr(item.name,item.read_bytes())
        base.safe_write(bundle,buff.getvalue())
        with zipfile.ZipFile(io.BytesIO(bundle.read_bytes())) as z:
            need(z.namelist()==[x.name for x in files] and
                 all(z.read(x.name)==x.read_bytes() for x in files),
                 "ZIP self-audit failed")
        print("PASS B171",report["status"])
        print("UPLOAD REVIEW ONLY:",bundle.relative_to(ROOT))
        print("NO FWSC / NO FLASH / NO MIDI / NO DEVICE / NO NOR")
        return 0
    except (base.Stop,OSError,ValueError,TypeError,RuntimeError,
            KeyError,ImportError,zipfile.BadZipFile) as e:
        print("STOP:",e,file=sys.stderr)
        print("NO FWSC / NO FLASH / NO DEVICE")
        return 1

if __name__=="__main__":
    raise SystemExit(main())
