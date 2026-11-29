#!/usr/bin/env python3
"""B195 packed write native review on exact owner-linked B191. NO FWSC."""
from __future__ import annotations
import argparse,io,json,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta191_fm822_project_fx_repair as parent
import beta170_fm821_restore_lease_native_review as b170
import beta136_fm816_mpc_review as base
import beta187_fm821_packed_checksums_native_review as b187
PARENT_SHA="0d23f651c66069f113f4009a332cfb34614c9880a94515ea6e1fecd320448b6c"
DEST=ROOT/"hardware/ac791n/build/beta195_packed_restore_review"
SOURCE="B195_PACKED_RESTORE_REVIEW_ONLY_DO_NOT_FLASH.c"
OLD='#include "beta186_packed_bank_native_review.inc"'
HOOK="beta195_packed_bank_native_review.inc"
NATIVE="beta195_packed_restore_native_review.inc"
CORE="beta195_packed_restore_core.h"
NEW='#include "'+HOOK+'"'
EXTRA=b187.EXTRA+'\n#define B195_LINK_REVIEW_ONLY 1\n#include "'+NATIVE+'"\n#undef B195_LINK_REVIEW_ONLY'
DISPATCH=b187.NEW_DISPATCH
NEXT=DISPATCH.replace("if (!(","if (!(b195_usb_service() || ",1)
OTA_ANCHOR="\n    if (usb.uboot_req) {"
OTA_GUARD="\n    /* B195 owns the shared writer buffers until FINISH or abort. */\n    if (b195_live.active) return;"+OTA_ANCHOR
def need(ok,msg):
    if not ok:raise base.Stop("STOP B195 packed restore: "+msg)
def transform(src):
    need(all(src.count(x)==1 for x in (OLD,b187.EXTRA,DISPATCH,OTA_ANCHOR)) and NEW not in src,"B191 exact anchors missing")
    return src.replace(OLD,NEW,1).replace(b187.EXTRA,EXTRA,1).replace(DISPATCH,NEXT,1).replace(OTA_ANCHOR,OTA_GUARD,1)
def configure():
    parent.configure()
    old_make=b170.candidate_source;old_reverse=b170.restore_original;old_guards=b170.included_core_guards
    state={}
    def restore(candidate):
        if candidate==state.get("combined"):candidate=state["parent"]
        return old_reverse(candidate)
    def make(source):
        b170.restore_original=old_reverse
        original=old_make(source)
        need(base.sha(original.encode())==PARENT_SHA,"not exact linked B191 source")
        changed=transform(original);state.update(parent=original,combined=changed)
        b170.restore_original=restore;b170.guards(source,changed);return changed
    def guards():
        old_guards()
        need(state["combined"]==transform(state["parent"]),"generated source drift")
        folder=ROOT/"hardware/ac791n/project"
        for n in (HOOK,NATIVE,CORE):
            need((folder/n).is_file() and not (folder/n).is_symlink(),"missing "+n)
        need((b170.MIN_BANK_GAP,b170.MIN_STATIC_RAM)==(4096,3072),"memory reserve drift")
    b170.candidate_source=make;b170.restore_original=restore;b170.included_core_guards=guards;b170.DEST=DEST;b170.SOURCE_NAME=SOURCE
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--source-only",action="store_true");g.add_argument("--link-review",action="store_true")
    a=p.parse_args(argv)
    try:
        configure()
        import stagebk9_factory_free as linker
        actual=linker.actual_link
        def link(root,out,src,report):
            base.safe_write(out/parent.MODULE,parent.module().encode())
            actual(root,out,src,report)
        linker.actual_link=link
        try:report,receipt=b170.build(link=a.link_review)
        finally:linker.actual_link=actual
        out=receipt.parent;folder=ROOT/"hardware/ac791n/project"
        parts=[out/SOURCE]
        for n in (parent.MODULE,HOOK,NATIVE,CORE):
            base.safe_write(out/n,(folder/n).read_bytes());parts.append(out/n)
        report.update({"format":"B195 PACKED RESTORE REVIEW ONLY","parent_B191_source_sha256":PARENT_SHA,
            "status":"JIELI LINK REVIEW ONLY — DO NOT FLASH" if a.link_review else "SOURCE ONLY — DO NOT FLASH",
            "packed_write_body_bytes":159,"logical_banks":["A","B","C","DX7+Bass"],
            "legacy_recovery_retained":True,"packed_backup_proof_single_use":True,
            "physical_chord_required":True,"physical_writes":False,"flash_approved":False,"fwsc_generated":False})
        if a.link_review:
            import build_beta01 as compiler
            from beta135_fm816_linked_symbols import parse_symbols
            elf=out/"StageBK9_FM808_REVIEW_ONLY.elf";binary=out/"StageBK9_FM808_APP_LINK_ONLY.bin"
            found={s["symbol"]:s for s in parse_symbols(compiler.tc("common/bin/objdump","-t",elf))}
            for name in ("b195_usb_service","b186_bank_usb_review","b187_checksum_usb_review","stagebi_usb_service","bk11j_usb_service","bb72_sync_service"):
                need(found.get(name,{}).get("section")==".text","missing linked service "+name)
            need(found.get("sx_frame",{}).get("bytes",0)>=159,"actual receive buffer too small")
            need(found.get("sx_out_q",{}).get("bytes")==256,"TX queue changed")
            need(found.get("bb71d_mix",{}).get("bytes")==78,"full FX mixer lost")
            need(binary.read_bytes().count(b"B195 PACKED BANK RESTORE REVIEW")==1,"B195 native marker missing")
            report.update({"native_elf_sha256":base.sha(elf.read_bytes()),"native_rx_bytes":found["sx_frame"]["bytes"],
                "native_app_delta_vs_B191":len(binary.read_bytes())-162496})
            parts.extend([binary,elf])
        final=out/"Beta195_Packed_Restore_Review.json";base.safe_write(final,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode());parts.append(final)
        bundle=out/("Beta195_Packed_Restore_"+("Native_Link" if a.link_review else "Source")+"_REVIEW_ONLY_DO_NOT_FLASH.zip")
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
            for f in parts:z.writestr(f.name,f.read_bytes())
        base.safe_write(bundle,buf.getvalue())
        with zipfile.ZipFile(bundle) as z:need(all(z.read(f.name)==f.read_bytes() for f in parts),"review bundle mismatch")
        print(report["status"]);print("UPLOAD:",bundle.relative_to(ROOT));print("NO FWSC / NO DEVICE / DO NOT FLASH");return 0
    except (base.Stop,ValueError,OSError,RuntimeError,KeyError,TypeError,ImportError) as e:
        print("STOP:",e,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
