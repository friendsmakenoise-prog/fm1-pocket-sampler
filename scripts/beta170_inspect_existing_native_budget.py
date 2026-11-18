#!/usr/bin/env python3
"""B170: read-only report of ALREADY LINKED Mac native memory budget.

This tool never compiles, links, packages or sends anything. It inspects
the existing SHA-addressed B170 source/ELF/native build artifacts created
by the previous --link-review STOP and reports independently computed
RAM and app-to-BBD1 gap. A full native safety review is STILL necessary.
NO FWSC, NO USB/MIDI, NO M-UPGRADE, NO DEVICE ACCESS.
"""
from __future__ import annotations
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta170_fm821_restore_lease_native_review as review
import beta126_fm816_drum_writer as origin
import build_beta01 as compiler

def need(ok,reason):
    if not ok:raise ValueError("STOP B170 existing-link inspection: "+reason)

def safe_bytes(path):
    path=Path(path)
    need(path.is_file() and not path.is_symlink(),
         "missing/symlinked genuine previous link: "+str(path))
    return path.read_bytes()

def run():
    source=review.candidate_source(review.parent_source())
    out=review.output_folder(source)
    nativefile=out/origin.LINKED
    sourcefile=out/review.SOURCE_NAME
    elffile=out/"StageBK9_FM808_REVIEW_ONLY.elf"
    need(out.is_dir() and not out.is_symlink(),"no previous SHA-addressed native link")
    need(safe_bytes(sourcefile)==source.encode(),
         "previous generated source C differs from exact B164->B170")
    native=safe_bytes(nativefile)
    elf=safe_bytes(elffile)
    need(native[:4]==bytes.fromhex("04818000") and
         native.count(b"FM-1_994")==2 and
         native.count(review.MARK)==1,
         "linked app identity, boot entry or B170 marker missing")
    syms=compiler.tc("common/bin/objdump","-t",elffile)
    sections=compiler.tc("common/bin/objdump","-h",elffile)
    ram=compiler.symval(syms,"_bss_end")-compiler.RAM_ORIGIN
    free=98304-ram
    gap=origin.BASE-origin.APP-len(native)
    need(ram>=0 and ram<=98304 and len(native)>0 and gap>=0,
         "ELF RAM/APP structure invalid: not the B170 native output")
    summary=review.budget_status(free,gap,len(native))
    need(" .ram_text " in syms and "bb145_timer5_irq" in syms and
         "bb_fm_render" in syms and ".ram_text" in sections and
         "b170_usb_service" in syms,
         "original audio/Timer5/B170 native symbols absent")
    report={
        "format":"B170 LAST NATIVE LINK — READ ONLY / NO FWSC",
        "status":"RESOURCE BUDGET "+("WITHIN LIMITS" if summary["passes_both_hard_gates"]
                                    else "BLOCKED — NEVER FLASH"),
        "source_sha256":hashlib.sha256(source.encode()).hexdigest(),
        "elf_sha256":hashlib.sha256(elf).hexdigest(),
        "linked_native_sha256":hashlib.sha256(native).hexdigest(),
        "limits":summary,
        "actual_jieli_link_reused_without_recompilation":True,
        "full_native_safety_audit_completed":False,
        "flash_approved":False,
        "hardware_access":False,
        "physical_writes":False,
    }
    receipt=out/"Beta170_Existing_Link_Resource_Diagnostic_ONLY.json"
    raw=(json.dumps(report,sort_keys=True,indent=2)+"\n").encode()
    need(not receipt.is_symlink(),"diagnostic receipt symlink")
    if receipt.exists():
        need(receipt.is_file() and receipt.read_bytes()==raw,
             "existing diagnostic report changed; no overwrite")
    else:
        receipt.write_bytes(raw)
    bundle=out/"Beta170_Existing_Link_Resource_Diagnostic_ONLY.zip"
    files=(sourcefile,nativefile,elffile,receipt)
    need(not bundle.is_symlink(),"diagnostic archive symlink")
    zbuf=io.BytesIO()
    with zipfile.ZipFile(zbuf,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for p in files:z.writestr(p.name,safe_bytes(p))
    if bundle.exists():
        need(bundle.is_file(),"diagnostic ZIP path is not a file")
        with zipfile.ZipFile(bundle) as z:
            need(z.namelist()==[p.name for p in files] and
                 all(z.read(p.name)==safe_bytes(p) for p in files),
                 "existing diagnostic ZIP differs; no overwrite")
    else:
        bundle.write_bytes(zbuf.getvalue())
    print(json.dumps(summary,sort_keys=True,indent=2))
    print("UPLOAD READ-ONLY NATIVE DIAGNOSTIC:",bundle.relative_to(ROOT))
    print("NO FWSC / NO USB / NO DEVICE / NO FLASH")
    return report

def main():
    try:
        run()
    except (ValueError,OSError,RuntimeError,ImportError,KeyError,
            TypeError,zipfile.BadZipFile) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
