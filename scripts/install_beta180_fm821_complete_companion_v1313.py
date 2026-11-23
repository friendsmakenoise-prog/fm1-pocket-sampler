#!/usr/bin/env python3
"""B180: clone the verified COMPLETE B179 1.3.12 Mac app to separate 1.3.13.

NEVER overwrite or alter the original 1.3.12, its current custom-kit
backups, physical writers, firmware assets, projects or current FM821.
--preflight is read-only; --install only publishes a newly signed .app.
B180 changes ONLY the existing FM821 Backup/Restore UI import and adds
two separately reviewed READ-ONLY host performance modules.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import plistlib
import shutil
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta179_fm821_complete_companion_v1312 as prior
import beta180_mac_parent_seal_diagnostic as parent_seal

SOURCE=prior.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.13 FM821 Timed Read-Only Complete.app"
DISPLAY="B-Boy Companion Beta 1.3.13 FM821 Timed Read-Only Complete"
SUFFIX=".fm821timed1313"
ENTRY=prior.ENTRY
BOOT_ENTRY="bboy_companion.py"
BOOT_ANCHOR="from __future__ import annotations\n"
BOOT_REPLACEMENT=("from __future__ import annotations\n\n"
                  "import sys as _bboy_b180_sys\n"
                  "_bboy_b180_sys.dont_write_bytecode = True\n")
OLD_IMPORT=prior.NEW_IMPORT
NEW_IMPORT="import bboy_beta180_fm821_backup_ui as recovery"
NEW_FILES=("bboy_beta180_fm821_speed_profile.py",
           "bboy_beta180_fm821_backup_ui.py")
UI_PARENT="import bboy_beta179_fm821_backup_ui as previous"

class Stop(RuntimeError):pass
def need(ok,why):
    if not ok:raise Stop("STOP B180 full Companion 1.3.13: "+why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def runtime(app):
    return prior.runtime(app)

def read_modules():
    modules={}
    for name in NEW_FILES:
        src=ROOT/"companion"/name
        need(src.is_file() and not src.is_symlink(),
             "missing reviewed B180 Python module "+name)
        contents=src.read_text(encoding="utf-8")
        ast.parse(contents,filename=name)
        modules[name]=contents
    backend=modules[NEW_FILES[0]]
    pane=modules[NEW_FILES[1]]
    need(
        'import bboy_beta179_fm821_readonly_backup as previous' in backend and
        'POLL_SECONDS=0.002' in backend and
        'ORIGINAL_POLL_SECONDS=0.006' in backend and
        'previous.capture_from_readers' in backend and
        'previous.save_snapshot' in backend and
        'previous.verify_snapshot' in backend and
        'previous.abc._read' in backend and
        'previous.dx7._read_bank' in backend and
        'previous.ALLOWED_DRUM_OPERATIONS==frozenset((0x20,0x27))' in backend and
        'physical_double_read_required' in backend and
        'ROM_light_B177_approved' in backend and
        UI_PARENT in pane and
        'class RecoveryPanel(previous.RecoveryPanel):' in pane and
        'profile.read_connected(' in pane and
        'profile.save_snapshot(' in pane and
        'profile.verify_snapshot(' in pane,
        "B180 reviewed read-only profile/UI inheritance drift")
    return modules

def inspect(source=SOURCE,dest=DEST):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink() and source!=dest,
         "installed complete B179 FM821 1.3.12 parent missing")
    need(dest.suffix==".app" and dest.parent.is_dir() and
         not dest.parent.is_symlink() and
         not dest.exists() and not dest.is_symlink(),
         "new B180 app destination unsafe or already exists")
    manifest_file=source/"Contents/Info.plist"
    need(manifest_file.is_file() and not manifest_file.is_symlink(),
         "complete B179 Mac app Info.plist missing")
    meta=plistlib.loads(manifest_file.read_bytes())
    need(meta.get("CFBundleName")==prior.DISPLAY and
         meta.get("CFBundleDisplayName")==prior.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and
         meta["CFBundleIdentifier"].endswith(prior.SUFFIX),
         "parent is not exact B179 1.3.12 Complete app")
    exe=meta.get("CFBundleExecutable")
    need(type(exe) is str and bool(exe) and
         (source/"Contents/MacOS"/exe).is_file() and
         not (source/"Contents/MacOS"/exe).is_symlink(),
         "original native Mac launcher missing")
    folder=runtime(source)
    original=prior.parent.audit_runtime(folder)
    need(original["current_physical_identity"]=="FM-1_821" and
         original["current_drum_fwsc_sha256"]==prior.parent.FW_SHA,
         "original full Companion FM821 identity/pinned FWSC changed")
    entry=folder/ENTRY
    need(entry.is_file() and not entry.is_symlink(),
         "original Crate entrypoint missing")
    text=entry.read_text(encoding="utf-8")
    need(text.count(OLD_IMPORT)==1 and
         NEW_IMPORT not in text,
         "one exact B179 RecoveryPanel import required")
    new_entry=text.replace(OLD_IMPORT,NEW_IMPORT,1)
    ast.parse(new_entry,filename=ENTRY)
    # Python's own compiled bytecode INSIDE a signed .app may change later
    # and invalidate the seal. Patch ONLY the cloned main script, BEFORE its
    # local imports, to prevent regeneration inside the newly signed 1.3.13.
    bootstrap=folder/BOOT_ENTRY
    need(bootstrap.is_file() and not bootstrap.is_symlink(),
         "original full Companion Python entrypoint missing")
    original_boot=bootstrap.read_text(encoding="utf-8")
    need(original_boot.count(BOOT_ANCHOR)==1 and
         "dont_write_bytecode" not in original_boot and
         "bboy_b180_sys" not in original_boot,
         "original full Companion Python bootstrap not eligible for "
         "single early bytecode suppression")
    new_boot=original_boot.replace(BOOT_ANCHOR,BOOT_REPLACEMENT,1)
    ast.parse(new_boot,filename=BOOT_ENTRY)
    patches={ENTRY:new_entry,BOOT_ENTRY:new_boot}
    # Require the actual installed B179 sound backend and UI be the
    # reviewed source, allowing only B166's three verified base UI parents.
    old=prior.module_content()
    need((folder/prior.NEW_FILES[0]).is_file() and
         not (folder/prior.NEW_FILES[0]).is_symlink() and
         (folder/prior.NEW_FILES[0]).read_text(encoding="utf-8")==
         old[prior.NEW_FILES[0]],
         "installed B179 FM821 backup backend altered")
    ui=(folder/prior.NEW_FILES[1])
    need(ui.is_file() and not ui.is_symlink(),
         "installed B179 RecoveryPanel missing")
    actual=ui.read_text(encoding="utf-8")
    matches=[name for name in prior.SUPPORTED_RECOVERY_PARENTS
             if actual.count("import "+name+" as previous")==1]
    need(len(matches)==1 and
         sum(actual.count("import "+name+" as previous")
             for name in prior.SUPPORTED_RECOVERY_PARENTS)==1,
         "unexpected B179 current complete UI inheritance")
    expected=old[prior.NEW_FILES[1]].replace(
        prior.PANE_PARENT_IMPORT,
        "import "+matches[0]+" as previous",1)
    need(actual==expected,
         "B179 owner RecoveryPanel differs from audited source")
    modules=read_modules()
    for name in NEW_FILES:
        need(not (folder/name).exists() and not (folder/name).is_symlink(),
             "B180 add-on already exists: "+name)
    current_firmware=prior.parent.resource_path(source)
    need(current_firmware.is_file() and
         not current_firmware.is_symlink() and
         sha(current_firmware.read_bytes())==prior.parent.FW_SHA,
         "original FM821 pinned FWSC asset differs")
    for stage in prior.parent.RETAINED_STAGES:
        asset=stage.resource_path(source)
        need(asset.is_file() and not asset.is_symlink() and
             sha(asset.read_bytes())==stage.FW_SHA,
             "historical rollback FWSC differs")
    # Prefer the complete signature. If this *already opened* signed Python
    # app fails, permit ONLY independently proven signed-native and exact
    # signed resource hashes with differences confined to __pycache__/*.pyc.
    # Any changed .py, FWSC, native host, Info.plist or unexplained seal FAILS.
    signed=parent_seal.verify_parent(source)
    need(signed["parent_accepted_for_clone_on_this_host"],
         "original B179 signed 1.3.12 parent authentication failed")
    return source,dest,meta,patches,modules,{
        "status":"PASS B180 full 1.3.12 parent / read-only 1.3.13 preflight",
        "source_complete_companion":str(source),
        "new_separate_companion":str(dest),
        "inherited_UI_parent":matches[0],
        "parent_runtime_module_count":original["full_python_modules_ast_checked"],
        "actual_parent_source_backup_verified":True,
        "parent_mac_full_signature_verified":
            signed["macOS_full_signature_verified"],
        "parent_signing_cache_only_drift_verified":
            signed["cache_only_resource_drift_verified"],
        "parent_signed_resource_status":signed["status"],
        "new_cloned_app_bytecode_writes_disabled":True,
        "original_FM821_FWSC_sha256":prior.parent.FW_SHA,
        "new_reviewed_readonly_files":list(NEW_FILES),
        "physical_write_modules_unchanged":True,
        "device_contact":False,"FWSC_generated":False,
        "B180_hardware_speedup_measured":False,
        "B177_flash_approved":False
    }

def verify(source,dest,meta,patched,modules,*,signed=False):
    source,dest=Path(source),Path(dest)
    need(dest.is_dir() and not dest.is_symlink(),
         "new complete B180 staged app missing")
    new_meta=plistlib.loads((dest/"Contents/Info.plist").read_bytes())
    need(new_meta.get("CFBundleName")==new_meta.get("CFBundleDisplayName")==DISPLAY and
         new_meta.get("CFBundleIdentifier")==meta["CFBundleIdentifier"]+SUFFIX and
         new_meta.get("CFBundleExecutable")==meta["CFBundleExecutable"],
         "new B180 full Mac app identity changed")
    old_rt,new_rt=runtime(source),runtime(dest)
    original={p.name:p.read_bytes() for p in old_rt.glob("*.py")
              if p.is_file() and not p.is_symlink()}
    installed={p.name:p.read_bytes() for p in new_rt.glob("*.py")
               if p.is_file() and not p.is_symlink()}
    need(set(installed)==set(original)|set(NEW_FILES),
         "missing/extra new complete Companion runtime modules")
    need(type(patched) is dict and set(patched)=={ENTRY,BOOT_ENTRY},
         "B180 exact two-script patch set changed")
    for name,data in original.items():
        if name in patched:
            need(installed[name]==patched[name].encode("utf-8"),
                 "unapproved B180 reviewed runtime patch: "+name)
        else:
            need(installed[name]==data,
                 "original complete Companion module changed: "+name)
    need("sys as _bboy_b180_sys" in patched[BOOT_ENTRY] and
         "_bboy_b180_sys.dont_write_bytecode = True" in patched[BOOT_ENTRY],
         "early Python bytecode write suppression missing")
    for name,text in modules.items():
        need(installed[name]==text.encode("utf-8"),
             "reviewed B180 speed profile module source modified: "+name)
    for stage in prior.parent.RETAINED_STAGES:
        old,new=stage.resource_path(source),stage.resource_path(dest)
        need(old.is_file() and new.is_file() and
             new.read_bytes()==old.read_bytes() and
             sha(new.read_bytes())==stage.FW_SHA,
             "historical rollback firmware changed")
    old,new=prior.parent.resource_path(source),prior.parent.resource_path(dest)
    need(old.is_file() and new.is_file() and
         new.read_bytes()==old.read_bytes() and
         sha(new.read_bytes())==prior.parent.FW_SHA,
         "bundled FM821 original FWSC changed")
    exe=meta["CFBundleExecutable"]
    old_exe,new_exe=(source/"Contents/MacOS"/exe,
                     dest/"Contents/MacOS"/exe)
    need(old_exe.is_file() and new_exe.is_file() and
         not old_exe.is_symlink() and not new_exe.is_symlink(),
         "full native executable missing or symlinked")
    if not signed:
        need(old_exe.read_bytes()==new_exe.read_bytes(),
             "native Mac launcher changed BEFORE signing")
        signed_host=False
    else:
        result=prior.verify_signed_native_host(source,dest,exe)
        signed_host=result["macOS_signed_host_verified"]
    original_audit=prior.parent.audit_runtime(new_rt)
    need(original_audit["current_physical_identity"]=="FM-1_821",
         "full FM821 runtime write gates changed")
    return {
        "status":"PASS B180 complete 1.3.13 clone verified",
        "pre_sign_host_exact":not signed,
        "macOS_signature_verified":signed_host,
        "full_companion_original_modules_byte_exact":True,
        "historical_and_current_FM821_FWSC_byte_exact":True,
        "FM821_firmware_modified":False,
        "physical_USB_NOR_or_MIDI_access":False,
        "B177_flash_approved":False
    }

def remove_only_staged_bytecode_cache(staged):
    """Remove Python-generated bytecode ONLY from the new temporary clone.

    NEVER touch the original complete 1.3.12 app, and never remove any
    non-.pyc file, symlink or code. The Python entrypoint prevents future
    bytecode writes before local module imports in the new signed app.
    """
    root=Path(staged)/"Contents/Resources"
    need(root.is_dir() and not root.is_symlink(),
         "new staged app resources not an ordinary directory")
    count=0
    caches=sorted(root.rglob("__pycache__"),key=lambda p:len(p.parts),
                  reverse=True)
    for folder in caches:
        need(folder.is_dir() and not folder.is_symlink(),
             "unsafe staged bytecode directory")
        for child in folder.iterdir():
            need(child.is_file() and not child.is_symlink() and
                 child.suffix==".pyc",
                 "unexpected non-bytecode resource in staged cache")
            child.unlink()
            count+=1
        folder.rmdir()
    # A legacy root-level .pyc would not be an acknowledged safe cache.
    need(not list(root.rglob("*.pyc")),
         "unrecognised Python bytecode outside __pycache__ in clone")
    return count

def install(source,dest,meta,patched,modules):
    source,dest=Path(source),Path(dest)
    need(not dest.exists() and not dest.is_symlink(),
         "B180 will NEVER overwrite an existing complete Companion")
    stage_root=Path(tempfile.mkdtemp(prefix=".bboy-fm821-b180-",dir=dest.parent))
    staged=stage_root/dest.name
    try:
        shutil.copytree(source,staged,symlinks=True)
        folder=runtime(staged)
        need(type(patched) is dict and set(patched)=={ENTRY,BOOT_ENTRY},
             "unexpected B180 runtime patch set")
        for name,contents in patched.items():
            with (folder/name).open("w",encoding="utf-8") as stream:
                stream.write(contents);stream.flush();os.fsync(stream.fileno())
        for name,contents in modules.items():
            path=folder/name
            need(not path.exists() and not path.is_symlink(),
                 "duplicate B180 new module")
            with path.open("x",encoding="utf-8") as stream:
                stream.write(contents);stream.flush();os.fsync(stream.fileno())
        new=dict(meta)
        new["CFBundleName"]=new["CFBundleDisplayName"]=DISPLAY
        new["CFBundleIdentifier"]+=SUFFIX
        with (staged/"Contents/Info.plist").open("wb") as handle:
            plistlib.dump(new,handle)
        # Only AFTER copying: remove mutable Python caches from the CLONE
        # before sealing it. The owner app and backup folder are untouched.
        removed_cache_files=remove_only_staged_bytecode_cache(staged)
        pre=verify(source,staged,meta,patched,modules,signed=False)
        need(pre["full_companion_original_modules_byte_exact"],
             "B180 complete original runtime pre-sign audit missing")
        # Trust the previously proved B124 / B166 / B179 macOS signer.
        prior.parent.signer()(staged)
        signed=verify(source,staged,meta,patched,modules,signed=True)
        if prior._is_macos():
            need(signed["macOS_signature_verified"],
                 "B180 new complete Mac app signature not verified")
        need(not dest.exists() and not dest.is_symlink(),
             "B180 destination appeared while staging; refuse overwrite")
        os.rename(staged,dest)
        return dest
    finally:
        shutil.rmtree(stage_root,ignore_errors=True)

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    flags=parser.add_mutually_exclusive_group(required=True)
    flags.add_argument("--preflight",action="store_true",
                       help="READ ONLY inspect installed complete 1.3.12 + B180")
    flags.add_argument("--install",action="store_true",
                       help="install NEW signed 1.3.13 app clone, no firmware/device")
    parser.add_argument("--source",type=Path,default=SOURCE)
    parser.add_argument("--dest",type=Path,default=DEST)
    args=parser.parse_args(argv)
    try:
        src,dst,meta,entry,mods,receipt=inspect(args.source,args.dest)
        for key,value in receipt.items():
            print(key+":",value)
        if args.install:
            installed=install(src,dst,meta,entry,mods)
            print("PASS B180 installed separate COMPLETE read-only Companion:",
                  installed)
            print("No ROM-light flash / no USB/NOR/MIDI/device write")
        return 0
    except (Stop,prior.Stop,OSError,ValueError,ImportError,RuntimeError,
            plistlib.InvalidFileException,SyntaxError,KeyError) as exc:
        print("STOP:",exc,file=sys.stderr)
        print("Existing B179 1.3.12 untouched / no device / no FWSC",
              file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
