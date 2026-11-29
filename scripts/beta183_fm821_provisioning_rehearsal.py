#!/usr/bin/env python3
"""Owner-specific B183 provisioning/rollback rehearsal IN MEMORY ONLY.
No output firmware, no device access, no new product ID or recovery claim.
"""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import stageaz_fwsc as fw
import stagebe_package as be
import beta178_fm821_recovery_feasibility as recovery
import bboy_beta179_fm821_readonly_backup as backup

APP=0x4120
BANK=0x5a000
END=0x92000
CFG=0x920dc
CFG_LEN=383
GAP=4096
IDENTITY="FM-1_821"
PLACE=b"FM-1_994"
PARENT_SHA="3f1eca2a0971ed0895c23d3b957ea34b3026926a5c386b9e210dbe013b9e80a2"
PARENT_NATIVE_SHA="23fae5e14dfd69e0903410bcc7953a271b9d058a33a7801d072d4cc72ec4593d"
PARENT_BANK_SHA="93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db"
PARENT_LEN=345904
FWNAME="FM821_Beta165_CPU_Optimised_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
ZIPNAME="Beta183_ROM_Light_Packed_Native_Link_REVIEW_ONLY_DO_NOT_FLASH.zip"
PIN={
 "B183_ROM_LIGHT_PACKED_REVIEW_ONLY_DO_NOT_FLASH.c":"22e444f74148446ef4695d4d4814816979337a0b4d69b69bc66fe12798afbe27",
 "StageBK9_FM808_APP_LINK_ONLY.bin":"cbd1473c7a2fa2bd67fbd627d844189a2e28dc41e4ccf715ed46628c90b06a32",
 "StageBK9_FM808_REVIEW_ONLY.elf":"1604cc5c33dbd4cdb0d05b17b39f7fd58667a0c9ece0b2489172b3bdfc91f7f6",
 "B183_NATIVE_USB_DISASSEMBLY.txt":"7774e32639cdf2b91ea6192afc0c0f12abee5ee53af0087154b6c3e46e12b153",
 "Beta183_ROM_Light_Packed_Review.json":"067469c82e53e79eb702a61aa3924c6af2f3acb4c163bfc3dad8a3a82f00f07b",
}
class Stop(RuntimeError):pass
def need(ok,msg):
    if not ok:raise Stop("STOP B183 provisioning: "+msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(path,maximum):
    p=Path(path).expanduser()
    need(p.is_file() and not p.is_symlink() and 0<p.stat().st_size<=maximum,
         "missing/unsafe input: "+str(p))
    return p.read_bytes()

def native(path):
    with zipfile.ZipFile(io.BytesIO(read(path,4_000_000))) as z:
        names=z.namelist()
        need(len(names)==len(PIN) and set(names)==set(PIN),
             "wrong five-member B183 ZIP")
        for name,digest in PIN.items():
            need(z.getinfo(name).file_size<=2_000_000 and sha(z.read(name))==digest,
                 "owner native member SHA changed: "+name)
        linked=z.read("StageBK9_FM808_APP_LINK_ONLY.bin")
        receipt=json.loads(z.read("Beta183_ROM_Light_Packed_Review.json"))
    need(len(linked)==159728 and receipt["native_budget"]["passes_both_hard_gates"] is True
         and receipt["free_static_ram_bytes"]==10592 and receipt["flash_approved"] is False,
         "native budget or review state changed")
    return linked

def layout(plain):
    need(len(plain)==fw.FLASH,"wrong flash member length")
    rows=be.section_rows(plain)
    need(rows["app"]["offset"]==APP-0x4000 and rows["app"]["length"]==CFG-APP
         and rows["cfg"]["offset"]==CFG-0x4000 and rows["cfg"]["length"]==CFG_LEN
         and rows["vm"]["offset"]==fw.FLASH and rows["vm"]["length"]==0x56000
         and fw.crc(plain[APP:CFG])==rows["app"]["data_crc"]
         and fw.crc(plain[0x4020:CFG+CFG_LEN])==rows["area"]["data_crc"],
         "original JLFS geometry or CRC invalid")
    return rows

def splice(plain,linked,bank):
    """Pure memory transformation; caller authenticates actual inputs.
    Retain same FM821 identity for a rehearsal only, never publish bytes.
    """
    rows=layout(plain)
    need(isinstance(linked,bytes) and len(linked)%4==0 and
         linked[:4]==bytes.fromhex("04818000") and linked.count(PLACE)==2
         and linked.count(IDENTITY.encode())==0 and BANK-APP-len(linked)>=GAP,
         "bad linked entry/identity/gap")
    recovery.validated_bbd1(bank)
    code=linked.replace(PLACE,IDENTITY.encode())
    out=bytearray(plain)
    out[APP:BANK]=code+b"\xff"*(BANK-APP-len(code))
    out[BANK:END]=bank
    fw.set_jlfs_crc(out,0x4020,out[APP:CFG])
    fw.set_jlfs_crc(out,0x4000,out[0x4020:CFG+CFG_LEN])
    out=bytes(out)
    after=layout(out)
    need(all(rows[k][f]==after[k][f] for k in rows
             for f in ("name","offset","length","attr")),"JLFS descriptors moved")
    allowed=set(range(0x4000,0x4004))|set(range(0x4020,0x4024))
    need(all(i in allowed or APP<=i<END for i,(a,b) in
             enumerate(zip(plain,out)) if a!=b),"protected boot/cfg/tail changed")
    need(out[BANK:END]==bank and out[END:]==plain[END:],
         "exact custom bank or tail not preserved")
    recovery.validated_bbd1(out[BANK:END])
    return out

def roundtrip(parent,logical,parts,plain,raw_bank):
    encoded=fw.encrypt_flash(plain)
    need(encoded[BANK:END]==raw_bank,
         "re-encrypted custom bank differs from captured physical bytes")
    wrapped=fw.rewrap(parent,logical,encoded,IDENTITY)
    _,items=fw.parse(wrapped,IDENTITY)
    need(len(items)==8 and fw.decrypt_flash(items[0]["raw"])==plain and
         [i["raw"] for i in items[1:]]==[i["raw"] for i in parts[1:]],
         "UFW roundtrip or protected members differ")
    layout(plain)
    # Return digest only; no binary or package leaves memory.
    return sha(wrapped)

def rehearse(parent_path,native_path,snapshot):
    parent=read(parent_path,4_000_000)
    need(len(parent)==699956 and sha(parent)==PARENT_SHA,
         "not the exact B165 FM821 package")
    logical,parts=fw.parse(parent,IDENTITY)
    old=fw.decrypt_flash(parts[0]["raw"]);layout(old)
    old_code=old[APP:APP+PARENT_LEN].replace(IDENTITY.encode(),PLACE)
    need(sha(old_code)==PARENT_NATIVE_SHA and
         old[APP+PARENT_LEN:BANK]==b"\xff"*(BANK-APP-PARENT_LEN) and
         sha(old[BANK:END])==PARENT_BANK_SHA,"B165 native/bank ancestry drift")
    linked=native(native_path)
    snap=Path(snapshot).expanduser()
    manifest=backup.verify_snapshot(snap)
    bank=read(snap/"drums.bbd1",END-BANK)
    raw_bank=read(snap/"drums_raw_encrypted.bin",END-BANK)
    need(sha(bank)==manifest["files"]["drums.bbd1"]["sha256"] and
         sha(raw_bank)==manifest["files"]["drums_raw_encrypted.bin"]["sha256"],
         "snapshot changed since verification")
    # The existing package bank may differ from the actual user's kit.
    # Both hypothetical upgrade and rollback carry the identical verified kit.
    target=splice(old,linked,bank)
    rollback=splice(old,old_code,bank)
    candidate_sha=roundtrip(parent,logical,parts,target,raw_bank)
    rollback_sha=roundtrip(parent,logical,parts,rollback,raw_bank)
    return {"status":"PASS IN-MEMORY PROVISIONING REHEARSAL — NO FWSC OUTPUT",
        "parent_fwsc_sha256":sha(parent),"native_sha256":sha(linked),
        "snapshot_manifest_sha256":sha(read(snap/"fm821_sound_backup.json",24000)),
        "snapshot_path":str(snap),"custom_BBD1_sha256":sha(bank),
        "custom_encrypted_BBD1_sha256":sha(raw_bank),
        "custom_bank_differs_from_original_package":bank!=old[BANK:END],
        "all_16_pads_verified":True,
        "candidate_and_rollback_contain_exact_custom_bank":True,
        "hypothetical_candidate_same_identity_digest":candidate_sha,
        "hypothetical_rollback_same_identity_digest":rollback_sha,
        "protected_boot_cfg_tail_and_seven_UFW_members_unchanged":True,
        "both_JLFS_CRCs_valid_for_candidate_and_rollback":True,
        "growth_above_4KiB_reserve":BANK-APP-len(linked)-GAP,
        "ABC_DX7_Bass_archive_validated_not_embedded":True,
        "project_FX_backup_verified":False,"snapshot_current_device_match_proven":False,
        "independent_bootloader_recovery_proven":False,
        "updater_preserves_live_VM_and_NOR_proven":False,
        "physical_power_cut_recovery_proven":False,
        "firmware_identity_allocated":False,"FWSC_written":False,
        "device_access":False,"flash_approved":False}

def select_exact(paths,digest,label):
    valid=[]
    for p in paths:
        p=Path(p)
        if p.is_file() and not p.is_symlink() and p.stat().st_size<4_000_000:
            if sha(p.read_bytes())==digest:valid.append(p)
    need(valid,"exact "+label+" not found; supply explicit path")
    return valid[0]

def find_parent():
    default=ROOT/"hardware/ac791n/build/beta165_fm821_reviewed_package"/("fwsc-"+PARENT_SHA)/FWNAME
    candidates=[default,Path.home()/"Downloads"/FWNAME]
    for app in sorted((Path.home()/"Applications").glob("B-Boy Companion*.app")):
        candidates.extend(app.glob("Contents/Resources/**/"+FWNAME))
    return select_exact(candidates,PARENT_SHA,"FM821 FWSC")

def find_native():
    candidates=sorted((ROOT/"hardware/ac791n/build/beta183_fm821_rom_light_packed_review").glob("source-*/"+ZIPNAME))
    candidates.append(Path.home()/"Downloads"/ZIPNAME)
    for p in candidates:
        if p.is_file() and not p.is_symlink():
            native(p)
            return p
    raise Stop("original combined review ZIP not found; use --native")

def find_snapshots(roots):
    found=[]
    for root in roots:
        root=Path(root).expanduser()
        if not root.is_dir() or root.is_symlink():continue
        for index,(folder,dirs,files) in enumerate(os.walk(root,followlinks=False)):
            if index>=20000:break
            here=Path(folder)
            dirs[:]=[d for d in dirs if not d.startswith(".") and
                     not d.endswith((".app",".git",".photoslibrary")) and
                     d not in ("node_modules","GitHub","build","Library") and
                     len(here.relative_to(root).parts)<6]
            if "fm821_sound_backup.json" in files:found.append(here)
    return sorted(set(found))

def choose_snapshot(roots):
    paths=find_snapshots(roots)
    need(paths,"no sound backup folder found; use --snapshot with its exact path")
    print("Select the verified sound snapshot to rehearse:",file=sys.stderr)
    for i,path in enumerate(paths,1):print(f"{i}: {path}",file=sys.stderr)
    choice=input("Snapshot number (Enter to cancel): ").strip()
    need(choice.isdigit() and 1<=int(choice)<=len(paths),"no valid snapshot selected")
    return paths[int(choice)-1]

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--parent-fwsc",type=Path)
    p.add_argument("--native",type=Path)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--snapshot",type=Path)
    g.add_argument("--discover",action="store_true")
    args=p.parse_args(argv)
    try:
        parent=args.parent_fwsc or find_parent()
        link=args.native or find_native()
        snap=args.snapshot or choose_snapshot([Path.home()/d for d in ("Documents","Desktop","Downloads")])
        print(json.dumps(rehearse(parent,link,snap),indent=2,sort_keys=True))
        return 0
    except (Stop,ValueError,OSError,RuntimeError,KeyError,TypeError,zipfile.BadZipFile,EOFError) as exc:
        print(str(exc),file=sys.stderr)
        print("NO FWSC OUTPUT / NO DEVICE / DO NOT FLASH",file=sys.stderr)
        return 1
if __name__=="__main__":raise SystemExit(main())
