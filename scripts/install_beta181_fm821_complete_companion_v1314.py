#!/usr/bin/env python3
"""B181 FM821: separate COMPLETE 1.3.14 read-only A/B/C performance clone.

Source is owner's already installed and working B180 complete 1.3.13,
NEVER B179 or an unchecked standalone app. The clone changes exactly ONE
Crate recovery UI import, adds B181 read-only A/B/C backend and new UI,
removes .pyc ONLY in the NEW staged clone, then uses the existing trusted
macOS signer and Apple --deep --strict signature check. All physical
writers, restore transport, projects, sound editor, legacy/current FWSC,
native launcher and B180 drum reader are otherwise byte-identical.
No device opens, flash, M-Flasher or firmware build.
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
import install_beta180_fm821_complete_companion_v1313 as prior
import beta181_mac_b180_parent_seal_diagnostic as parent_seal

SOURCE=prior.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.14 FM821 ABC Timed Read-Only Complete.app"
DISPLAY="B-Boy Companion Beta 1.3.14 FM821 ABC Timed Read-Only Complete"
SUFFIX=".fm821abctimed1314"
ENTRY=prior.ENTRY
OLD_IMPORT=prior.NEW_IMPORT
NEW_IMPORT="import bboy_beta181_fm821_backup_ui as recovery"
NEW_FILES=("bboy_beta181_fm821_abc_readonly.py",
           "bboy_beta181_fm821_backup_ui.py")

class Stop(RuntimeError):pass
def need(ok,msg):
    if not ok:raise Stop("STOP B181 complete Companion 1.3.14: "+msg)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def runtime(app):return prior.runtime(app)

def modules():
    out={}
    for name in NEW_FILES:
        path=ROOT/"companion"/name
        need(path.is_file() and not path.is_symlink(),
             "reviewed B181 module missing: "+name)
        raw=path.read_text(encoding="utf-8")
        ast.parse(raw,filename=name)
        out[name]=raw
    backend=out[NEW_FILES[0]]
    pane=out[NEW_FILES[1]]
    need(
        "import bboy_beta180_fm821_speed_profile as previous" in backend and
        "POLL_SECONDS=0.002" in backend and
        "ORIGINAL_ABC_POLL_SECONDS=0.006" in backend and
        "wire.READ_BEGIN,wire.READ,wire.READ_END" in backend and
        "previous.capture_profiled" in backend and
        "previous.save_snapshot" in backend and
        "previous.verify_snapshot" in backend and
        "previous._read_exchange" in backend and
        "previous._read_sector" in backend and
        "base.dx7._read_bank" in backend and
        "full_sample_double_reads_required" in backend and
        "import bboy_beta180_fm821_backup_ui as previous" in pane and
        "import bboy_beta181_fm821_abc_readonly as profile" in pane and
        "class RecoveryPanel(previous.RecoveryPanel):" in pane and
        "profile.read_connected(" in pane and
        "profile.save_snapshot(" in pane and
        "profile.verify_snapshot(" in pane,
        "B181 reviewed read-only interface or inheritance changed")
    return out

def inspect(source=SOURCE,dest=DEST):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink() and
         source!=dest and dest.suffix==".app" and
         dest.parent.is_dir() and not dest.parent.is_symlink() and
         not dest.exists() and not dest.is_symlink(),
         "original complete B180 app missing or new app destination already exists")
    info=source/"Contents/Info.plist"
    need(info.is_file() and not info.is_symlink(),
         "original B180 Info.plist missing")
    meta=plistlib.loads(info.read_bytes())
    need(meta.get("CFBundleName")==prior.DISPLAY and
         meta.get("CFBundleDisplayName")==prior.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and
         meta["CFBundleIdentifier"].endswith(prior.SUFFIX),
         "source is not exact complete B180 1.3.13 app")
    exe=meta.get("CFBundleExecutable")
    need(type(exe) is str and bool(exe) and
         (source/"Contents/MacOS"/exe).is_file() and
         not (source/"Contents/MacOS"/exe).is_symlink(),
         "native complete Companion launcher missing")
    rt=runtime(source)
    original=prior.prior.parent.audit_runtime(rt)
    need(original["current_physical_identity"]=="FM-1_821" and
         original["current_drum_fwsc_sha256"]==prior.prior.parent.FW_SHA,
         "live original FM821 identity, runtime or FWSC drift")
    entry=rt/ENTRY
    need(entry.is_file() and not entry.is_symlink(),
         "original Crate entrypoint missing")
    text=entry.read_text(encoding="utf-8")
    need(text.count(OLD_IMPORT)==1 and NEW_IMPORT not in text,
         "one exact B180 RecoveryPanel import required")
    patched=text.replace(OLD_IMPORT,NEW_IMPORT,1)
    ast.parse(patched,filename=ENTRY)
    # Installed previous B180 app must match exact reviewed code, not an
    # arbitrary app with a similar title. Also inspect unchanged B179 readers.
    previous_modules=prior.read_modules()
    for name,expected in previous_modules.items():
        actual=rt/name
        need(actual.is_file() and not actual.is_symlink() and
             actual.read_text(encoding="utf-8")==expected,
             "original B180 read-only sound module changed: "+name)
    for name in prior.prior.NEW_FILES:
        old=rt/name
        need(old.is_file() and not old.is_symlink(),
             "missing original B179 FM821 sound reader/UI: "+name)
    bootstrap=rt/prior.BOOT_ENTRY
    need(bootstrap.is_file() and not bootstrap.is_symlink() and
         bootstrap.read_text(encoding="utf-8").count(
             "_bboy_b180_sys.dont_write_bytecode = True")==1,
         "original B180 early bytecode suppression missing")
    for stage in prior.prior.parent.RETAINED_STAGES:
        asset=stage.resource_path(source)
        need(asset.is_file() and not asset.is_symlink() and
             sha(asset.read_bytes())==stage.FW_SHA,
             "original historical FWSC mutated")
    current=prior.prior.parent.resource_path(source)
    need(current.is_file() and not current.is_symlink() and
         sha(current.read_bytes())==prior.prior.parent.FW_SHA,
         "bundled physical FM821 FWSC changed")
    additions=modules()
    for name in NEW_FILES:
        need(not (rt/name).exists() and not (rt/name).is_symlink(),
             "B181 reviewed module unexpectedly already exists")
    # A launched B180 1.3.13 may carry Python-generated .pyc changes.
    # Never blindly ignore CodeResources: native code MUST be signed and
    # every non-cache sealed resource must match signed SHA256 exactly.
    # The preceding source/module/FWSC audits are additional constraints.
    signed=parent_seal.inspect(source)
    need(signed["accepted_for_macOS_clone"] if prior.prior._is_macos()
         else signed["source_modified"] is False,
         "B181 signed source trust check refused complete B180 parent")
    return source,dest,meta,patched,additions,{
        "status":"PASS B181 source complete B180 1.3.13 / new 1.3.14 preflight",
        "original_complete_companion":str(source),
        "new_complete_companion":str(dest),
        "original_B180_module_count":original["full_python_modules_ast_checked"],
        "macOS_parent_full_signature_valid":
            signed["source_macOS_strict_signature_verified"],
        "macOS_parent_signed_native_verified":
            signed["source_macOS_native_signature_verified"],
        "parent_cache_only_resource_drift_verified":
            signed["source_cache_only_drift_verified"],
        "parent_resource_signature_status":signed["status"],
        "original_1_3_13_modified_or_resigned":False,
        "current_FM821_FWSC_sha256":prior.prior.parent.FW_SHA,
        "original_B179_B180_readers_untouched":True,
        "original_physical_writer_modules_unchanged":True,
        "new_read_only_files":list(NEW_FILES),
        "physical_usb_access":False,
        "FWSC_generated":False,
        "B181_hardware_speedup_proven":False,
        "B177_flash_approved":False
    }

def verify(source,dest,meta,patched,added,*,signed=False):
    source,dest=Path(source),Path(dest)
    need(dest.is_dir() and not dest.is_symlink(),
         "B181 newly staged application missing")
    info=plistlib.loads((dest/"Contents/Info.plist").read_bytes())
    need(info.get("CFBundleName")==DISPLAY and
         info.get("CFBundleDisplayName")==DISPLAY and
         info.get("CFBundleIdentifier")==meta["CFBundleIdentifier"]+SUFFIX and
         info.get("CFBundleExecutable")==meta["CFBundleExecutable"],
         "B181 new complete Mac bundle identity drift")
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
             "reviewed B181 read-only module differs: "+name)
    for stage in prior.prior.parent.RETAINED_STAGES:
        orig=stage.resource_path(source);cloned=stage.resource_path(dest)
        need(orig.is_file() and cloned.is_file() and
             cloned.read_bytes()==orig.read_bytes() and
             sha(cloned.read_bytes())==stage.FW_SHA,
             "historical FWSC rollback asset changed")
    old_fw=prior.prior.parent.resource_path(source)
    new_fw=prior.prior.parent.resource_path(dest)
    need(old_fw.is_file() and new_fw.is_file() and
         new_fw.read_bytes()==old_fw.read_bytes() and
         sha(new_fw.read_bytes())==prior.prior.parent.FW_SHA,
         "bundled FM821 physical firmware changed")
    exe=meta["CFBundleExecutable"]
    old_exe=source/"Contents/MacOS"/exe
    new_exe=dest/"Contents/MacOS"/exe
    need(old_exe.is_file() and new_exe.is_file() and
         not old_exe.is_symlink() and not new_exe.is_symlink(),
         "original native executable missing or symlinked")
    if signed:
        result=prior.prior.verify_signed_native_host(source,dest,exe)
        code_ok=result["macOS_signed_host_verified"]
    else:
        need(old_exe.read_bytes()==new_exe.read_bytes(),
             "original native executable changed BEFORE codesign")
        code_ok=False
    need(prior.prior.parent.audit_runtime(new)["current_physical_identity"]==
         "FM-1_821","B181 FM821 live device identity drift")
    return {"status":"PASS B181 complete signed 1.3.14 clone",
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
    stage=Path(tempfile.mkdtemp(prefix=".bboy-fm821-b181-",dir=dest.parent))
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
        prior.remove_only_staged_bytecode_cache(clone)
        verify(source,clone,meta,patched,added,signed=False)
        prior.prior.parent.signer()(clone)
        result=verify(source,clone,meta,patched,added,signed=True)
        if prior.prior._is_macos():
            need(result["macOS_signed_host_verified"],
                 "new B181 native macOS signature not verified")
        need(not dest.exists() and not dest.is_symlink(),
             "B181 output appeared during signing; refuse overwrite")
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
            print("PASS installed NEW complete B181 read-only 1.3.14:",folder)
            print("Original 1.3.13, all backups, USB and firmware untouched")
        return 0
    except (Stop,parent_seal.Stop,prior.Stop,prior.prior.Stop,
            OSError,ValueError,
            plistlib.InvalidFileException,KeyError,RuntimeError,
            ImportError,SyntaxError) as exc:
        print("STOP:",exc,file=sys.stderr)
        print("Original B180 1.3.13 unchanged / no USB / no firmware",
              file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
