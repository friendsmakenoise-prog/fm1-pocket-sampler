#!/usr/bin/env python3
"""B175 isolated cold project codec minsize review — NO FWSC/DEVICE.

Uses B174's verified smaller USB/BANK restore shadow modules and B164/FM821
pinned source and native PI32V2 linker. Additional change: only Clang minsize
annotations in external BBP1/BBP2 save/load/codec helpers. No source logic,
protocol, project format, flash layout or storage addresses change.
Preserves all existing hard reserves, six-voice audio, Timer5/LED scheduling,
protected LCD, physical NOR ownership and approval gates.
"""
from __future__ import annotations
import argparse
import io
import json
import sys
from pathlib import Path
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta174_fm821_control_minsize_review as b174
import beta171_fm821_restore_lease_size_review as b171
import beta170_fm821_restore_lease_native_review as b170
import beta136_fm816_mpc_review as base

DEST=ROOT/"hardware/ac791n/build/beta175_fm821_project_cold_minsize_review"
SOURCE_NAME="B175_FM821_PROJECT_COLD_MINSIZE_NATIVE_REVIEW_ONLY_DO_NOT_FLASH.c"
INCLUDES=(
 ("bbp2_compact.c","beta175_bbp2_compact.c",(
  "bbp2_overlap","bbp2_crc_bb1","bbp2_verify_bbp1",
  "bbp2_count_nonzero","bbp2_run","bbp2_rle","bbp2_bitmap",
  "bbp2_inflate","bbp2_crc_stream","bbp2_choice",
  "bbp2_encode_sections","bbp2_encode","bbp2_decode",
  "bbp2_best","bbp2_restore","bbp2_decode_to_sections",
  "bbp2_rehydrate_inplace"
 )),
 ("bb71_project_format.c","beta175_bb71_project_format.c",(
  "bb71_crc","bb71_encode","bb71_decode","bb71_choose_latest"
 )),
)

def need(ok,why):
    if not ok:raise base.Stop("STOP B175 cold-code: "+why)

def annotate_back(source):
    for parent,shadow,_ in INCLUDES:
        anchor='#include "'+shadow+'"'
        need(source.count(anchor)<=1,
             "duplicate cold-project shadow include: "+shadow)
        source=source.replace(anchor,'#include "'+parent+'"')
    return source

def candidate_source(source):
    # Delegate FIRST to the unchanged B174/B172/170 exact-lineage 0x03/04/05/06
    # builder and its protected original audio/LCD/Timer5 and HAL guards.
    candidate=BASE_CANDIDATE(source)
    for parent,shadow,_ in INCLUDES:
        anchor='#include "'+parent+'"'
        need(candidate.count(anchor)==1,
             "original project-format include missing: "+parent)
        candidate=candidate.replace(anchor,'#include "'+shadow+'"')
    need(annotate_back(candidate)==BASE_CANDIDATE(source),
         "cannot perfectly reverse cold-path include modifications")
    # Run original FM821 application and four-service guards again.
    b170.guards(source,candidate)
    return candidate

def restore_original(source):
    return BASE_RESTORE(annotate_back(source))

def included_core_guards():
    BASE_INCLUDED()
    project=ROOT/"hardware/ac791n/project"
    for parent,shadow,names in INCLUDES:
        oldpath=project/parent
        newpath=project/shadow
        need(newpath.is_file() and not newpath.is_symlink(),
             "unsafe/missing cold-path file: "+shadow)
        old=oldpath.read_text()
        new=newpath.read_text()
        need(new.count("__attribute__((minsize))")==len(names),
             shadow+": unexpected number of function annotations")
        for name in names:
            need(new.count(name+"(")>=1,
                 shadow+": missing original function: "+name)
        undone=new.replace("static __attribute__((minsize)) ","static ").replace(
            "__attribute__((minsize)) int ","int ")
        need(undone==old,
             shadow+": BBP1/BBP2 project functionality or codec drifted")
    need(b170.MIN_BANK_GAP==4096 and b170.MIN_STATIC_RAM==3072,
         "protected resource reserve thresholds changed")

def configure():
    global BASE_CANDIDATE,BASE_RESTORE,BASE_INCLUDED
    b174.configure()
    BASE_CANDIDATE=b170.candidate_source
    BASE_RESTORE=b170.restore_original
    BASE_INCLUDED=b170.included_core_guards
    b170.candidate_source=candidate_source
    b170.restore_original=restore_original
    b170.included_core_guards=included_core_guards
    b170.DEST=DEST
    b170.SOURCE_NAME=SOURCE_NAME

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    m=p.add_mutually_exclusive_group(required=True)
    m.add_argument("--source-only",action="store_true")
    m.add_argument("--link-review",action="store_true")
    args=p.parse_args(argv)
    configure()
    try:
        report,receipt=b170.build(link=args.link_review)
        report.update({
            "format":"B175 BBP1/BBP2 COLD-CODE SIZE REVIEW ONLY",
            "source_change":"exactly 21 function minsize annotations; no project format or audio changes",
            "B174_native_app_baseline_bytes":348720,
            "B174_gap_baseline_bytes":3248,
            "min_protected_BBD1_gap_bytes":4096,
            "min_free_static_RAM_bytes":3072,
            "shadow_cold_path_files":[pair[1] for pair in INCLUDES],
            "flash_approved":False,
            "physical_writes":False,
            "no_device_access":True,
            "fwsc_generated":False,
        })
        out=receipt.parent
        newreceipt=out/("Beta175_Cold_Project_"+
                        ("Native" if args.link_review else "Source")+
                        "_Review.json")
        base.safe_write(newreceipt,
            (json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
        if args.link_review:
            import beta126_fm816_drum_writer as origin
            artifacts=(out/SOURCE_NAME,out/origin.LINKED,
                       out/"StageBK9_FM808_REVIEW_ONLY.elf",newreceipt)
        else:
            artifacts=(out/SOURCE_NAME,newreceipt)
        bundle=out/("Beta175_FM821_Cold_Project_"+
                    ("Native_Link" if args.link_review else "Source")+
                    "_REVIEW_ONLY.zip")
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
            for f in artifacts:
                need(f.is_file() and not f.is_symlink(),
                     "missing or symlinked artifact: "+f.name)
                z.writestr(f.name,f.read_bytes())
        base.safe_write(bundle,buf.getvalue())
        with zipfile.ZipFile(io.BytesIO(bundle.getvalue())) as z:
            need(z.namelist()==[f.name for f in artifacts] and
                 all(z.read(f.name)==f.read_bytes() for f in artifacts),
                 "read-only artifact bundle byte mismatch")
        print("PASS B175",report["status"])
        print("UPLOAD READ-ONLY REVIEW:",bundle.relative_to(ROOT))
        print("NO FWSC / NO FLASH / NO DEVICE / NO USB / NO MIDI / NO NOR")
        return 0
    except (base.Stop,ValueError,TypeError,OSError,RuntimeError,KeyError,
            ImportError,zipfile.BadZipFile) as e:
        print("STOP:",e,file=sys.stderr)
        print("NO FWSC / DO NOT FLASH / NO DEVICE")
        return 1

if __name__=="__main__":
    raise SystemExit(main())
