#!/usr/bin/env python3
"""Install B-BOY Companion 1.3.1 — portable future-firmware profiles.

Clones COMPLETE installed Beta1.3.0 Restore Profiles FM816.app into a
NEW full Mac app with only the Restore Sounds UI import/title changed
and two NEW offline portable-export/compatibility files. No existing
backup, physical transfer, firmware source, project or sound editor
is modified. NO USB/NOR/M-UPGRADE actions in this installer.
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
import install_beta130_restore_profiles_companion as previous

SOURCE=previous.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.1 Portable Profiles FM816.app"
DISPLAY="B-Boy Companion Beta 1.3.1 Portable Profiles FM816"
SUFFIX=".portable131"
CRATE="bboy_beta128b_crate.py"
OLD="import bboy_beta130_restore_ui as recovery"
NEW="import bboy_beta131_portable_ui as recovery"
OLD_TITLE="Companion 1.3.0"
NEW_TITLE="Companion 1.3.1"
MODULES=("bboy_beta131_portable_profile.py","bboy_beta131_portable_ui.py")
REQUIRED=(
    "bboy_companion.py","bboy_beta130_restore_ui.py",
    "bboy_beta130_restore_profile.py","bboy_beta129_profiles.py",
    "bboy_beta129_backup_ui.py","bboy_beta128b_recovery.py",
    "bboy_beta120_banks.py","beta100_sample_swap.py",
    "beta110_dx7_swap.py","beta126_drum_swap.py",
    "bboy_beta130_fm816_sample_restore.py",
    "bboy_beta130_fm816_dx7_restore.py",
    "bboy_beta127_workflow.py","bboy_beta124_drum_bank.py",
    "bboy_projectui.py","bboy_usb.py"
)
class Stop(RuntimeError):pass
def need(ok,message):
    if not ok:raise Stop("STOP Beta1.3.1 portable Companion: "+message)
def runtime(app):return previous.runtime(app)

def inspect(source=SOURCE,dest=DEST):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink() and source!=dest,
         "complete installed Beta1.3.0 Restore Profiles app missing")
    need(dest.suffix==".app" and dest.parent.is_dir() and
         not dest.parent.is_symlink() and not dest.is_symlink(),
         "destination must be a separate app in an existing folder")
    info=source/"Contents/Info.plist"
    need(info.is_file() and not info.is_symlink(),
         "complete source app plist unavailable")
    meta=plistlib.loads(info.read_bytes())
    need(meta.get("CFBundleName")==previous.DISPLAY and
         meta.get("CFBundleDisplayName")==previous.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and
         meta["CFBundleIdentifier"].endswith(previous.SUFFIX),
         "source is not installed complete Beta1.3.0")
    executable=meta.get("CFBundleExecutable")
    need(type(executable) is str and bool(executable) and
         (source/"Contents/MacOS"/executable).is_file(),
         "complete native Companion executable missing")
    rt=runtime(source)
    for name in (CRATE,)+REQUIRED:
        path=rt/name
        need(path.is_file() and not path.is_symlink(),
             "complete prior feature missing: "+name)
    old_crate=(rt/CRATE).read_text(encoding="utf-8")
    need(old_crate.count(OLD)==1 and old_crate.count(OLD_TITLE)==1 and
         NEW not in old_crate,
         "source restore import/title changed since Beta1.3.0")
    new_crate=old_crate.replace(OLD,NEW).replace(OLD_TITLE,NEW_TITLE)
    ast.parse(new_crate,filename=CRATE)
    bundled={}
    for name in MODULES:
        path=ROOT/"companion"/name
        need(path.is_file() and not path.is_symlink() and
             not (rt/name).exists() and not (rt/name).is_symlink(),
             "portable profile module missing or already present: "+name)
        source_text=path.read_text(encoding="utf-8")
        ast.parse(source_text,filename=name)
        bundled[name]=source_text
    need("def ulaw_to_pcm16(" in bundled[MODULES[0]] and
         "def export(" in bundled[MODULES[0]] and
         "def verify(" in bundled[MODULES[0]] and
         "physical_transfer_authorized" in bundled[MODULES[0]] and
         "class RecoveryPanel(earlier.RecoveryPanel)" in bundled[MODULES[1]] and
         "portable.export(" in bundled[MODULES[1]] and
         "portable.verify(" in bundled[MODULES[1]],
         "portable export, profile verification or original full Restore UI absent")
    return source,dest,meta,new_crate,bundled

def verify(source,dest,meta,new_crate,bundled):
    source,dest=Path(source),Path(dest)
    need(dest.is_dir() and not dest.is_symlink(),
         "new app clone not installed")
    info=plistlib.loads((dest/"Contents/Info.plist").read_bytes())
    need(info.get("CFBundleIdentifier")==meta["CFBundleIdentifier"]+SUFFIX and
         info.get("CFBundleName")==DISPLAY and
         info.get("CFBundleDisplayName")==DISPLAY and
         info.get("CFBundleExecutable")==meta["CFBundleExecutable"],
         "installed app identity mismatch")
    a=runtime(source);b=runtime(dest)
    need((b/CRATE).read_text(encoding="utf-8")==new_crate,
         "portable Restore Sounds route/title not pinned")
    for name,text in bundled.items():
        path=b/name
        need(path.is_file() and not path.is_symlink() and
             path.read_text(encoding="utf-8")==text,
             "portable module was modified unexpectedly: "+name)
    original={p.name:p.read_bytes() for p in a.iterdir()
              if p.is_file() and not p.is_symlink() and p.name!=CRATE}
    clone={p.name:p.read_bytes() for p in b.iterdir()
           if p.is_file() and not p.is_symlink()
           and p.name not in MODULES and p.name!=CRATE}
    need(original==clone,"old FM816 sound, project, backup or write client modified")
    need((dest/"Contents/MacOS"/info["CFBundleExecutable"]).is_file(),
         "original native executable absent")
    return True

def install(source,dest,meta,crate,bundled):
    need(not dest.exists() and not dest.is_symlink(),
         "separate 1.3.1 app already exists; never overwrite")
    workspace=Path(tempfile.mkdtemp(prefix=".bboy-portable131-",dir=dest.parent))
    staged=workspace/dest.name
    try:
        shutil.copytree(source,staged,symlinks=True)
        rt=runtime(staged)
        with (rt/CRATE).open("w",encoding="utf-8") as f:
            f.write(crate);f.flush();os.fsync(f.fileno())
        for name,text in bundled.items():
            with (rt/name).open("x",encoding="utf-8") as f:
                f.write(text);f.flush();os.fsync(f.fileno())
        revised=dict(meta)
        revised["CFBundleIdentifier"]=meta["CFBundleIdentifier"]+SUFFIX
        revised["CFBundleName"]=revised["CFBundleDisplayName"]=DISPLAY
        with (staged/"Contents/Info.plist").open("wb") as f:plistlib.dump(revised,f)
        previous.previous.prior.base.codesign(staged)
        need(verify(source,staged,meta,crate,bundled),
             "new app verification or original client preservation failed")
        need(not dest.exists() and not dest.is_symlink(),
             "destination appeared during install")
        os.rename(staged,dest)
    finally:
        shutil.rmtree(workspace,ignore_errors=True)
    return dest

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--install",action="store_true")
    ap.add_argument("--source-app",type=Path,default=SOURCE)
    ap.add_argument("--destination-app",type=Path,default=DEST)
    args=ap.parse_args(argv)
    try:
        source,dest,meta,crate,bundled=inspect(args.source_app,args.destination_app)
        print("PASS: installed complete 1.3.0 FM816 Companion preserved")
        print("PASS: firmware-neutral sounds, pad WAVs and read-only capability preview")
        if args.install:
            install(source,dest,meta,crate,bundled)
            print("PASS: separate B-BOY Companion 1.3.1 installed:",dest)
        elif dest.exists():
            verify(source,dest,meta,crate,bundled)
            print("PASS: existing 1.3.1 complete app verified:",dest)
        else:
            print("PASS: separate 1.3.1 destination available:",dest)
        print("NO USB / MIDI / NOR / M-UPGRADE / FIRMWARE FLASH")
        return 0
    except (Stop,ValueError,OSError,RuntimeError,KeyError,ImportError) as exc:
        print("STOP Beta1.3.1 clone:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
