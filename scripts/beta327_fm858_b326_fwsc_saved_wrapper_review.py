#!/usr/bin/env python3
"""B327 review-only wrapper: exact B326 native APP + saved FM857 FM858 FWSC.

Offline output is NOT flash-approved; no USB, MIDI, M-UPGRADE or physical NOR.
First reproduce the accepted B317 FM858 package byte-for-byte from its
unmodified B317 native code and exact FM857 parent FWSC. Then wrap B326.
Never infer physical custom NOR/project-journal preservation from saved FWSC.
"""
from __future__ import annotations
import argparse,hashlib,json,sys,traceback,zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta315_fm858_timer_fwsc_candidate_review as b315

B317="B317_HEX_TIMER_COMPACT_FM858_FWSC_REVIEW_ONLY.zip"
B317_SHA="ae46fa6a1023eff0420dd4070ce8709cdb5670175b4363454802526c56124ae5"
B326="B326_B323_GAIN_B317_C0HX_COMPACT_NATIVE_EMULATOR_REVIEW_ONLY.zip"
B326_SHA="327183a2917350d20a0232a621727995735cd14fab2dad7dbe5e310c0fa7c2ec"
B317_FWSC="FM858_B317_HEX_TIMER_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
B317_FWSC_SHA="9adec1c0e9fba31ba700a2ec035b5f879e739152c6f2cbfda3e8bef076a45a57"
B317_NATIVE="B316_COMPACT_NATIVE_REVIEW_ONLY_DO_NOT_FLASH.bin"
B317_NATIVE_SHA="67729a30b2313c0401e0e22cc3a1a7cc8f342034ab891f7cf5d9a268e36502f2"
B326_NATIVE="B326_GAIN_C0HX_COMPACT_APP_REVIEW_ONLY_DO_NOT_FLASH.bin"
B326_NATIVE_SHA="e84cc0b02ee298da13c80732342ab8336eb02ed63c4482b852362f6ee1b8cc7f"
B327_FWSC="B327_FM858_B326_GAIN_C0HX_WRAPPED_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
B327_FWSC_SHA="038e0745b1d79bd58b29fd1f0613812125fef612e0a16752d6cc11154f7465a4"
OUTPUT="B327_B326_GAIN_C0HX_FM858_FWSC_REVIEW_ONLY.zip"
FM857="FM857_ACCEPTED_ORIGINAL_DO_NOT_FLASH.fwsc"
FM854="FM854_HISTORICAL_ROLLBACK_DO_NOT_FLASH.fwsc"
NATIVE_BYTES=185128
FM857_OCCUPIED=185180
def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def need(ok:bool,msg:str):
    if not ok:raise ValueError("STOP B327: "+msg)
def locate(name,digest,explicit=None)->Path:
    dirs=[b315.BUILD,Path.home()/"Downloads",Path("/mnt/data")]
    paths=([explicit] if explicit is not None else [] )+[p/name for p in dirs]
    paths+=sorted(b315.BUILD.glob("B3*/"+name))
    for p in paths:
        if (p is not None and p.is_file() and not p.is_symlink() and
            0<p.stat().st_size<20_000_000 and sha(p.read_bytes())==digest):return p
    raise ValueError("STOP B327 expected exact owner archive: "+name)
def inputs(z):
    fw=z.read(FM857);fallback=z.read(FM854)
    need(sha(fw)==b315.B304_FWSC_SHA and len(fw)==699956,
         "original exact saved FM857 file changed")
    need(sha(fallback)==b315.FM854_SHA and len(fallback)==699956,
         "exact historical fallback FM854 missing")
    logical,members=b315.codec.parse(fw,b315.PARENT_VERSION)
    need(len(members)==8 and
         [x["name"] for x in members]==
         ["flash.bin","info.log","USR","isd_config.ini","ota.bin",
          "script.ver","blimit.bin","tail.bin"],
         "UFW member names/order drift")
    old=b315.codec.decrypt_flash(members[0]["raw"])
    need(b315.codec.encrypt_flash(old)==members[0]["raw"] and
         len(old)==b315.FLASH_LEN,"FM857 encrypted FLASH lossless roundtrip")
    rows=[b315.codec.jlfs(old,0x4000+i*32) for i in range(7)]
    need([row["name"] for row in rows]==
         ["app_area_head","app.bin","cfg_tool.bin","VM","PRCT","BTIF","USR"],
         "original protected JLFS descriptors changed")
    need(rows[0]["length"]==0x8e25b and
         rows[1]["offset"]==0x120 and rows[1]["length"]==b315.APP_SLOT and
         rows[3]["offset"]==b315.FLASH_LEN and rows[3]["length"]==0x56000,
         "saved FM857 VM/bank boundaries drift")
    need(b315.codec.crc(old[b315.APP:b315.APP_END])==rows[1]["data_crc"] and
         b315.codec.crc(old[0x4020:b315.AREA_END])==rows[0]["data_crc"],
         "original saved JLFS CRCs invalid")
    original=old[b315.APP:b315.APP+b315.B304_NATIVE_CODE_BYTES]
    need(len(original)==FM857_OCCUPIED and
         sha(original)==b315.B304_NATIVE_CODE_SHA and
         original.count(b315.PARENT_VERSION.encode())==2,
         "original accepted FM857 program contents drift")
    need(NATIVE_BYTES<FM857_OCCUPIED and
         b315.APP+NATIVE_BYTES+4096<b315.FIRST_BANK,
         "candidate would overrun original occupied executable or sound banks")
    return dict(parent=fw,rollback=fallback,logical=logical,members=members,
                old=old,rows=rows)

def generate(z317:zipfile.ZipFile,z326:zipfile.ZipFile):
    expected=json.loads(z317.read("receipt.json"))
    need(expected.get("guards_pass") is True and
         expected.get("chosen_variant")=="oz_hex_directfmus_launch" and
         expected.get("candidate_app_bytes")==NATIVE_BYTES and
         expected.get("flash_approved") is False,
         "accepted B317 source changed")
    accepted=json.loads(z326.read("receipt.json"))
    need(accepted.get("guards_pass") is True and
         accepted.get("emulator_cases_passed")==9 and
         accepted.get("musical_hashes_match_B313_and_B323")==45 and
         accepted.get("candidate_app_bytes")==NATIVE_BYTES and
         accepted.get("adaptive_second_voice_enabled") is False and
         accepted.get("firmware_generated") is False and
         accepted.get("flash_approved") is False,
         "B326 native musical preflight incomplete")
    data=inputs(z317)
    oldnative=z317.read(B317_NATIVE)
    need(sha(oldnative)==B317_NATIVE_SHA,"original B317 native app drift")
    oldfw,oldreport=b315.package(oldnative,data,app_bytes=NATIVE_BYTES)
    need(sha(oldfw)==B317_FWSC_SHA and oldfw==z317.read(B317_FWSC),
         "original B317 firmware cannot be reproduced BYTE-FOR-BYTE; STOP")
    native=z326.read(B326_NATIVE)
    need(sha(native)==B326_NATIVE_SHA and
         native==z326.read("B314_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin"),
         "B326 native app is not independently accepted")
    fw,report=b315.package(native,data,app_bytes=NATIVE_BYTES)
    need(sha(fw)==B327_FWSC_SHA and fw!=oldfw,
         "B327 new FM858 product hash changed unexpectedly")
    old_plain=data["old"];new_logical,new_members=b315.codec.parse(fw,b315.VERSION)
    new_plain=b315.codec.decrypt_flash(new_members[0]["raw"])
    need(new_plain[b315.APP+NATIVE_BYTES:]==
         old_plain[b315.APP+NATIVE_BYTES:] and
         new_plain[b315.FIRST_BANK:]==old_plain[b315.FIRST_BANK:],
         "FM857 saved original executable suffix, bank or journal overwritten")
    need(all(new_members[i]==data["members"][i] for i in range(1,8)),
         "UFW nonflash source member changed")
    first_nonff=old_plain[b315.APP+NATIVE_BYTES:b315.APP+FM857_OCCUPIED]
    # B315 is a general-purpose accepted wrapper, but its original provenance
    # fields refer to a *different* B314 experiment. Avoid presenting them
    # as though the B327 selected native source came from B314.
    for stale in ("source_native_b314_sha256",
                  "source_owner_b314_zip_sha256",
                  "source_fm857_b304_zip_sha256"):
        report.pop(stale,None)
    report.update(status=
        "PASS B327 ORIGINAL B317 BIT-EXACT REPRODUCTION + B326 MIXER C0HX SAVED FM857 FWSC REVIEW ONLY",
        B317_archive_sha256=B317_SHA,B326_archive_sha256=B326_SHA,
        new_B327_candidate_fwsc_sha256=B327_FWSC_SHA,
        original_B317_FWSC_reproduced_bit_exact=True,
        original_saved_FM857_executable_nonblank_52byte_suffix_sha256=sha(first_nonff),
        saved_FM857_executable_headroom_bytes=FM857_OCCUPIED-NATIVE_BYTES,
        actual_user_hardware_NOR_bank_readback_verified=False,
        physical_restore_verified=False,
        manufacturer_VM_overlaps_journal=True,
        adaptive_second_voice_enabled=False,
        hardware_timer_calibrated=False,
        device_access=False,firmware_generated=True,
        flash_approved=False,hardware_trial_approved=False)
    return fw,report
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--b317-zip",type=Path)
    p.add_argument("--b326-zip",type=Path)
    p.add_argument("--out",type=Path)
    args=p.parse_args()
    path317=locate(B317,B317_SHA,args.b317_zip)
    path326=locate(B326,B326_SHA,args.b326_zip)
    with b315.safezip(path317) as z317,b315.safezip(path326) as z326:
        firmware,receipt=generate(z317,z326)
    out=args.out or b315.BUILD/OUTPUT
    out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("README_STRICT_REVIEW_ONLY_DO_NOT_FLASH.txt",
             "B327 exact offline rewrapped B326 32bit mixer with B317 C0HX.\\n"
             "NO hardware approval, NO physical NOR readback; NOT FOR M-UPGRADE.\\n"
             "Saved FM857 source is NOT the user's current device flash data.\\n"
             "Use only after independent recovery + explicit hardware approval.\\n")
        z.writestr("receipt.json",json.dumps(receipt,sort_keys=True,indent=2)+"\n")
        z.writestr(B327_FWSC,firmware)
    with zipfile.ZipFile(out) as z:
        need(z.testzip() is None and len(z.namelist())==3,
             "B327 final review archive CRC/manifest")
    print(receipt["status"])
    print("B317 POSITIVE CONTROL REWRAP BYTE-EXACT PASS")
    print("B327 FWSC SHA:",sha(firmware))
    print("REVIEW ONLY / NO FLASH / NO DEVICE ACCESS")
    print("UPLOAD:",out)
if __name__=="__main__":main()
