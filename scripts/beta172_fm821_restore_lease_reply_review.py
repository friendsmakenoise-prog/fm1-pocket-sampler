#!/usr/bin/env python3
"""B172 — share post-reply lease code across USB03/04/05; NATIVE REVIEW ONLY.

Reuses exact B164/FM821 source hash, B170 original native PI32V2 linker and
unchanged RAM/BBD1 gates, via B171's reversible source/adapter generator.
Never packages .fwsc, contacts USB/MIDI or writes NOR.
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
import beta171_fm821_restore_lease_size_review as b171
import beta170_fm821_restore_lease_native_review as b170
import beta136_fm816_mpc_review as base
import beta138_fm816_led_lcd_audit as audit

DEST=ROOT/"hardware/ac791n/build/beta172_fm821_lease_reply_review"
SOURCE_NAME="B172_FM821_LEASE_REPLY_NATIVE_REVIEW_ONLY_DO_NOT_FLASH.c"
MARK=b"B172-USB06-RESTORE-LEASE-REPLY-SHARING-REVIEW"
CORE="beta171_restore_lease_core.h"
SHARED="beta172_restore_shared.h"
USB06="beta172_restore_auth_service.c"
PREVIOUS_AUTH="beta171_restore_auth_service.c"
PREVIOUS_SHARED="beta171_restore_shared.h"
PREVIOUS_ADAPTERS=tuple(b171.NEW_ADAPTERS)
ADAPTERS=(
    "beta172_drum_restore_service.c",
    "beta172_abc_restore_service.c",
    "beta172_dx7_restore_service.c",
)
ORIGINAL_B171={
    "CORE":b171.CORE,"SHARED":b171.SHARED,
    "USB06":b171.USB06,"NEW_ADAPTERS":b171.NEW_ADAPTERS,
    "MARK":b171.MARK,"DEST":b171.DEST,
    "SOURCE_NAME":b171.SOURCE_NAME,
    "included_core_guards":b171.included_core_guards,
}

def need(ok,why):
    if not ok:raise base.Stop("STOP B172 restore: "+why)

def included_core_guards():
    p=ROOT/"hardware/ac791n/project"
    for f in (CORE,SHARED,USB06,PREVIOUS_AUTH,PREVIOUS_SHARED,
              *ADAPTERS,*PREVIOUS_ADAPTERS):
        need((p/f).is_file() and not (p/f).is_symlink(),
             "missing/unsafe C service: "+f)
    # Exact new USB06 receiver, with no alteration to the existing
    # physical ARM, SysEx validation, manifest or reply protocol.
    expected=(p/PREVIOUS_AUTH).read_text().replace(
        '#include "'+PREVIOUS_SHARED+'"','#include "'+SHARED+'"').replace(
        "B171-USB06-RESTORE-LEASE-SIZE-RECOVERY-REVIEW",MARK.decode())
    need((p/USB06).read_text()==expected,
         "changed USB06 receiver beyond include/identity")
    shared=(p/SHARED).read_text()
    need('#include "'+PREVIOUS_SHARED+'"' in shared,
         "original BEGIN CRC/chord helper missing")
    for invariant in (
        "b170_observe_commit(r,service,wire_nonce,now,",
        "b170_observe_readback(",
        "b170_activity(r,service,r->write_nonce,now,idle,home)",
        "b170_drum_read_progress(r,now,idle,home)",
        "b170_revoke(r)","B172_EVENT_ABORT","B172_EVENT_READ_END",
        "B172_REPLY_VERIFIED","B172_REPLY_ACCEPT",
        "slot!=r->plan[r->index].slot",
        "service!=B170_S04"):
        need(invariant in shared,"shared reply invariant missing: "+invariant)
    # Verify all 3 real original transfer receivers and physical NOR
    # routines are byte-identical except the deliberately shared
    # *post-reply* state observation.
    begins=(
        "    if(lease_begin&&reply.status==B126_ACCEPT){",
        "    if(lease_begin&&ack.status==BG_ACCEPT){",
        " if(lease_begin&&ack.status==BK11J_ACCEPT){",
    )
    for old,new,begin in zip(PREVIOUS_ADAPTERS,ADAPTERS,begins):
        earlier=(p/old).read_text()
        candidate=(p/new).read_text()
        need(earlier.split(begin,1)[0]==candidate.split(begin,1)[0],
             new+": original physical/NOR receiver prefix modified")
        need(earlier.split("ota_frame_done();",1)[1] ==
             candidate.split("ota_frame_done();",1)[1],
             new+": original reply encoding/send tail modified")
        for essential in (
            "b170_accepted(&b170_restore_lease",
            "b172_note_reply(",
            "B172_EVENT_COMMIT","B172_EVENT_ABORT",
            "B172_REPLY_ACCEPT","B172_REPLY_VERIFIED"):
            need(essential in candidate,
                 new+": post-reply core invariant absent: "+essential)
        for unchanged in (
            "b126_current_bank","b126_final_bank","b126_flash_erase",
            "b126_flash_read","b126_flash_program",
            "beta100_dismount","beta101_hal_erase",
        ):
            if unchanged+"(" in earlier:
                if unchanged=="b126_flash_program":
                    # Historical declaration splits its arguments across
                    # two lines; the generic extractor deliberately fails.
                    before=earlier.split("static int b126_flash_program(",1)[1].split(
                        "static int b126_current_bank(",1)[0]
                    after=candidate.split("static int b126_flash_program(",1)[1].split(
                        "static int b126_current_bank(",1)[0]
                    need(before==after,
                         new+": physical NOR safety code drift: "+unchanged)
                else:
                    need(audit.function_source(earlier,unchanged)==
                         audit.function_source(candidate,unchanged),
                         new+": physical NOR safety code drift: "+unchanged)
    for f in (SHARED,*ADAPTERS):
        need("malloc(" not in (p/f).read_text(),
             "new memory allocation forbidden: "+f)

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
    parser=argparse.ArgumentParser(description=__doc__)
    modes=parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--source-only",action="store_true")
    modes.add_argument("--link-review",action="store_true")
    a=parser.parse_args(argv)
    configure()
    try:
        report,old_receipt=b170.build(link=a.link_review)
        report.update({
            "format":"B172 FM821 RESTORE LEASE REPLY SHARING — REVIEW ONLY",
            "native_parent":"B164/FM821 exact source + B170/B171 original safety gates",
            "shared_post_reply_observer":SHARED,
            "shadow_adapters":list(ADAPTERS),
            "real_flash_approved":False,
            "hardware_access":False,"physical_writes":False,
            "companion_live_scheduler_implemented":False,
        })
        out=old_receipt.parent
        receipt=out/("Beta172_Reply_"+
                     ("Native" if a.link_review else "Source")+
                     "_Review.json")
        base.safe_write(receipt,
            (json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
        if a.link_review:
            import beta126_fm816_drum_writer as origin
            files=(out/SOURCE_NAME,out/origin.LINKED,
                   out/"StageBK9_FM808_REVIEW_ONLY.elf",receipt)
        else:files=(out/SOURCE_NAME,receipt)
        bundle=out/("Beta172_FM821_Reply_"+
                    ("Native_Link" if a.link_review else "Source")+
                    "_REVIEW_ONLY.zip")
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
            for f in files:
                need(f.is_file() and not f.is_symlink(),"missing review file: "+f.name)
                z.writestr(f.name,f.read_bytes())
        base.safe_write(bundle,buf.getvalue())
        with zipfile.ZipFile(io.BytesIO(bundle.read_bytes())) as z:
            need(z.namelist()==[f.name for f in files] and
                 all(z.read(f.name)==f.read_bytes() for f in files),
                 "review ZIP byte self-check failed")
        print("PASS B172",report["status"])
        print("UPLOAD READ-ONLY REVIEW:",bundle.relative_to(ROOT))
        print("NO FWSC / NO DEVICE / NO FLASH / NO USB / NO MIDI / NO NOR")
        return 0
    except (base.Stop,ValueError,OSError,RuntimeError,TypeError,
            KeyError,ImportError,zipfile.BadZipFile) as exc:
        print("STOP:",exc,file=sys.stderr)
        print("NO FWSC / NO FLASH / NO DEVICE")
        return 1
if __name__=="__main__":
    raise SystemExit(main())
