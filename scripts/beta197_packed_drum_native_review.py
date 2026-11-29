#!/usr/bin/env python3
"""Exact B195 lineage packed drum native review; no package, no device."""
from pathlib import Path
import argparse,io,json,sys,zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta195_packed_restore_native_review as parent
b170=parent.b170
base=parent.base
PARENT_SHA="6974307d6530e553ce700e37561f07fc36d2c7484d2aca84b03155b879710c60"
DEST=ROOT/"hardware/ac791n/build/beta197_packed_drum_review"
SOURCE="B197_PACKED_DRUM_REVIEW_ONLY_DO_NOT_FLASH.c"
NATIVE="beta197_packed_drum_native_review.inc"
CORE="beta197_packed_drum_core.h"
EXTRA=parent.EXTRA+'\n#define B197_LINK_REVIEW_ONLY 1\n#include "'+NATIVE+'"\n#undef B197_LINK_REVIEW_ONLY'
NEXT=parent.NEXT.replace("b195_usb_service() ||","b197_usb_service() || b195_usb_service() ||",1)
GUARD=parent.OTA_GUARD.replace("if (b195_live.active)","if (b195_live.active || b197_live.active)",1)
def need(ok,msg):
    if not ok:raise base.Stop("STOP B197: "+msg)
def transform(src):
    need(all(src.count(x)==1 for x in (parent.EXTRA,parent.NEXT,parent.OTA_GUARD)),"B195 anchors changed")
    return src.replace(parent.EXTRA,EXTRA,1).replace(parent.NEXT,NEXT,1).replace(parent.OTA_GUARD,GUARD,1)
def configure():
    parent.configure()
    make0,reverse0,guards0=b170.candidate_source,b170.restore_original,b170.included_core_guards
    state={}
    def reverse(src):
        if src==state.get("candidate"):src=state["parent"]
        return reverse0(src)
    def make(src):
        b170.restore_original=reverse0
        old=make0(src)
        need(base.sha(old.encode())==PARENT_SHA,"exact B195 source missing")
        new=transform(old);state.update(parent=old,candidate=new)
        b170.restore_original=reverse;b170.guards(src,new);return new
    def guards():
        guards0()
        need(state["candidate"]==transform(state["parent"]),"source drift")
        for n in (NATIVE,CORE):
            p=ROOT/"hardware/ac791n/project"/n
            need(p.is_file() and not p.is_symlink(),"missing "+n)
    b170.candidate_source=make;b170.restore_original=reverse;b170.included_core_guards=guards
    b170.DEST=DEST;b170.SOURCE_NAME=SOURCE
def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    g=ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--source-only",action="store_true");g.add_argument("--link-review",action="store_true")
    a=ap.parse_args(argv);linked={}
    try:
        configure()
        import stagebk9_factory_free as linker
        import build_beta01 as compiler
        actual=linker.actual_link
        def link(root,out,src,report):
            base.safe_write(out/parent.parent.MODULE,parent.parent.module().encode())
            actual(root,out,src,report)
            linked.update(out=out,report=dict(report))
        linker.actual_link=link
        error=None
        try:report,receipt=b170.build(link=a.link_review)
        except Exception as e:
            if not linked:raise
            error=str(e);report={}
        finally:linker.actual_link=actual
        out=linked["out"] if linked else receipt.parent
        folder=ROOT/"hardware/ac791n/project"
        files={SOURCE:(out/SOURCE).read_bytes()}
        for name in (NATIVE,CORE,parent.NATIVE,parent.CORE,parent.HOOK):
            files[name]=(folder/name).read_bytes()
        if a.link_review:
            elf=out/"StageBK9_FM808_REVIEW_ONLY.elf";app=out/"StageBK9_FM808_APP_LINK_ONLY.bin"
            files[elf.name]=elf.read_bytes();files[app.name]=app.read_bytes()
            from beta135_fm816_linked_symbols import parse_sections,parse_symbols
            sections=compiler.tc("common/bin/objdump","-h",elf);symbols=compiler.tc("common/bin/objdump","-t",elf)
            files["sections.txt"]=sections.encode();files["symbols.txt"]=symbols.encode()
            files["ram_disassembly.txt"]=compiler.tc("common/bin/objdump","-d","-j",".ram_text",elf).encode()
            sym={x["symbol"]:x for x in parse_symbols(symbols)}
            sec=parse_sections(sections)
            free=linked["report"]["ram_remaining"];gap=0x5a000-0x4120-len(files[app.name])
            report.update({"native_budget":b170.budget_status(free,gap,len(files[app.name])),
                "fast_sram_code_bytes":sec[".ram_text"]["bytes"],"parent_fast_sram_code_bytes":10588,
                "native_app_sha256":base.sha(files[app.name]),"native_elf_sha256":base.sha(files[elf.name])})
            need(all(sym.get(n,{}).get("section")==".text" for n in ("b197_usb_service","b195_usb_service","b126_usb_service","b187_checksum_usb_review","bb72_sync_service")),"linked service missing")
            need(sym.get("sx_frame",{}).get("bytes",0)>=159 and sym.get("sx_out_q",{}).get("bytes")==256 and sym.get("bb71d_mix",{}).get("bytes")==78,"buffer geometry changed")
            need(files[app.name].count(b"B197 PACKED DRUM REVIEW")==1,"B197 marker absent")
        report.update({"format":"B197 PACKED DRUM NATIVE REVIEW","parent_B195_source_sha256":PARENT_SHA,
            "inherited_guard_error":error,"flash_approved":False,"device_access":False,
            "fwsc_generated":False,"status":"REVIEW ONLY — DO NOT FLASH"})
        files["Beta197_Packed_Drum_Review.json"]=(json.dumps(report,indent=2,sort_keys=True)+"\n").encode()
        target=out/"Beta197_Packed_Drum_REVIEW_ONLY_DO_NOT_FLASH.zip"
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
            for n,v in files.items():z.writestr(n,v)
        base.safe_write(target,buf.getvalue())
        with zipfile.ZipFile(target) as z:need(all(z.read(n)==v for n,v in files.items()),"ZIP mismatch")
        print("UPLOAD:",target.relative_to(ROOT))
        if error:print("INHERITED GUARD STOP (diagnostics retained):",error)
        print("NO FWSC / NO DEVICE ACCESS / DO NOT FLASH")
        return 1 if error else 0
    except Exception as e:print("STOP:",e,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
