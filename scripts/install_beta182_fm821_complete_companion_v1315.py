#!/usr/bin/env python3
"""B182 REVIEW: clone installed complete signed B181 1.3.14 -> new 1.3.15.

Only add B182 1ms READ-only drum adapter + dedicated fixed completion UI,
and patch the ONE existing Crate RecoveryPanel import. Existing B181
A/B/C read-only 2ms, DX7/Bass, B179/B180 kit validators, every physical
writer/project/editor and all current/historical firmware assets remain
byte-for-byte identical. The original B181 1.3.14 may contain reviewed
pre-popup-fix B181 modules; source audit explicitly recognises only those
two pinned variants and validates full signed CodeResources/cache-only drift.

Never modify original app, device, bootloader or backup library. Never
overwrite an existing destination; only sign/verify a new app clone.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import os
from pathlib import Path
import plistlib
import shutil
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta181_fm821_complete_companion_v1314 as prior
import beta182_mac_b181_parent_seal_diagnostic as parent_seal

SOURCE=prior.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.15 FM821 Drum 1ms Read-Only Complete.app"
DISPLAY="B-Boy Companion Beta 1.3.15 FM821 Drum 1ms Read-Only Complete"
SUFFIX=".fm821drum1ms1315"
ENTRY=prior.ENTRY
OLD_IMPORT=prior.NEW_IMPORT
NEW_IMPORT="import bboy_beta182_fm821_backup_ui as recovery"
NEW_FILES=("bboy_beta182_fm821_drum_readonly.py",
           "bboy_beta182_fm821_backup_ui.py")

class Stop(RuntimeError):pass
def need(ok,msg):
    if not ok:raise Stop("STOP B182 complete Companion 1.3.15: "+msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def runtime(app):return prior.runtime(app)

def modules():
    out={}
    for name in NEW_FILES:
        path=ROOT/"companion"/name
        need(path.is_file() and not path.is_symlink(),
             "reviewed B182 read-only module missing: "+name)
        value=path.read_text(encoding="utf-8")
        ast.parse(value,filename=name)
        out[name]=value
    backend=out[NEW_FILES[0]]
    pane=out[NEW_FILES[1]]
    need(
        "import bboy_beta181_fm821_abc_readonly as previous" in backend and
        "POLL_SECONDS=0.001" in backend and
        "ORIGINAL_DRUM_POLL_SECONDS=0.002" in backend and
        "SCHEMA=\"BBOY-FM821-B182-DRUM-READONLY-1MS-V1\"" in backend and
        "op in (wire.CAPS,wire.READ)" in backend and
        "previous.read_sample(" in backend and
        "b179.dx7._read_bank" in backend and
        "previous.save_snapshot" in backend and
        "previous.verify_snapshot" in backend and
        "read_exchange(rx,tx,mido,wire.CAPS,nonce)" in backend and
        "physical_speedup_confirmed" in backend and
        "original_56_sector_double_read_preserved" in backend and
        "import bboy_beta181_fm821_backup_ui as previous" in pane and
        "import bboy_beta182_fm821_drum_readonly as profile" in pane and
        "class RecoveryPanel(previous.RecoveryPanel):" in pane and
        "def fm821_back_up(self):" in pane and
        "def fm821_poll(self):" in pane and
        "profile.read_connected(" in pane and
        "profile.save_snapshot(" in pane and
        "profile.verify_snapshot(" in pane and
        "folder/profile.REPORT_FILE" in pane,
        "B182 reviewed isolated read-only / completion UI design changed")
    return out

def inspect(source=SOURCE,dest=DEST):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink() and
         source!=dest and dest.suffix==".app" and
         dest.parent.is_dir() and not dest.parent.is_symlink() and
         not dest.exists() and not dest.is_symlink(),
         "original complete B181 app missing or B182 app destination unsafe")
    info=source/"Contents/Info.plist"
    need(info.is_file() and not info.is_symlink(),
         "original complete B181 Info.plist missing")
    meta=plistlib.loads(info.read_bytes())
    need(meta.get("CFBundleName")==prior.DISPLAY and
         meta.get("CFBundleDisplayName")==prior.DISPLAY and
         type(meta.get("CFBundleIdentifier")) is str and
         meta["CFBundleIdentifier"].endswith(prior.SUFFIX),
         "source is not the exact complete B181 1.3.14 app")
    exe=meta.get("CFBundleExecutable")
    need(type(exe) is str and bool(exe) and
         "/" not in exe and "\\" not in exe and
         (source/"Contents/MacOS"/exe).is_file() and
         not (source/"Contents/MacOS"/exe).is_symlink(),
         "original native signed Mac host missing or unsafe")
    rt=runtime(source)
    audit=prior.prior.prior.parent.audit_runtime(rt)
    need(audit["current_physical_identity"]=="FM-1_821" and
         audit["current_drum_fwsc_sha256"]==
         prior.prior.prior.parent.FW_SHA,
         "original complete app FM821 runtime/FWSC identity mismatch")
    entry=rt/ENTRY
    need(entry.is_file() and not entry.is_symlink(),
         "original Crate RecoveryPanel entrypoint absent")
    text=entry.read_text(encoding="utf-8")
    need(text.count(OLD_IMPORT)==1 and NEW_IMPORT not in text,
         "exact B181 full RecoveryPanel import missing or repeated")
    new_entry=text.replace(OLD_IMPORT,NEW_IMPORT,1)
    ast.parse(new_entry,filename=ENTRY)
    bootstrap=rt/prior.prior.BOOT_ENTRY
    need(bootstrap.is_file() and not bootstrap.is_symlink() and
         bootstrap.read_text(encoding="utf-8").count(
             "_bboy_b180_sys.dont_write_bytecode = True")==1,
         "B180 inherited signed app cache-prevention entry changed")
    for name,accepted in parent_seal.ACCEPTED_B181_GIT_BLOBS.items():
        path=rt/name
        need(path.is_file() and not path.is_symlink() and
             parent_seal.git_blob_hash(path.read_bytes()) in accepted,
             "B181 source differs from either reviewed pre/post-popup release: "+
             name)
    for name,value in prior.prior.read_modules().items():
        path=rt/name
        need(path.is_file() and not path.is_symlink() and
             path.read_text(encoding="utf-8")==value,
             "original inherited B180 sound module differs: "+name)
    for stage in prior.prior.prior.parent.RETAINED_STAGES:
        asset=stage.resource_path(source)
        need(asset.is_file() and not asset.is_symlink() and
             sha(asset.read_bytes())==stage.FW_SHA,
             "original historical rollback firmware FWSC differs")
    fw=prior.prior.prior.parent.resource_path(source)
    need(fw.is_file() and not fw.is_symlink() and
         sha(fw.read_bytes())==prior.prior.prior.parent.FW_SHA,
         "original FM821 firmware asset SHA changed")
    added=modules()
    for name in NEW_FILES:
        need(not (rt/name).exists() and not (rt/name).is_symlink(),
             "B182 add-on already present in source app")
    original_seal=parent_seal.inspect(source)
    need(original_seal["accepted_for_mac_clone"] if
         prior.prior.prior._is_macos() else
         original_seal["source_modified"] is False,
         "B182 signed parent source trust gate rejected original 1.3.14")
    return source,dest,meta,new_entry,added,{
        "status":"PASS B182 read-only complete 1.3.15 clone preflight",
        "existing_full_Companion":str(source),
        "separate_new_full_Companion":str(dest),
        "original_runtime_python_modules":
            audit["full_python_modules_ast_checked"],
        "original_mac_full_signature_verified":
            original_seal["macOS_parent_full_signature_verified"],
        "original_mac_signed_native_verified":
            original_seal["macOS_parent_signed_native_verified"],
        "original_cache_only_drift_verified":
            original_seal["parent_cache_only_seal_drift_verified"],
        "original_safety_status":original_seal["status"],
        "new_reviewed_READ_ONLY_modules":list(NEW_FILES),
        "inherited_ABC_read_poll_s":0.002,
        "experimental_drum_read_poll_s":0.001,
        "all_existing_USB_writer_modules_untouched":True,
        "original_FM821_FWSC_sha256":prior.prior.prior.parent.FW_SHA,
        "no_device_access":True,"FWSC_generated":False,
        "B182_hardware_speedup_confirmed":False,
        "B177_flash_approved":False
    }

def verify(source,dest,meta,patched,added,*,signed=False):
    source,dest=Path(source),Path(dest)
    need(dest.is_dir() and not dest.is_symlink(),
         "B182 newly staged application missing")
    info=plistlib.loads((dest/"Contents/Info.plist").read_bytes())
    need(info.get("CFBundleName")==DISPLAY and
         info.get("CFBundleDisplayName")==DISPLAY and
         info.get("CFBundleIdentifier")==meta["CFBundleIdentifier"]+SUFFIX and
         info.get("CFBundleExecutable")==meta["CFBundleExecutable"],
         "B182 new complete Mac bundle identity drift")
    old,new=runtime(source),runtime(dest)
    before={p.name:p.read_bytes() for p in old.glob("*.py")
            if p.is_file() and not p.is_symlink()}
    after={p.name:p.read_bytes() for p in new.glob("*.py")
           if p.is_file() and not p.is_symlink()}
    need(set(after)==set(before)|set(NEW_FILES),
         "complete Companion runtime module set changed")
    for name,contents in before.items():
        need(after[name]==(patched.encode("utf-8") if name==ENTRY else contents),
             "unexpected inherited Companion Python change: "+name)
    for name,contents in added.items():
        need(after[name]==contents.encode("utf-8"),
             "reviewed B182 read-only module differs: "+name)
    for stage in prior.prior.prior.parent.RETAINED_STAGES:
        orig=stage.resource_path(source);cloned=stage.resource_path(dest)
        need(orig.is_file() and cloned.is_file() and
             cloned.read_bytes()==orig.read_bytes() and
             sha(cloned.read_bytes())==stage.FW_SHA,
             "historical FWSC rollback asset changed")
    old_fw=prior.prior.prior.parent.resource_path(source)
    new_fw=prior.prior.prior.parent.resource_path(dest)
    need(old_fw.is_file() and new_fw.is_file() and
         new_fw.read_bytes()==old_fw.read_bytes() and
         sha(new_fw.read_bytes())==prior.prior.prior.parent.FW_SHA,
         "bundled FM821 physical firmware changed")
    exe=meta["CFBundleExecutable"]
    old_exe=source/"Contents/MacOS"/exe
    new_exe=dest/"Contents/MacOS"/exe
    need(old_exe.is_file() and new_exe.is_file() and
         not old_exe.is_symlink() and not new_exe.is_symlink(),
         "original native executable missing or symlinked")
    if signed:
        result=prior.prior.prior.verify_signed_native_host(source,dest,exe)
        code_ok=result["macOS_signed_host_verified"]
    else:
        need(old_exe.read_bytes()==new_exe.read_bytes(),
             "original native executable changed BEFORE codesign")
        code_ok=False
    need(prior.prior.prior.parent.audit_runtime(new)["current_physical_identity"]==
         "FM-1_821","B182 FM821 live device identity drift")
    return {"status":"PASS B182 complete signed 1.3.15 clone",
            "pre_sign_executable_byte_exact":not signed,
            "macOS_signed_host_verified":code_ok,
            "full_original_companion_writers_projects_byte_exact":True,
            "original_B179_B180_readers_byte_exact":True,
            "all_current_historical_FM821_FWSC_byte_exact":True,
            "FWSC_generated":False,
            "device_access":False,
            "B177_flash_approved":False}

def install(source,dest,meta,patched,added):
    source,dest=Path(source),Path(dest)
    need(not dest.exists() and not dest.is_symlink(),
         "will NEVER overwrite previous complete Companion app")
    stage=Path(tempfile.mkdtemp(prefix=".bboy-fm821-b182-",dir=dest.parent))
    clone=stage/dest.name
    try:
        shutil.copytree(source,clone,symlinks=True)
        rt=runtime(clone)
        with (rt/ENTRY).open("w",encoding="utf-8") as stream:
            stream.write(patched);stream.flush();os.fsync(stream.fileno())
        for name,contents in added.items():
            with (rt/name).open("x",encoding="utf-8") as stream:
                stream.write(contents);stream.flush();os.fsync(stream.fileno())
        new=dict(meta)
        new["CFBundleName"]=new["CFBundleDisplayName"]=DISPLAY
        new["CFBundleIdentifier"]+=SUFFIX
        with (clone/"Contents/Info.plist").open("wb") as f:
            plistlib.dump(new,f)
        # Clone-only cache removal; the original 1.3.13 remains untouched.
        prior.prior.remove_only_staged_bytecode_cache(clone)
        verify(source,clone,meta,patched,added,signed=False)
        prior.prior.prior.parent.signer()(clone)
        result=verify(source,clone,meta,patched,added,signed=True)
        if prior.prior.prior._is_macos():
            need(result["macOS_signed_host_verified"],
                 "new B182 native macOS signature not verified")
        need(not dest.exists() and not dest.is_symlink(),
             "B182 output appeared during signing; refuse overwrite")
        os.rename(clone,dest)
        return dest
    finally:
        shutil.rmtree(stage,ignore_errors=True)

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument("--preflight",action="store_true")
    group.add_argument("--install",action="store_true")
    p.add_argument("--source",type=Path,default=SOURCE)
    p.add_argument("--dest",type=Path,default=DEST)
    args=p.parse_args(argv)
    try:
        src,dest,meta,entry,added,receipt=inspect(args.source,args.dest)
        for k,v in receipt.items():print(k+":",v)
        if args.install:
            folder=install(src,dest,meta,entry,added)
            print("PASS installed NEW complete B182 read-only 1.3.15:",folder)
            print("Original 1.3.14, all backups, USB and firmware untouched")
        return 0
    except (Stop,parent_seal.Stop,prior.Stop,prior.prior.Stop,
            prior.prior.prior.Stop,
            OSError,ValueError,
            plistlib.InvalidFileException,KeyError,RuntimeError,
            ImportError,SyntaxError) as exc:
        print("STOP:",exc,file=sys.stderr)
        print("Original B181 1.3.14 unchanged / no USB / no firmware",
              file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
