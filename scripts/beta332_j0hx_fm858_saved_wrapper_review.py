#!/usr/bin/env python3
"""B332 — immutable B331 J0HX join-wait native app into SAVED FM857 FWSC.

CRITICAL: review-only package. It is NOT a flashable-approved firmware.
Requires exact original B317, B326, B327, B331 owner ZIP evidence. First
reproduce the independently accepted B317 and B327 FM858 wrappers BYTE FOR
BYTE, then package the B331 J0HX final native application and reopen/verify.

This changes only bytes in the SAVED FM857 image; it does NOT read or
preserve the user's live bespoke FM857 physical NOR, private project journal
or factory calibration. No USB/MIDI, no bootloader and no on-device writes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
import zipfile

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta315_fm858_timer_fwsc_candidate_review as b315
import beta327_fm858_b326_fwsc_saved_wrapper_review as b327

BUILD=ROOT/"hardware/ac791n/build"
INPUTS={
    "b317":("B317_HEX_TIMER_COMPACT_FM858_FWSC_REVIEW_ONLY.zip",
            "ae46fa6a1023eff0420dd4070ce8709cdb5670175b4363454802526c56124ae5"),
    "b326":("B326_B323_GAIN_B317_C0HX_COMPACT_NATIVE_EMULATOR_REVIEW_ONLY.zip",
            "327183a2917350d20a0232a621727995735cd14fab2dad7dbe5e310c0fa7c2ec"),
    "b327":("B327_B326_GAIN_C0HX_FM858_FWSC_REVIEW_ONLY.zip",
            "25025e16e7b4224ca9cc8a6bea5cb4fe735d28b316d5b00360f96fc8aced7f1c"),
    "b331":("B331_NATIVE_B323_GAIN_J0HX_JOIN_WAIT_EMULATOR_REVIEW_ONLY.zip",
            "cfdd36b693f01aef958b9ef135aeb2fa1033187b513a165de5b0c6c1dcef00f3"),
}
B331_NATIVE_NAME="B331_J0HX_JOIN_WAIT_APP_REVIEW_ONLY_DO_NOT_FLASH.bin"
B331_NATIVE_SHA="f4435749617addc582e17a00009515844b3ba47449cac8a57d51a35a4a425c39"
B331_NATIVE_BYTES=185096
B332_FWSC_NAME="B332_FM858_J0HX_JOIN_WAIT_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
B332_FWSC_SHA="eda9557d897fb8753c8eec334408357db2c4b5a96e2fce1924b1a0668bfb45e0"
OUTPUT="B332_B331_J0HX_FM858_SAVED_WRAPPER_REVIEW_ONLY.zip"
MAX_FM857_ORIGINAL_EXE=185180

def sha(blob:bytes)->str:return hashlib.sha256(blob).hexdigest()
def need(ok:bool,reason:str)->None:
    if not ok:raise ValueError("STOP B332: "+reason)
def locate(label:str,explicit:pathlib.Path|None=None)->pathlib.Path:
    name,digest=INPUTS[label]
    def is_exact(p:pathlib.Path)->bool:
        return (p.is_file() and not p.is_symlink() and
                0<p.stat().st_size<20_000_000 and sha(p.read_bytes())==digest)
    if explicit is not None:
        need(is_exact(explicit),"explicit SHA-pinned "+label+" ZIP mismatched")
        return explicit
    for folder in (BUILD,pathlib.Path.home()/"Downloads",pathlib.Path("/mnt/data")):
        for candidate in [folder/name]:
            if is_exact(candidate):return candidate
    for candidate in sorted(BUILD.glob("B3*/"+name)):
        if is_exact(candidate):return candidate
    raise ValueError("STOP B332 exact "+label+" ZIP unavailable")
def safezip(path:pathlib.Path)->zipfile.ZipFile:
    z=zipfile.ZipFile(path)
    names=z.namelist()
    need(z.testzip() is None and len(names)==len(set(names)) and
         all(n and not n.startswith("/") and ".." not in n.split("/") and
             "\\" not in n for n in names),
         "damaged/duplicate/path-traversal member in "+path.name)
    return z
def assemble(z317,z326,z327,z331):
    # b327.generate itself rewraps B317 original app against saved FM857,
    # checks exact accepted B317 firmware SHA and byte-for-byte contents,
    # then rewraps actual B326 app and checks the exact B327 FWSC SHA.
    second_positive_fwsc,second_receipt=b327.generate(z317,z326)
    need(sha(second_positive_fwsc)==b327.B327_FWSC_SHA and
         second_positive_fwsc==z327.read(b327.B327_FWSC) and
         second_receipt["original_B317_FWSC_reproduced_bit_exact"] is True,
         "B317/B327 two positive control FWSC packages did not reproduce")
    old=b327.inputs(z317)
    need(sha(old["parent"])==b315.B304_FWSC_SHA,
         "saved original FM857 firmware source SHA drift")
    r=json.loads(z331.read("receipt.json"))
    need(r["guards_pass"] is True and r["native_compiled"] is True and
         r["emulator_cases_passed"]==9 and
         r["emulator_matches_B313_B323_B326_45_fields_each"] is True and
         r["cpu1_digest_fault_first_failure"]==6 and
         r["no_FWSC"] is True and
         r["flash_approved"] is False and
         r["hardware_trial_approved"] is False and
         r["adaptive_second_voice_enabled"] is False and
         r["original_20_byte_transport_link"] is True and
         r["cpu1_mailbox_64byte_aligned"] is True and
         r["native_static_free_ram_bytes"]==5856,
         "accepted B331 full native nine-case/CPU1 ABI evidence changed")
    app=z331.read(B331_NATIVE_NAME)
    need(len(app)==B331_NATIVE_BYTES and sha(app)==B331_NATIVE_SHA and
         sha(app)==r["candidate_native_app_sha256"] and
         app==z331.read("B313_TIMER_PROBE_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin") and
         len(app)<=MAX_FM857_ORIGINAL_EXE and
         app.count(b"FM-1_994")==2 and app.count(b"J0HX")==1 and
         app.count(b"C0HX")==0,
         "B331 final J0HX app not authenticated / executable size exceeds cap")
    # DO NOT use the legacy B314_REBASED_APP...bin from original owner B331
    # ZIP: it is a pre-final nine-redirect intermediate with two non-direct
    # FMUS calls. Only the final B331-named app passed the emulator.
    fwsc,report=b315.package(app,old,app_bytes=B331_NATIVE_BYTES)
    need(sha(fwsc)==B332_FWSC_SHA and len(fwsc)==699956,
         "B332 wrapped FM858 expected immutable output SHA/size changed")
    need(report.get("decoded_flash_changes_only_app_and_two_jlfs_crcs") is True and
         report.get("seven_nonflash_ufw_members_byte_identical") is True and
         report.get("protected_jlfs_descriptors_byte_identical") is True and
         report.get("fwsc_outer_and_inner_crcs_valid") is True and
         report.get("flash_approved") is False,
         "saved FM857 protected-region/CRC validation incomplete")
    parent_plain=old["old"]
    _,outer=b315.codec.parse(fwsc,b315.VERSION)
    fresh=b315.codec.decrypt_flash(outer[0]["raw"])
    unchanged=parent_plain[b315.APP+B331_NATIVE_BYTES:]
    need(fresh[b315.APP+B331_NATIVE_BYTES:]==unchanged and
         fresh[b315.FIRST_BANK:]==parent_plain[b315.FIRST_BANK:] and
         len(parent_plain[b315.APP+B331_NATIVE_BYTES:
                          b315.APP+MAX_FM857_ORIGINAL_EXE])==84,
         "original 84-byte occupied code suffix or saved NOR banks modified")
    allowed=set(range(b315.APP,b315.APP+B331_NATIVE_BYTES))
    allowed.update(range(0x4000,0x4004))
    allowed.update(range(0x4020,0x4024))
    diffs={i for i,(x,y) in enumerate(zip(parent_plain,fresh)) if x!=y}
    need(diffs<=allowed and len(diffs)>100000,"unknown decoded flash modification")
    header_changes={i for i in diffs if i<b315.APP}
    need(len(header_changes)==8,"JLFS two CRC/header words changed unexpectedly")
    # Correct the generic B315 reporting labels: B332 is NOT sourced from
    # the historical B314 native parent or B304 ZIP input.
    for stale in ("source_native_b314_sha256",
                  "source_owner_b314_zip_sha256",
                  "source_fm857_b304_zip_sha256"):
        report.pop(stale,None)
    report.update(
        status="PASS B332 SAVED FM857 J0HX FM858 WRAPPER / STRICT REVIEW ONLY",
        accepted_B317_zip_sha256=INPUTS["b317"][1],
        accepted_B326_zip_sha256=INPUTS["b326"][1],
        accepted_B327_zip_sha256=INPUTS["b327"][1],
        accepted_B331_zip_sha256=INPUTS["b331"][1],
        B331_final_native_app_sha256=B331_NATIVE_SHA,
        B332_FM858_candidate_fwsc_sha256=B332_FWSC_SHA,
        original_B317_FWSC_reproduced_byte_exact=True,
        original_B327_FWSC_reproduced_byte_exact=True,
        saved_original_FM857_occupied_executable_headroom=84,
        original_84byte_suffix_preserved_sha256=sha(
            parent_plain[b315.APP+B331_NATIVE_BYTES:
                         b315.APP+MAX_FM857_ORIGINAL_EXE]),
        changed_decoded_flash_bytes_outside_approved_regions=0,
        original_B331_legacy_B314_named_app_is_not_final=True,
        manufacturer_VM_overlaps_custom_song_journal=True,
        current_physical_1MiB_NOR_readback_proven=False,
        physical_restore_or_rollback_tested=False,
        hardware_join_wait_measured=False,
        raw_TIMER_calibrated=False,
        audio_crackling_eliminated_proven=False,
        adaptive_second_voice_enabled=False,
        firmware_generated=True,
        flash_approved=False,
        hardware_trial_approved=False,
        device_access=False,
    )
    return fwsc,report
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for label in INPUTS:
        p.add_argument("--"+label+"-zip",type=pathlib.Path)
    p.add_argument("--out",type=pathlib.Path)
    args=p.parse_args()
    paths={k:locate(k,getattr(args,k+"_zip")) for k in INPUTS}
    with safezip(paths["b317"]) as z317, \
         safezip(paths["b326"]) as z326, \
         safezip(paths["b327"]) as z327, \
         safezip(paths["b331"]) as z331:
        fwsc,receipt=assemble(z317,z326,z327,z331)
    output=args.out or BUILD/OUTPUT
    output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("README_STRICT_DO_NOT_FLASH.txt",
          "B332 saved-FM857 J0HX join-wait FM858 FWSC REVIEW ONLY.\n"
          "DO NOT FLASH / DO NOT USE M-UPGRADE OR M-FLASHER.\n"
          "Live custom FM857 physical NOR was not read back. The user's\n"
          "factory calibration, song journal and interrupted-update recovery\n"
          "are not proven preserved by a saved-image simulation.\n"
          "No physical TIMER calibration or proof of audio speed improvement.\n")
        z.writestr("receipt.json",json.dumps(receipt,sort_keys=True,indent=2)+"\n")
        z.writestr(B332_FWSC_NAME,fwsc)
    with zipfile.ZipFile(output) as z:
        need(z.testzip() is None and len(z.namelist())==3,
             "finished B332 review archive damaged")
    print(receipt["status"])
    print("FWSC SHA:",sha(fwsc))
    print("REVIEW ONLY / NO FLASH / NO DEVICE ACCESS")
    print("OUTPUT:",output)
if __name__=="__main__":main()
