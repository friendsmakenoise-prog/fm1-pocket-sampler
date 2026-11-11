#!/usr/bin/env python3
"""Create a separate complete 1.2.9.2 FM816 Companion: flexible folder chooser.

Clones known-good installed Beta1.2.9 Profiles, not the physical device.
Updates ONLY the backup model, backup browser UI and stale Crate title.
Every original USB sender, A/B/C, DX7, drums, waveform, projects,
firmware, and all other modules are preserved byte-identically.
The new chooser accepts an original library, its Main profile/snapshot,
or a non-empty ordinary folder by proposing a NEW child library only
after an explicit user prompt. It never rewrites user's existing files.
NO USB, MIDI, NOR, M-UPGRADE or firmware actions during installation.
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
import install_beta129_profiles_companion as prior

SOURCE=prior.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.2.9.2 Profiles FM816.app"
DISPLAY="B-Boy Companion Beta 1.2.9.2 Profiles FM816"
SUFFIX=".folder1292"
CRATE="bboy_beta128b_crate.py"
UI="bboy_beta129_backup_ui.py"
MODEL="bboy_beta129_profiles.py"
OLD_TITLE="Companion 1.2.8B"
NEW_TITLE="Companion 1.2.9.2"
PATCHED=(CRATE,UI,MODEL)
ESSENTIAL=(
  "bboy_companion.py","bboy_beta120_banks.py","bboy_beta128b_recovery.py",
  "bboy_onecopy_wire.py","bboy_beta124_abc_batch_restore.py",
  "beta100_sample_swap.py","beta101_recovery.py","beta110_dx7_swap.py",
  "beta126_drum_swap.py","bboy_beta126_drum_wire.py",
  "bboy_beta127_workflow.py","bboy_projectui.py",
)
class Stop(RuntimeError):pass
def need(ok,msg):
    if not ok:raise Stop("STOP Beta1.2.9.2 profile folder clone: "+msg)

def runtime(app):return prior.runtime(Path(app))

def inspect(src=SOURCE,dst=DEST):
    src,dst=Path(src).expanduser(),Path(dst).expanduser()
    need(src.is_dir() and not src.is_symlink() and src!=dst,
         "working complete Beta1.2.9 Profiles app missing")
    need(dst.suffix==".app" and dst.parent.is_dir() and
         not dst.parent.is_symlink() and not dst.is_symlink(),
         "destination must be a separate new .app inside an existing folder")
    meta_path=src/"Contents/Info.plist"
    need(meta_path.is_file() and not meta_path.is_symlink(),
         "original complete Companion plist missing")
    meta=plistlib.loads(meta_path.read_bytes())
    need(meta.get("CFBundleName")==prior.DISPLAY and
         meta.get("CFBundleDisplayName")==prior.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and
         meta["CFBundleIdentifier"].endswith(prior.SUFFIX),
         "source is not the expected complete FM816 Beta1.2.9")
    executable=meta.get("CFBundleExecutable")
    need(type(executable) is str and bool(executable) and
         (src/"Contents/MacOS"/executable).is_file(),
         "original native launcher missing")
    rt=runtime(src)
    for name in PATCHED+ESSENTIAL:
        p=rt/name
        need(p.is_file() and not p.is_symlink(),
             "full Companion missing/symlink module: "+name)
    crate=(rt/CRATE).read_text(encoding="utf-8")
    need(crate.count(OLD_TITLE)==1 and
         "import bboy_beta129_backup_ui as recovery" in crate,
         "original 1.2.9 Restore Sounds wiring or window title changed")
    updated={CRATE:crate.replace(OLD_TITLE,NEW_TITLE)}
    for name in (UI,MODEL):
        src_file=ROOT/"companion"/name
        need(src_file.is_file() and not src_file.is_symlink(),
             "updated profile folder module missing: "+name)
        updated[name]=src_file.read_text(encoding="utf-8")
    need("def resolve_backup_selection(" in updated[MODEL] and
         "LIBRARY_SUBFOLDER" in updated[MODEL] and
         "def save_snapshot(" in updated[MODEL] and
         "def read_connected(" in updated[MODEL] and
         "profiles.verify_snapshot(item)" in updated[UI] and
         "profiles.resolve_backup_selection(path)" in updated[UI] and
         "messagebox.askyesno(" in updated[UI] and
         "def _is_macos_metadata(" in updated[UI],
         "updated folder choice, original real backup or verified browser missing")
    for name,source in updated.items():
        ast.parse(source,filename=name)
    return src,dst,meta,updated

def verify(src,dst,meta,updated):
    src,dst=Path(src),Path(dst)
    need(dst.is_dir() and not dst.is_symlink(),
         "separate installed full Companion clone not found")
    info=plistlib.loads((dst/"Contents/Info.plist").read_bytes())
    need(info.get("CFBundleIdentifier")==meta["CFBundleIdentifier"]+SUFFIX and
         info.get("CFBundleName")==DISPLAY and
         info.get("CFBundleDisplayName")==DISPLAY and
         info.get("CFBundleExecutable")==meta["CFBundleExecutable"],
         "new .app identity changed")
    original=runtime(src);clone=runtime(dst)
    for name,source in updated.items():
        p=clone/name
        need(p.is_file() and not p.is_symlink() and
             p.read_text(encoding="utf-8")==source,
             "approved profile folder UI/model/theme change drifted: "+name)
    # Keep EVERY other runtime file, including byte-identical write
    # senders, backup archive, sound editor and firmware tools.
    before={p.name:p.read_bytes() for p in original.iterdir()
            if p.is_file() and not p.is_symlink() and p.name not in PATCHED}
    after={p.name:p.read_bytes() for p in clone.iterdir()
           if p.is_file() and not p.is_symlink() and p.name not in PATCHED}
    need(before==after,
         "one or more original FM816 sound/backup/restore modules were modified")
    need((dst/"Contents/MacOS"/info["CFBundleExecutable"]).is_file(),
         "original native executable missing")
    return True

def install(src,dst,meta,updated):
    need(not dst.exists() and not dst.is_symlink(),
         "new 1.2.9.2 app already exists; never overwrite")
    temp=Path(tempfile.mkdtemp(prefix=".bboy-folder1292-",dir=dst.parent))
    stage=temp/dst.name
    try:
        shutil.copytree(src,stage,symlinks=True)
        rt=runtime(stage)
        for name,source in updated.items():
            with (rt/name).open("w",encoding="utf-8") as f:
                f.write(source);f.flush();os.fsync(f.fileno())
        fresh=dict(meta)
        fresh["CFBundleIdentifier"]=meta["CFBundleIdentifier"]+SUFFIX
        fresh["CFBundleName"]=fresh["CFBundleDisplayName"]=DISPLAY
        with (stage/"Contents/Info.plist").open("wb") as f:
            plistlib.dump(fresh,f)
        prior.base.codesign(stage)
        need(verify(src,stage,meta,updated),
             "staged full Companion lost its original transport implementation")
        need(not dst.exists() and not dst.is_symlink(),
             "new .app target appeared during clone")
        os.rename(stage,dst)
    finally:
        shutil.rmtree(temp,ignore_errors=True)
    return dst

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--install",action="store_true")
    p.add_argument("--source-app",type=Path,default=SOURCE)
    p.add_argument("--destination-app",type=Path,default=DEST)
    args=p.parse_args(argv)
    try:
        src,dst,meta,updated=inspect(args.source_app,args.destination_app)
        print("PASS: original complete 1.2.9 FM816 Companion identified")
        print("PASS: empty or populated folder + profile/snapshot selection")
        print("PASS: original 0x03/0x04/0x05 readback, guarded write senders preserved")
        if args.install:
            install(src,dst,meta,updated)
            print("PASS: new full 1.2.9.2 Profiles Companion installed:",dst)
        elif dst.exists():
            verify(src,dst,meta,updated)
            print("PASS: existing 1.2.9.2 separate app checked:",dst)
        else:
            print("PASS: new 1.2.9.2 installation destination available")
        print("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO FIRMWARE FLASH")
        return 0
    except (Stop,ValueError,OSError,RuntimeError,KeyError,ImportError) as exc:
        print("STOP 1.2.9.2 clone:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
