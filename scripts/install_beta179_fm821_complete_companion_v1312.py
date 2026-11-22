#!/usr/bin/env python3
"""B179: Clone COMPLETE installed FM821 Companion 1.3.11 to 1.3.12.

Adds FM821-only double-read sound backup to the existing full Backup/Restore
tab. Does NOT add a standalone app, drop Quick Compare, change physical
writer/restore code, replace firmware assets, or access any MIDI/device.
--preflight is READ ONLY. --install copies the installed Mac app to a NEW
destination; NEVER overwrites it. No FWSC is built or installed.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta166_fm821_complete_companion_v1311 as parent

SOURCE=parent.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.12 FM821 Read-Only Complete.app"
DISPLAY="B-Boy Companion Beta 1.3.12 FM821 Read-Only Complete"
SUFFIX=".fm821readonly1312"
# B166's actual complete Companion launcher selects the recovery UI HERE,
# NOT in bboy_companion.py. All three options are explicitly B166-supported.
ENTRY="bboy_beta128b_crate.py"
SUPPORTED_RECOVERY_PARENTS=(
    "bboy_beta132_quick_ui",
    "bboy_beta131_portable_ui",
    "bboy_beta130_restore_ui",
)
ORIGINAL_IMPORT="import bboy_beta132_quick_ui as recovery"
NEW_IMPORT="import bboy_beta179_fm821_backup_ui as recovery"
PANE_PARENT_IMPORT="import bboy_beta132_quick_ui as previous"
NEW_FILES=(
 "bboy_beta179_fm821_readonly_backup.py",
 "bboy_beta179_fm821_backup_ui.py",
)

class Stop(RuntimeError):pass
def need(ok,why):
    if not ok:raise Stop("STOP B179 full Companion 1.3.12: "+why)
def sha(blob):
    return hashlib.sha256(blob).hexdigest()
def runtime(app):
    return parent.runtime(app)

MACHO_MAGICS=frozenset((
    b"\xcf\xfa\xed\xfe",  # thin Mach-O 64-bit LE
    b"\xfe\xed\xfa\xcf",  # thin Mach-O 64-bit BE
    b"\xce\xfa\xed\xfe",  # thin Mach-O 32-bit LE
    b"\xfe\xed\xfa\xce",  # thin Mach-O 32-bit BE
    b"\xca\xfe\xba\xbe",  # universal FAT32 BE
    b"\xbe\xba\xfe\xca",  # universal FAT32 LE
    b"\xca\xfe\xba\xbf",  # universal FAT64 BE
    b"\xbf\xba\xfe\xca",  # universal FAT64 LE
))

def _is_macos():
    return sys.platform=="darwin"

def verify_signed_native_host(source,dest,exe):
    """After *exact* pre-sign equality, permit only verified macOS signing.

    The original B124 owner signer runs /usr/bin/codesign --force --deep
    --sign -, which legitimately changes LC_CODE_SIGNATURE / __LINKEDIT.
    That signed executable must NOT be compared byte-for-byte against
    the original.  The real Mac must instead pass Apple's strict deep
    validation with the app's final Info.plist identifier/resources.
    """
    src=Path(source)/"Contents/MacOS"/exe
    new=Path(dest)/"Contents/MacOS"/exe
    need(src.is_file() and new.is_file() and
         not src.is_symlink() and not new.is_symlink(),
         "native Mac Companion executable missing or symlinked")
    with src.open("rb") as source_file:
        source_magic=source_file.read(4)
    with new.open("rb") as signed_file:
        signed_magic=signed_file.read(4)
    if not _is_macos():
        need(new.read_bytes()==src.read_bytes(),
             "native Mac Companion executable unexpectedly changed outside macOS")
        return {"macOS_signed_host_verified":False,
                "native_host_matches_on_non_Mac":True}
    need(source_magic in MACHO_MAGICS and signed_magic==source_magic,
         "native Mac host is not the expected Mach-O architecture")
    command=["/usr/bin/codesign","--verify","--deep","--strict",str(dest)]
    try:
        checked=subprocess.run(command,capture_output=True,text=True,
                               timeout=120)
    except (OSError,subprocess.TimeoutExpired) as exc:
        raise Stop("STOP B179 Mac host codesign verification unavailable: "+
                   str(exc)) from exc
    need(checked.returncode==0,
         "signed native Mac Companion failed strict deep codesign verification: "+
         checked.stderr[-1400:])
    return {"macOS_signed_host_verified":True,
            "native_host_matches_on_non_Mac":False}

def module_content():
    output={}
    for name in NEW_FILES:
        p=ROOT/"companion"/name
        need(p.is_file() and not p.is_symlink(),
             "missing or symlinked B179 source module "+name)
        txt=p.read_text(encoding="utf-8")
        ast.parse(txt,filename=name)
        output[name]=txt
    backend=output[NEW_FILES[0]]
    pane=output[NEW_FILES[1]]
    need('IDENTITY="FM-1_821"' in backend and
         'ALLOWED_DRUM_OPERATIONS=frozenset((drum_wire.CAPS,drum_wire.READ))' in backend and
         'PROJECTS_INCLUDED=False' in backend and
         'FULL_COMPANION_UI_WIRED=False' in backend and
         'FULL_BOOT_BACKUP_INCLUDED=False' in backend and
         'import bboy_beta132_quick_ui as previous' in pane and
         'class RecoveryPanel(previous.RecoveryPanel):' in pane and
         'fm821.read_connected(' in pane and
         'fm821.save_snapshot(' in pane and
         'fm821.verify_snapshot(' in pane,
         "B179 backup-only and current Quick Compare parent contract changed")
    return output

def inspect(source=SOURCE,dest=DEST):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink() and source!=dest,
         "exact installed FM821 complete 1.3.11 parent unavailable")
    need(dest.suffix==".app" and dest.parent.is_dir() and
         not dest.parent.is_symlink() and not dest.is_symlink() and
         not dest.exists(),
         "new 1.3.12 app destination unavailable or already exists")
    info=source/"Contents/Info.plist"
    need(info.is_file() and not info.is_symlink(),
         "original Mac app plist missing")
    meta=plistlib.loads(info.read_bytes())
    need(meta.get("CFBundleName")==parent.DISPLAY and
         meta.get("CFBundleDisplayName")==parent.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and
         meta["CFBundleIdentifier"].endswith(parent.SUFFIX),
         "original full FM821 1.3.11 app identity mismatch")
    exe=meta.get("CFBundleExecutable")
    need(isinstance(exe,str) and bool(exe) and
         (source/"Contents/MacOS"/exe).is_file(),
         "original complete Companion native launcher missing")
    folder=runtime(source)
    audit=parent.audit_runtime(folder)
    need(audit["current_physical_identity"]=="FM-1_821" and
         audit["current_drum_fwsc_sha256"]==parent.FW_SHA,
         "old 1.3.11 runtime or drum asset identity changed")
    old=folder/ENTRY
    need(old.is_file() and not old.is_symlink(),
         "original complete Companion entrypoint missing")
    text=old.read_text(encoding="utf-8")
    # The real B166 parent accepts three existing recovery layers; preserve
    # the EXACT one used by this owner's actual complete 1.3.11 app.
    matches=[name for name in SUPPORTED_RECOVERY_PARENTS
             if text.count("import "+name+" as recovery")==1]
    need(len(matches)==1 and NEW_IMPORT not in text and
         sum(text.count("import "+name+" as recovery")
             for name in SUPPORTED_RECOVERY_PARENTS)==1,
         "expected exactly one B166-supported recovery-panel import in "+
         ENTRY+"; actual supported matches: "+repr(matches))
    active=matches[0]
    parent_file=folder/(active+".py")
    need(parent_file.is_file() and not parent_file.is_symlink(),
         "existing active recovery panel missing: "+active)
    parent_code=ast.parse(parent_file.read_text(encoding="utf-8"),
                          filename=parent_file.name)
    need(any(isinstance(node,ast.ClassDef) and node.name=="RecoveryPanel"
             for node in parent_code.body),
         "existing active recovery panel has no RecoveryPanel class: "+active)
    patched=text.replace("import "+active+" as recovery",NEW_IMPORT,1)
    ast.parse(patched,filename=ENTRY)
    modules=module_content()
    # Reviewed new pane defaults to current Quick Compare, but this physical
    # app may select Portable or Restore. Do not introduce/downgrade features.
    pane=modules[NEW_FILES[1]]
    need(pane.count(PANE_PARENT_IMPORT)==1,
         "reviewed B179 backup pane inheritance marker changed")
    pane=pane.replace(PANE_PARENT_IMPORT,"import "+active+" as previous",1)
    ast.parse(pane,filename=NEW_FILES[1])
    modules[NEW_FILES[1]]=pane
    for name in NEW_FILES:
        need(not (folder/name).exists() and not (folder/name).is_symlink(),
             "B179 add-on module already exists in current app: "+name)
    firmware=parent.resource_path(source)
    need(firmware.is_file() and not firmware.is_symlink() and
         sha(firmware.read_bytes())==parent.FW_SHA and
         len(firmware.read_bytes())==parent.FW_BYTES,
         "original pinned complete FM821 FWSC was changed")
    return source,dest,meta,patched,modules,{
        "status":"PASS B179 read-only full Mac Companion preflight",
        "parent_full_companion":str(source),"new_companion":str(dest),
        "original_FM821_bundled_FWSC_sha256":parent.FW_SHA,
        "preserved_full_companion_runtime_modules":audit["full_python_modules_ast_checked"],
        "new_UI_parent":active,
        "existing_recovery_import_preserved_by_subclass":True,
        "extra_files":list(NEW_FILES),
        "all_physical_writer_modules_untouched":True,
        "bootloader_touched":False,
        "device_access":False,"fwsc_generated":False,
        "FM821_backup_hardware_verified":False,
        "B177_firmware_installation_approved":False,
    }

def verify(source,dest,meta,patched,modules,*,signed=False):
    """Before signing, demand byte-identical native host; after, trust only
    the original B124 signer plus strict macOS code-signature verification.
    All non-signature source modules and bundled firmware retain byte hashes.
    """
    src=Path(source);dst=Path(dest)
    need(dst.is_dir() and not dst.is_symlink(),
         "new complete 1.3.12 app not found")
    rt_old=runtime(src);rt_new=runtime(dst)
    manifest=plistlib.loads((dst/"Contents/Info.plist").read_bytes())
    need(manifest.get("CFBundleName")==manifest.get("CFBundleDisplayName")==DISPLAY and
         manifest.get("CFBundleIdentifier")==meta["CFBundleIdentifier"]+SUFFIX and
         manifest.get("CFBundleExecutable")==meta["CFBundleExecutable"],
         "Mac bundle identity or native host changed")
    before={p.name:sha(p.read_bytes()) for p in rt_old.glob("*.py")
            if p.is_file() and not p.is_symlink()}
    after={p.name:sha(p.read_bytes()) for p in rt_new.glob("*.py")
           if p.is_file() and not p.is_symlink()}
    need(set(after)==set(before)|set(NEW_FILES),
         "one or more COMPLETE Companion modules disappeared/changed")
    for name,old_sha in before.items():
        if name==ENTRY:
            need((rt_new/name).read_text(encoding="utf-8")==patched,
                 "complete companion entrypoint has unrelated edits")
        else:
            need(after[name]==old_sha,
                 "legacy editor, restore, transport or project module changed: "+name)
    for name,txt in modules.items():
        need((rt_new/name).read_text(encoding="utf-8")==txt,
             "B179 FM821 backup source differs from reviewed module: "+name)
    for previous in parent.RETAINED_STAGES:
        old=previous.resource_path(src)
        new=previous.resource_path(dst)
        need(old.is_file() and new.is_file() and
             sha(old.read_bytes())==previous.FW_SHA and
             new.read_bytes()==old.read_bytes(),
             "historical firmware asset or rollback chain changed")
    old=parent.resource_path(src);new=parent.resource_path(dst)
    need(old.is_file() and new.is_file() and
         sha(old.read_bytes())==parent.FW_SHA and
         new.read_bytes()==old.read_bytes(),
         "FM821 factory firmware resource mutated")
    exe=meta["CFBundleExecutable"]
    old_exe=src/"Contents/MacOS"/exe
    new_exe=dst/"Contents/MacOS"/exe
    need(old_exe.is_file() and new_exe.is_file() and
         not old_exe.is_symlink() and not new_exe.is_symlink(),
         "native Mac Companion launcher missing or symlinked")
    if not signed:
        # This check runs BEFORE the original codesign tool modifies Mach-O
        # LC_CODE_SIGNATURE, so it must remain byte-for-byte exact.
        need(new_exe.read_bytes()==old_exe.read_bytes(),
             "native Mac Companion executable changed BEFORE codesign")
        host_result={"macOS_signed_host_verified":False,
                     "native_host_pre_sign_byte_exact":True}
    else:
        host_result=verify_signed_native_host(src,dst,exe)
        host_result["native_host_pre_sign_byte_exact"]=True
    ast.parse((rt_new/ENTRY).read_text(encoding="utf-8"))
    for name in NEW_FILES:ast.parse((rt_new/name).read_text(encoding="utf-8"))
    need(parent.audit_runtime(rt_new)["current_physical_identity"]=="FM-1_821",
         "original full Companion runtime safety preflight failed after clone")
    return {
        "result":"PASS B179 full Companion clone verification",
        "complete_app_preserved":True,
        "physical_writers_byte_exact":True,
        "unchanged_firmware_assets":True,
        "new_fm821_UI_installed":True,
        "FM821_hardware_READ_verified":False,
        "fwsc_generated":False,"hardware_access":False,
        "B177_flash_approved":False,
        **host_result,
    }

def install(source,dest,meta,patched,modules):
    need(not Path(dest).exists() and not Path(dest).is_symlink(),
         "will NEVER overwrite existing full Companion")
    dest=Path(dest)
    stage_dir=Path(tempfile.mkdtemp(prefix=".bboy-fm821-b179-",dir=dest.parent))
    staged=stage_dir/dest.name
    try:
        shutil.copytree(source,staged,symlinks=True)
        folder=runtime(staged)
        with (folder/ENTRY).open("w",encoding="utf-8") as stream:
            stream.write(patched);stream.flush();os.fsync(stream.fileno())
        for name,code in modules.items():
            path=folder/name
            need(not path.exists() and not path.is_symlink(),
                 "destination B179 module already exists")
            with path.open("x",encoding="utf-8") as stream:
                stream.write(code);stream.flush();os.fsync(stream.fileno())
        info=dict(meta)
        info["CFBundleName"]=info["CFBundleDisplayName"]=DISPLAY
        info["CFBundleIdentifier"]+=SUFFIX
        with (staged/"Contents/Info.plist").open("wb") as stream:
            plistlib.dump(info,stream)
        # Prove the cloned native executable and all guarded resources are
        # EXACT before the original trusted macOS signer touches the Mach-O.
        before_sign=verify(source,staged,meta,patched,modules,signed=False)
        need(before_sign["native_host_pre_sign_byte_exact"] is True,
             "pre-sign executable equality not established")
        # Original B124 signer runs codesign --force --deep --sign -
        # and verifies signature; this legitimately changes the Mach-O.
        parent.signer()(staged)
        after_sign=verify(source,staged,meta,patched,modules,signed=True)
        if _is_macos():
            need(after_sign["macOS_signed_host_verified"] is True,
                 "post-sign native host verification incomplete on macOS")
        need(not dest.exists() and not dest.is_symlink(),
             "destination appeared while cloning; refuse overwrite")
        os.rename(staged,dest)
        return dest
    finally:
        shutil.rmtree(stage_dir,ignore_errors=True)

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preflight",action="store_true",
                      help="read-only inspect installed complete 1.3.11 and B179 modules")
    mode.add_argument("--install",action="store_true",
                      help="clone to NEW signed 1.3.12 Companion app; no device/FWSC")
    ap.add_argument("--source",type=Path,default=SOURCE)
    ap.add_argument("--dest",type=Path,default=DEST)
    args=ap.parse_args(argv)
    try:
        old,new,meta,patched,modules,report=inspect(args.source,args.dest)
        for key,value in report.items():print(key+":",value)
        if args.install:
            dst=install(old,new,meta,patched,modules)
            print("PASS installed NEW COMPLETE Companion clone:",dst)
            print("NO firmware flash / no device write / no B177 approval")
        return 0
    except (Stop,OSError,ValueError,RuntimeError,ImportError,
            plistlib.InvalidFileException,SyntaxError) as exc:
        print("STOP:",exc,file=sys.stderr)
        print("Existing 1.3.11 untouched / no device / no firmware",file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
