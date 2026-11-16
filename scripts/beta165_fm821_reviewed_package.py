#!/usr/bin/env python3
"""B165 FM821: SHA-pinned, review-only FM820->FM821 firmware package.

Physical FM820 remains installed. Reuse owner-installed COMPLETE FM820
Companion firmware or exact B159 reviewed firmware from ignored build,
plus independently audited genuine Mac-linked B164 native/source/ELF.

Change ONLY JLFS app code bytes [0x4120,0x5a000) and the TWO JLFS
CRC header pairs. Preserve all other decrypted flash bytes, BBD1
16-pad bank, boot, cfg, VM, seven nonflash UFW members, metadata,
transport and format. Outer FWSC SHA must EXACTLY match independent
offline reconstruction published in B165 review; any drift STOPS.

This script never calls USB/MIDI, NOR, M-UPGRADE or a firmware writer.
It generates a REVIEW-ONLY package for independent inspection and
explicit, separate owner hardware permission; NOT approved to flash.
"""
from __future__ import annotations
import argparse
import io
import json
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta164_fm821_drum_velocity_cpu_review as b164
import beta126_fm816_drum_writer as orig
import beta136_fm816_mpc_review as guard
import stageaz_fwsc as fw
import stagebe_package as be

OLD=b"FM-1_820"
NEW=b"FM-1_821"
PLACE=b"FM-1_994"
OLD_FWSC_SHA="3ace31c3409134b10bfe6e89f8247ee74a69f808bca7922dbebeeec03cf43bb5"
OLD_NATIVE_SHA="2fe577532a2568ea63345396d31a90369b63b5d5f45f74fe4e0b740d8ac3c3c4"
NEW_FWSC_SHA="3f1eca2a0971ed0895c23d3b957ea34b3026926a5c386b9e210dbe013b9e80a2"
NEW_NATIVE_SHA="23fae5e14dfd69e0903410bcc7953a271b9d058a33a7801d072d4cc72ec4593d"
NEW_SOURCE_SHA="37c9b63aae15b249e9391582832760f2f62f9938c4ff0fa6a70ec3a615c37b12"
NEW_ELF_SHA="1ee16958b668384dce405bf01cfdc5dc3d6da2769875c3afea9976c78367d4fe"
BBD1_SHA="93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db"
OLD_NATIVE_LEN=346016
NEW_NATIVE_LEN=345904
FWSC_LEN=699956
FREE_STATIC_RAM=10800
APP=0x4120
BASE=0x5a000
BANK_END=0x92000
GAP=6064
APP_PARENT=ROOT/"hardware/ac791n/build/beta159_fm820_reviewed_package"/("fwsc-"+OLD_FWSC_SHA)/"FM820_Beta159_FX_Context_Sequencer_LED_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
COMPANION=Path.home()/"Applications/B-Boy Companion Beta 1.3.10 FM820 Complete.app"
SOURCE_DIR=b164.DEST/("source-"+NEW_SOURCE_SHA)
SOURCE_PATH=SOURCE_DIR/b164.SOURCE_NAME
NATIVE_PATH=SOURCE_DIR/orig.LINKED
ELF_PATH=SOURCE_DIR/"StageBK9_FM808_REVIEW_ONLY.elf"
LINK_RECEIPT=SOURCE_DIR/"Beta164_FM821_Drum_Link_Review.json"
DEST=ROOT/"hardware/ac791n/build/beta165_fm821_reviewed_package"
TRIAL_NAME="FM821_Beta165_CPU_Optimised_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
REPORT_NAME="Beta165_FM821_Parent_Preservation_Review.json"

class Stop(RuntimeError):pass

def need(ok,msg):
    if not ok:raise Stop("STOP B165 FM821 reviewed package: "+msg)

def sha(raw):return guard.sha(raw)

def read(path):
    path=Path(path)
    need(path.is_file() and not path.is_symlink(),
         "missing or symlinked owner-reviewed input: "+str(path))
    return path.read_bytes()

def choose_fm820_parent(explicit=None):
    """Never assume that an arbitrary firmware-looking file is FM820."""
    if explicit is not None:
        candidates=[Path(explicit).expanduser()]
    else:
        candidates=[APP_PARENT]
        if COMPANION.is_dir() and not COMPANION.is_symlink():
            candidates+=list(COMPANION.glob(
                "Contents/Resources/**/fm820_verified/"
                "FM820_Beta159_FX_Context_Sequencer_LED_REVIEW_ONLY_DO_NOT_FLASH.fwsc"))
    valid=[]
    for p in candidates:
        if not p.is_file() or p.is_symlink():continue
        data=p.read_bytes()
        if len(data)==FWSC_LEN and sha(data)==OLD_FWSC_SHA:
            valid.append((p,data))
    need(len(valid)>=1,
         "known B159 FM820 firmware absent: use --parent-fwsc path from complete Companion")
    need(all(data==valid[0][1] for _,data in valid),
         "FM820 parent resources differ unexpectedly")
    return valid[0][1]

def linked_b164():
    need(not any(x.is_symlink() for x in
         (b164.DEST,SOURCE_DIR,SOURCE_PATH,NATIVE_PATH,ELF_PATH,LINK_RECEIPT)),
         "native review path contains symlink")
    src=read(SOURCE_PATH)
    native=read(NATIVE_PATH)
    elf=read(ELF_PATH)
    link=json.loads(read(LINK_RECEIPT))
    need(sha(src)==NEW_SOURCE_SHA and sha(native)==NEW_NATIVE_SHA and
         sha(elf)==NEW_ELF_SHA and len(native)==NEW_NATIVE_LEN and
         native[:4]==bytes.fromhex("04818000") and
         native.count(PLACE)==2 and native.count(OLD)==native.count(NEW)==0,
         "owner Mac B164 actual source/native/ELF SHA or identity drifted")
    need(link.get("status")=="JIELI LINK PASS; EXPERIMENTAL REVIEW ONLY; NO FWSC" and
         link.get("source_sha256")==NEW_SOURCE_SHA and
         link.get("native_sha256")==NEW_NATIVE_SHA and
         link.get("native_app_bytes")==NEW_NATIVE_LEN and
         link.get("parent_b162_source_sha256")==b164.PARENT_SOURCE_SHA and
         link.get("free_static_ram")==FREE_STATIC_RAM and
         link.get("gap_to_BBD1")==GAP and
         link.get("cache_symbol_bytes")==64 and
         link.get("native_sram_code_bytes")==10572 and
         link.get("audio_renderer_remains_in_flash") is True and
         link.get("flash_approved") is False and
         link.get("physical_writes") is False and
         link.get("hardware_access") is False,
         "owner Mac native linker receipt or protected layout invalid")
    need(native.count(orig.MARK)==1 and
         native.count(orig.previous.BRIDGE_MARK)==1,
         "verified USB/backup/16-pad bridge markers absent")
    return src,native,elf,link

def splice_plain(oldplain,new_native):
    """App and FF gap only; CRCs deliberately updated separately."""
    need(len(oldplain)==fw.FLASH and APP==be.APP and
         (BASE,BANK_END,be.CFG,be.CFG_LEN)==(0x5a000,0x92000,0x920dc,383),
         "motherboard manufacturer JLFS geometry changed")
    need(len(new_native)==NEW_NATIVE_LEN and
         new_native[:4]==bytes.fromhex("04818000") and
         new_native.count(PLACE)==2 and
         new_native.count(OLD)==new_native.count(NEW)==0 and
         sha(new_native)==NEW_NATIVE_SHA,
         "new actual B164 linked binary is not the pinned owner native")
    old=oldplain[APP:APP+OLD_NATIVE_LEN]
    need(len(old)==OLD_NATIVE_LEN and old[:4]==new_native[:4] and
         old.count(OLD)==2 and old.count(NEW)==0 and
         sha(old.replace(OLD,PLACE))==OLD_NATIVE_SHA and
         oldplain[APP+OLD_NATIVE_LEN:BASE]==
            b"\xff"*(BASE-APP-OLD_NATIVE_LEN),
         "FM820 parent native, identity or original FF bank gap differs")
    after=new_native.replace(PLACE,NEW)
    result=bytearray(oldplain)
    result[APP:BASE]=after+b"\xff"*(BASE-APP-len(after))
    need(len(result)==fw.FLASH and
         result[:APP]==oldplain[:APP] and result[BASE:]==oldplain[BASE:] and
         result[APP:APP+NEW_NATIVE_LEN]==after and
         result[APP+NEW_NATIVE_LEN:BASE]==b"\xff"*GAP and
         len(result[APP:BASE])==BASE-APP and GAP>=4096,
         "candidate app replacement changed bank, boot, VM or image size")
    return result

def package(parent,new_native):
    """Rebuild authenticated FM820 package with APP and two CRC pairs only."""
    need(len(parent)==FWSC_LEN and sha(parent)==OLD_FWSC_SHA,
         "FM820 parent firmware SHA/length changed")
    oldlogical,oldparts=fw.parse(parent,OLD.decode())
    need(len(oldparts)==8 and len(oldparts[0]["raw"])==fw.FLASH,
         "original FM820 UFW member geometry changed")
    oldplain=fw.decrypt_flash(oldparts[0]["raw"])
    oldrows=be.section_rows(oldplain)
    need(all(oldrows[name]["offset"]==expected for name,expected in
             (("app",APP-0x4000),("cfg",be.CFG-0x4000),("vm",0x93000))) and
         oldrows["app"]["length"]==be.CFG-APP and
         oldrows["vm"]["length"]==0x56000 and
         fw.crc(oldplain[APP:be.CFG])==oldrows["app"]["data_crc"] and
         fw.crc(oldplain[0x4020:be.CFG+be.CFG_LEN])==oldrows["area"]["data_crc"] and
         sha(oldplain[BASE:BANK_END])==BBD1_SHA,
         "parent JLFS checksum/VM or 16-pad BBD1 source differs")
    out=splice_plain(oldplain,new_native)
    fw.set_jlfs_crc(out,0x4020,out[APP:be.CFG])
    fw.set_jlfs_crc(out,0x4000,out[0x4020:be.CFG+be.CFG_LEN])
    newplain=bytes(out)
    rows=be.section_rows(newplain)
    need(all(rows[k][f]==oldrows[k][f] for k in oldrows
             for f in ("name","offset","length","attr")) and
         fw.crc(newplain[APP:be.CFG])==rows["app"]["data_crc"] and
         fw.crc(newplain[0x4020:be.CFG+be.CFG_LEN])==rows["area"]["data_crc"],
         "JLFS descriptor geometry or actual data CRC changed")
    need(newplain[:0x4000]==oldplain[:0x4000] and
         newplain[0x4004:0x4020]==oldplain[0x4004:0x4020] and
         newplain[0x4024:APP]==oldplain[0x4024:APP] and
         newplain[BASE:]==oldplain[BASE:] and
         sha(newplain[BASE:BANK_END])==BBD1_SHA,
         "boot, project data, sample storage, VM or BBD1 changed")
    allowed={0x4000,0x4001,0x4002,0x4003,0x4020,0x4021,0x4022,0x4023}
    need(all(i in allowed or APP<=i<BASE for i,(x,y) in
             enumerate(zip(oldplain,newplain)) if x!=y),
         "plaintext diff outside EXACT app+CRC windows")
    fwsc=fw.rewrap(parent,oldlogical,fw.encrypt_flash(newplain),NEW.decode())
    newlogical,newparts=fw.parse(fwsc,NEW.decode())
    actual=fw.decrypt_flash(newparts[0]["raw"])
    need(len(fwsc)==FWSC_LEN and sha(fwsc)==NEW_FWSC_SHA and
         len(newparts)==len(oldparts)==8 and actual==newplain and
         [p["raw"] for p in newparts[1:]]==
         [p["raw"] for p in oldparts[1:]] and
         actual[APP:APP+NEW_NATIVE_LEN].count(NEW)==2,
         "independently audited FM821 SHA, 8-member UFW or readback drifted")
    return fwsc,{
        "status":"PACKAGED REVIEW ONLY; NOT FLASH APPROVED",
        "format":"B165 FM821 APP+JLFS CRC PARENT DIFFERENTIAL",
        "identity":NEW.decode(),
        "parent_identity":OLD.decode(),
        "parent_fwsc_sha256":OLD_FWSC_SHA,
        "candidate_fwsc_sha256":NEW_FWSC_SHA,
        "new_b164_native_sha256":NEW_NATIVE_SHA,
        "new_b164_source_sha256":NEW_SOURCE_SHA,
        "new_b164_elf_sha256":NEW_ELF_SHA,
        "fwsc_bytes":FWSC_LEN,
        "new_native_app_bytes":NEW_NATIVE_LEN,
        "delta_native_bytes_vs_fm820":NEW_NATIVE_LEN-OLD_NATIVE_LEN,
        "free_static_ram_bytes":FREE_STATIC_RAM,
        "native_to_BBD1_gap_bytes":GAP,
        "original_16pad_BBD1_sha256":BBD1_SHA,
        "preserved_other_ufw_members":7,
        "parent_fwsc_preserved_unchanged":True,
        "all_plaintext_flash_bytes_unchanged_except_native_app_and_crc":True,
        "full_companion_update_needed_before_physical_trial":True,
        "audio_CPU_improvement_measured":False,
        "flash_approved":False,
        "hardware_access":False,
        "physical_writes":False,
    }

def build(parent=None):
    parent_fwsc=choose_fm820_parent(parent)
    src,native,elf,receipt=linked_b164()
    new,report=package(parent_fwsc,native)
    out=DEST/("fwsc-"+NEW_FWSC_SHA)
    need(not any(p.is_symlink() for p in (DEST,DEST.parent,out)),
         "unsafe package output directory/symlink")
    out.mkdir(parents=True,exist_ok=True)
    target=out/TRIAL_NAME
    payload=(json.dumps(report,indent=2,sort_keys=True)+"\n").encode()
    receiptpath=out/REPORT_NAME
    for path,data in ((target,new),(receiptpath,payload)):
        need(not path.is_symlink(),"unsafe package output file symlink")
        if path.is_file():
            need(path.read_bytes()==data,"existing review file contents conflict")
        else:
            guard.safe_write(path,data)
    zipfile_path=DEST/("fwsc-"+NEW_FWSC_SHA+".zip")
    buff=io.BytesIO()
    with zipfile.ZipFile(buff,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for name,data in ((TRIAL_NAME,new),(REPORT_NAME,payload)):
            z.writestr(name,data)
    zipped=buff.getvalue()
    need(not zipfile_path.is_symlink(),"unsafe review ZIP symlink")
    if zipfile_path.is_file():
        # ZIP metadata timestamps can vary; verify embedded expected bytes
        with zipfile.ZipFile(io.BytesIO(zipfile_path.read_bytes())) as z:
            need(z.namelist()==[TRIAL_NAME,REPORT_NAME] and
                 z.read(TRIAL_NAME)==new and
                 z.read(REPORT_NAME)==payload,
                 "existing ZIP has conflicting firmware or manifest bytes")
    else:
        guard.safe_write(zipfile_path,zipped)
    print("PASS B165 EXACT FM820->FM821 APP+CRC PACKAGE — REVIEW ONLY")
    print("SHA256:",NEW_FWSC_SHA)
    print("NATIVE:",NEW_NATIVE_SHA)
    print("FWSC:",target.relative_to(ROOT))
    print("UPLOAD REVIEW ZIP:",zipfile_path.relative_to(ROOT))
    print("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO FLASH")
    return report

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--package-review-only",action="store_true")
    p.add_argument("--parent-fwsc",type=Path,default=None)
    args=p.parse_args(argv)
    if not args.package_review_only:
        p.error("explicit --package-review-only is required; no flash mode exists")
    try:
        build(args.parent_fwsc)
        return 0
    except (Stop,ValueError,OSError,TypeError,KeyError,RuntimeError,
            ImportError,zipfile.BadZipFile) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1
if __name__=="__main__":
    raise SystemExit(main())
