#!/usr/bin/env python3
"""B177 + B183 packed read-only native size/link experiment; NO FWSC/device."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta177_fm821_rom_light_native_review as parent
import beta170_fm821_restore_lease_native_review as b170
import beta136_fm816_mpc_review as base
import beta183_fm821_bulk_read_native_review as original
import beta178_fm821_recovery_feasibility as pins

DEST=ROOT/"hardware/ac791n/build/beta183_fm821_rom_light_packed_review"
SOURCE="B183_ROM_LIGHT_PACKED_REVIEW_ONLY_DO_NOT_FLASH.c"
INCLUDE='#include "beta174_drum_restore_service.c"'
EXTRA='\n#define B183_PACKED_LINK_REVIEW_ONLY 1\n#include "beta183_rom_light_packed_link_review.inc"\n#undef B183_PACKED_LINK_REVIEW_ONLY'
DISPATCH="if (!(b170_usb_service() || b126_usb_service() || bk11j_usb_service())"
NEW_DISPATCH="if (!(b170_usb_service() || b183_packed_usb_review() || b126_usb_service() || bk11j_usb_service())"
B177_SHA=pins.PINS["B177"][1]

def need(ok,msg):
    if not ok:raise base.Stop("STOP B183 packed link review: "+msg)

def transform(source):
    need(source.count(INCLUDE)==1 and source.count(DISPATCH)==1,
         "B177 include/dispatch anchors changed")
    need("b183_packed_usb_review" not in source and EXTRA not in source,
         "packed review already present")
    return source.replace(INCLUDE,INCLUDE+EXTRA,1).replace(DISPATCH,NEW_DISPATCH,1)

def reverse(candidate,source):
    need(transform(source)==candidate,"unexpected native source delta")
    return source

def configure():
    parent.configure()
    old_candidate=b170.candidate_source
    old_restore=b170.restore_original
    old_guards=b170.included_core_guards
    state={}
    def restore(candidate):
        if candidate==state.get("combined"):
            candidate=reverse(candidate,state["parent"])
        return old_restore(candidate)
    def make(source):
        b170.restore_original=old_restore
        result=old_candidate(source)
        need(hashlib.sha256(result.encode()).hexdigest()==B177_SHA,
             "not the exact owner-linked B177 ROM-light source")
        changed=transform(result)
        state.update(parent=result,combined=changed)
        b170.restore_original=restore
        b170.guards(source,changed)
        return changed
    def guards():
        old_guards()
        original.check_sources()
        need(state.get("combined")==transform(state["parent"]),
             "combined candidate source drift")
        need((b170.MIN_BANK_GAP,b170.MIN_STATIC_RAM)==(4096,3072),
             "original hard reserves changed")
    b170.candidate_source=make
    b170.restore_original=restore
    b170.included_core_guards=guards
    b170.DEST=DEST
    b170.SOURCE_NAME=SOURCE

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    modes=ap.add_mutually_exclusive_group(required=True)
    modes.add_argument("--source-only",action="store_true")
    modes.add_argument("--link-review",action="store_true")
    args=ap.parse_args(argv)
    try:
        configure()
        report,receipt=b170.build(link=args.link_review)
        out=receipt.parent
        report.update({
            "format":"B183 PACKED + B177 ROM LIGHT — NATIVE REVIEW ONLY",
            "status":"JIELI LINK REVIEW ONLY — DO NOT FLASH" if args.link_review else "SOURCE ONLY — DO NOT FLASH",
            "parent_B177_sha256":B177_SHA,
            "B177_app_bytes":158656,
            "B176_app_bytes":347152,
            "packed_candidate_namespace":"0x07",
            "packed_ops":["0x28 CAPS","0x29 READ128"],
            "framed_reply_bytes":162,
            "usb_midi_events_per_reply":54,
            "physical_speedup_measured":False,
            "native_queue_consumer_verified":False,
            "native_namespace_collision_free_proven":False,
            "native_162_byte_delivery_proven":False,
            "independent_boot_recovery_proven":False,
            "invalid_bank_provisioning_proven":False,
            "flash_approved":False,"fwsc_generated":False,
            "hardware_access":False,"physical_writes":False,
        })
        parts=[out/SOURCE]
        if args.link_review:
            import build_beta01 as compiler
            from beta135_fm816_linked_symbols import parse_symbols
            from beta177_fm821_rom_light_core import SYMBOLS
            elf=out/"StageBK9_FM808_REVIEW_ONLY.elf"
            binary=out/"StageBK9_FM808_APP_LINK_ONLY.bin"
            syms=parse_symbols(compiler.tc("common/bin/objdump","-t",elf))
            found={s["symbol"]:s for s in syms}
            for name in ("b183_packed_usb_review","ota_wire_send","ota_frame_get",
                         "ota_frame_done","b170_usb_service","b126_usb_service",
                         "stagebi_usb_service","bk11j_usb_service","b124_drum_boot_mount"):
                need(name in found and found[name]["section"]==".text",
                     "native symbol absent/moved: "+name)
            need(not any(name in found for name in SYMBOLS),
                 "factory drum arrays survived linked application")
            need(found.get("bb177_silent_sample",{}).get("bytes")==2,
                 "ROM-light neutral sample missing")
            need(found.get("sx_out_q",{}).get("bytes")==256,
                 "native TX queue size changed")
            report.update({
                "native_app_delta_vs_B177":report["native_app_bytes"]-158656,
                "native_app_saved_vs_B176":347152-report["native_app_bytes"],
                "native_elf_sha256":hashlib.sha256(elf.read_bytes()).hexdigest(),
                "native_packed_handler_bytes":found["b183_packed_usb_review"]["bytes"],
                "native_tx_queue_bytes":256,
                "remaining_growth_above_reserve":report["gap_to_BBD1_bytes"]-4096,
                "factory_drums_absent_from_ELF":True,
            })
            # Include queue consumer disassembly in evidence, not a PASS claim.
            poll=found.get("bb_recovery_usb_poll")
            need(poll is not None,"native queue poll missing")
            # Use raw full disassembly and exact JieLi symbol labels; avoid
            # objdump's noisy range mode. Keep only target function bodies.
            raw=compiler.tc("common/bin/objdump","-d",elf)
            if isinstance(raw,bytes):raw=raw.decode(errors="replace")
            import re
            wanted={"bb_recovery_usb_poll","ota_wire_send","b183_packed_usb_review"}
            active=False;seen=set();lines=[]
            for line in raw.splitlines():
                m=re.fullmatch(r"\s*([A-Za-z_][\w.]*)\s*:",line)
                if m:
                    active=m.group(1) in wanted
                    if active:seen.add(m.group(1))
                if active:lines.append(line)
            need(seen==wanted,"JieLi disassembly labels missing")
            dis=out/"B183_NATIVE_USB_DISASSEMBLY.txt"
            base.safe_write(dis,("\n".join(lines)+"\n").encode())
            parts.extend([binary,elf,dis])
        final=out/"Beta183_ROM_Light_Packed_Review.json"
        base.safe_write(final,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
        parts.append(final)
        archive=out/("Beta183_ROM_Light_Packed_"+("Native_Link" if args.link_review else "Source")+"_REVIEW_ONLY_DO_NOT_FLASH.zip")
        mem=io.BytesIO()
        with zipfile.ZipFile(mem,"w",zipfile.ZIP_DEFLATED) as z:
            for p in parts:
                need(p.is_file() and not p.is_symlink(),"unsafe artifact "+p.name)
                z.writestr(p.name,p.read_bytes())
        base.safe_write(archive,mem.getvalue())
        with zipfile.ZipFile(archive) as z:
            need(z.namelist()==[p.name for p in parts] and
                 all(z.read(p.name)==p.read_bytes() for p in parts),"ZIP readback failed")
        print(report["status"])
        print("UPLOAD:",archive.relative_to(ROOT))
        print("NO FWSC / NO DEVICE / DO NOT FLASH")
        return 0
    except (base.Stop,ValueError,OSError,RuntimeError,KeyError,TypeError,ImportError,zipfile.BadZipFile) as exc:
        print("STOP:",exc,file=sys.stderr)
        print("NO FWSC / NO DEVICE / DO NOT FLASH",file=sys.stderr)
        return 1

if __name__=="__main__":raise SystemExit(main())
