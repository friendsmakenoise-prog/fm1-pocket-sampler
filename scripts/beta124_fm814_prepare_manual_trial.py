#!/usr/bin/env python3
"""FM814 manual firmware trial: stage exact reviewed files UNDER Git repo build/.

Unlike the earlier FM813 preparation (~/Documents/FM1 B-Boy), this
creates its *working* trial bundle inside the repo's existing
git-ignored hardware/ac791n/build directory, as owner requested.
Personal source sound backups remain in ~/Documents to avoid accidental
Git tracking or losing them with a deleted checkout.

NO USB / NO M-UPGRADE / NO NOR writer. Owner deliberately selects the
copy in the familiar manufacturer's updater ONLY after checking
the independently reviewed FM814 candidate and recovery Companion.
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
import beta124_fm813_recovery_readiness as recovery
import beta124_fm813_prepare_manual_trial as previous
import beta124_fm814_independent_preflight as independent
import beta124_fm814_distinct_identity as version
import install_beta124_fm814_companion as installer

DEST=ROOT/"hardware/ac791n/build/beta124_fm814_manual_trial"
FRESH=previous.FRESH
KIT=previous.KIT
FW=version.OUT/version.FILENAME
# Pinned to actual independent Mac preflight, 7 Nov 2026.  A
# differently packaged candidate MUST NOT enter the manual trial.
VERIFIED_FM814_SHA="33df635e4c71dd8a661a7522165d9541a8081edd08abe0fe042abbfc55c3fad7"
ROLLBACK=previous.PARENT
FW_FILE="FM814_Custom_Kick_MANUAL_TRIAL.fwsc"
RECOVERY_FILE="FM812_Known_Good_ROLLBACK.fwsc"
KIT_FILE="FM812_Drums_Pad01_Edited.bbdk"
SOUNDS="FM812_PreTrial_Four_Bank_Backup"
README="MANUAL_TRIAL_README.txt"
MANIFEST="FM814_Trial_SHA256_Manifest.json"

class Stop(RuntimeError):pass
def need(condition,msg):
    if not condition:raise Stop("STOP FM814 trial stage: "+msg)
def sha(blob):return hashlib.sha256(blob).hexdigest()

def copy_verified(source,dest,expected,max_size=8_000_000):
    raw=previous.exact_file(source,expected,str(source),max_size)
    need(not dest.exists() and not dest.is_symlink(),
         "never overwrite an existing staged file: "+str(dest))
    with dest.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    need(previous.exact_file(dest,expected,"staged file",max_size)==raw,
         "staged copy differs")
    return {"bytes":len(raw),"sha256":expected}

def audit(fresh=FRESH,kit=KIT):
    bank=recovery.verify_backup(fresh)
    for name,digest in previous.PRE_TRIAL_HASHES.items():
        need(bank["banks"][name]["sha256"]==digest,
             "7 Nov four-bank physical snapshot hash drifted: "+name)
    custom=recovery.verify_one_kick_kit(
        kit,ROOT/"hardware/ac791n/reference/FM793_verified_source.c")
    need(custom["image_sha256"]==version.BBD1_SHA,
         "trial custom Kick kit changed from FM813 independently reviewed image")
    source,target,meta,changes=installer.identify(installer.SOURCE,installer.DEST)
    need(target.is_dir() and installer.verify(target,meta,changes),
         "separate FULL FM814 recovery Companion is not installed")
    result=independent.check(ROOT)
    fwsha=result["fm814_sha256"]
    need(fwsha==VERIFIED_FM814_SHA,
         "FM814 differs from owner's independently verified Mac FWSC SHA")
    need(result["app_tail_unchanged"] is True and
         result["original_roms_preserved"] is True and
         result["flash_approved"] is False and
         result["custom_image_sha256"]==version.BBD1_SHA,
         "FM814 UFW/JLFS/BBD1 independent review must pass")
    return fwsha

def build(target=DEST,fresh=FRESH,kit=KIT):
    target=Path(target).expanduser()
    need(target.parent.is_dir() and not target.parent.is_symlink() and
         not target.exists() and not target.is_symlink() and
         str(target.resolve()).startswith(
             str((ROOT/"hardware/ac791n/build").resolve())+"/"),
         "trial MUST be a new directory inside ignored hardware/ac791n/build/")
    fwsha=audit(fresh,kit)
    temp=Path(tempfile.mkdtemp(prefix=".fm814-manual-trial-",dir=target.parent))
    try:
        files={}
        files[FW_FILE]=copy_verified(FW,temp/FW_FILE,fwsha)
        files[RECOVERY_FILE]=copy_verified(
            ROLLBACK,temp/RECOVERY_FILE,version.FM812_SHA)
        kitsha=sha(Path(kit).read_bytes())
        files[KIT_FILE]=copy_verified(kit,temp/KIT_FILE,kitsha,1_000_000)
        backup=temp/SOUNDS
        backup.mkdir()
        previous_manifest=Path(fresh)/"manifest.json"
        msha=sha(previous_manifest.read_bytes())
        files[SOUNDS+"/manifest.json"]=copy_verified(
            previous_manifest,backup/"manifest.json",msha,20_000)
        for name,digest in previous.PRE_TRIAL_HASHES.items():
            files[SOUNDS+"/"+name]=copy_verified(
                Path(fresh)/name,backup/name,digest,100_000)
        notes=(
           "FM814 — MANUAL manufacturer M-UPGRADE trial of STATIC Kick01\n\n"
           "IMPORTANT: This tool DOES NOT FLASH OR WRITE TO FM-1.\n"
           "The custom Kick is packed into firmware app.bin; do NOT try\n"
           "a live drum-bank update, which invalidates JLFS checksums.\n\n"
           "Before manual install:\n"
           "1. Copy this whole folder to a SEPARATE disk and verify its hashes.\n"
           "2. Export/back up any independent project/patch settings that\n"
           "   are NOT among the four A/B/C and DX7+Bass sound-bank files.\n"
           "3. Close Companion/DAW MIDI apps; keep FM-1 power and USB stable.\n"
           "4. Select ONLY "+FW_FILE+" in the familiar manufacturer M-UPGRADE.\n"
           "5. No manual erase, forced reflash or interrupted updater.\n\n"
           "After boot, FIRST check identity FM-1_814, custom Kick pad 01,\n"
           "other 15 factory drums; then sequencer/FX/projects and A/B/C,\n"
           "50 DX7 and 10 Bass voices. Assume successful M-UPGRADE wipes\n"
           "all FOUR sound banks, as the owner previously observed.\n"
           "If absent, explicitly restore each verified bank with the\n"
           "FULL separate FM814 Companion and readback/reboot validation.\n\n"
           "If FM814 fails, STOP and capture the error before trying an\n"
           "unreviewed recovery method. The exact known-good FM812 firmware\n"
           "and 4-bank physical backup are in this folder. M-UPGRADE may\n"
           "refuse old identities/downgrades; FM812 rollback is NOT proven\n"
           "from FM814. Confirm a supported recovery route first.\n")
        p=temp/README
        p.write_text(notes,encoding="utf-8")
        files[README]={"bytes":p.stat().st_size,"sha256":sha(p.read_bytes())}
        report={
          "schema":"BBOY-FM814-MANUAL-TRIAL-V1",
          "identity":"FM-1_814","fm814_sha256":fwsha,
          "fm813_parent_sha256":version.OLD_SHA,
          "fm812_rollback_sha256":version.FM812_SHA,
          "custom_kick_image_sha256":version.BBD1_SHA,
          "full_fm814_recovery_companion":str(installer.DEST),
          "physical_snapshot_folder":str(fresh),
          "backup_is_double_read":True,
          "automatic_flash_performed":False,
          "physical_device_access":False,
          "notes":"Owner must operate M-UPGRADE; expect full 4-bank restore",
          "files":files,
        }
        (temp/MANIFEST).write_text(json.dumps(report,indent=2)+"\n")
        need(not target.exists() and not target.is_symlink(),
             "target appeared while staging; no-overwrite")
        os.rename(temp,target)
    finally:
        if temp.exists():shutil.rmtree(temp,ignore_errors=True)
    print("PASS: FM814 MANUAL TRIAL FILES STAGED INSIDE GIT-IGNORED BUILD")
    print("Selected M-UPGRADE firmware:",target/FW_FILE)
    print("Reviewed FM814 SHA256:",fwsha)
    print("Known-good FM812 rollback:",target/RECOVERY_FILE)
    print("Fresh four-bank restore archive:",target/SOUNDS)
    print("NO DEVICE ACCESS / NO FIRMWARE FLASH / NO NOR WRITES")
    return target

def verify(target=DEST):
    folder=Path(target).expanduser()
    need(folder.is_dir() and not folder.is_symlink(),
         "FM814 staged manual trial directory missing")
    p=folder/MANIFEST
    need(p.is_file() and not p.is_symlink(),"trial checksum manifest missing")
    report=json.loads(p.read_text(encoding="utf-8"))
    need(report.get("schema")=="BBOY-FM814-MANUAL-TRIAL-V1" and
         report.get("identity")=="FM-1_814" and
         report.get("fm813_parent_sha256")==version.OLD_SHA and
         report.get("fm812_rollback_sha256")==version.FM812_SHA and
         report.get("custom_kick_image_sha256")==version.BBD1_SHA and
         report.get("automatic_flash_performed") is False and
         report.get("physical_device_access") is False and
         report.get("backup_is_double_read") is True,
         "FM814 pinned identity, snapshot or no-write metadata altered")
    expected={FW_FILE,RECOVERY_FILE,KIT_FILE,README,
              *[SOUNDS+"/"+name for name in ("manifest.json",*previous.PRE_TRIAL_HASHES)]}
    files=report.get("files")
    need(isinstance(files,dict) and set(files)==expected,
         "FM814 manual bundle file inventory changed")
    need(isinstance(report.get("fm814_sha256"),str) and
         len(report["fm814_sha256"])==64,
         "FM814 package SHA missing")
    for name,meta in files.items():
        need(isinstance(meta,dict) and
             isinstance(meta.get("bytes"),int) and
             isinstance(meta.get("sha256"),str),
             "staged file manifest invalid "+name)
        data=previous.exact_file(folder/name,meta["sha256"],name)
        need(len(data)==meta["bytes"],"staged file size drift: "+name)
    need(report["fm814_sha256"]==VERIFIED_FM814_SHA,
         "manual bundle FM814 SHA differs from verified Mac preflight")
    need(files[FW_FILE]["sha256"]==report["fm814_sha256"] and
         files[RECOVERY_FILE]["sha256"]==version.FM812_SHA and
         all(files[SOUNDS+"/"+name]["sha256"]==digest
             for name,digest in previous.PRE_TRIAL_HASHES.items()),
         "staged firmware/rollback/sound banks changed from audited inputs")
    print("PASS: FM814 COMPLETE LOCAL MANUAL TRIAL SHA VERIFIED")
    print("Firmware:",folder/FW_FILE)
    print("FM814 SHA256:",report["fm814_sha256"])
    print("NO FIRMWARE FLASH / NO DEVICE WRITES")
    return True

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    modes=ap.add_mutually_exclusive_group(required=True)
    modes.add_argument("--prepare",action="store_true")
    modes.add_argument("--verify",action="store_true")
    ap.add_argument("--destination",type=Path,default=DEST)
    ns=ap.parse_args(argv)
    try:
        if ns.prepare:
            build(ns.destination)
            verify(ns.destination)
        else:
            verify(ns.destination)
        return 0
    except (Stop,RuntimeError,ValueError,KeyError,OSError,ImportError) as exc:
        print("STOP FM814 MANUAL TRIAL:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
