#!/usr/bin/env python3
"""Restore exact previously working full-FX BBP1 codec on B187 native lineage.
Native review only: no FWSC or device access.
"""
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
import beta187_fm821_packed_checksums_native_review as parent
import beta170_fm821_restore_lease_native_review as b170
import beta136_fm816_mpc_review as base
import beta89_fx_recall_controls as fx
DEST=ROOT/"hardware/ac791n/build/beta191_fm822_project_fx_repair"
SOURCE="B191_PROJECT_FX_REPAIR_REVIEW_ONLY_DO_NOT_FLASH.c"
PARENT_SHA="2d6b880c87ed56699548ed84c9a18e420f61ac6e4ade6a1383125e1e82f0ff4e"
OLD='#include "beta176_bb71_stage_d.c"'
MODULE="beta191_bb71_stage_d_fx.c"
NEW='#include "'+MODULE+'"'
def need(ok,msg):
    if not ok:raise base.Stop("STOP B191 project FX: "+msg)
def transform(src):
    need(src.count(OLD)==1 and NEW not in src,"missing exact B176 snapshot include")
    return src.replace(OLD,NEW,1)
def reverse(candidate,original):
    need(transform(original)==candidate,"unexpected main source change")
    return original
def module():
    folder=ROOT/"hardware/ac791n/project"
    legacy=(folder/"bb71_stage_d.c").read_text()
    stale=(folder/"beta176_bb71_stage_d.c").read_text()
    fixed=(folder/MODULE).read_text()
    need(stale.replace("static __attribute__((minsize)) ","static ")==legacy,
         "B176 source ancestry changed")
    need(fx.patch(legacy)==fixed and fx.shadow(fixed)==legacy,
         "not exact known full-FX snapshot code")
    need("BB71D_MIX_LEGACY_LEN==36u && BB71D_MIX_LEN==78u" in fixed and
         "bb89d_valid_fx(sections[4].bytes,sections[4].length)" in fixed and
         "bb71d_unpack_mix(sections[4].bytes,sections[4].length)" in fixed,
         "full mixer and FX validation missing")
    return fixed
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
        need(base.sha(result.encode())==PARENT_SHA,"not exact B187 owner-linked source")
        changed=transform(result)
        state.update(parent=result,combined=changed)
        b170.restore_original=restore
        b170.guards(source,changed)
        return changed
    def guards():
        old_guards()
        need(state["combined"]==transform(state["parent"]),"main source drift")
        module()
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
        import stagebk9_factory_free as linker
        actual=linker.actual_link
        def link(root,out,src,report):
            # Quoted include resolves from main source directory first.
            base.safe_write(out/MODULE,module().encode())
            actual(root,out,src,report)
        linker.actual_link=link
        try:report,receipt=b170.build(link=args.link_review)
        finally:linker.actual_link=actual
        out=receipt.parent
        base.safe_write(out/MODULE,module().encode())
        report.update({"format":"B191 FULL FX PROJECT REPAIR REVIEW ONLY",
            "status":"JIELI LINK REVIEW ONLY — DO NOT FLASH" if args.link_review else "SOURCE ONLY — DO NOT FLASH",
            "parent_B187_source_sha256":PARENT_SHA,"snapshot_module_sha256":fx.TARGET_SHA,
            "legacy_mixer_bytes":36,"current_mixer_bytes":78,
            "packed_and_legacy_usb_main_source_unchanged":True,
            "physical_project_restore_proven":False,"flash_approved":False,"fwsc_generated":False})
        parts=[out/SOURCE,out/MODULE]
        if args.link_review:
            import build_beta01 as compiler
            from beta135_fm816_linked_symbols import parse_symbols
            elf=out/"StageBK9_FM808_REVIEW_ONLY.elf"
            binary=out/"StageBK9_FM808_APP_LINK_ONLY.bin"
            image=binary.read_bytes()
            need(image.count(fx.MARKER.encode())==1,"full FX marker missing from LINKED app")
            symbols={s["symbol"]:s for s in parse_symbols(compiler.tc("common/bin/objdump","-t",elf))}
            need(symbols.get("bb71d_mix",{}).get("bytes")==78,"linked mixer buffer is not 78 bytes")
            for name in ("bb72_sync_service","b170_usb_service","b183_packed_usb_review",
                         "b186_bank_usb_review","b187_checksum_usb_review"):
                need(symbols.get(name,{}).get("section")==".text","missing linked service "+name)
            report.update({"linked_FX_marker":fx.MARKER,"linked_mixer_buffer_bytes":78,
                           "native_app_delta_vs_B187":len(image)-161488,
                           "native_elf_sha256":base.sha(elf.read_bytes())})
            parts.extend([binary,elf])
        final=out/"Beta191_Project_FX_Repair_Review.json"
        base.safe_write(final,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
        parts.append(final)
        target=out/("Beta191_Project_FX_Repair_"+("Native_Link" if args.link_review else "Source")+"_REVIEW_ONLY_DO_NOT_FLASH.zip")
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
            for path in parts:z.writestr(path.name,path.read_bytes())
        base.safe_write(target,buf.getvalue())
        with zipfile.ZipFile(target) as z:
            need(z.namelist()==[p.name for p in parts] and
                 all(z.read(p.name)==p.read_bytes() for p in parts),"ZIP readback mismatch")
        print(report["status"]);print("UPLOAD:",target.relative_to(ROOT))
        print("NO FWSC / NO DEVICE / DO NOT FLASH");return 0
    except (base.Stop,ValueError,OSError,RuntimeError,KeyError,TypeError,ImportError) as exc:
        print("STOP:",exc,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
