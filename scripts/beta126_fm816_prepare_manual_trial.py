#!/usr/bin/env python3
"""Prepare exact owner-reviewed FM816 physical trial files (NO FLASH).

An opt-in local-only staging helper. The source FWSC remains the independently
verified FM816 package; this program *copies bytes* and never changes
firmware instructions, USB/NOR state, files inside installed Mac .app bundles
or the original confirmed FM814 rollback/4-bank archives.

For experimental FM816 app-tail writes, intermediate JLFS CRCs are invalid.
A cut in power or a failed device write may leave the FM-1 UNBOOTABLE.
No independent bootloader recovery has been proved. A source/build PREVIEW
or a staged bundle does not authorise flashing/writing.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta126_fm816_independent_preflight as independent
import beta126_fm816_drum_writer as writer
import beta124_fm814_prepare_manual_trial as previous
import beta124_fm814_distinct_identity as fm814
import install_beta126_fm816_full_companion as installer
import bboy_beta126_drum_plan as plan

DEST=ROOT/"hardware/ac791n/build/beta126_fm816_manual_trial"
FWSC_SHA="059ed626b03004e5e3bef67d9cfa5c3f4c9f99655b1e28cd7607c0f29a5cf840"
FM814_SHA=previous.VERIFIED_FM814_SHA
STATIC_BANK_SHA=fm814.BBD1_SHA
FWSC_SOURCE=ROOT/writer.OUTPUT/writer.FIRMWARE
TRIAL_FWSC="FM816_OnePad_Drum_Writer_MANUAL_TRIAL_CANDIDATE.fwsc"
GOOD_FWSC="FM814_Known_Good_ROLLBACK.fwsc"
OLDER_FWSC="FM812_Previous_ROLLBACK.fwsc"
ORIGINAL_KIT="FM812_Drums_Pad01_Edited.bbdk"
SNARE_KIT="FM812_Drums_Pad02_Edited.bbdk"
SOUND_DIR="FM812_PreTrial_Four_Bank_Backup"
MANIFEST="FM816_Manual_Trial_SHA256_Manifest.json"
INSTRUCTIONS="FM816_TRIAL_README.txt"
SNARE=Path.home()/"Documents/FM1 B-Boy/Drum Kits"/SNARE_KIT

class Stop(RuntimeError):pass
def need(ok,reason):
    if not ok:raise Stop("STOP FM816 manual trial: "+reason)
def sha(data):return hashlib.sha256(data).hexdigest()

def _checked(path,expected,max_bytes=8_000_000):
    path=Path(path).expanduser()
    need(path.is_file() and not path.is_symlink() and
         0<path.stat().st_size<=max_bytes,
         "missing/unsafe/oversized file: "+str(path))
    raw=path.read_bytes()
    need(sha(raw)==expected,"source SHA differs: "+str(path))
    return raw

def _copy(src,dst,expected,max_bytes=8_000_000):
    data=_checked(src,expected,max_bytes)
    need(not dst.exists() and not dst.is_symlink(),
         "existing output must never be overwritten: "+str(dst))
    with dst.open("xb") as out:
        out.write(data);out.flush();os.fsync(out.fileno())
    need(_checked(dst,expected,max_bytes)==data,
         "staged copy readback differs: "+str(dst))
    return {"sha256":expected,"bytes":len(data)}

def audit(snare=SNARE):
    report=independent.check(ROOT) # Rechecks exact actual FM814/FM816 packages
    need(report["candidate_fm816_sha256"]==FWSC_SHA and
         report["working_fm814_sha256"]==FM814_SHA and
         report["unchanged_custom_kick_BBD1_sha256"]==STATIC_BANK_SHA and
         report["both_JLFS_CRCs_valid"] is True and
         report["hardware_writer_verified"] is False,
         "FM816 native/UFW/drum bundle differs from owner-reviewed result")
    need(previous.verify(previous.DEST),
         "original FM814 manual trial and four physical backups not valid")
    # Exact inherited full Companion install remains immutable; the
    # older standalone 1.2.4 app is NOT required.
    parent,new,metadata,tab,modules=installer.inspect()
    need(new.is_dir() and installer.verify(new,metadata,tab,modules),
         "complete Beta 1.2.6 Companion was not independently verified")
    kit=Path(snare).expanduser()
    prepared=plan.prepare(FWSC_SOURCE,kit,2)
    need(prepared.key==2 and
         [s.index for s in prepared.modified]==[17,18,0,1] and
         all(s.expected_old_crc!=s.expected_new_crc
             for s in prepared.modified) and
         prepared.proof["crc16_unchanged"] is True and
         prepared.proof["power_loss_atomic"] is False,
         "prepared snare no longer matches exact one-pad FM816 offline preview")
    return {
        "stage":"BBOY-FM816-ONE-PAD-CONTROLLED-TRIAL-V1",
        "physical_key":2,
        "reviewed_fm816_sha256":FWSC_SHA,
        "known_good_fm814_sha256":FM814_SHA,
        "baseline_custom_kick_bbd1_sha256":STATIC_BANK_SHA,
        "snare_kit_sha256":sha(_checked(kit,sha(kit.read_bytes()),1_000_000)),
        "affected_physical_sectors":[hex(s.address) for s in prepared.modified],
        "protected_15_other_drums":True,
        "firmware_identity":"FM-1_816",
        "app_tail_writer_power_cut_recovery_proven":False,
        "stock_rom_mode_available_proven":False,
        "automatic_firmware_flash_performed":False,
        "device_access":False,
        "physical_write_performed":False,
        "flash_approval_granted":False
    }

def prepare(target=DEST,snare=SNARE):
    target=Path(target).expanduser()
    need(not target.exists() and not target.is_symlink() and
         target.parent.is_dir() and not target.parent.is_symlink() and
         str(target.resolve()).startswith(
             str((ROOT/"hardware/ac791n/build").resolve())+"/"),
         "must select a NEW folder under the ignored firmware build directory")
    result=audit(snare)
    prev=previous.DEST
    backup=prev/previous.SOUNDS
    sources={
        TRIAL_FWSC:(FWSC_SOURCE,FWSC_SHA),
        GOOD_FWSC:(prev/previous.FW_FILE,FM814_SHA),
        OLDER_FWSC:(prev/previous.RECOVERY_FILE,fm814.FM812_SHA),
        ORIGINAL_KIT:(prev/previous.KIT_FILE,
                      sha((prev/previous.KIT_FILE).read_bytes())),
        SNARE_KIT:(Path(snare).expanduser(),result["snare_kit_sha256"]),
        SOUND_DIR+"/manifest.json":(
            backup/"manifest.json",sha((backup/"manifest.json").read_bytes())),
    }
    for name,expected in previous.previous.PRE_TRIAL_HASHES.items():
        sources[SOUND_DIR+"/"+name]=(backup/name,expected)
    staging=Path(tempfile.mkdtemp(prefix=".fm816-trial-",dir=target.parent))
    try:
        (staging/SOUND_DIR).mkdir()
        files={}
        for name,(src,expected) in sources.items():
            files[name]=_copy(src,staging/name,expected)
        readme=(
            "FM816 — EXPERIMENTAL MANUAL FIRMWARE TRIAL / NO AUTOMATIC FLASH\n\n"
            "This folder contains exact SHA-verified bytes; its preparation\n"
            "DOES NOT GRANT PERMISSION TO FLASH. It is NOT a signed recovery\n"
            "image and is NOT evidence of a safe interrupted app write.\n\n"
            "POTENTIAL PERMANENT LOSS: a failed four-sector live snare swap\n"
            "can invalidate boot-time JLFS CRCs. The existing FM814 app\n"
            "did NOT respond to M-Flasher's ROM-download request, and\n"
            "independent recovery from a corrupt app has NOT been proved.\n\n"
            "First, review the exact FM816 image in this directory with\n"
            "the owner and obtain separate approval for the firmware trial.\n"
            "Use the familiar manufacturer M-UPGRADE only after approval.\n"
            "Do not run the drum-transfer button until FM816 has booted,\n"
            "its firmware identity and all restored sounds are verified,\n"
            "and a one-pad physical trial has been separately agreed.\n\n"
            "M-UPGRADE may invalidate independent A/B/C and DX7+Bass banks.\n"
            "All four archived physical sound-bank files are in "+SOUND_DIR+"/.\n"
            "The working FM814 firmware is "+GOOD_FWSC+".\n"
            "Retain FM814, the archive and this manifest off-device.\n"
            "No rollback from a nonbooting application is guaranteed.\n\n"
            "First planned one-pad replacement: physical 02 SNARE;\n"
            "raw physical 4KiB sectors 0x6B000, 0x6C000, 0x5A000, 0x5B000.\n"
            "Audio sectors go first, metadata sectors last. An interrupted\n"
            "sequence is NOT power-loss atomic even with final CRC neutral.\n")
        (staging/INSTRUCTIONS).write_text(readme,encoding="utf-8")
        files[INSTRUCTIONS]={"sha256":sha(readme.encode()),
                             "bytes":len(readme.encode())}
        result["files"]=files
        (staging/MANIFEST).write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
        need(not target.exists() and not target.is_symlink(),
             "target appeared while staging; refuse to overwrite")
        os.rename(staging,target)
    finally:
        if staging.exists():shutil.rmtree(staging,ignore_errors=True)
    verify(target)
    return target

def verify(target=DEST):
    target=Path(target).expanduser()
    need(target.is_dir() and not target.is_symlink(),
         "manual trial staging folder missing")
    entry=target/MANIFEST
    need(entry.is_file() and not entry.is_symlink(),"manifest missing")
    meta=json.loads(entry.read_text(encoding="utf-8"))
    need(meta.get("stage")=="BBOY-FM816-ONE-PAD-CONTROLLED-TRIAL-V1" and
         meta.get("reviewed_fm816_sha256")==FWSC_SHA and
         meta.get("known_good_fm814_sha256")==FM814_SHA and
         meta.get("baseline_custom_kick_bbd1_sha256")==STATIC_BANK_SHA and
         meta.get("physical_key")==2 and
         meta.get("flash_approval_granted") is False and
         meta.get("device_access") is False and
         meta.get("automatic_firmware_flash_performed") is False and
         meta.get("physical_write_performed") is False and
         meta.get("affected_physical_sectors")==
         ["0x6b000","0x6c000","0x5a000","0x5b000"],
         "trial firmware/safety/sector manifest changed")
    expected={TRIAL_FWSC,GOOD_FWSC,OLDER_FWSC,ORIGINAL_KIT,SNARE_KIT,
              INSTRUCTIONS,SOUND_DIR+"/manifest.json",
              *[SOUND_DIR+"/"+x for x in previous.previous.PRE_TRIAL_HASHES]}
    files=meta.get("files")
    need(isinstance(files,dict) and set(files)==expected,
         "bundle lost a sound-bank backup or contains unexpected file")
    for name,info in files.items():
        need(isinstance(info,dict) and isinstance(info.get("sha256"),str)
             and isinstance(info.get("bytes"),int),
             "bad manifest entry "+name)
        need(len(_checked(target/name,info["sha256"]))==info["bytes"],
             "staged file size changed "+name)
    need(files[TRIAL_FWSC]["sha256"]==FWSC_SHA and
         files[GOOD_FWSC]["sha256"]==FM814_SHA and
         files[OLDER_FWSC]["sha256"]==fm814.FM812_SHA and
         files[SNARE_KIT]["sha256"]==meta["snare_kit_sha256"],
         "firmware/kit backup checksum altered")
    for name,value in previous.previous.PRE_TRIAL_HASHES.items():
        need(files[SOUND_DIR+"/"+name]["sha256"]==value,
             "archived bank SHA changed "+name)
    print("PASS: FM816 CONTROLLED MANUAL TRIAL BUNDLE SHA256 VERIFIED")
    print("FM816 trial CANDIDATE (NOT FLASH APPROVED):",target/TRIAL_FWSC)
    print("Known-good FM814 rollback:",target/GOOD_FWSC)
    print("All four bank archive:",target/SOUND_DIR)
    print("FIRST ONE-PAD TRIAL: 02 SNARE — 4 physically pinned sectors")
    print("NO DEVICE ACCESS / NO MIDI / NO NOR WRITES / NO M-UPGRADE")
    return True

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--prepare",action="store_true")
    mode.add_argument("--verify",action="store_true")
    p.add_argument("--snare",type=Path,default=SNARE)
    p.add_argument("--destination",type=Path,default=DEST)
    a=p.parse_args(argv)
    try:
        if a.check:
            report=audit(a.snare)
            print("PASS FM816 reviewed firmware+complete Companion+Pad02 offline trial inputs")
            print("Affected 4KiB sectors:",", ".join(report["affected_physical_sectors"]))
            print("NO DEVICE IO / NO FLASH APPROVAL")
        elif a.prepare:
            prepare(a.destination,a.snare)
        else:verify(a.destination)
        return 0
    except (Stop,RuntimeError,ValueError,OSError,ImportError,KeyError) as e:
        print("STOP FM816 trial bundle:",e,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
