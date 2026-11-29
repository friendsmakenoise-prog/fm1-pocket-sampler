#!/usr/bin/env python3
"""Package the exact owner-linked B191 project repair. No device access."""
from pathlib import Path
import argparse
import io
import json
import os
import sys
import tempfile
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta188_fm822_packed_review_package as old
p=old.p
IDENTITY="FM-1_823"
PARENT_ID=old.NEW
PARENT_SHA="a0140dbe282af57af341e6bd0edced116a51172554b12e1328f77967ee575541"
ROLLBACK_SHA="24c5667fbfb3f5a77e2315ba57b7e9ef9863aa55cce4f8af2b6559b3bcd65799"
BANK_SHA="64858b732e41c8f587c6b20a53a40fa961f356c4ab727ee6e3be29f98e1fd8ce"
RAW_SHA="4172fa5862c46bf9491086aaa31f11e2acd46beb09116e83d39290c62ee4b9fc"
ZIPNAME="Beta191_Project_FX_Repair_Native_Link_REVIEW_ONLY_DO_NOT_FLASH.zip"
PIN={
"B191_PROJECT_FX_REPAIR_REVIEW_ONLY_DO_NOT_FLASH.c":"0d23f651c66069f113f4009a332cfb34614c9880a94515ea6e1fecd320448b6c",
"beta191_bb71_stage_d_fx.c":"cbbe59c1deed6577f6702023cb57b09eb8a06c75d35f54978f78d06cbf028d95",
"StageBK9_FM808_APP_LINK_ONLY.bin":"968ac3e46e96402aaea64693b00e4a6ef1145a770a1fa2636aec62732797eb3a",
"StageBK9_FM808_REVIEW_ONLY.elf":"15ee16f43b57f4432e2931fd0cc94efa7d68c7a3b66245e2830c1c0c6eb9c0b8",
"Beta191_Project_FX_Repair_Review.json":"bb278457f53c1f98a1b2f69bcbc6707ecb92f2c87390d000c29c5d5a89c9928e"}
DEST=ROOT/"hardware/ac791n/build/beta192_fm823_project_repair_review"
CANDIDATE="FM823_Beta192_Full_FX_Project_Repair_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
ROLLBACK=old.ROLLBACK
REPORT="Beta192_FM823_Project_Repair_Review.json"
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B192: "+msg)
def native(path):
    with zipfile.ZipFile(io.BytesIO(p.read(path,4_000_000))) as z:
        need(len(z.namelist())==len(PIN) and set(z.namelist())==set(PIN),"wrong B191 ZIP members")
        for name,digest in PIN.items():
            need(z.getinfo(name).file_size<=2_000_000 and p.sha(z.read(name))==digest,"B191 member changed: "+name)
        code=z.read("StageBK9_FM808_APP_LINK_ONLY.bin")
        meta=json.loads(z.read("Beta191_Project_FX_Repair_Review.json"))
    need(len(code)==162496 and code.count(b"BB89 FULL FX PROJECT RECALL 782")==1 and
         meta["linked_mixer_buffer_bytes"]==78 and meta["free_static_ram_bytes"]==10496 and
         meta["gap_to_BBD1_bytes"]==189472 and meta["native_budget"]["passes_both_hard_gates"] is True and
         meta["flash_approved"] is False,"native FX/memory gates")
    return code
def find_native():
    paths=sorted((ROOT/"hardware/ac791n/build/beta191_fm822_project_fx_repair").glob("source-*/"+ZIPNAME))
    paths.append(Path.home()/"Downloads"/ZIPNAME)
    for path in paths:
        if path.is_file() and not path.is_symlink():
            native(path);return path
    raise RuntimeError("B191 native ZIP missing; use --native")
def read_parent(path):
    with zipfile.ZipFile(io.BytesIO(p.read(path,4_000_000))) as z:
        need(len(z.namelist())==3 and set(z.namelist())=={old.CANDIDATE,old.ROLLBACK,old.REPORT},
             "not B188 review package")
        for name,digest in ((old.CANDIDATE,PARENT_SHA),(old.ROLLBACK,ROLLBACK_SHA)):
            need(z.getinfo(name).file_size==699956 and p.sha(z.read(name))==digest,"B188 member changed: "+name)
        return z.read(old.CANDIDATE),z.read(old.ROLLBACK)
def splice(plain,linked):
    bank=plain[p.BANK:p.END]
    out=bytearray(p.splice(plain,linked,bank))
    code=out[p.APP:p.APP+len(linked)]
    need(code.count(p.IDENTITY.encode())==2 and IDENTITY.encode() not in code,"identity sites")
    out[p.APP:p.APP+len(linked)]=code.replace(p.IDENTITY.encode(),IDENTITY.encode())
    p.fw.set_jlfs_crc(out,0x4020,out[p.APP:p.CFG])
    p.fw.set_jlfs_crc(out,0x4000,out[0x4020:p.CFG+p.CFG_LEN])
    p.layout(out)
    need(out[p.BANK:]==plain[p.BANK:] and out[:0x4000]==plain[:0x4000] and
         out[p.APP:p.APP+len(linked)].replace(IDENTITY.encode(),p.PLACE)==linked,
         "protected bytes or linked app differ")
    return bytes(out)
def build(parent_path,native_path):
    parent,rollback=read_parent(parent_path)
    logical,parts=p.fw.parse(parent,PARENT_ID)
    oldplain=p.fw.decrypt_flash(parts[0]["raw"]);p.layout(oldplain)
    oldcode=oldplain[p.APP:p.APP+161488]
    need(oldcode.count(PARENT_ID.encode())==2 and
         p.sha(oldcode.replace(PARENT_ID.encode(),p.PLACE))==old.PIN["StageBK9_FM808_APP_LINK_ONLY.bin"] and
         oldplain[p.APP+161488:p.BANK]==b"\xff"*190480 and
         p.sha(oldplain[p.BANK:p.END])==BANK_SHA and p.sha(parts[0]["raw"][p.BANK:p.END])==RAW_SHA,
         "parent application or custom kit differs")
    linked=native(native_path)
    plain=splice(oldplain,linked)
    candidate=old.wrap(parent,logical,parts,plain,parts[0]["raw"][p.BANK:p.END],IDENTITY)
    report={"status":"PACKAGED REVIEW ONLY — DO NOT FLASH",
        "identity":IDENTITY,"parent_sha256":PARENT_SHA,"rollback_sha256":ROLLBACK_SHA,
        "candidate_sha256":p.sha(candidate),"native_sha256":p.sha(linked),
        "native_app_bytes":len(linked),"custom_BBD1_sha256":BANK_SHA,
        "custom_encrypted_BBD1_sha256":RAW_SHA,"both_JLFS_CRCs_valid":True,
        "protected_boot_cfg_tail_and_seven_UFW_members_unchanged":True,
        "rollback_exact_original_FM821":True,"song_and_ABC_DX7_not_embedded":True,
        "physical_project_restore_proven":False,"updater_VM_preservation_proven":False,
        "independent_boot_recovery_proven":False,"flash_approved":False,"device_access":False}
    return candidate,rollback,report
def publish(candidate,rollback,report):
    DEST.mkdir(parents=True,exist_ok=True)
    need(not DEST.is_symlink() and not DEST.parent.is_symlink(),"unsafe output folder")
    path=DEST/("fwsc-"+report["candidate_sha256"]+".zip")
    payload={CANDIDATE:candidate,ROLLBACK:rollback,REPORT:(json.dumps(report,indent=2,sort_keys=True)+"\n").encode()}
    with tempfile.TemporaryDirectory(prefix=".b192-",dir=DEST) as td:
        stage=Path(td)/"review.zip"
        with zipfile.ZipFile(stage,"x",zipfile.ZIP_DEFLATED) as z:
            for name,raw in payload.items():z.writestr(name,raw)
        if not path.exists():os.link(stage,path)
        need(not path.is_symlink(),"unsafe published bundle")
        with zipfile.ZipFile(path) as z:
            need(z.namelist()==list(payload) and all(z.read(n)==v for n,v in payload.items()),"published ZIP differs")
    return path
def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--package-review-only",action="store_true",required=True)
    ap.add_argument("--native",type=Path)
    ap.add_argument("--parent",type=Path,default=old.DEST/("fwsc-"+PARENT_SHA+".zip"))
    a=ap.parse_args(argv)
    try:
        result=build(a.parent,a.native or find_native())
        print("UPLOAD:",publish(*result))
        print("NO DEVICE ACCESS / DO NOT FLASH")
        return 0
    except (OSError,ValueError,RuntimeError,KeyError,TypeError,zipfile.BadZipFile) as exc:
        print("STOP:",exc,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
