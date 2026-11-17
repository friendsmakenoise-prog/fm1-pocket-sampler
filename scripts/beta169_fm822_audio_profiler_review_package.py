#!/usr/bin/env python3
"""B169 FM822 audio profiler: exact-owner SHA-pinned review-only FWSC.

Never a physical update: uses real owner Mac B167 source/ELF/native and
exact previously reviewed FM821 B165 image as sole parent. Changes only
application [0x4120,0x5a000), JLFS app/area header CRCs, outer UFW CRC
and product identity. Seven other UFW members and all physical bank/user
data bytes within the package remain exactly the original.
No device I/O, no M-UPGRADE invocation, no flash permission.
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
import beta167_fm821_audio_phase_profiler_review as b167
import beta165_fm821_reviewed_package as b165
import beta136_fm816_mpc_review as base
import beta126_fm816_drum_writer as drums
import stageaz_fwsc as fw
import stagebe_package as be

OLD=b"FM-1_821"
NEW=b"FM-1_822"
PLACE=b"FM-1_994"
OLD_FWSC_SHA="3f1eca2a0971ed0895c23d3b957ea34b3026926a5c386b9e210dbe013b9e80a2"
NEW_FWSC_SHA="7752e9d50bd9ada1bd417c2276879216ddbd16590e7cdca834a210671a190793"
OLD_NATIVE_SHA=b165.NEW_NATIVE_SHA
NEW_NATIVE_SHA="65cf959cc45003ead07b43fae33be56d52475279abdbac1750db2aa23572f442"
NEW_SOURCE_SHA="239da18b979311baa75464ccea4df1a6250fd8b0d0b68850fb5ec02abf18fa0c"
NEW_ELF_SHA="dbfab4c00972359c80e085098677f49d9fa111db4ef4ba585f4d5bf1b958baf9"
BBD1_SHA=b165.BBD1_SHA
OLD_NATIVE_LEN=345904
NEW_NATIVE_LEN=346700
FWSC_LEN=699956
APP=0x4120
BASE=0x5a000
BANK_END=0x92000
GAP=5268
FREE_STATIC_RAM=10800
OLD_PARENT_DIR=b165.DEST/("fwsc-"+OLD_FWSC_SHA)
OLD_PARENT=OLD_PARENT_DIR/b165.TRIAL_NAME
COMPANION=Path.home()/"Applications/B-Boy Companion Beta 1.3.11 FM821 Complete.app"
NATIVE_DIR=b167.DEST/("source-"+NEW_SOURCE_SHA)
NATIVE_PATH=NATIVE_DIR/drums.LINKED
SOURCE_PATH=NATIVE_DIR/b167.SOURCE_NAME
ELF_PATH=NATIVE_DIR/"StageBK9_FM808_REVIEW_ONLY.elf"
LINK_RECEIPT=NATIVE_DIR/"Beta167_FM821_Profiling_Link_Review.json"
DEST=ROOT/"hardware/ac791n/build/beta169_fm822_audio_profiler_package"
FWSC_NAME="FM822_Beta169_Audio_Phase_Profiler_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
REVIEW_NAME="Beta169_FM822_Parent_Preservation_Audit.json"
ZIP_NAME="Beta169_FM822_Audio_Profiler_REVIEW_ONLY_DO_NOT_FLASH.zip"

class Stop(RuntimeError):pass

def need(ok,msg):
    if not ok: raise Stop("STOP B169 FM822 audio profiler package: "+msg)

def sha(raw):return base.sha(raw)

def verified_file(path):
    path=Path(path).expanduser()
    need(path.is_file() and not path.is_symlink(),
         "exact owner review input missing or symlinked: "+str(path))
    return path.read_bytes()

def parent_fwsc(explicit=None):
    if explicit is not None:
        candidates=(Path(explicit).expanduser(),)
    else:
        candidates=[OLD_PARENT]
        if COMPANION.is_dir() and not COMPANION.is_symlink():
            candidates.extend(COMPANION.glob(
                "Contents/Resources/**/fm821_verified/"
                "FM821_Beta165_CPU_Optimised_REVIEW_ONLY_DO_NOT_FLASH.fwsc"))
    valid=[]
    for p in candidates:
        if p.is_file() and not p.is_symlink():
            raw=p.read_bytes()
            if len(raw)==FWSC_LEN and sha(raw)==OLD_FWSC_SHA:
                valid.append(raw)
    need(valid and all(x==valid[0] for x in valid),
         "pinned working FM821 B165 source missing/different, supply --parent-fwsc")
    return valid[0]

def genuine_b167():
    src=verified_file(SOURCE_PATH)
    native=verified_file(NATIVE_PATH)
    elf=verified_file(ELF_PATH)
    report=json.loads(verified_file(LINK_RECEIPT))
    need(len(native)==NEW_NATIVE_LEN and
         sha(src)==NEW_SOURCE_SHA and sha(native)==NEW_NATIVE_SHA and
         sha(elf)==NEW_ELF_SHA and
         native[:4]==bytes.fromhex("04818000") and
         native.count(PLACE)==2 and
         native.count(OLD)==native.count(NEW)==0,
         "real owner JieLi source/ELF/native SHA or identity changed")
    need(report.get("status")==
             "NATIVE JIELI LINK PASS; PROFILER REVIEW ONLY; NO FWSC" and
         report.get("source_sha256")==NEW_SOURCE_SHA and
         report.get("linked_native_sha256")==NEW_NATIVE_SHA and
         report.get("parent_linked_B164_C_sha256")==b167.PARENT_C_SHA and
         report.get("parent_linked_B164_native_sha256")==OLD_NATIVE_SHA and
         report.get("static_ram_free_bytes")==FREE_STATIC_RAM and
         report.get("drum_BBD1_gap_bytes")==GAP and
         report.get("ram_text_bytes")==10572 and
         report.get("CPU_improvement_measured") is False and
         report.get("flash_approved") is False and
         report.get("physical_writes") is False,
         "genuine Mac B167 reviewed link report changed")
    need(native.count(drums.MARK)==1 and
         native.count(drums.previous.BRIDGE_MARK)==1,
         "original 16-pad drum and USB transport bridge markers missing")
    return src,native,elf,report

def splice_plain(oldplain,native):
    """Only app+FF extension, NOT JLFS CRC rows (separate caller)."""
    need(len(oldplain)==fw.FLASH and APP==be.APP and
         (BASE,BANK_END,be.CFG,be.CFG_LEN)==(0x5a000,0x92000,0x920dc,383),
         "physical flash/JLFS original geometry changed")
    need(len(native)==NEW_NATIVE_LEN and sha(native)==NEW_NATIVE_SHA and
         native[:4]==bytes.fromhex("04818000") and native.count(PLACE)==2 and
         native.count(OLD)==native.count(NEW)==0,
         "owner Mac linked profiler native incorrect")
    old=oldplain[APP:APP+OLD_NATIVE_LEN]
    need(len(old)==OLD_NATIVE_LEN and old.count(OLD)==2 and
         old.count(NEW)==0 and old[:4]==native[:4] and
         sha(old.replace(OLD,PLACE))==OLD_NATIVE_SHA and
         oldplain[APP+OLD_NATIVE_LEN:BASE]==b"\xff"*(BASE-APP-OLD_NATIVE_LEN),
         "installed FM821 exact app, original identity or erased gap changed")
    new=native.replace(PLACE,NEW)
    data=bytearray(oldplain)
    data[APP:BASE]=new+b"\xff"*(BASE-APP-len(new))
    need(len(data)==len(oldplain) and GAP==BASE-APP-len(native) and GAP>=4096
         and data[:APP]==oldplain[:APP] and data[BASE:]==oldplain[BASE:],
         "new app touched drum bank, config, VM or boot")
    return data

def package(parent,native):
    need(len(parent)==FWSC_LEN and sha(parent)==OLD_FWSC_SHA,
         "exact previous FM821 FWSC SHA/length mismatch")
    logical,olditems=fw.parse(parent,OLD.decode())
    need(len(olditems)==8 and len(olditems[0]["raw"])==fw.FLASH,
         "original UFW member geometry differs")
    old=fw.decrypt_flash(olditems[0]["raw"])
    original=be.section_rows(old)
    need(all(original[k]["offset"]==pos for k,pos in
             (("app",APP-0x4000),("cfg",be.CFG-0x4000),("vm",0x93000))) and
         original["app"]["length"]==be.CFG-APP and
         original["vm"]["length"]==0x56000 and
         fw.crc(old[APP:be.CFG])==original["app"]["data_crc"] and
         fw.crc(old[0x4020:be.CFG+be.CFG_LEN])==original["area"]["data_crc"] and
         sha(old[BASE:BANK_END])==BBD1_SHA,
         "FM821 parent JLFS metadata, CRC, BBD1 drum bank changed")
    result=splice_plain(old,native)
    fw.set_jlfs_crc(result,0x4020,result[APP:be.CFG])
    fw.set_jlfs_crc(result,0x4000,result[0x4020:be.CFG+be.CFG_LEN])
    plain=bytes(result)
    rows=be.section_rows(plain)
    need(all(rows[k][f]==original[k][f] for k in original
             for f in ("name","offset","length","attr")) and
         fw.crc(plain[APP:be.CFG])==rows["app"]["data_crc"] and
         fw.crc(plain[0x4020:be.CFG+be.CFG_LEN])==rows["area"]["data_crc"],
         "new JLFS descriptor or checksum incorrect")
    need(plain[:0x4000]==old[:0x4000] and
         plain[0x4004:0x4020]==old[0x4004:0x4020] and
         plain[0x4024:APP]==old[0x4024:APP] and
         plain[BASE:]==old[BASE:] and
         sha(plain[BASE:BANK_END])==BBD1_SHA,
         "original boot, sound, NOR BBD1, config or user-data not preserved")
    allowed={0x4000,0x4001,0x4002,0x4003,0x4020,0x4021,0x4022,0x4023}
    need(all(i in allowed or APP<=i<BASE for i,(x,y) in
             enumerate(zip(old,plain)) if x!=y),
         "any decoded flash byte outside app and two checksum header pairs changed")
    final=fw.rewrap(parent,logical,fw.encrypt_flash(plain),NEW.decode())
    _,items=fw.parse(final,NEW.decode())
    need(len(final)==FWSC_LEN and sha(final)==NEW_FWSC_SHA and
         len(items)==len(olditems)==8 and
         fw.decrypt_flash(items[0]["raw"])==plain and
         [i["raw"] for i in items[1:]]==[i["raw"] for i in olditems[1:]] and
         plain[APP:APP+NEW_NATIVE_LEN].count(NEW)==2,
         "independent expected FM822 full FWSC SHA or seven UFW members changed")
    return final,{
       "format":"B169 FM822 DIAGNOSTIC FWSC — OWNER REVIEW ONLY — DO NOT FLASH",
       "status":"COMPLETE FWSC FORMAT + PARENT DIFFERENTIAL VERIFIED; NOT FLASH APPROVED",
       "old_firmware_identity":OLD.decode(),"candidate_identity":NEW.decode(),
       "parent_fm821_fwsc_sha256":OLD_FWSC_SHA,
       "candidate_fm822_fwsc_sha256":NEW_FWSC_SHA,
       "candidate_native_b167_sha256":NEW_NATIVE_SHA,
       "candidate_source_sha256":NEW_SOURCE_SHA,
       "candidate_elf_sha256":NEW_ELF_SHA,
       "candidate_fwsc_bytes":FWSC_LEN,
       "candidate_native_bytes":NEW_NATIVE_LEN,
       "native_size_delta_vs_physically_proven_FM821":NEW_NATIVE_LEN-OLD_NATIVE_LEN,
       "gap_app_to_BBD1_bytes":GAP,
       "free_static_RAM_bytes_linker":FREE_STATIC_RAM,
       "bank_bbd1_sha256":BBD1_SHA,
       "drum_bank_original_16_pads_preserved":True,
       "seven_nonflash_ufw_members_byte_identical":True,
       "all_decrypted_flash_outside_app_and_2_crc_pairs_byte_identical":True,
       "preexisting_S_M_L_profile_measured_on_hardware":False,
       "may_require_new_companion_identity_FM822":True,
       "manufacturer_M_UPGRADE_physical_bank_preservation_not_proven":True,
       "hardware_access":False,"physical_writes":False,"flash_approved":False
    }

def build(explicit=None):
    parent=parent_fwsc(explicit)
    src,native,elf,report=genuine_b167()
    candidate,details=package(parent,native)
    dest=DEST/("fwsc-"+NEW_FWSC_SHA)
    need(not any(p.is_symlink() for p in (DEST,DEST.parent,dest)),
         "output review folder contains unsafe symlink")
    dest.mkdir(parents=True,exist_ok=True)
    payload=(json.dumps(details,indent=2,sort_keys=True)+"\n").encode()
    for path,data in ((dest/FWSC_NAME,candidate),(dest/REVIEW_NAME,payload)):
        need(not path.is_symlink(),"existing output symlink")
        if path.exists():
            need(path.is_file() and path.read_bytes()==data,
                 "existing B169 review output changed, do not overwrite")
        else:base.safe_write(path,data)
    zipped=io.BytesIO()
    with zipfile.ZipFile(zipped,"w",compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(FWSC_NAME,candidate)
        z.writestr(REVIEW_NAME,payload)
    archive=DEST/ZIP_NAME
    need(not archive.is_symlink(),"existing review ZIP is symlink")
    if archive.exists():
        with zipfile.ZipFile(archive) as z:
            need(z.namelist()==[FWSC_NAME,REVIEW_NAME] and
                 z.read(FWSC_NAME)==candidate and
                 z.read(REVIEW_NAME)==payload,
                 "existing ZIP differs from authenticated expected FM822 candidate")
    else:base.safe_write(archive,zipped.getvalue())
    print("PASS B169 EXACT FM821 -> FM822 PROFILER PACKAGE; REVIEW ONLY — NO FLASH")
    print("FWSC SHA256:",NEW_FWSC_SHA)
    print("OUTPUT:",archive.relative_to(ROOT))
    print("NO FWSC APPROVAL / NO DEVICE / NO USB / NO MIDI / NO M-UPGRADE")
    return details

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--package-review-only",action="store_true")
    p.add_argument("--parent-fwsc",type=Path,default=None)
    a=p.parse_args(argv)
    if not a.package_review_only:
        p.error("must choose --package-review-only; no flash mode exists")
    try:
        build(a.parent_fwsc)
        return 0
    except (Stop,ValueError,TypeError,OSError,KeyError,RuntimeError,
            ImportError,zipfile.BadZipFile) as e:
        print("STOP:",e,file=sys.stderr)
        return 1
if __name__=="__main__":
    raise SystemExit(main())
