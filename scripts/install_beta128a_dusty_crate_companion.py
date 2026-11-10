#!/usr/bin/env python3
"""Install full Beta1.2.8A DUSTY CRATE as separate .app from Beta1.2.7.

SOURCE app, A/B/C, 16 drums, DX7/Bass, projects, USB, storage and
all recorded musical assets are left byte-exact. Only bboy_companion.py's
CrateHome import points to bboy_beta128_crate; the new crate module
lazy-loads the preserved old bboy_crate on request. ttk palette is
applied at GUI startup. NO firmware, MIDI, NOR or M-UPGRADE activity.
"""
from __future__ import annotations
import argparse
import ast
from pathlib import Path
import os
import plistlib
import shutil
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts")]
import install_beta127_streamlined_companion as previous

SOURCE=previous.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.2.8A Dusty Crate FM816.app"
DISPLAY="B-Boy Companion Beta 1.2.8A Dusty Crate FM816"
SUFFIX=".crate128a"
MAIN="bboy_companion.py"
OLD="from bboy_crate import CrateHome"
NEW="from bboy_beta128_crate import CrateHome"
MODULES=("bboy_beta128_theme.py","bboy_beta128_crate.py")
ESSENTIAL=(
   "bboy_crate.py","bboy_beta127_drum_ui.py","bboy_beta127_workflow.py",
   "beta126_drum_swap.py","bboy_beta120_banks.py","bboy_beta124_drum_bank.py",
   "bboy_beta126_drum_wire.py","beta100_sample_swap.py",
   "beta101_recovery.py","beta110_dx7_swap.py",
   "bboy_projectui.py","bboy_recordui.py","bboy_storageui.py",
   "bboy_fwui13.py","bboy_usb.py",
)

class Stop(RuntimeError):pass
def need(ok,why):
    if not ok:raise Stop("STOP Beta1.2.8A Dusty Crate: "+why)

def runtime(app):
    path=previous._runtime(Path(app))
    need(path.is_dir() and not path.is_symlink(),"full Companion runtime missing")
    return path

def inspect(source=SOURCE,dest=DEST):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink() and source!=dest,
         "installed complete Beta1.2.7 is missing")
    need(dest.suffix==".app" and dest.parent.is_dir() and
         not dest.parent.is_symlink() and not dest.is_symlink(),
         "choose a NEW .app path under a safe existing directory")
    plist=source/"Contents/Info.plist"
    need(plist.is_file() and not plist.is_symlink(),
         "complete original Info.plist missing")
    metadata=plistlib.loads(plist.read_bytes())
    need(metadata.get("CFBundleName")==previous.DISPLAY and
         metadata.get("CFBundleDisplayName")==previous.DISPLAY and
         isinstance(metadata.get("CFBundleIdentifier"),str) and
         metadata["CFBundleIdentifier"].endswith(previous.SUFFIX),
         "source is not the complete audited Beta1.2.7 FM816 app")
    exe=metadata.get("CFBundleExecutable")
    need(isinstance(exe,str) and bool(exe) and
         (source/"Contents/MacOS"/exe).is_file(),
         "original native launcher missing")
    rt=runtime(source)
    for name in (MAIN,)+ESSENTIAL:
        p=rt/name
        need(p.is_file() and not p.is_symlink(),
             "full Companion feature missing/symlinked: "+name)
    main=(rt/MAIN).read_text(encoding="utf-8")
    need(main.count(OLD)==1 and NEW not in main and
         main.count("self.crate=CrateHome(")==1 and
         "self.tabs.insert(0,self.crate.frame" in main and
         "BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER" in main and
         "BankTransferTab(self.tabs, root, self)" in main,
         "old complete Crate/Bank Transfer integration changed")
    patched=main.replace(OLD,NEW)
    ast.parse(patched,filename=MAIN)
    bundles={}
    for filename in MODULES:
        p=ROOT/"companion"/filename
        need(p.is_file() and not p.is_symlink(),
             "new Dusty Crate file missing: "+filename)
        need(not (rt/filename).exists() and not (rt/filename).is_symlink(),
             "old app already contains staged module: "+filename)
        blob=p.read_bytes()
        ast.parse(blob.decode("utf-8"),filename=filename)
        bundles[filename]=blob
    crate=bundles["bboy_beta128_crate.py"]
    theme=bundles["bboy_beta128_theme.py"]
    need(b"legacy.CrateHome(" in crate and
         b"theme.apply(root)" in crate and
         b"Bank Transfer" in crate and
         b"Drum Samples" in crate and
         b"no_required_gradients" in theme and
         b"HARDWARE_TOKENS" in theme,
         "visual theme, hardware motif or old lab route missing")
    return source,dest,metadata,patched,bundles

def verify(source,dest,metadata,patched,bundles):
    source,dest=Path(source),Path(dest)
    need(dest.is_dir() and not dest.is_symlink(),"new clone is missing")
    info=plistlib.loads((dest/"Contents/Info.plist").read_bytes())
    need(info.get("CFBundleIdentifier")==metadata["CFBundleIdentifier"]+SUFFIX and
         info.get("CFBundleName")==DISPLAY and
         info.get("CFBundleDisplayName")==DISPLAY and
         info.get("CFBundleExecutable")==metadata.get("CFBundleExecutable"),
         "new native app display/executable identity mismatch")
    src_rt=runtime(source);dst_rt=runtime(dest)
    need((dst_rt/MAIN).read_text(encoding="utf-8")==patched,
         "new home routing/main Companion source changed")
    for name,blob in bundles.items():
        path=dst_rt/name
        need(path.is_file() and not path.is_symlink() and
             path.read_bytes()==blob,"new theme/Crate module drifted: "+name)
    original={p.name:p.read_bytes() for p in src_rt.iterdir()
              if p.is_file() and not p.is_symlink()}
    copied={p.name:p.read_bytes() for p in dst_rt.iterdir()
            if p.is_file() and not p.is_symlink()
            and p.name not in MODULES and p.name!=MAIN}
    before={k:v for k,v in original.items() if k!=MAIN}
    need(before==copied,
         "one or more original transfer/sample/USB/backup modules changed")
    need((dest/"Contents/MacOS"/info["CFBundleExecutable"]).is_file(),
         "original native launcher missing from clone")
    return True

def install(source,dest,metadata,patched,bundles):
    source,dest=Path(source),Path(dest)
    need(not dest.exists() and not dest.is_symlink(),
         "new 1.2.8A destination already exists; never overwrite")
    stage=Path(tempfile.mkdtemp(prefix=".bboy-dusty128-",dir=dest.parent))
    output=stage/dest.name
    try:
        shutil.copytree(source,output,symlinks=True)
        rt=runtime(output)
        (rt/MAIN).write_text(patched,encoding="utf-8")
        for name,blob in bundles.items():
            with (rt/name).open("xb") as out:
                out.write(blob);out.flush();os.fsync(out.fileno())
        meta=dict(metadata)
        meta["CFBundleIdentifier"]=metadata["CFBundleIdentifier"]+SUFFIX
        meta["CFBundleName"]=meta["CFBundleDisplayName"]=DISPLAY
        with (output/"Contents/Info.plist").open("wb") as out:
            plistlib.dump(meta,out)
        previous.full.codesign(output)
        need(verify(source,output,metadata,patched,bundles),
             "new app failed byte-exact full Companion preservation")
        need(not dest.exists() and not dest.is_symlink(),
             "new destination appeared during staging")
        os.rename(output,dest)
    finally:
        shutil.rmtree(stage,ignore_errors=True)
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
        src,dst,meta,main,bundles=inspect(args.source_app,args.destination_app)
        print("PASS: complete 1.2.7 FM816 app and all transfers preserved")
        print("PASS: new Dusty Crate theme + portable hardware palette checked")
        print("PASS: original FM791/803/804 Crate retained behind Advanced")
        if args.install:
            install(src,dst,meta,main,bundles)
            print("PASS: NEW full Beta1.2.8A Dusty Crate installed:",dst)
        elif dst.exists():
            verify(src,dst,meta,main,bundles)
            print("PASS: installed Beta1.2.8A full Companion verified:",dst)
        else:
            print("PASS: new separate Beta1.2.8A app path available:",dst)
        print("NO USB / NO MIDI / NO NOR / NO FIRMWARE FLASH / NO M-UPGRADE")
        return 0
    except (Stop,ValueError,RuntimeError,OSError,KeyError,ImportError) as exc:
        print("STOP Beta1.2.8A install:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
