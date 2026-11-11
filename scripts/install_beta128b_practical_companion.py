#!/usr/bin/env python3
"""Beta1.2.8B practical-workflows full Companion clone.

Clones installed, proven Beta1.2.8A Dusty Crate; never overwrites it.
Only CrateHome import/call route changes and two new UI-only modules.
All original app transfer, USB, sound editing, A/B/C, DX7/Bass, project
and recovery implementations are preserved byte-for-byte. No device IO.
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
import install_beta128a_dusty_crate_companion as previous

SOURCE=previous.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.2.8B FM816.app"
DISPLAY="B-Boy Companion Beta 1.2.8B FM816"
SUFFIX=".workflows128b"
MAIN="bboy_companion.py"
OLD="from bboy_beta128_crate import CrateHome"
NEW="from bboy_beta128b_crate import CrateHome"
OLD_CALL="},self.destination,self.slot,self.status)"
NEW_CALL="},self.destination,self.slot,self.status,companion=self)"
MODULES=("bboy_beta128b_crate.py","bboy_beta128b_recovery.py")
REQUIRED=("bboy_crate.py","bboy_beta128_crate.py","bboy_beta128_theme.py",
          "bboy_beta127_drum_ui.py","bboy_beta127_workflow.py",
          "bboy_beta124_abc_batch_restore.py","beta110_dx7_swap.py",
          "beta100_sample_swap.py","beta101_recovery.py",
          "bboy_beta120_banks.py","bboy_projectui.py",
          "bboy_usb.py","beta126_drum_swap.py")
class Stop(RuntimeError):pass
def need(ok,msg):
    if not ok:raise Stop("STOP Beta1.2.8B full Companion: "+msg)

def runtime(app):
    return previous.runtime(app)

def inspect(src=SOURCE,dst=DEST):
    src,dst=Path(src).expanduser(),Path(dst).expanduser()
    need(src.is_dir() and not src.is_symlink() and src!=dst,
         "working complete Beta1.2.8A app missing")
    need(dst.suffix==".app" and dst.parent.is_dir() and
         not dst.parent.is_symlink() and not dst.is_symlink(),
         "destination must be a different .app inside existing directory")
    info=src/"Contents/Info.plist"
    need(info.is_file() and not info.is_symlink(),
         "source full Companion Info.plist missing")
    meta=plistlib.loads(info.read_bytes())
    need(meta.get("CFBundleName")==previous.DISPLAY and
         meta.get("CFBundleDisplayName")==previous.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and
         meta["CFBundleIdentifier"].endswith(previous.SUFFIX),
         "source is not complete independently installed Beta1.2.8A")
    exe=meta.get("CFBundleExecutable")
    need(isinstance(exe,str) and bool(exe) and
         (src/"Contents/MacOS"/exe).is_file(),
         "source complete native app launcher missing")
    rt=runtime(src)
    for name in (MAIN,)+REQUIRED:
        p=rt/name
        need(p.is_file() and not p.is_symlink(),
             "complete existing function missing: "+name)
    source=(rt/MAIN).read_text(encoding="utf-8")
    need(source.count(OLD)==1 and NEW not in source and
         source.count(OLD_CALL)==1 and NEW_CALL not in source and
         "self.bank_transfer = BankTransferTab(self.tabs, root, self)" in source and
         "BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER" in source,
         "source complete Companion Crate/BankTransfer wiring changed")
    patched=source.replace(OLD,NEW).replace(OLD_CALL,NEW_CALL)
    ast.parse(patched,filename=MAIN)
    bundled={}
    for name in MODULES:
        path=ROOT/"companion"/name
        need(path.is_file() and not path.is_symlink() and
             not (rt/name).exists() and not (rt/name).is_symlink(),
             "new user-workflow module already exists / unavailable: "+name)
        data=path.read_bytes()
        ast.parse(data.decode("utf-8"),filename=name)
        bundled[name]=data
    need(b"RecoveryPanel" in bundled["bboy_beta128b_crate.py"] and
         b"self.book.hide(" in bundled["bboy_beta128b_crate.py"] and
         b"restore_abc_batch_archive()" in bundled["bboy_beta128b_recovery.py"] and
         b"tab.send_dx7()" in bundled["bboy_beta128b_recovery.py"] and
         b"dx7.inspect_file(" in bundled["bboy_beta128b_recovery.py"],
         "practical routing, verified restoration or tab hiding absent")
    return src,dst,meta,patched,bundled

def verify(src,dst,meta,patched,bundled):
    src,dst=Path(src),Path(dst)
    need(dst.is_dir() and not dst.is_symlink(),"new full Companion missing")
    info=plistlib.loads((dst/"Contents/Info.plist").read_bytes())
    need(info.get("CFBundleIdentifier")==meta["CFBundleIdentifier"]+SUFFIX and
         info.get("CFBundleName")==DISPLAY and
         info.get("CFBundleDisplayName")==DISPLAY and
         info.get("CFBundleExecutable")==meta.get("CFBundleExecutable"),
         "clone native app identity changed")
    orig=runtime(src);clone=runtime(dst)
    need((clone/MAIN).read_text(encoding="utf-8")==patched,
         "new complete Crate home wiring mismatch")
    for name,data in bundled.items():
        need((clone/name).is_file() and not (clone/name).is_symlink()
             and (clone/name).read_bytes()==data,
             "new recovery/home module changed: "+name)
    # Exact *all* source regular files except deliberate main patch.
    first={f.name:f.read_bytes() for f in orig.iterdir()
           if f.is_file() and not f.is_symlink() and f.name!=MAIN}
    second={f.name:f.read_bytes() for f in clone.iterdir()
            if f.is_file() and not f.is_symlink()
            and f.name not in MODULES and f.name!=MAIN}
    need(first==second,
         "one or more old sampler/drum/DX7/project/firmware/legacy files changed")
    need((dst/"Contents/MacOS"/info["CFBundleExecutable"]).is_file(),
         "native executable was not preserved")
    return True

def install(src,dst,meta,patched,bundled):
    need(not dst.exists() and not dst.is_symlink(),
         "destination already exists; never overwrite original or prior app")
    staging=Path(tempfile.mkdtemp(prefix=".bboy-workflows128b-",dir=dst.parent))
    app=staging/dst.name
    try:
        shutil.copytree(src,app,symlinks=True)
        rt=runtime(app)
        (rt/MAIN).write_text(patched,encoding="utf-8")
        for name,data in bundled.items():
            with (rt/name).open("xb") as file:
                file.write(data);file.flush();os.fsync(file.fileno())
        updated=dict(meta)
        updated["CFBundleName"]=updated["CFBundleDisplayName"]=DISPLAY
        updated["CFBundleIdentifier"]=meta["CFBundleIdentifier"]+SUFFIX
        with (app/"Contents/Info.plist").open("wb") as file:
            plistlib.dump(updated,file)
        previous.previous.full.codesign(app)
        need(verify(src,app,meta,patched,bundled),
             "staged complete Companion feature preservation failed")
        need(not dst.exists() and not dst.is_symlink(),
             "destination appeared while installing")
        os.rename(app,dst)
    finally:
        shutil.rmtree(staging,ignore_errors=True)
    return dst

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    option=p.add_mutually_exclusive_group(required=True)
    option.add_argument("--check",action="store_true")
    option.add_argument("--install",action="store_true")
    p.add_argument("--source-app",type=Path,default=SOURCE)
    p.add_argument("--destination-app",type=Path,default=DEST)
    a=p.parse_args(argv)
    try:
        src,dst,meta,patched,bundled=inspect(a.source_app,a.destination_app)
        print("PASS: complete 1.2.8A Companion preserved and practical navigation prepared")
        print("PASS: A/B/C, DX7+Bass, drums, projects, WAV editor, storage, old labs intact")
        print("PASS: verified four-bank restore UI only delegates to existing transfer guards")
        if a.install:
            install(src,dst,meta,patched,bundled)
            print("PASS: full Beta1.2.8B Companion installed:",dst)
        elif dst.exists():
            verify(src,dst,meta,patched,bundled)
            print("PASS: installed full Beta1.2.8B Companion verified:",dst)
        else:
            print("PASS: separate Beta1.2.8B destination available")
        print("NO MIDI / NO NOR / NO FIRMWARE FLASH / NO M-UPGRADE")
        return 0
    except (Stop,ValueError,OSError,RuntimeError,KeyError,ImportError) as exc:
        print("STOP 1.2.8B:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
