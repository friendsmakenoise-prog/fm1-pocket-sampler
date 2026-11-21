#!/usr/bin/env python3
"""B176 — FM821 cold project snapshot minsize review; NO FWSC/DEVICE.

Extends the smaller B175 FM821 restore lease native-linked candidate by
selecting a shadow copy of bb71_stage_d.c. Adds only 17 minsize attributes
to cold project pack/restore/validation functions; no behaviour, project
schema, audio, NOR ownership or physical storage-layout changes.
Uses owner-verified B164 SHA ancestry and inherited JieLi Mac native
linker + >=3072 B RAM and >=4096 B BBD1 hard gates.
"""
from __future__ import annotations
import argparse
import io
import json
import sys
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta175_fm821_cold_project_minsize_review as b175
import beta170_fm821_restore_lease_native_review as b170
import beta136_fm816_mpc_review as base

DEST=ROOT/"hardware/ac791n/build/beta176_fm821_snapshot_cold_review"
SOURCE_NAME="B176_FM821_SNAPSHOT_COLD_REVIEW_ONLY_DO_NOT_FLASH.c"
ORIGINAL="bb71_stage_d.c"
SHADOW="beta176_bb71_stage_d.c"
FUNCTIONS=(
    "bb71d_pack_seq","bb71d_unpack_seq",
    "bb71d_pack_bass","bb71d_unpack_bass",
    "bb71d_pack_sample","bb71d_unpack_sample",
    "bb71d_pack_synth","bb71d_unpack_synth",
    "bb71d_pack_mix","bb71d_unpack_mix",
    "bb71d_pack_drum","bb71d_validate_drum",
    "bb71d_unpack_drum","bb71d_validate_sample",
    "bb71d_validate_seq","bb71_take_snapshot",
    "bb71_restore_snapshot",
)

def need(ok,detail):
    if not ok:raise base.Stop("STOP B176 snapshot: "+detail)

def shadow_to_parent(source):
    need(source.count('#include "'+SHADOW+'"')<=1,
         "duplicate shadow snapshot include")
    return source.replace('#include "'+SHADOW+'"',
                          '#include "'+ORIGINAL+'"')

def candidate_source(original):
    parent=BASE_CANDIDATE(original)
    old='#include "'+ORIGINAL+'"'
    need(parent.count(old)==1,"original FM821 snapshot include absent")
    changed=parent.replace(old,'#include "'+SHADOW+'"',1)
    need(shadow_to_parent(changed)==parent,
         "snapshot include cannot be exactly reversed")
    # Existing SHA-pinned B164/170/175 source/Timer5/audio gates.
    b170.guards(original,changed)
    return changed

def restore_original(candidate):
    return BASE_RESTORE(shadow_to_parent(candidate))

def included_core_guards():
    BASE_INCLUDED()
    project=ROOT/"hardware/ac791n/project"
    old=project/ORIGINAL
    new=project/SHADOW
    need(old.is_file() and new.is_file() and not new.is_symlink(),
         "missing or symlinked actual snapshot module")
    before=old.read_text()
    after=new.read_text()
    need(after.count("__attribute__((minsize))")==len(FUNCTIONS),
         "not exactly 17 snapshot function annotations")
    reverted=after.replace("static __attribute__((minsize)) ","static ")
    need(reverted==before,
         "snapshot pack/unpack/validation C logic changed")
    for name in FUNCTIONS:
        import re
        rx=r"(?m)^static __attribute__\(\(minsize\)\) (?:void|int|uint32_t) "+re.escape(name)+r"\s*\("
        need(len(re.findall(rx,after))==1,
             "missing or duplicated specific snapshot function: "+name)
    need((b170.MIN_STATIC_RAM,b170.MIN_BANK_GAP)==(3072,4096),
         "original hard RAM or BBD1 reserve weakened")

def configure():
    global BASE_CANDIDATE,BASE_RESTORE,BASE_INCLUDED
    b175.configure()
    BASE_CANDIDATE=b170.candidate_source
    BASE_RESTORE=b170.restore_original
    BASE_INCLUDED=b170.included_core_guards
    b170.candidate_source=candidate_source
    b170.restore_original=restore_original
    b170.included_core_guards=included_core_guards
    b170.DEST=DEST
    b170.SOURCE_NAME=SOURCE_NAME

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source-only",action="store_true")
    mode.add_argument("--link-review",action="store_true")
    args=parser.parse_args(argv)
    configure()
    try:
        report,receipt=b170.build(link=args.link_review)
        report.update({
            "format":"B176 FM821 SHADOW SNAPSHOT COLD MINSIZE — REVIEW ONLY",
            "B175_actual_app_bytes":348240,
            "B175_actual_gap_before_BBD1_bytes":3728,
            "B175_remaining_shortfall_bytes":368,
            "snapshot_shadow_c_file":SHADOW,
            "new_size_annotations":len(FUNCTIONS),
            "min_static_RAM_free_bytes":b170.MIN_STATIC_RAM,
            "min_protected_BBD1_gap_bytes":b170.MIN_BANK_GAP,
            "flash_approved":False,"hardware_access":False,
            "physical_writes":False,"fwsc_generated":False,
        })
        folder=receipt.parent
        result=folder/("Beta176_Snapshot_"+("Native" if args.link_review else "Source")+"_Review.json")
        base.safe_write(result,(json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
        if args.link_review:
            import beta126_fm816_drum_writer as origin
            files=(folder/SOURCE_NAME,folder/origin.LINKED,
                folder/"StageBK9_FM808_REVIEW_ONLY.elf",result)
        else:files=(folder/SOURCE_NAME,result)
        bundle=folder/("Beta176_FM821_Snapshot_"+
                       ("Native_Link" if args.link_review else "Source")+
                       "_REVIEW_ONLY.zip")
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
            for f in files:
                need(f.is_file() and not f.is_symlink(),
                     "missing or unsafe review artifact "+f.name)
                z.writestr(f.name,f.read_bytes())
        base.safe_write(bundle,buf.getvalue())
        with zipfile.ZipFile(io.BytesIO(bundle.read_bytes())) as z:
            need(z.namelist()==[x.name for x in files] and
                 all(z.read(x.name)==x.read_bytes() for x in files),
                 "review ZIP byte self-audit failed")
        print("PASS B176",report["status"])
        print("UPLOAD REVIEW ONLY:",bundle.relative_to(ROOT))
        print("NO FWSC / NO FLASH / NO DEVICE / NO USB / NO MIDI / NO NOR")
        return 0
    except (base.Stop,OSError,ValueError,TypeError,RuntimeError,
            KeyError,ImportError,zipfile.BadZipFile) as error:
        print("STOP:",error,file=sys.stderr)
        print("NO FWSC / DO NOT FLASH / NO DEVICE")
        return 1

if __name__=="__main__":
    raise SystemExit(main())
