#!/usr/bin/env python3
"""Stage the exact owner-approved FM813 MANUAL hardware trial (NO FLASH).

Only operates on local Mac files. Never runs M-UPGRADE, opens MIDI, erases
NOR, or modifies the reviewed original FWSC/working FM812 Companion.
Creates a new no-overwrite, checksum-verified local trial directory with:
 - byte-identical FM813 .fwsc (already independently package-reviewed)
 - byte-identical known-good FM812 rollback .fwsc
 - fresh physical double-read A/B/C and DX7+Bass archive
 - immutable SHA-256 manifest and cautious trial/rollback notes.

The owner separately operates the previously proven manufacturer M-UPGRADE
GUI and is responsible for recovering sound banks and power-cycle tests.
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
import beta124_fm813_independent_preflight as preflight

CANDIDATE=preflight.CANDIDATE
PARENT=preflight.FM812
KIT=Path.home()/"Documents/FM1 B-Boy/Drum Kits/FM812_Drums_Pad01_Edited.bbdk"
FRESH=Path.home()/("Documents/FM1 B-Boy/FM812_PostRestore_NOR_Backups/"
                   "FM812_NOR_20261107T101510247758Z")
DEST=Path.home()/"Documents/FM1 B-Boy/FM813_First_Hardware_Trial"
CANDIDATE_COPY="FM813_Custom_Kick_MANUAL_TRIAL.fwsc"
ROLLBACK_COPY="FM812_Known_Good_ROLLBACK.fwsc"
ORIGINAL_KIT_COPY="FM812_Drums_Pad01_Edited.bbdk"
BACKUP_DIR="FM812_PreTrial_Four_Bank_Backup"
FIRMWARE_SHA="061d6afb64590ef31a2f05eccaed27f9e2cab9c56476da9e37377e52afc0c162"
ROLLBACK_SHA="e62d47cb1456b1bee5dddda90947da79722d046e2bbff423e8d5b971655038aa"
BBD1_SHA="93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db"
PRE_TRIAL_HASHES={
    "A.ulaw":"46e92073fa42a1b2851534b64a6a6a2bda8907e939922cfbf3a52b01093ce4cc",
    "B.ulaw":"ec9e2b47fc571a18572e7f3610fb02a998932f63003081fdc692c8dff20af91a",
    "C.ulaw":"eca988e50b53abbcd1864a0ac254fe6f7413c0a4aa855f25e8802296ffa67e14",
    "dx7_bass_bank.bin":"094120696ccf1f4d92ba7e6c1dc21ffa84bfdab00153d0dde2a56051030465f0",
}

class Stop(RuntimeError):
    pass

def need(ok,msg):
    if not ok:
        raise Stop("STOP FM813 manual trial: "+msg)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def exact_file(path, expected, label, max_bytes=8_000_000):
    path=Path(path).expanduser()
    need(path.is_file() and not path.is_symlink() and
         0<path.stat().st_size<=max_bytes,
         label+" missing, symlinked or unexpectedly sized: "+str(path))
    data=path.read_bytes()
    need(sha(data)==expected,label+" SHA-256 mismatch")
    return data

def checked_copy(source,dest,expected,max_bytes=8_000_000):
    """Read + SHA-verify, write to NEW local file, fsync, readback verify."""
    data=exact_file(source,expected,str(source),max_bytes)
    dest=Path(dest)
    need(not dest.exists() and not dest.is_symlink(),
         "never overwrite a trial file: "+str(dest))
    with dest.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    need(exact_file(dest,expected,"staged trial file",max_bytes)==data,
         "staged file differs from original")
    return {"bytes":len(data),"sha256":expected}

def audit_inputs(fresh=FRESH,kit=KIT):
    """Validate physical snapshot, original kick, firmware and full Companion.

    Even after prior Mac passes this rechecks ORIGINAL source files before
    allowing a manual-trial copy; it does not read/modify the device.
    """
    fresh=Path(fresh).expanduser()
    kit=Path(kit).expanduser()
    contents=recovery.verify_backup(fresh)
    for name,digest in PRE_TRIAL_HASHES.items():
        need(contents["banks"][name]["sha256"]==digest,
             "fresh 7 Nov physical bank is not the approved content: "+name)
    kick=recovery.verify_one_kick_kit(
        kit,ROOT/"hardware/ac791n/reference/FM793_verified_source.c")
    need(kick["image_sha256"]==BBD1_SHA,
         "custom kick is not the pinned BBD1 image")
    companion=recovery.verify_full_recovery_companion()
    report=preflight.check(ROOT)
    need(report.get("fwsc_sha256")==FIRMWARE_SHA and
         report.get("parent_fm812_sha256")==ROLLBACK_SHA and
         report.get("drum_bank_sha256")==BBD1_SHA and
         report.get("flash_approved") is False and
         report.get("runtime_drum_write_enabled") is False,
         "trial firmware doesn't match previously reviewed FM813")
    exact_file(CANDIDATE,FIRMWARE_SHA,"FM813 independently reviewed FWSC")
    exact_file(PARENT,ROLLBACK_SHA,"FM812 known-good rollback FWSC")
    return {"backup":contents,"kick":kick,"companion":companion,"fw_report":report}

def prepare(target=DEST,fresh=FRESH,kit=KIT):
    """Stage exact trial copies to a NEW directory; never flash anything."""
    target=Path(target).expanduser()
    need(target.name and target.parent.is_dir() and
         not target.parent.is_symlink() and
         not target.exists() and not target.is_symlink(),
         "trial directory already exists, or destination parent is unsafe")
    audited=audit_inputs(fresh,kit)
    tmp=Path(tempfile.mkdtemp(prefix=".fm813-manual-trial-",dir=target.parent))
    try:
        files={}
        files[CANDIDATE_COPY]=checked_copy(
            CANDIDATE,tmp/CANDIDATE_COPY,FIRMWARE_SHA)
        files[ROLLBACK_COPY]=checked_copy(
            PARENT,tmp/ROLLBACK_COPY,ROLLBACK_SHA)
        kitsha=sha(Path(kit).read_bytes())
        files[ORIGINAL_KIT_COPY]=checked_copy(
            kit,tmp/ORIGINAL_KIT_COPY,kitsha,1_000_000)
        backup=tmp/BACKUP_DIR
        backup.mkdir()
        f=Path(fresh)
        manifestsha=sha((f/"manifest.json").read_bytes())
        files[BACKUP_DIR+"/manifest.json"]=checked_copy(
            f/"manifest.json",backup/"manifest.json",manifestsha,20_000)
        for name,expected in PRE_TRIAL_HASHES.items():
            files[BACKUP_DIR+"/"+name]=checked_copy(
                f/name,backup/name,expected,100_000)
        notes=(
            "FM813 FIRST MANUAL HARDWARE TRIAL — OWNER AUTHORIZED\n"
            "This bundle was assembled from independently audited original files.\n"
            "It does NOT install firmware or send any MIDI/USB/NOR writes.\n\n"
            "Before manual flashing:\n"
            "  1. Copy this entire folder to an external drive and compare hashes.\n"
            "  2. Disconnect Companion/audio apps from the FM-1 MIDI port.\n"
            "  3. Keep stable power and the manufacturer M-UPGRADE workflow.\n"
            "  4. Select ONLY "+CANDIDATE_COPY+" in your familiar firmware updater.\n"
            "  5. Do not interrupt flashing or disconnect while it is writing.\n\n"
            "After the device reboots:\n"
            "  1. Check display/boot and identity FM-1_813 before transferring.\n"
            "  2. Audition physical drum pad 01 custom Kick; compare another 15.\n"
            "  3. Test sequencer transport, patterns, FX and project Save/Load.\n"
            "  4. Check Sample A/B/C and 50 DX7 + 10 Bass sound bank playback.\n"
            "  5. If bank restore is needed, use COMPLETE FM813 Companion and\n"
            "     intentional per-bank transfer/readback, then power-cycle.\n"
            "  6. If boot or drum playback fails, revert using the exact FM812\n"
            "     known-good rollback FWSC and 4-bank backup in this folder.\n"
            "     Recovery assumes manufacturer M-UPGRADE can still be entered.\n\n"
            "IMPORTANT: The BBD1 bank is part of checksum-protected app.bin.\n"
            "This trial tests STATIC packaged Kick audio, NOT live pad writing.\n"
            "Original firmware packages and original backup are unchanged.\n"
        )
        n=tmp/"TRIAL_AND_ROLLBACK_README.txt"
        n.write_text(notes,encoding="utf-8")
        files[n.name]={"bytes":n.stat().st_size,"sha256":sha(n.read_bytes())}
        record={
            "schema":"BBOY-FM813-MANUAL-TRIAL-FILES-V1",
            "owner_approved_manual_trial":True,
            "no_flash_performed":True,
            "no_midi_or_usb_access":True,
            "source_backup":str(f),
            "full_recovery_companion":audited["companion"],
            "edited_physical_key":1,"edited_voice":7,
            "embedded_bbd1_sha256":BBD1_SHA,
            "fm813_firmware_sha256":FIRMWARE_SHA,
            "fm812_rollback_sha256":ROLLBACK_SHA,
            "files":files,
        }
        index=tmp/"TRIAL_FILES_SHA256.json"
        index.write_text(json.dumps(record,indent=2)+"\n",encoding="utf-8")
        for name,meta in files.items():
            exact_file(tmp/name,meta["sha256"],"final staged "+name)
        # No overwrite even if another process created the destination.
        need(not target.exists() and not target.is_symlink(),
             "destination appeared while staging")
        os.rename(tmp,target)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp,ignore_errors=True)
    print("PASS: OWNER-APPROVED FM813 MANUAL-TRIAL FILES STAGED")
    print("FIRMWARE FOR MANUAL M-UPGRADE:",target/CANDIDATE_COPY)
    print("FM813 SHA-256:",FIRMWARE_SHA)
    print("KNOWN-GOOD FM812 ROLLBACK:",target/ROLLBACK_COPY)
    print("FM812 SHA-256:",ROLLBACK_SHA)
    print("FRESH FOUR-BANK RESTORE ARCHIVE:",target/BACKUP_DIR)
    print("NEXT: external-drive copy + owner-operated firmware updater.")
    print("NO FLASH PERFORMED / NO DEVICE USB/MIDI/NOR WRITES")
    return target

def verify_staged(target=DEST):
    folder=Path(target).expanduser()
    need(folder.is_dir() and not folder.is_symlink(),
         "trial folder not found")
    recordpath=folder/"TRIAL_FILES_SHA256.json"
    need(recordpath.is_file() and not recordpath.is_symlink(),
         "trial SHA manifest missing")
    data=json.loads(recordpath.read_text(encoding="utf-8"))
    need(data.get("schema")=="BBOY-FM813-MANUAL-TRIAL-FILES-V1" and
         data.get("owner_approved_manual_trial") is True and
         data.get("no_flash_performed") is True and
         data.get("fm813_firmware_sha256")==FIRMWARE_SHA and
         data.get("fm812_rollback_sha256")==ROLLBACK_SHA and
         data.get("embedded_bbd1_sha256")==BBD1_SHA,
         "manual trial identity/approval metadata changed")
    files=data.get("files")
    need(isinstance(files,dict) and
         set(files)=={CANDIDATE_COPY,ROLLBACK_COPY,ORIGINAL_KIT_COPY,
              "TRIAL_AND_ROLLBACK_README.txt",
              *[BACKUP_DIR+"/"+name for name in ("manifest.json",*PRE_TRIAL_HASHES)]},
         "trial file inventory changed")
    for name,meta in files.items():
        need(isinstance(meta,dict) and
             meta.get("sha256") and isinstance(meta.get("bytes"),int),
             "invalid per-file trial manifest: "+name)
        src=folder/name
        raw=exact_file(src,meta["sha256"],name)
        need(len(raw)==meta["bytes"],
             "trial file length mismatch: "+name)
        if name.startswith(BACKUP_DIR+"/") and name.endswith(".bin"):
            need(sha(raw)==PRE_TRIAL_HASHES["dx7_bass_bank.bin"],
                 "truncated bank verification mismatch")
    print("PASS: FM813 MANUAL-TRIAL BUNDLE COPIES SHA-256 VERIFIED")
    print("Exact approved candidate:",folder/CANDIDATE_COPY)
    print("NO USB/NOR WRITES. Owner operates manufacturer M-UPGRADE separately.")
    return True

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    command=parser.add_mutually_exclusive_group(required=True)
    command.add_argument("--prepare",action="store_true")
    command.add_argument("--verify",action="store_true")
    parser.add_argument("--destination",type=Path,default=DEST)
    parser.add_argument("--backup-dir",type=Path,default=FRESH)
    parser.add_argument("--kit",type=Path,default=KIT)
    args=parser.parse_args(argv)
    try:
        if args.prepare:
            prepare(args.destination,args.backup_dir,args.kit)
            verify_staged(args.destination)
        else:
            verify_staged(args.destination)
        return 0
    except (Stop,RuntimeError,ValueError,KeyError,OSError,ImportError) as exc:
        print("STOP FM813 MANUAL TRIAL:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
