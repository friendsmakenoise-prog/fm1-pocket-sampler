#!/usr/bin/env python3
"""B315 FM858 CPU0 peak-TIMER diagnostic FWSC — OFFLINE REVIEW ONLY.

Use *only* byte-exact previously accepted B314 overlay/emulator ZIP and B304
FM857 firmware-wrapper ZIP. Repack native B314 program to distinct FM-1_858
identity, preserving the exact provided FM857 wrapper's non-app bytes and
every protected UFW/JLFS/ROM sound sector. Reopen independently with B294
decoder and reject any unexpected changed byte or CRC. NEVER FLASH.
This is not a backup of current DEVICE NOR banks, projects or journal.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import sys
import tempfile
import traceback
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import stageaz_fwsc as codec
import beta294_fm854_fwsc_wrapper_native_dryrun as independent

BUILD=ROOT/"hardware/ac791n/build"
B314_NAME="B314_OWNER_VISIBLE_TIMER_NATIVE_EMULATOR_REVIEW_ONLY.zip"
B314_SHA="cf02b5b73a1d80ef832093848df5445fadf68923ba689aa9f1148777eae2784e"
B304_NAME="B304_FM857_FAST_DRUM_FWSC_CANDIDATE_REVIEW_ONLY.zip"
B304_SHA="e5882a3896187f5b31af5fa562f99321c61a53298227abaa33dc1e41430afd48"
B304_FWSC_NAME="FM857_B304_FAST_DRUM_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
B304_FWSC_SHA="dbad28f39c761d91a1595b673f323ad6c08b79b64fac119410ba2596c63ea5c2"
B304_NATIVE_CODE_SHA="af5761a33b90e69d6eb26734d98b42f46e3e3380edf2af6616c15b5911dd8279"
B304_NATIVE_CODE_BYTES=185180
FM854_NAME="FM854_EXACT_ROLLBACK_DO_NOT_FLASH.fwsc"
FM854_SHA="6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf"
B314_APP_NAME="B314_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin"
B314_APP_SHA="31fdf5640117b1aa5291557f23225e924649eb8f97b058580c4f26c755e451ca"
B314_APP_BYTES=185368
B313_PARENT_SHA="e615a4f60435548b6190b8148f862c2cace57a1dd7e71317c983540ad9c8079e"
VERSION="FM-1_858"
PARENT_VERSION="FM-1_857"
PLACEHOLDER=b"FM-1_994"
APP=0x4120
APP_SLOT=0x8dfbc
APP_END=APP+APP_SLOT
AREA_END=0x4000+0x8e25b
FIRST_BANK=0x5a000
FLASH_LEN=0x93000
OUTPUT="B315_FM858_TIMER_DIAGNOSTIC_FWSC_CANDIDATE_REVIEW_ONLY.zip"
FWSC_NAME="FM858_B315_CPU0_TIMER_REVIEW_ONLY_DO_NOT_FLASH.fwsc"

def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def need(ok:bool,msg:str):
    if not ok:raise ValueError("STOP B315: "+msg)
def locate(name,digest,specified=None):
    paths=([specified] if specified is not None else
           [BUILD/name,Path.home()/"Downloads"/name]+
           sorted(BUILD.glob("B304*/"+name))+
           sorted(BUILD.glob("B314*/"+name))+
           sorted(BUILD.glob("B3*/"+name))+
           sorted(BUILD.glob("B3*/*/"+name)))
    for p in paths:
        if p and p.is_file() and not p.is_symlink() and 0<p.stat().st_size<20_000_000:
            if sha(p.read_bytes())==digest:return p
    raise ValueError("STOP B315: missing exact SHA-pinned "+name+"; supply explicit ZIP path")
def safezip(path):
    z=zipfile.ZipFile(path)
    names=z.namelist()
    need(z.testzip() is None and len(names)==len(set(names)) and
         all(n and not n.startswith("/") and ".." not in n.split("/") for n in names),
         "unsafe or damaged ZIP "+path.name)
    return z
def native_input(z:zipfile.ZipFile)->bytes:
    r=json.loads(z.read("receipt.json"))
    for key,expect in (
       ("guards_pass",True),("native_overlay_compiled",True),
       ("emulator_cases_passed",9),
       ("all_nine_audio_voice_drum_gain_state_hashes_match_b313",True),
       ("native_original_elf_unchanged",True),
       ("original_cpu1_mailbox_64byte_aligned",True),
       ("original_20_byte_link_unchanged",True),
       ("hooks_exact",9),("original_static_free_ram",5856),
       ("firmware_generated",False),("flash_approved",False),
       ("adaptive_second_voice_enabled",False)):
        need(r.get(key)==expect,"B314 source acceptance drift: "+key)
    app=z.read(B314_APP_NAME)
    need(len(app)==B314_APP_BYTES and sha(app)==B314_APP_SHA and
         r.get("rebased_app_sha256")==B314_APP_SHA and
         r.get("native_parent_sha256")==B313_PARENT_SHA and
         r.get("rebased_app_bytes")==B314_APP_BYTES and
         app.count(PLACEHOLDER)==2 and VERSION.encode() not in app and
         PARENT_VERSION.encode() not in app and
         APP+B314_APP_BYTES+4096<FIRST_BANK,
         "B314 exact unlabelled native program/identity/bank margin")
    parent=z.read("B313_NATIVE_PARENT_UNCHANGED_REVIEW_ONLY.bin")
    need(sha(parent)==B313_PARENT_SHA and len(parent)==182360,
         "B314 native parent/CPU1 ABI pin")
    hooks=json.loads(z.read("b314_nine_hooks.json"))
    need(len(hooks)==9 and len({x["address"] for x in hooks})==9,
         "B314 nine-call evidence missing")
    inner=z.read("B314_NINE_CASE_NATIVE_EMULATOR_REVIEW_ONLY.zip")
    with zipfile.ZipFile(__import__("io").BytesIO(inner)) as i:
        need(i.testzip() is None,"B314 inner emulator evidence damaged")
        receipt=json.loads(i.read("receipt.json"))
        need(receipt.get("guards_pass") is True and
             receipt.get("emulator_cases_passed")==9 and
             receipt.get("exact_app_sha256")==B314_APP_SHA and
             len(receipt.get("cases",[]))==9 and
             all(c.get("case_pass") is True for c in receipt["cases"]),
             "B314 native emulator acceptance incomplete")
    return app
def parent_inputs(z:zipfile.ZipFile,candidate_app_bytes:int=B314_APP_BYTES):
    r=json.loads(z.read("receipt.json"))
    need(r.get("guards_pass") is True and
         r.get("candidate_version")==PARENT_VERSION and
         r.get("candidate_fwsc_sha256")==B304_FWSC_SHA and
         r.get("candidate_fwsc_bytes")==699956 and
         r.get("decrypted_flash_changed_regions_only_app_and_crc") is True and
         r.get("seven_nonflash_ufw_members_byte_identical") is True and
         r.get("flash_approved") is False,
         "B304 authenticated FM857 package receipt drift")
    parent=z.read(B304_FWSC_NAME)
    rollback=z.read(FM854_NAME)
    need(len(parent)==699956 and sha(parent)==B304_FWSC_SHA and
         sha(rollback)==FM854_SHA,
         "FM857 and historical FM854 firmware source SHA drift")
    logical,members=codec.parse(parent,PARENT_VERSION)
    need(len(members)==8 and members[0]["name"]=="flash.bin" and
         members[0]["length"]==FLASH_LEN,
         "FM857 UFW geometry not original")
    old=codec.decrypt_flash(members[0]["raw"])
    need(len(old)==FLASH_LEN and
         codec.encrypt_flash(old)==members[0]["raw"],
         "FM857 lossless SFC decode/encrypt roundtrip")
    expected=["app_area_head","app.bin","cfg_tool.bin","VM","PRCT","BTIF","USR"]
    rows=[codec.jlfs(old,0x4000+i*32) for i in range(7)]
    need([r["name"] for r in rows]==expected and
         rows[0]["length"]==0x8e25b and
         rows[1]["offset"]==0x120 and rows[1]["length"]==APP_SLOT and
         rows[3]["offset"]==FLASH_LEN and rows[3]["length"]==0x56000,
         "FM857 protected JLFS descriptor/VM geometry drift")
    need(codec.crc(old[APP:APP_END])==rows[1]["data_crc"] and
         codec.crc(old[0x4020:AREA_END])==rows[0]["data_crc"],
         "FM857 original firmware JLFS application CRC failure")
    need(old[APP:APP+B304_NATIVE_CODE_BYTES].count(PARENT_VERSION.encode())==2
         and sha(old[APP:APP+B304_NATIVE_CODE_BYTES])==B304_NATIVE_CODE_SHA,
         "B305 independently verified original FM857 executable drift")
    # Critical: any byte beyond FM857's original 185180-byte executable
    # must be *genuinely blank FF*. A shorter compact B316 app does not
    # consume any additional suffix bytes and must not assume they are FF.
    need(182360<=candidate_app_bytes<=APP_SLOT and
         APP+candidate_app_bytes+4096<FIRST_BANK,
         "candidate executable length/protected bank geometry")
    extra=old[APP+B304_NATIVE_CODE_BYTES:APP+candidate_app_bytes]
    if candidate_app_bytes>B304_NATIVE_CODE_BYTES:
        need(len(extra)==candidate_app_bytes-B304_NATIVE_CODE_BYTES and
             all(b==0xff for b in extra),
             "B315 would overwrite nonblank existing FM857 app suffix bytes")
    return dict(parent=parent,rollback=rollback,logical=logical,
                members=members,old=old,rows=rows)
def relabel(native:bytes,app_bytes:int=B314_APP_BYTES)->bytes:
    need(isinstance(native,bytes) and len(native)==app_bytes and
         native.count(PLACEHOLDER)==2 and
         native.count(PARENT_VERSION.encode())==0 and
         native.count(VERSION.encode())==0,
         "native input is not exactly FM-1_994 marked B314 review app")
    code=native.replace(PLACEHOLDER,VERSION.encode())
    need(len(code)==app_bytes and
         code.count(VERSION.encode())==2 and
         code.count(PLACEHOLDER)==0,"distinct FM858 identity relabel failed")
    return code
def package(native:bytes,inputs:dict,app_bytes:int=B314_APP_BYTES):
    code=relabel(native,app_bytes)
    need(182360<=app_bytes<=B314_APP_BYTES and
         APP+app_bytes+4096<FIRST_BANK,
         "compacted candidate executable geometry")
    need(all(key in inputs for key in ("parent","old","rollback","logical","members","rows")),
         "original FM857 decoded wrapper absent")
    old=inputs["old"]
    parent=inputs["parent"]
    logical=inputs["logical"]
    members=inputs["members"]
    need(isinstance(old,bytes) and len(old)==FLASH_LEN and
         isinstance(parent,bytes) and sha(parent)==B304_FWSC_SHA and
         isinstance(logical,bytes) and len(members)==8,
         "unauthenticated FM857 parent wrapper arguments")
    new=bytearray(old)
    new[APP:APP+app_bytes]=code
    codec.set_jlfs_crc(new,0x4020,new[APP:APP_END])
    codec.set_jlfs_crc(new,0x4000,new[0x4020:AREA_END])
    newplain=bytes(new)
    permitted=set(range(0x4000,0x4004))|set(range(0x4020,0x4024))
    permitted.update(range(APP,APP+app_bytes))
    changes=[i for i,(x,y) in enumerate(zip(old,newplain)) if x!=y]
    need(len(changes)>100000 and all(i in permitted for i in changes) and
         newplain[:0x4000]==old[:0x4000] and
         newplain[APP+app_bytes:]==old[APP+app_bytes:] and
         newplain[FIRST_BANK:]==old[FIRST_BANK:] and
         all(newplain[0x4000+i*32:0x4020+i*32]==
             old[0x4000+i*32:0x4020+i*32] for i in range(2,7)),
         "FM858 candidate touched non-app, user-bank, journal or JLFS descriptor bytes")
    enc=codec.encrypt_flash(newplain)
    fwsc=codec.rewrap(parent,logical,enc,VERSION)
    need(len(fwsc)==len(parent)==699956 and
         sha(fwsc)!=sha(parent),"outer FWSC build size/product drift")
    lo,mem=codec.parse(fwsc,VERSION)
    need(len(lo)==len(logical) and len(mem)==len(members)==8 and
         mem[0]["raw"]==enc,"FM858 UFW product/CRC parse drift")
    for j in range(1,8):
        need(mem[j]==members[j],"protected nonflash UFW member changed "+members[j]["name"])
    # The B294 decoder is independent of stageaz_fwsc's SFC parser.
    sfc=independent.decode_sfc(enc)
    need(sfc==newplain[0x4000:FLASH_LEN],
         "independent SFC decoder differs after FM858 wrap")
    jlfs,decoded_app=independent.decode_jlfs(sfc)
    need(decoded_app[:app_bytes]==code and
         decoded_app[app_bytes:]==old[APP+app_bytes:APP_END] and
         decoded_app.count(VERSION.encode())==2 and
         codec.crc(decoded_app)==jlfs[1]["crc16"] and
         sfc[FIRST_BANK-0x4000:]==old[FIRST_BANK:],
         "independent inner JLFS app/CRC, suffix or protected banks mismatch")
    report=dict(status="PASS B315 FM858 TIMER FWSC REVIEW-ONLY WRAPPER - NOT FLASH APPROVED",
       guards_pass=True,candidate_version=VERSION,
       candidate_fwsc_sha256=sha(fwsc),candidate_fwsc_bytes=len(fwsc),
       decoded_candidate_program_sha256=sha(code),
       source_native_b314_sha256=B314_APP_SHA,
       actual_repacked_native_sha256=sha(native),
       source_owner_b314_zip_sha256=B314_SHA,
       source_fm857_b304_zip_sha256=B304_SHA,
       exact_fm857_parent_sha256=B304_FWSC_SHA,
       exact_fm854_historical_rollback_sha256=FM854_SHA,
       candidate_app_bytes=app_bytes,
       candidate_firmware_wrapper_bytes=len(fwsc),
       existing_fm857_program_bytes=B304_NATIVE_CODE_BYTES,
       expanded_into_exact_FF_suffix_bytes=max(0,app_bytes-B304_NATIVE_CODE_BYTES),
       original_app_suffix_preserved_bytes=APP_SLOT-app_bytes,
       protected_first_bank_gap_bytes=FIRST_BANK-APP-app_bytes,
       seven_nonflash_ufw_members_byte_identical=True,
       protected_jlfs_descriptors_byte_identical=True,
       decoded_flash_changes_only_app_and_two_jlfs_crcs=True,
       fwsc_outer_and_inner_crcs_valid=True,
       hardware_timing_measured=False,hardware_crackle_fixed=False,
       current_physical_nor_banks_readback_verified=False,
       current_song_and_abc_sound_backups_restorable_verified=False,
       user_projects_preserved_by_firmware_alone=False,
       manufacturer_vm_overlaps_journal=True,
       companion_fm858_supported_verified=False,
       device_access=False,firmware_generated=True,
       flash_approved=False,hardware_trial_approved=False)
    return fwsc,report
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--b314-zip",type=Path)
    ap.add_argument("--b304-zip",type=Path)
    ap.add_argument("--preflight-only",action="store_true",
        help="Verify exact inputs only, construct no FWSC")
    args=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix="B315_FM858_FWSC_REVIEW_",dir=BUILD))
    receipt=dict(guards_pass=False,firmware_generated=False,flash_approved=False,
                 hardware_trial_approved=False,device_access=False,
                 status="STOP B315 incomplete")
    artifact=None
    sources=None
    try:
        b314_path=locate(B314_NAME,B314_SHA,args.b314_zip)
        b304_path=locate(B304_NAME,B304_SHA,args.b304_zip)
        with safezip(b314_path) as z:
            native=native_input(z)
        with safezip(b304_path) as z:
            sources=parent_inputs(z)
        if args.preflight_only:
            receipt.update(status="PASS B315 EXACT FM857 PARENT AND B314 SOURCE PREFLIGHT ONLY",
                           guards_pass=True,firmware_generated=False,
                           source_owner_b314_zip_sha256=B314_SHA,
                           source_fm857_b304_zip_sha256=B304_SHA,
                           flash_approved=False)
        else:
            artifact,receipt=package(native,sources)
    except (Exception,SystemExit) as exc:
        receipt["status"]="STOP B315: "+type(exc).__name__+": "+str(exc)
        receipt["guards_pass"]=False
        receipt["firmware_generated"]=False
        (out/"error_traceback.txt").write_text(traceback.format_exc())
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2,sort_keys=True)+"\n")
    (out/"README_DO_NOT_FLASH.txt").write_text(
       "B315 FM-1_858 CPU0 TIMER diagnostic REVIEW ONLY; NOT APPROVED TO FLASH.\n"
       "The B314 program has nine accepted native call hooks, unchanged CPU1\n"
       "mailbox/20-byte link/5,856B RAM and 9/9 emulator cases. The firmware\n"
       "wrapper preserves protected regions relative to THE SAVED FM857 FILE,\n"
       "not necessarily the device's customized A/B/C/drum/DX7 NOR sectors.\n"
       "FM857 is currently installed; FM858 Companion support is not yet\n"
       "certified. Save and independently verify CURRENT complete projects\n"
       "and sound banks plus FM857 and FM854 rollback before any hardware test.\n"
       "The manufacturer's VM descriptor overlaps the project journal.\n"
       "Do not run M-UPGRADE or send any firmware from this review ZIP.\n"
       "Independent offline B316 UFW/JLFS/CRC/recovery audit, Companion\n"
       "identity update and explicit owner consent to the exact FWSC SHA\n"
       "are mandatory before a separate physical hardware trial.\n")
    if artifact is not None and receipt.get("guards_pass"):
        (out/FWSC_NAME).write_bytes(artifact)
        (out/B304_FWSC_NAME).write_bytes(sources["parent"])
        (out/FM854_NAME).write_bytes(sources["rollback"])
    dest=out/OUTPUT
    with zipfile.ZipFile(dest,"w",zipfile.ZIP_DEFLATED) as z:
        for path in sorted(out.iterdir()):
            if path.is_file() and path!=dest:z.write(path,path.name)
    with zipfile.ZipFile(dest) as z:
        need(z.testzip() is None,"output review ZIP CRC")
    print(receipt["status"])
    print("UPLOAD:",dest)
    print("NO HARDWARE WRITES / REVIEW-ONLY FWSC / NEVER FLASH")
    return 0 if receipt.get("guards_pass") else 1
if __name__=="__main__":raise SystemExit(main())
