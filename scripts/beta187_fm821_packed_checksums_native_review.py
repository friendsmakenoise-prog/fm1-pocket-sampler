#!/usr/bin/env python3
"""B187 shared packed idle gate and checksums on exact B186 source ancestry. No FWSC."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta186_fm821_packed_all_banks_native_review as parent
import beta183_fm821_rom_light_packed_link_review as drums
import beta170_fm821_restore_lease_native_review as b170
import beta136_fm816_mpc_review as base
DEST=ROOT/"hardware/ac791n/build/beta187_fm821_packed_checksums_review"
SOURCE="B187_PACKED_CHECKSUMS_REVIEW_ONLY_DO_NOT_FLASH.c"
PARENT_SHA="fc68ab0c8bff0e4509dfdbf441ca2d8221a255b86d0b43ac24ccd40a14e7edef"
DRUM=drums.INCLUDE+drums.EXTRA
DRUM_GUARDED=DRUM.replace('#define B183_PACKED_LINK_REVIEW_ONLY 1',
    'static uint8_t b187_idle(void);\n#define b170_idle b187_idle\n#define B183_PACKED_LINK_REVIEW_ONLY 1')+'\n#undef b170_idle'
BANK=parent.EXTRA
EXTRA='\n#define B187_LINK_REVIEW_ONLY 1\n#include "beta187_checksum_native_review.inc"\n#undef B187_LINK_REVIEW_ONLY'
DISPATCH=parent.NEW_DISPATCH
NEW_DISPATCH=DISPATCH.replace("b186_bank_usb_review() || ","b186_bank_usb_review() || b187_checksum_usb_review() || ",1)
def need(ok,msg):
    if not ok:raise base.Stop("STOP B187 packed native review: "+msg)
def transform(source):
    need(all(source.count(a)==1 for a in (DRUM,BANK,DISPATCH)),
         "original B186 anchors missing or repeated")
    need("b187_idle" not in source and EXTRA not in source,"B187 already present")
    return source.replace(DRUM,DRUM_GUARDED,1).replace(BANK,BANK+EXTRA,1).replace(DISPATCH,NEW_DISPATCH,1)
def reverse(candidate,source):
    need(transform(source)==candidate,"unexpected B187 source delta")
    return source
def configure():
    parent.configure()
    old_make=b170.candidate_source
    old_reverse=b170.restore_original
    old_guards=b170.included_core_guards
    state={}
    def restore(candidate):
        if candidate==state.get("combined"):candidate=reverse(candidate,state["parent"])
        return old_reverse(candidate)
    def make(source):
        b170.restore_original=old_reverse
        result=old_make(source)
        need(hashlib.sha256(result.encode()).hexdigest()==PARENT_SHA,
             "not exact owner-linked B186 source")
        changed=transform(result)
        state.update(parent=result,combined=changed)
        b170.restore_original=restore
        b170.guards(source,changed)
        return changed
    def guards():
        old_guards()
        need(state.get("combined")==transform(state["parent"]),
             "B187 generated source drift")
        p=ROOT/"hardware/ac791n/project"
        core=(p/"beta187_checksum_core.h").read_text()
        hook=(p/"beta187_checksum_native_review.inc").read_text()
        need("#ifndef B187_LINK_REVIEW_ONLY" in hook and
             "return b186_idle();" in hook and
             "b186_validate(" in hook and "b126_flash_read(" in hook and
             "b183_review_tx_failed=1u" in hook,"checksum idle/region/failed TX gate drift")
        need(all(word not in core+hook for word in
            ("stagebi_hal_erase(","stagebi_hal_prog(","bk11k_erase(","bk11k_program(",
             "b126_flash_erase(","b126_flash_program(","backup_proven=",
             "beta100_backed_up_on_wire[","b170_accepted(","bg_receive(","bk11j_receive(")),
             "checksum receiver must never invoke or authorise a legacy writer")
        need((b170.MIN_BANK_GAP,b170.MIN_STATIC_RAM)==(4096,3072),"hard reserve changed")
    b170.candidate_source=make;b170.restore_original=restore
    b170.included_core_guards=guards;b170.DEST=DEST;b170.SOURCE_NAME=SOURCE
def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    g=ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--source-only",action="store_true")
    g.add_argument("--link-review",action="store_true")
    args=ap.parse_args(argv)
    try:
        configure()
        report,receipt=b170.build(link=args.link_review)
        out=receipt.parent
        report.update({"format":"B187 PACKED CHECKSUMS NATIVE REVIEW ONLY",
            "status":"JIELI LINK REVIEW ONLY — DO NOT FLASH" if args.link_review else "SOURCE ONLY — DO NOT FLASH",
            "parent_B186_source_sha256":PARENT_SHA,"parent_B186_app_bytes":160928,
            "shared_idle_gate":True,"checksum_ops":[46,47],"checksum_only_skip_authorized":False,
            "checksum_advisory_only":True,
            "legacy_data_replies":29248,"packed_data_replies":7312,
            "framed_data_reply_bytes":162,"packed_control_frames":18,
            "all_banks_double_read_required":True,
            "legacy_write_authority_unchanged":True,
            "physical_speedup_measured":False,"native_delivery_proven":False,
            "independent_boot_recovery_proven":False,"flash_approved":False,
            "fwsc_generated":False,"hardware_access":False,"physical_writes":False})
        parts=[out/SOURCE]
        if args.link_review:
            import build_beta01 as compiler
            from beta135_fm816_linked_symbols import parse_symbols
            from beta177_fm821_rom_light_core import SYMBOLS
            elf=out/"StageBK9_FM808_REVIEW_ONLY.elf"
            binary=out/"StageBK9_FM808_APP_LINK_ONLY.bin"
            syms=parse_symbols(compiler.tc("common/bin/objdump","-t",elf))
            found={s["symbol"]:s for s in syms}
            wanted={"b187_checksum_usb_review","b186_bank_usb_review","b183_packed_usb_review","ota_wire_send",
                    "bb_recovery_usb_poll"}
            for name in wanted|{"b170_usb_service","b126_usb_service",
                                  "stagebi_usb_service","bk11j_usb_service","b124_drum_boot_mount"}:
                need(name in found and found[name]["section"]==".text","missing native symbol "+name)
            need(not any(name in found for name in SYMBOLS),"ROM arrays reintroduced")
            need(found.get("sx_out_q",{}).get("bytes")==256,"USB queue changed")
            report.update({"native_app_delta_vs_B186":report["native_app_bytes"]-160928,
                "remaining_growth_above_reserve":report["gap_to_BBD1_bytes"]-4096,
                "native_elf_sha256":hashlib.sha256(elf.read_bytes()).hexdigest(),
                "native_bank_handler_bytes":found["b186_bank_usb_review"]["bytes"],
                "native_tx_queue_bytes":256})
            raw=compiler.tc("common/bin/objdump","-d",elf)
            if isinstance(raw,bytes):raw=raw.decode(errors="replace")
            active=False;seen=set();lines=[]
            for line in raw.splitlines():
                m=re.fullmatch(r"\s*([A-Za-z_][\w.]*)\s*:",line)
                if m:
                    active=m.group(1) in wanted
                    if active:seen.add(m.group(1))
                if active:lines.append(line)
            need(seen==wanted,"native disassembly labels missing")
            dis=out/"B187_NATIVE_USB_DISASSEMBLY.txt"
            base.safe_write(dis,("\n".join(lines)+"\n").encode())
            parts.extend([binary,elf,dis])
        final=out/"Beta187_Packed_Checksums_Review.json"
        base.safe_write(final,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
        parts.append(final)
        bundle=out/("Beta187_Packed_Checksums_"+("Native_Link" if args.link_review else "Source")+"_REVIEW_ONLY_DO_NOT_FLASH.zip")
        mem=io.BytesIO()
        with zipfile.ZipFile(mem,"w",zipfile.ZIP_DEFLATED) as z:
            for p in parts:
                need(p.is_file() and not p.is_symlink(),"unsafe artifact "+p.name)
                z.writestr(p.name,p.read_bytes())
        base.safe_write(bundle,mem.getvalue())
        with zipfile.ZipFile(bundle) as z:
            need(z.namelist()==[p.name for p in parts] and all(z.read(p.name)==p.read_bytes() for p in parts),
                 "review ZIP readback failed")
        print(report["status"]);print("UPLOAD:",bundle.relative_to(ROOT))
        print("NO FWSC / NO DEVICE / DO NOT FLASH");return 0
    except (base.Stop,ValueError,OSError,RuntimeError,KeyError,TypeError,ImportError,zipfile.BadZipFile) as exc:
        print("STOP:",exc,file=sys.stderr);print("NO FWSC / NO DEVICE / DO NOT FLASH",file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
