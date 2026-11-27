#!/usr/bin/env python3
"""B188: assemble owner-reviewed B187 native into FM822 review candidate.
No device, updater or flash mode. Exact verified complete project required.
Retain a matching custom-kit FM821 rollback package; NOT independent recovery.
"""
from __future__ import annotations
import argparse
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta183_fm821_provisioning_rehearsal as p
import bboy_beta183_complete_project as full
NEW="FM-1_822"
ZIPNAME="Beta187_Packed_Checksums_Native_Link_REVIEW_ONLY_DO_NOT_FLASH.zip"
ZIP_SHA="bf5ab03ccf51386bcd175cb77987c079224e3287425d70f5b1906decefe53fc1"
PIN={
"B187_PACKED_CHECKSUMS_REVIEW_ONLY_DO_NOT_FLASH.c":"2d6b880c87ed56699548ed84c9a18e420f61ac6e4ade6a1383125e1e82f0ff4e",
"StageBK9_FM808_APP_LINK_ONLY.bin":"019c1bed2d39ab50e23f68a02c94bd4279f7c4c5d4f17d62c34da9720712d5f3",
"StageBK9_FM808_REVIEW_ONLY.elf":"7a90834f9127e37b0c9b3cc11e2f2ff6d9b0d62998d54b96411eb20b87f7640c",
"B187_NATIVE_USB_DISASSEMBLY.txt":"554605b3a28223ca3db7c6b28fc4765471938ef97ae9b6f4a3602e3c5cc11e01",
"Beta187_Packed_Checksums_Review.json":"3e577a032cb0448c08a6c1b7474888b66da347970395f8f609d0fcf79a5e07f1"}
DEST=ROOT/"hardware/ac791n/build/beta188_fm822_package_review"
CANDIDATE="FM822_Beta188_Packed_Checksums_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
ROLLBACK="FM821_Beta188_Custom_Kit_Rollback_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
REPORT="Beta188_FM822_Package_Review.json"
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B188 package: "+msg)
def native(path):
    raw=p.read(path,4_000_000)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        need(len(names)==len(PIN) and set(names)==set(PIN),"wrong B187 native bundle")
        for name,digest in PIN.items():
            need(z.getinfo(name).file_size<=2_000_000 and p.sha(z.read(name))==digest,
                 "owner-reviewed B187 member changed: "+name)
        linked=z.read("StageBK9_FM808_APP_LINK_ONLY.bin")
        meta=json.loads(z.read("Beta187_Packed_Checksums_Review.json"))
    # ZIP container metadata may differ on deterministic rebuild; every
    # member must be exactly identical to the independently audited upload.
    need(len(linked)==161488 and meta["native_budget"]["passes_both_hard_gates"] is True
         and meta["free_static_ram_bytes"]==10544 and meta["fast_sram_code_bytes"]==10572
         and meta["gap_to_BBD1_bytes"]==190480 and meta["flash_approved"] is False,
         "native limits/review status changed")
    return linked
def find_native():
    paths=sorted((ROOT/"hardware/ac791n/build/beta187_fm821_packed_checksums_review").glob("source-*/"+ZIPNAME))
    paths.append(Path.home()/"Downloads"/ZIPNAME)
    for path in paths:
        if path.is_file() and not path.is_symlink():
            native(path);return path
    raise RuntimeError("exact B187 native review absent; use --native")
def project_data(path):
    # Validate the same immutable copy we extract, avoiding changes between reads.
    raw=full._read(Path(path).expanduser(),full.MAX_ARCHIVE)
    with tempfile.TemporaryDirectory(prefix="bboy-b188-project-") as td:
        clone=Path(td)/"project.bboyproj";clone.write_bytes(raw)
        doc=full.verify(clone)
        need(doc["pairing_provenance"]==full.CAPTURE_PROVENANCE and
             doc["sound_source_identity"]==p.IDENTITY and doc["fx_included"] is True,
             "choose a recent complete FM821 same-session capture with FX")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            bank=z.read("sounds/drums.bbd1")
            encrypted=z.read("sounds/drums_raw_encrypted.bin")
    return raw,doc,bank,encrypted
def splice_candidate(old,linked,bank):
    # Reuse the already tested exact layout and custom-kit transformation,
    # then deliberately retag the two known candidate identity sites only.
    plain=p.splice(old,linked,bank)
    before=plain[p.APP:p.APP+len(linked)]
    need(before.count(p.IDENTITY.encode())==2 and NEW.encode() not in before,
         "unexpected identity sites")
    out=bytearray(plain)
    out[p.APP:p.APP+len(linked)]=before.replace(p.IDENTITY.encode(),NEW.encode())
    p.fw.set_jlfs_crc(out,0x4020,out[p.APP:p.CFG])
    p.fw.set_jlfs_crc(out,0x4000,out[0x4020:p.CFG+p.CFG_LEN])
    p.layout(out)
    need(out[p.BANK:]==plain[p.BANK:] and out[:0x4000]==plain[:0x4000] and
         out[p.APP:p.APP+len(linked)].replace(NEW.encode(),p.PLACE)==linked,
         "candidate identity change affected protected bytes")
    return bytes(out)
def wrap(parent,logical,parts,plain,raw_bank,identity):
    encoded=p.fw.encrypt_flash(plain)
    need(encoded[p.BANK:p.END]==raw_bank,"encrypted bank does not match captured physical bytes")
    fwsc=p.fw.rewrap(parent,logical,encoded,identity)
    _,items=p.fw.parse(fwsc,identity)
    need(len(fwsc)==len(parent) and len(items)==8 and
         p.fw.decrypt_flash(items[0]["raw"])==plain and
         [x["raw"] for x in items[1:]]==[x["raw"] for x in parts[1:]],
         "package roundtrip/protected members differ")
    return fwsc
def build(parent_path,native_path,project_path):
    parent=p.read(parent_path,4_000_000)
    need(len(parent)==699956 and p.sha(parent)==p.PARENT_SHA,"wrong FM821 parent")
    logical,parts=p.fw.parse(parent,p.IDENTITY)
    old=p.fw.decrypt_flash(parts[0]["raw"]);p.layout(old)
    old_code=old[p.APP:p.APP+p.PARENT_LEN].replace(p.IDENTITY.encode(),p.PLACE)
    need(p.sha(old_code)==p.PARENT_NATIVE_SHA and
         old[p.APP+p.PARENT_LEN:p.BANK]==b"\xff"*(p.BANK-p.APP-p.PARENT_LEN) and
         p.sha(old[p.BANK:p.END])==p.PARENT_BANK_SHA,"FM821 parent code/bank changed")
    linked=native(native_path)
    raw_project,doc,bank,encrypted=project_data(project_path)
    candidate_plain=splice_candidate(old,linked,bank)
    rollback_plain=p.splice(old,old_code,bank)
    candidate=wrap(parent,logical,parts,candidate_plain,encrypted,NEW)
    rollback=wrap(parent,logical,parts,rollback_plain,encrypted,p.IDENTITY)
    report={"status":"PACKAGED REVIEW ONLY — NOT APPROVED TO FLASH",
        "identity":NEW,"rollback_identity":p.IDENTITY,
        "parent_sha256":p.sha(parent),"native_sha256":p.sha(linked),
        "candidate_sha256":p.sha(candidate),"rollback_sha256":p.sha(rollback),
        "complete_project_sha256":p.sha(raw_project),"song_sha256":doc["record_sha256"],
        "sound_snapshot_manifest_sha256":doc["sound_snapshot_manifest_sha256"],
        "custom_BBD1_sha256":p.sha(bank),"custom_encrypted_BBD1_sha256":p.sha(encrypted),
        "same_custom_drum_bank_in_both":True,
        "both_JLFS_CRCs_valid":True,"protected_boot_cfg_tail_and_seven_UFW_members_unchanged":True,
        "ABC_DX7_Bass_and_song_archived_not_embedded":True,
        "snapshot_current_device_match_proven":False,"updater_VM_preservation_proven":False,
        "independent_boot_recovery_proven":False,"physical_USB_delivery_proven":False,
        "worst_case_stack_proven":False,"physical_speedup_measured":False,
        "flash_approved":False,"device_access":False,"physical_writes":False}
    return candidate,rollback,report
def publish(candidate,rollback,report):
    DEST.mkdir(parents=True,exist_ok=True)
    need(not DEST.is_symlink() and not DEST.parent.is_symlink(),"unsafe output folder")
    output=DEST/("fwsc-"+report["candidate_sha256"]+".zip")
    payload={CANDIDATE:candidate,ROLLBACK:rollback,REPORT:(json.dumps(report,indent=2,sort_keys=True)+"\n").encode()}
    with tempfile.TemporaryDirectory(prefix=".b188-",dir=DEST) as folder:
        stage=Path(folder)/"review.zip"
        with zipfile.ZipFile(stage,"x",zipfile.ZIP_DEFLATED) as z:
            for name,raw in payload.items():z.writestr(name,raw)
        with zipfile.ZipFile(stage) as z:
            need(z.namelist()==list(payload) and all(z.read(n)==v for n,v in payload.items()),
                 "ZIP verification failed")
        if output.exists():
            need(not output.is_symlink(),"unsafe existing bundle")
            with zipfile.ZipFile(output) as z:
                need(z.namelist()==list(payload) and all(z.read(n)==v for n,v in payload.items()),
                     "existing bundle differs")
        else:os.link(stage,output)
    return output
def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--package-review-only",action="store_true",required=True)
    ap.add_argument("--parent-fwsc",type=Path)
    ap.add_argument("--native",type=Path)
    ap.add_argument("--project",type=Path,required=True)
    args=ap.parse_args(argv)
    try:
        candidate,rollback,report=build(args.parent_fwsc or p.find_parent(),
                                       args.native or find_native(),args.project)
        output=publish(candidate,rollback,report)
        print(report["status"]);print("UPLOAD:",output)
        print("No device access, updater, erase or flash")
        return 0
    except (ValueError,OSError,RuntimeError,KeyError,TypeError,zipfile.BadZipFile) as exc:
        print("STOP:",exc,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
