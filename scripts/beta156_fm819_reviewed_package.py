#!/usr/bin/env python3
"""B156 FM819: package exactly linked B155 into the owner-working FM818 FWSC.

READ-ONLY INPUTS; WRITES NEW FILES IN GIT-IGNORED BUILD ONLY.
No hardware, USB/MIDI, NOR, M-UPGRADE or firmware-flashing operation.

1. Verify the actual B155 Mac-linked C, binary and source/link receipt.
2. Independently authenticate the exact owner-working FM818 B153 FWSC,
   including live identity markers, linker SHA, BBD1 and JLFS geometry.
3. Replace only app code [APP, BASE), retag FM-1_994 -> FM-1_819,
   carry other flash bytes, boot/OTA and UFW members unchanged.
4. Recompute precisely the JLFS app/area and UFW flash checksums.
5. Emit SHA-addressed candidate, JSON manifest and ZIP for audit.
Never install before a matching COMPLETE FM819 Companion is verified.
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
import beta153_fm818_reviewed_package as b153
import beta155_fm819_fx_return_glow_review as b155
import beta124_fm814_distinct_identity as fm814
import beta124_fm813_readonly_drum_bridge as bridge
import beta126_fm816_drum_writer as original
import stageaz_fwsc as fw
import stagebe_package as be
import beta136_fm816_mpc_review as guard

OLD_ID=b"FM-1_818"
NEW_ID=b"FM-1_819"
UNLINKED_ID=b"FM-1_994"
OLD_FWSC_SHA="88b43a9c9794b5b931c65ef38733189bb8a0b25e01091c5f0d1499541391e039"
OLD_NATIVE_SHA="d23c8166e0b34b397edb14bbd1b5fcce686bf39d01958325db1f5d5b4e4ce097"
FWSC_BYTES=699956
SOURCE_SHA="657f56b55b6446bfd67130068a695f7945cd103ebc93c8eaa9bb62714f066ad8"
NATIVE_BYTES=346000
FREE_RAM=10896
BBD1_GAP=5968
SOURCE_DIR=b155.DEST/("source-"+SOURCE_SHA)
SOURCE_PATH=SOURCE_DIR/b155.SOURCE_NAME
LINK_PATH=SOURCE_DIR/original.LINKED
LINK_REPORT=SOURCE_DIR/"Beta155_FX_Glow_Link_Review.json"
FM818_FWSC=b153.DEST/("fwsc-"+OLD_FWSC_SHA)/b153.TRIAL_NAME
OLD_NATIVE_PATH=b153.LINK_PATH
DEST=ROOT/"hardware/ac791n/build/beta156_fm819_reviewed_package"
TRIAL_NAME="FM819_Beta156_FX_Return_Brighter_Glow_MANUAL_TRIAL_CANDIDATE.fwsc"
REPORT_NAME="Beta156_FM819_Reviewed_Package.json"


class Stop(RuntimeError):
    pass


def need(ok,msg):
    if not ok:
        raise Stop("STOP B156 FM819 reviewed package: "+msg)


def sha(blob):
    return guard.sha(blob)


def safe_read(path):
    path=Path(path)
    need(path.is_file() and not path.is_symlink(),
         "missing/unsafe reviewed input file: "+str(path))
    return path.read_bytes()


def linked_b155():
    """Pin the *actual* 346000-byte owner's JieLi native link and report."""
    need(not any(p.is_symlink() for p in (
         b155.DEST,SOURCE_DIR,SOURCE_PATH,LINK_PATH,LINK_REPORT)),
         "B155 link input contains a symlink")
    source=safe_read(SOURCE_PATH)
    native=safe_read(LINK_PATH)
    receipt=json.loads(safe_read(LINK_REPORT).decode("utf-8"))
    need(type(receipt) is dict and sha(source)==SOURCE_SHA and
         receipt.get("format")=="B155 FM819 FX RETURN + VISIBLE LED DIM REVIEW" and
         receipt.get("status")=="JIELI LINK PASS; EXPERIMENTAL REVIEW ONLY; NO FWSC" and
         receipt.get("source_sha256")==SOURCE_SHA and
         receipt.get("parent_fm818_source_sha256")==b155.B152_SOURCE_SHA and
         receipt.get("parent_fm818_native_sha256")==OLD_NATIVE_SHA and
         receipt.get("target_trial_identity")=="FM-1_819" and
         receipt.get("trial_glow_ns")==6000 and
         receipt.get("glow_same_fast_timer5_hz")==10000 and
         receipt.get("fx_short_cycle")==b155.PAGE_RETURN and
         receipt.get("global_fx_dim_landmark_on_non_home_non_seq") is True and
         receipt.get("flash_approved") is False and
         receipt.get("device_access") is False and
         receipt.get("physical_writes") is False,
         "B155 linked source provenance, FX/glow changes or no-flash state changed")
    need(len(native)==NATIVE_BYTES and len(native)%4==0 and
         native[:4]==bytes.fromhex("04818000") and
         receipt.get("native_sha256")==sha(native) and
         receipt.get("native_app_bytes")==NATIVE_BYTES and
         receipt.get("free_static_ram")==FREE_RAM and
         receipt.get("gap_to_BBD1")==BBD1_GAP and
         receipt.get("delta_native_bytes_vs_fm818")==80 and
         receipt.get("delta_free_ram_bytes_vs_fm818")==0 and
         receipt.get("delta_BBD1_gap_bytes_vs_fm818")==-80 and
         receipt.get("dim_irq_symbol_section") in (".bss",".data") and
         len(native)<=original.MAX_LINKED and
         original.BASE-original.APP-len(native)==BBD1_GAP and
         native.count(UNLINKED_ID)==2 and
         native.count(OLD_ID)==native.count(NEW_ID)==0 and
         native.count(original.MARK)==1 and
         native.count(bridge.BRIDGE_MARK)==1,
         "B155 linked native identity, memory or protected writer markers drifted")
    return source,native,receipt


def proven_fm818_parent():
    """Accept ONLY the earlier authenticated B153 FM818 package and native."""
    raw=safe_read(FM818_FWSC)
    old_native=safe_read(OLD_NATIVE_PATH)
    need(len(raw)==FWSC_BYTES and sha(raw)==OLD_FWSC_SHA and
         len(old_native)==b153.B152_NATIVE_BYTES and sha(old_native)==OLD_NATIVE_SHA and
         old_native.count(UNLINKED_ID)==2 and
         old_native.count(OLD_ID)==old_native.count(NEW_ID)==0,
         "FM818 owner-working firmware/native SHA or length does not match review")
    _,parts=fw.parse(raw,OLD_ID.decode("ascii"))
    need(len(parts)==8 and len(parts[0]["raw"])==fw.FLASH,
         "FM818 UFW 8-member FLASH geometry differs")
    plain=fw.decrypt_flash(parts[0]["raw"])
    before=old_native.replace(UNLINKED_ID,OLD_ID)
    need(plain[original.APP:original.APP+len(before)]==before and
         plain[original.APP+len(before):original.BASE]==
            b"\xff"*(original.BASE-original.APP-len(before)),
         "original working FM818 executable or FF gap has changed")
    need(sha(plain[original.BASE:original.BANK_END])==fm814.BBD1_SHA,
         "original owner-working 16-pad BBD1 sound bank changed")
    rows=be.section_rows(plain)
    need(rows["app"]["offset"]==original.APP-0x4000 and
         rows["app"]["length"]==original.END-original.APP and
         rows["cfg"]["offset"]==original.END-0x4000 and
         rows["vm"]["offset"]==0x93000 and
         rows["vm"]["length"]==0x56000 and
         fw.crc(plain[original.APP:original.END])==rows["app"]["data_crc"] and
         fw.crc(plain[0x4020:original.END+be.CFG_LEN])==rows["area"]["data_crc"],
         "FM818 parent JLFS shape or CRC differs from owner-tested original")
    return raw,parts,plain,rows,old_native


def splice_plain(plain,old_native,new_native):
    """Pure app-only swap. No read/write of a physical FM-1 device."""
    need(len(plain)==fw.FLASH,"old plaintext flash has changed geometry")
    need(old_native.count(UNLINKED_ID)==new_native.count(UNLINKED_ID)==2 and
         old_native.count(OLD_ID)==0 and new_native.count(NEW_ID)==0,
         "unretagged native identity markers missing")
    need(len(old_native)==b153.B152_NATIVE_BYTES and
         len(new_native)==NATIVE_BYTES and
         original.APP+len(new_native)<=original.BASE-original.LINK_GAP,
         "native app length/bank safety margin incompatible with FM819")
    before=old_native.replace(UNLINKED_ID,OLD_ID)
    after=new_native.replace(UNLINKED_ID,NEW_ID)
    need(plain[original.APP:original.APP+len(before)]==before and
         plain[original.APP+len(before):original.BASE]==
           b"\xff"*(original.BASE-original.APP-len(before)),
         "parent app or untouched 0xFF gap cannot be authenticated")
    result=bytearray(plain)
    result[original.APP:original.BASE]=(
        after+b"\xff"*(original.BASE-original.APP-len(after)))
    need(len(result)==fw.FLASH and
         result[:original.APP]==plain[:original.APP] and
         result[original.BASE:]==plain[original.BASE:] and
         result[original.APP:original.APP+len(after)]==after and
         result[original.APP+len(after):original.BASE]==b"\xff"*BBD1_GAP,
         "FM819 executable splice changed protected A/B/C, BBD1 or filesystem bytes")
    return bytes(result)


def package(old_fwsc,old_parts,old_plain,old_rows,old_native,new_native):
    """Recompute only the two expected JLFS header CRCs, then UFW flash."""
    image=bytearray(splice_plain(old_plain,old_native,new_native))
    fw.set_jlfs_crc(image,0x4020,image[original.APP:original.END])
    fw.set_jlfs_crc(image,0x4000,image[0x4020:original.END+be.CFG_LEN])
    modified=bytes(image)
    rows=be.section_rows(modified)
    need(all(rows[k][field]==old_rows[k][field]
             for k in ("area","app","cfg","vm")
             for field in ("offset","length")) and
         fw.crc(modified[original.APP:original.END])==rows["app"]["data_crc"] and
         fw.crc(modified[0x4020:original.END+be.CFG_LEN])==rows["area"]["data_crc"] and
         modified[:0x4000]==old_plain[:0x4000] and
         modified[0x4040:original.APP]==old_plain[0x4040:original.APP] and
         modified[original.BASE:]==old_plain[original.BASE:],
         "FM819 JLFS CRC/geometry or protected flash bytes changed")
    logical,_=fw.parse(old_fwsc,OLD_ID.decode("ascii"))
    raw=fw.rewrap(old_fwsc,logical,fw.encrypt_flash(modified),
                  NEW_ID.decode("ascii"))
    _,parts=fw.parse(raw,NEW_ID.decode("ascii"))
    decoded=fw.decrypt_flash(parts[0]["raw"])
    need(len(raw)==len(old_fwsc)==FWSC_BYTES and decoded==modified and
         [p["raw"] for p in parts[1:]]==
         [p["raw"] for p in old_parts[1:]] and
         sha(decoded[original.BASE:original.BANK_END])==fm814.BBD1_SHA and
         decoded[original.APP:original.APP+len(new_native)].count(NEW_ID)==2,
         "FM819 UFW checksum, readback, boot/OTA member or BBD1 bank mismatched")
    return raw


def build():
    source,native,link=linked_b155()
    old_fwsc,parts,plain,rows,old_native=proven_fm818_parent()
    candidate=package(old_fwsc,parts,plain,rows,old_native,native)
    digest=sha(candidate)
    output=DEST/("fwsc-"+digest)
    need(not any(x.is_symlink() for x in (DEST,DEST.parent,output)),
         "unsafe package review output folder")
    output.mkdir(parents=True,exist_ok=True)
    target=output/TRIAL_NAME
    guard.safe_write(target,candidate)
    report={
        "format":"B156 FM819 OFFLINE REVIEW; NOT FLASH APPROVED",
        "status":"FM819 CRC/SHA VERIFIED; FULL FM819 COMPANION REQUIRED",
        "identity":"FM-1_819",
        "source_b155_sha256":SOURCE_SHA,
        "native_b155_sha256":sha(native),
        "native_app_bytes":len(native),
        "free_static_ram":link["free_static_ram"],
        "gap_to_BBD1":link["gap_to_BBD1"],
        "glow_pulse_nanoseconds":6000,
        "fx_cycle":"MIXER > FX1 DELAY > FX2 CRUSH > DRUM",
        "parent_fm818_firmware_sha256":OLD_FWSC_SHA,
        "parent_b152_native_sha256":OLD_NATIVE_SHA,
        "preserved_bbd1_sha256":fm814.BBD1_SHA,
        "firmware_sha256":digest,
        "firmware_bytes":len(candidate),
        "candidate_fwsc":str(target.relative_to(ROOT)),
        "complete_companion_required_identity":"FM-1_819",
        "complete_companion_required_firmware_sha256":digest,
        "must_update_complete_companion_before_trial":True,
        "rollback_fm818_sha256":OLD_FWSC_SHA,
        "flash_approved":False,
        "device_access":False,
        "physical_writes":False,
        "owner_power_cut_stress":"deferred",
    }
    receipt=output/REPORT_NAME
    guard.safe_write(receipt,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
    # The ZIP is a convenient *review bundle* and is not an updater.
    zip_path=DEST/("fwsc-"+digest+".zip")
    buff=io.BytesIO()
    with zipfile.ZipFile(buff,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for name,data in (
           (TRIAL_NAME,candidate),
           (REPORT_NAME,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode())):
            info=zipfile.ZipInfo(name,(2026,11,15,0,0,0))
            info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o100644<<16
            z.writestr(info,data)
    zip_data=buff.getvalue()
    guard.safe_write(zip_path,zip_data)
    with zipfile.ZipFile(io.BytesIO(zip_data)) as z:
        need(z.namelist()==[TRIAL_NAME,REPORT_NAME] and
             z.read(TRIAL_NAME)==candidate and
             json.loads(z.read(REPORT_NAME))==report,
             "self-contained review ZIP failed independent readback")
    print("PASS B156 FM819 SHA/CRC VERIFIED PACKAGE — NOT FLASH APPROVED")
    print(" Source B155 SHA256:",SOURCE_SHA)
    print(" Linked native SHA256:",sha(native))
    print(" Original FM818 SHA256:",OLD_FWSC_SHA)
    print(" Candidate FM819 SHA256:",digest)
    print(" Candidate FWSC:",target.relative_to(ROOT))
    print(" REVIEW BUNDLE TO UPLOAD:",zip_path.relative_to(ROOT))
    print("HOLD FLASH: exact SHA-pinned COMPLETE FM819 Companion required first")
    print("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO FLASH")
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package",action="store_true",
                        help="explicitly generate offline reviewed FM819 package and ZIP")
    args=parser.parse_args(argv)
    if not args.package:
        parser.error("--package required; an ordinary source/link review never makes FWSC")
    try:
        build()
        return 0
    except (Stop,b153.Stop,guard.Stop,ValueError,RuntimeError,OSError,
            ImportError,TypeError,KeyError,zipfile.BadZipFile) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
