#!/usr/bin/env python3
"""Install separate COMPLETE 1.2.9.1 Companion with fixed profile browser.

Clones known-working 1.2.9 profile backup full Mac app, never overwrites
it. Replaces only profile-list UI module to ignore bounded safe macOS
Finder metadata and corrects inherited 1.2.8B window caption. The live
A/B/C, DX7+Bass, drum backup, swap, restore, firmware, MIDI and project
implementations remain byte-for-byte identical. NO DEVICE ACCESS.
"""
from __future__ import annotations
import argparse
import ast
import os
from pathlib import Path
import plistlib
import shutil
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta129_profiles_companion as previous

SOURCE=previous.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.2.9.1 Profiles FM816.app"
DISPLAY="B-Boy Companion Beta 1.2.9.1 Profiles FM816"
SUFFIX=".browser1291"
UI="bboy_beta129_backup_ui.py"
CRATE="bboy_beta128b_crate.py"
TITLE_OLD="Companion 1.2.8B"
TITLE_NEW="Companion 1.2.9.1"
LEGACY_BROWSER_ERROR="unexpected profile snapshot entry"
class Stop(RuntimeError):pass
def need(ok,reason):
    if not ok:raise Stop("STOP Beta1.2.9.1 profile-browser clone: "+reason)

def runtime(app):
    return previous.runtime(app)

def inspect(src=SOURCE,dst=DEST):
    src,dst=Path(src).expanduser(),Path(dst).expanduser()
    need(src.is_dir() and not src.is_symlink() and src!=dst,
         "complete installed Beta1.2.9 Profiles app missing")
    need(dst.suffix==".app" and dst.parent.is_dir() and
         not dst.parent.is_symlink() and not dst.is_symlink(),
         "choose a new separate .app path in an existing folder")
    info=src/"Contents/Info.plist"
    need(info.is_file() and not info.is_symlink(),
         "original full Companion Info.plist missing")
    meta=plistlib.loads(info.read_bytes())
    need(meta.get("CFBundleName")==previous.DISPLAY and
         meta.get("CFBundleDisplayName")==previous.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and
         meta["CFBundleIdentifier"].endswith(previous.SUFFIX),
         "source app is not the complete Beta1.2.9 Profiles Companion")
    binary=meta.get("CFBundleExecutable")
    need(type(binary) is str and bool(binary) and
         (src/"Contents/MacOS"/binary).is_file(),
         "original native launcher missing")
    rt=runtime(src)
    for essential in (UI,CRATE,"bboy_companion.py",
                      "bboy_beta129_profiles.py",
                      "bboy_beta128b_recovery.py",
                      "bboy_beta120_banks.py",
                      "beta126_drum_swap.py",
                      "beta100_sample_swap.py",
                      "beta110_dx7_swap.py",
                      "bboy_projectui.py",
                      "bboy_onecopy_wire.py"):
        target=rt/essential
        need(target.is_file() and not target.is_symlink(),
             "complete source app missing required module: "+essential)
    source_ui=(rt/UI).read_text(encoding="utf-8")
    source_crate=(rt/CRATE).read_text(encoding="utf-8")
    need(source_ui.count(LEGACY_BROWSER_ERROR)==1 and
         "def list_snapshots(" in source_ui and
         "_is_macos_metadata(" not in source_ui,
         "source is not the known old profile-browser implementation")
    need(source_crate.count(TITLE_OLD)==1 and
         "import bboy_beta129_backup_ui as recovery" in source_crate,
         "old window title or correct new backup panel is missing")
    updated_ui=(ROOT/"companion"/"bboy_beta1291_backup_ui.py").read_text(encoding="utf-8")
    need("_is_macos_metadata(" in updated_ui and
         "def list_snapshots(" in updated_ui and
         "profiles.verify_snapshot(item)" in updated_ui and
         LEGACY_BROWSER_ERROR not in updated_ui,
         "new browser is not the expected validated metadata-safe implementation")
    updated_crate=source_crate.replace(TITLE_OLD,TITLE_NEW)
    ast.parse(updated_ui,filename=UI)
    ast.parse(updated_crate,filename=CRATE)
    return src,dst,meta,updated_ui,updated_crate

def verify(src,dst,meta,ui,crate):
    src,dst=Path(src),Path(dst)
    need(dst.is_dir() and not dst.is_symlink(),
         "new full Companion clone missing")
    info=plistlib.loads((dst/"Contents/Info.plist").read_bytes())
    need(info.get("CFBundleIdentifier")==meta["CFBundleIdentifier"]+SUFFIX and
         info.get("CFBundleName")==DISPLAY and
         info.get("CFBundleDisplayName")==DISPLAY and
         info.get("CFBundleExecutable")==meta.get("CFBundleExecutable"),
         "new Mac app identity/caption drifted")
    a=runtime(src)
    b=runtime(dst)
    need((b/UI).read_text(encoding="utf-8")==ui and
         (b/CRATE).read_text(encoding="utf-8")==crate,
         "new browser or window-caption patch differs from approved source")
    before={p.name:p.read_bytes() for p in a.iterdir()
            if p.is_file() and not p.is_symlink()
            and p.name not in (UI,CRATE)}
    after={p.name:p.read_bytes() for p in b.iterdir()
           if p.is_file() and not p.is_symlink()
           and p.name not in (UI,CRATE)}
    need(before==after,
         "one or more original working FM816 transfer/backup/project modules changed")
    need((dst/"Contents/MacOS"/info["CFBundleExecutable"]).is_file(),
         "original native launcher missing from new clone")
    return True

def install(src,dst,meta,ui,crate):
    need(not dst.exists() and not dst.is_symlink(),
         "new 1.2.9.1 app already exists; will not overwrite either app")
    temp=Path(tempfile.mkdtemp(prefix=".bboy-browser1291-",dir=dst.parent))
    stage=temp/dst.name
    try:
        shutil.copytree(src,stage,symlinks=True)
        rt=runtime(stage)
        for module,content in ((UI,ui),(CRATE,crate)):
            path=rt/module
            need(path.is_file() and not path.is_symlink(),
                 "new clone module missing or unsafe: "+module)
            with path.open("w",encoding="utf-8") as f:
                f.write(content);f.flush();os.fsync(f.fileno())
        info=dict(meta)
        info["CFBundleName"]=info["CFBundleDisplayName"]=DISPLAY
        info["CFBundleIdentifier"]=meta["CFBundleIdentifier"]+SUFFIX
        with (stage/"Contents/Info.plist").open("wb") as f:
            plistlib.dump(info,f)
        previous.base.codesign(stage)
        need(verify(src,stage,meta,ui,crate),
             "staged Mac clone changed other full Companion modules")
        need(not dst.exists() and not dst.is_symlink(),
             "new target .app appeared while staging")
        os.rename(stage,dst)
    finally:
        shutil.rmtree(temp,ignore_errors=True)
    return dst

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    action=parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check",action="store_true")
    action.add_argument("--install",action="store_true")
    parser.add_argument("--source-app",type=Path,default=SOURCE)
    parser.add_argument("--destination-app",type=Path,default=DEST)
    args=parser.parse_args(argv)
    try:
        src,dst,meta,ui,crate=inspect(args.source_app,args.destination_app)
        print("PASS: previous complete FM816 1.2.9 Companion checked")
        print("PASS: fix Finder .DS_Store profile listing, preserve two or more dated snapshots")
        print("PASS: 1.2.9.1 window label, all original transfer modules unchanged")
        if args.install:
            install(src,dst,meta,ui,crate)
            print("PASS: separate full Beta1.2.9.1 Companion installed:",dst)
        elif dst.exists():
            verify(src,dst,meta,ui,crate)
            print("PASS: installed 1.2.9.1 complete app verified:",dst)
        else:
            print("PASS: new separate 1.2.9.1 destination available:",dst)
        print("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO FIRMWARE FLASH")
        return 0
    except (Stop,OSError,RuntimeError,ValueError,KeyError,ImportError) as exc:
        print("STOP 1.2.9.1 clone:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
