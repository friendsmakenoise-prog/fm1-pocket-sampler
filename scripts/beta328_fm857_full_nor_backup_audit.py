#!/usr/bin/env python3
"""B328 strict READ-ONLY verifier for two current FM857 whole-NOR 1MiB backups.

Never connects to USB, MIDI or M-Flasher; does not read hardware, erase NOR,
restore the device, enter DOWNLOAD MODE, install firmware or modify bootloader.
The user must SAVE TWO separately acquired M-Flasher full-flash .bin files,
with matching original .json metadata, before using this verifier.

Raw NOR contains private factory calibration/device identifiers. Keep both
full .bin files private; share the small JSON *audit receipt* first.
"""
from __future__ import annotations
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import stageaz_fwsc as fw

B317_NAME="B317_HEX_TIMER_COMPACT_FM858_FWSC_REVIEW_ONLY.zip"
B317_SHA="ae46fa6a1023eff0420dd4070ce8709cdb5670175b4363454802526c56124ae5"
FM857_MEMBER="FM857_ACCEPTED_ORIGINAL_DO_NOT_FLASH.fwsc"
FM857_SHA="dbad28f39c761d91a1595b673f323ad6c08b79b64fac119410ba2596c63ea5c2"
FM857_APP_SHA="af5761a33b90e69d6eb26734d98b42f46e3e3380edf2af6616c15b5911dd8279"
PROJECT_SHAS={
 "1f9f95369611c07470e7fb848817315b221bb80dcdfb183e35539e7047fbad1f",
 "d2d3398f9cf4c0f696fc789b6d608ab1a91bc0bed65c2dc25fd02200c5c9d3c1",
}
NOR_BYTES=1048576
CODE_BYTES=185180
APP=0x4120
APP_END=0x920dc
AREA_END=0x9225b
FIRST_BANK=0x5a000
BANK_END=0x92000
RANGES={
  "bootloader_and_config":(0x00000,0x04000),
  "firmware_and_JLFS":(0x04000,0x5a000),
  "drum_BBD1":(0x5a000,0x92000),
  "tail_after_JLFS_flash":(0x93000,0x100000),
  "project_journal_candidate":(0x97000,0x9b000),
  "sample_A_region":(0xa0000,0xb3000),
  "sample_B_region":(0xb3000,0xc6000),
  "sample_C_region":(0xc6000,0xd9000),
  "DX7_Bass_region":(0xd9000,0xdb000),
  "remaining_factory_user_tail":(0xdb000,0x100000),
}
class Stop(ValueError):pass
def need(ok:bool,why:str):
    if not ok:raise Stop("STOP B328: "+why)
def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def safe_file(path:Path,size:int|None=None)->bytes:
    need(path.is_file() and not path.is_symlink(),
         "missing file or symlink: "+str(path))
    if size is not None:
        need(path.stat().st_size==size,
             "expected exact "+str(size)+" bytes: "+str(path))
    data=path.read_bytes()
    if size is not None:
        need(len(data)==size,"file changed while reading: "+str(path))
    return data
def accepted_reference(b317:bytes)->tuple[bytes,bytes]:
    need(sha(b317)==B317_SHA,"accepted B317 ZIP SHA changed")
    with zipfile.ZipFile(io.BytesIO(b317)) as z:
        names=z.namelist()
        need(z.testzip() is None and len(names)==len(set(names)) and
             all(n and not n.startswith("/") and ".." not in n.split("/")
                     and "\\" not in n for n in names),
             "unsafe/damaged B317 archive")
        saved=z.read(FM857_MEMBER)
    need(len(saved)==699956 and sha(saved)==FM857_SHA,
         "exact saved FM857 recovery reference changed")
    _,rows=fw.parse(saved,"FM-1_857")
    need(len(rows)==8 and rows[0]["length"]==fw.FLASH,
         "saved FM857 source UFW geometry")
    plain=fw.decrypt_flash(rows[0]["raw"])
    need(sha(plain[APP:APP+CODE_BYTES])==FM857_APP_SHA,
         "saved FM857 executable original source drift")
    return saved,plain

def verify_bytes(first:bytes,second:bytes,saved_plain:bytes,
                 expected_drums:bytes|None=None,
                 expected_drum_raw:bytes|None=None)->dict:
    """Genuine filesystem content checks, not proof of two USB acquisitions."""
    need(len(first)==len(second)==NOR_BYTES,
         "two raw 1,048,576-byte NOR files required")
    need(first==second,
         "two whole-NOR files differ: NO physical backup consistency acceptance")
    need(len(saved_plain)==fw.FLASH,"original saved FM857 plaintext reference missing")
    need(first[:fw.FLASH]!=b"\xff"*fw.FLASH and
         first[:fw.FLASH]!=b"\0"*fw.FLASH,
         "blank/zero full-flash file is not a real accepted backup")
    plain=fw.decrypt_flash(first[:fw.FLASH])
    rows=[fw.jlfs(plain,0x4000+i*32) for i in range(7)]
    names=["app_area_head","app.bin","cfg_tool.bin","VM","PRCT","BTIF","USR"]
    need([r["name"] for r in rows]==names,
         "physical JLFS header names/header CRC changed")
    need(rows[0]["length"]==0x8e25b and
         rows[1]["offset"]==0x120 and
         rows[1]["length"]==APP_END-APP and
         rows[3]["offset"]==fw.FLASH and
         rows[3]["length"]==0x56000,
         "physical JLFS app/VM geometry changed")
    need(fw.crc(plain[APP:APP_END])==rows[1]["data_crc"] and
         fw.crc(plain[0x4020:AREA_END])==rows[0]["data_crc"],
         "physical JLFS APP and containing app-area CRC mismatch")
    current=plain[APP:APP+CODE_BYTES]
    need(current.count(b"FM-1_857")==2,
         "physical readback lacks exactly TWO FM-1_857 program markers")
    expected=saved_plain[APP:APP+CODE_BYTES]
    code_match=current==expected
    bank=plain[FIRST_BANK:BANK_END]
    need(len(bank)==229376,"physical drum bank must be 56 full sectors")
    bbd1_header=bank[:4]==b"BBD1"
    match_plain=None if expected_drums is None else bank==expected_drums
    match_raw=None if expected_drum_raw is None else first[FIRST_BANK:BANK_END]==expected_drum_raw
    hashes={name:dict(start=hex(a),end_exclusive=hex(b),
        bytes=b-a,sha256=sha(first[a:b]))
        for name,(a,b) in RANGES.items()}
    status=("PASS B328 DOUBLE WHOLE-NOR FILES / ORIGINAL FM857 PROGRAM MATCH"
       if code_match and bbd1_header and
          match_plain is not False and match_raw is not False else
       "HOLD B328 BACKUPS IDENTICAL BUT PHYSICAL FIRMWARE/DRUM REQUIRES REVIEW")
    return dict(status=status,full_chip_bytes=NOR_BYTES,
       physical_full_image_sha256=sha(first),
       two_saved_raw_files_byte_identical=True,
       two_independent_USB_read_sessions_proven_by_files_alone=False,
       physical_firmware_identity="FM-1_857",
       physical_jlfs_app_and_area_crc_valid=True,
       physical_app_matches_exact_saved_FM857=code_match,
       physical_app_sha256=sha(current),
       saved_FM857_app_sha256=sha(expected),
       current_physical_drum_BBD1_header_present=bbd1_header,
       current_physical_drum_sha256=sha(bank),
       current_physical_drum_matches_optional_complete_project=match_plain,
       current_physical_drum_ciphertext_matches_optional_complete_project=match_raw,
       raw_nor_region_sha256=hashes,
       physical_sample_A_B_C_and_DX7_exact_decoding_verified=False,
       physical_restore_executed=False,
       independent_bootloader_recovery_proven=False,
       device_flash_JEDEC_chip_ID_observed=False,
       backup_contains_private_device_calibration_and_identifiers=True,
       saved_FM857_fwsc_is_not_live_flash_backup=True,
       FM858_firmware_flash_approved=False,
       adaptive_cpu0_second_voice_enabled=False,
       actually_connected_to_USB=False,
       sent_MIDI_command=False,
       wrote_flash=False)

def locate_b317(specified:Path|None)->Path:
    if specified is not None:
        need(specified.is_file() and
             sha(safe_file(specified))==B317_SHA,"--b317-zip SHA mismatch")
        return specified
    dirs=[ROOT/"hardware/ac791n/build",Path.home()/"Downloads",
          Path.cwd(),Path("/mnt/data")]
    for root in dirs:
        candidates=[root/B317_NAME]
        if root.name=="build":candidates+=sorted(root.glob("B3*/"+B317_NAME))
        for p in candidates:
            if p.is_file() and not p.is_symlink() and sha(p.read_bytes())==B317_SHA:
                return p
    raise Stop("accepted original B317 ZIP not found; supply --b317-zip")

def main(argv=None)->int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--first",required=True,type=Path,
        help="first independently saved M-Flasher whole-NOR 1MiB .bin")
    p.add_argument("--second",required=True,type=Path,
        help="second independently saved M-Flasher whole-NOR 1MiB .bin")
    p.add_argument("--b317-zip",type=Path,
        help="original SHA-pinned B317 reference ZIP if outside build/Downloads")
    p.add_argument("--complete-project",type=Path,
        help="optional one of TWO SHA-pinned owner FM857 Complete Projects")
    p.add_argument("--out",type=Path,
        help="new JSON receipt filename; never overwrite existing file")
    opts=p.parse_args(argv)
    try:
        first=opts.first.expanduser()
        second=opts.second.expanduser()
        need(first.resolve()!=second.resolve() and
             not (first.exists() and second.exists() and first.samefile(second)),
             "not two independent files: same path, symlink or hardlink")
        one=safe_file(first,NOR_BYTES)
        two=safe_file(second,NOR_BYTES)
        saved,plain=accepted_reference(safe_file(locate_b317(opts.b317_zip)))
        drums=None;drum_raw=None
        if opts.complete_project is not None:
            proj=safe_file(opts.complete_project.expanduser())
            need(sha(proj) in PROJECT_SHAS,
                 "only two independently accepted FM857 Complete Projects supported")
            with zipfile.ZipFile(io.BytesIO(proj)) as z:
                need(z.testzip() is None,"Complete Project ZIP CRC")
                drums=z.read("sounds/drums.bbd1")
                drum_raw=z.read("sounds/drums_raw_encrypted.bin")
            need(len(drums)==len(drum_raw)==229376,
                 "backed-up drums physical/decrypted length changed")
        receipt=verify_bytes(one,two,plain,drums,drum_raw)
        receipt.update(
            accepted_B317_review_zip_sha256=B317_SHA,
            exact_saved_FM857_FWSC_sha256=sha(saved),
            first_raw_backup_name=first.name,
            second_raw_backup_name=second.name,
            expected_complete_project_used=opts.complete_project is not None)
        out=opts.out or Path("B328_FM857_PHYSICAL_DOUBLE_NOR_READ_ONLY_AUDIT.json")
        need(not out.is_symlink(),"receipt output is a symlink")
        with out.open("x",encoding="utf-8") as f:
            json.dump(receipt,f,indent=2,sort_keys=True);f.write("\n")
        print(receipt["status"])
        print("Full 1MiB SHA256:",receipt["physical_full_image_sha256"])
        print("AUDIT RECEIPT:",out)
        print("NO USB / NO MIDI / NO FLASH. KEEP FULL RAW BACKUPS PRIVATE.")
        return 0 if receipt["status"].startswith("PASS") else 2
    except (OSError,Stop,ValueError,KeyError,zipfile.BadZipFile) as exc:
        print("STOP B328:",exc,file=sys.stderr)
        return 1
if __name__=="__main__":raise SystemExit(main())
