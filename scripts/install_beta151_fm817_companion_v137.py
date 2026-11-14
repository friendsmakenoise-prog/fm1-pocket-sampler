#!/usr/bin/env python3
"""Install FULL Companion 1.3.7 with an app-bundled, SHA-pinned FM817 FWSC.

Fixes macOS Errno 1 TCC/Files-and-Folders denial when the running .app opens
~/Documents/GitHub/.../beta148...fwsc during sound-profile/drum restore.

Inputs are only read by this offline Terminal installer. The FULL installed
Companion 1.3.6 is cloned to a separate signed 1.3.7 app and the exact
reviewed FM817 FWSC is copied INSIDE that app's Python runtime resources.
The running app no longer follows an automatic firmware path in Documents.

No device I/O, firmware update, flash write, MIDI or USB action here.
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
import install_beta150_fm817_companion_v136 as prior
import stageaz_fwsc as fw

SOURCE=prior.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.7 FM817 Complete.app"
DISPLAY="B-Boy Companion Beta 1.3.7 FM817 Complete"
SUFFIX=".fm817portable137"

FW_SHA=prior.prior.FM817_FW_SHA
FW_DEFAULT=ROOT/prior.prior.FM817_FW_REL
FW_BYTES=699956
FW_NAME="FM817_Beta148_LED_UI_OWNER_MANUAL_TRIAL_CANDIDATE.fwsc"
ASSET_DIR="fm817_verified"
MODULES=("bboy_beta127_workflow.py","bboy_beta126_drum_ui.py")


class Stop(RuntimeError):
    pass


def need(cond,why):
    if not cond:
        raise Stop("STOP FM817 1.3.7 Companion: "+why)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def verified_firmware(path):
    """Offline input SHA + wrapper checks; fail closed if macOS blocks it."""
    p=Path(path).expanduser()
    need(p.is_file() and not p.is_symlink(),
         "reviewed FM817 package missing or unsafe: "+str(p))
    try:
        raw=p.read_bytes()
    except PermissionError as exc:
        raise Stop(
            "macOS denied Terminal access to the reviewed FM817 FWSC: "+
            str(p)+". Select a copy in an accessible folder using --firmware."
        ) from exc
    need(len(raw)==FW_BYTES and digest(raw)==FW_SHA,
         "reviewed FM817 firmware package SHA-256/length mismatch; no install")
    logical,parts=fw.parse(raw,"FM-1_817")
    need(len(parts)==8 and len(parts[0]["raw"])==fw.FLASH,
         "FM817 firmware wrapper/member geometry differs from reviewed package")
    return raw


def runtime(app):
    return prior.runtime(app)


def resource_path(app):
    return runtime(app)/ASSET_DIR/FW_NAME


def patch_workflow(raw):
    need("FIRMWARE_CANDIDATES=(" in raw and
         prior.prior.FM817_FW_REL in raw,
         "installed 1.3.6 drum workflow no longer uses reviewed FM817 candidate")
    a=raw.index("FIRMWARE_CANDIDATES=(")
    b=raw.index("\n\nclass Stop(",a)
    replacement=(
        "# An immutable, SHA-pinned reference installed WITH this Companion;\n"
        "# do not load ~/Documents/GitHub or a user firmware build tree by default.\n"
        "VERIFIED_FM817_FWSC=(Path(__file__).resolve().parent/"
        +repr(ASSET_DIR)+"/"+repr(FW_NAME)+")\n"
        "VERIFIED_FM817_SHA256="+repr(FW_SHA)+"\n"
        "FIRMWARE_CANDIDATES=(VERIFIED_FM817_FWSC,)"
    )
    result=raw[:a]+replacement+raw[b:]
    need("REPO_ROOT/\"hardware/ac791n/build/" not in result and
         "FIRMWARE_CANDIDATES=(VERIFIED_FM817_FWSC,)" in result and
         'plan.firmware_plain(path)' in result,
         "default device reference still reads developer build or bypasses SHA")
    ast.parse(result,filename="bboy_beta127_workflow.py")
    return result


def patch_advanced_drum(raw):
    old='tab.b126_fwsc=tk.StringVar(value="")'
    need(raw.count(old)==1,
         "original advanced drum FWSC input has moved; refusing blind UI patch")
    replacement=(
        "tab.b126_fwsc=tk.StringVar(value=str("
        "Path(__file__).resolve().parent/"
        +repr(ASSET_DIR)+"/"+repr(FW_NAME)+"))"
    )
    result=raw.replace(old,replacement,1)
    need("plan.firmware_plain(path)" in result and
         "plan.prepare(tab.b126_fwsc.get()" in result,
         "advanced drum planner no longer verifies exact FWSC")
    ast.parse(result,filename="bboy_beta126_drum_ui.py")
    return result


def patched_modules(folder):
    changes={}
    for name in MODULES:
        p=folder/name
        need(p.is_file() and not p.is_symlink(),
             "complete Companion drum module missing: "+name)
        raw=p.read_text(encoding="utf-8")
        updated=patch_workflow(raw) if name==MODULES[0] else patch_advanced_drum(raw)
        need(updated!=raw,"expected bundled-reference change missing: "+name)
        changes[name]=updated
    return changes


def inspect(source=SOURCE,dest=DEST,firmware=FW_DEFAULT):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink() and source!=dest,
         "complete installed 1.3.6 source app missing or unsafe")
    need(dest.suffix==".app" and dest.parent.is_dir() and
         not dest.parent.is_symlink() and not dest.is_symlink(),
         "new 1.3.7 app location invalid")
    info_path=source/"Contents/Info.plist"
    need(info_path.is_file() and not info_path.is_symlink(),
         "source full Companion has no Info.plist")
    meta=plistlib.loads(info_path.read_bytes())
    need(meta.get("CFBundleName")==prior.DISPLAY and
         meta.get("CFBundleDisplayName")==prior.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and
         meta["CFBundleIdentifier"].endswith(prior.SUFFIX),
         "source must be the complete installed 1.3.6, not a partial/lab app")
    exe=meta.get("CFBundleExecutable","")
    need(isinstance(exe,str) and exe and
         (source/"Contents/MacOS"/exe).is_file(),
         "source native Companion executable missing")
    rt=runtime(source)
    previous_audit=prior.audit_runtime(rt)
    need(previous_audit["old_FM816_library_markers_accepted"] is True and
         previous_audit["live_device_writes_require_FM817"] is True,
         "source v1.3.6 full sound/identity audit did not pass")
    changes=patched_modules(rt)
    # Run prior whole-runtime audit against the resulting source BEFORE
    # copying anything or touching user backups.
    prior.audit_runtime(rt,changes)
    need(not resource_path(source).exists() and
         not resource_path(source).is_symlink(),
         "source app unexpectedly already contains a bundled firmware file")
    firmware_bytes=verified_firmware(firmware)
    return source,dest,meta,changes,firmware_bytes


def verify(source,dest,meta,changes,firmware_bytes):
    source,dest=Path(source),Path(dest)
    need(dest.is_dir() and not dest.is_symlink(),
         "new 1.3.7 full app not found")
    fresh=plistlib.loads((dest/"Contents/Info.plist").read_bytes())
    need(fresh.get("CFBundleName")==DISPLAY and
         fresh.get("CFBundleDisplayName")==DISPLAY and
         fresh.get("CFBundleIdentifier")==meta["CFBundleIdentifier"]+SUFFIX and
         fresh.get("CFBundleExecutable")==meta.get("CFBundleExecutable"),
         "complete 1.3.7 bundle identity/executable changed")
    before,after=runtime(source),runtime(dest)
    for name,code in changes.items():
        target=after/name
        need(target.is_file() and not target.is_symlink() and
             target.read_text(encoding="utf-8")==code,
             "installed full Companion patch differs: "+name)
    old={p.name:p.read_bytes() for p in before.iterdir()
         if p.is_file() and not p.is_symlink() and p.name not in MODULES}
    new={p.name:p.read_bytes() for p in after.iterdir()
         if p.is_file() and not p.is_symlink() and p.name not in MODULES}
    need(old==new,"unmodified full Companion sound/project module was changed")
    asset=resource_path(dest)
    need(asset.is_file() and not asset.is_symlink() and
         len(asset.read_bytes())==FW_BYTES and
         digest(asset.read_bytes())==FW_SHA and
         asset.read_bytes()==firmware_bytes,
         "embedded exact FM817 firmware resource is missing or different")
    need(not (after/"fm817_verified").is_symlink() and
         (dest/"Contents/MacOS"/fresh["CFBundleExecutable"]).is_file(),
         "unsafe embedded reference or native app launcher")
    prior.audit_runtime(after)
    # Don't mutate or replace the existing 1.3.6 app or any backup.
    return True


def install(source,dest,meta,changes,firmware_bytes):
    need(not dest.exists() and not dest.is_symlink(),
         "1.3.7 destination already exists; never overwrite full Companion")
    tmp=Path(tempfile.mkdtemp(prefix=".bboy-fm817-asset137-",dir=dest.parent))
    staged=tmp/dest.name
    try:
        shutil.copytree(source,staged,symlinks=True)
        root=runtime(staged)
        for name,code in changes.items():
            with (root/name).open("w",encoding="utf-8") as f:
                f.write(code);f.flush();os.fsync(f.fileno())
        asset=resource_path(staged)
        asset.parent.mkdir(mode=0o755)
        with asset.open("xb") as f:
            f.write(firmware_bytes);f.flush();os.fsync(f.fileno())
        meta=dict(meta)
        meta["CFBundleIdentifier"]+=SUFFIX
        meta["CFBundleName"]=meta["CFBundleDisplayName"]=DISPLAY
        with (staged/"Contents/Info.plist").open("wb") as f:
            plistlib.dump(meta,f)
        # Reuse the same tested native host codesign route as full 1.3.6.
        prior.prior.prior.previous.previous.prior.previous.previous.prior.base.codesign(staged)
        previous_meta=plistlib.loads((source/"Contents/Info.plist").read_bytes())
        verify(source,staged,previous_meta,changes,firmware_bytes)
        need(not dest.exists() and not dest.is_symlink(),
             "another app appeared at the destination before install")
        os.rename(staged,dest)
    finally:
        shutil.rmtree(tmp,ignore_errors=True)
    return dest


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    action=parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check",action="store_true")
    action.add_argument("--install",action="store_true")
    parser.add_argument("--firmware",type=Path,default=FW_DEFAULT,
                        help="exact reviewed FM817 FWSC; default from repo build")
    parser.add_argument("--source-app",type=Path,default=SOURCE)
    parser.add_argument("--destination-app",type=Path,default=DEST)
    args=parser.parse_args(argv)
    try:
        # A fully installed 1.3.7 app must be independently verifiable
        # without continued access to the developer's Documents folder.
        fw_input=args.firmware
        if args.check and args.firmware==FW_DEFAULT and args.destination_app.is_dir():
            fw_input=resource_path(args.destination_app)
        source,dest,meta,changes,firmware_bytes=inspect(
            args.source_app,args.destination_app,fw_input)
        if args.install:
            install(source,dest,meta,changes,firmware_bytes)
            print("PASS: complete FM817 Companion 1.3.7 installed:",dest)
        elif dest.exists():
            verify(source,dest,meta,changes,firmware_bytes)
            print("PASS: installed FM817 Companion 1.3.7 + bundled FWSC verified")
        else:
            print("PASS: complete 1.3.6 source and SHA-pinned FM817 firmware ready")
        print("COMPLETE APP: inherited sound profiles, 3-slot restore, DX7/Bass, "+
              "16 drums, waveform editor, recorder, BBP1 projects retained")
        print("VERIFIED FWSC SHA256:",FW_SHA)
        print("FM817 reference is inside app; no default ~/Documents/GitHub access")
        print("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO PHYSICAL FLASH")
        return 0
    except (Stop,PermissionError,OSError,ValueError,KeyError,ImportError,
            RuntimeError,SyntaxError) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
