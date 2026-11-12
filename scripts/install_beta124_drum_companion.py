#!/usr/bin/env python3
"""Clone the COMPLETE existing FM812 Companion and add an OFFLINE drum-kit tab.

Never modifies the installed FM812 Companion or any FM811 app. No USB/device,
firmware installation or NOR transfer is invoked. The drum tab deliberately
has no physical send control until a separate storage protocol is approved.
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
SOURCE=Path.home()/"Applications/B-Boy Companion Beta 1.2.3 FM812 NOR Only.app"
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.2.4 FM812 Drum Lab.app"
RUNTIME_CANDIDATES=(
    "Contents/Resources/CompanionRuntime",
    "Contents/Resources")
ADDED=("bboy_beta124_drum_bank.py","bboy_beta124_drum_ui.py")
SUFFIX=".beta124.fm812.drumoffline"

def need(ok,reason):
    if not ok:raise RuntimeError("STOP FM812 BETA124 Companion: "+reason)
def runtime(app):
    for name in RUNTIME_CANDIDATES:
        d=app/name
        if (d/"bboy_beta120_banks.py").is_file() and (d/"bboy_companion.py").is_file():
            return d
    raise RuntimeError("No complete FM812 Companion runtime found")

def changes_for_ui(current):
    need(current.count("        sections.add(dx, text='  DX7 bank  ')")==1,
         "Bank Transfer DX7 section not unique; refuse patch")
    need(current.count("        self.sections = sections")==1,
         "Bank Transfer tab section anchor not unique")
    need("bboy_beta123_bass_ui" in current and
         "B-BOY" in current and "FM-1_812" in current,
         "expected FULL FM812 with integrated Bass controls, not FM811 base")
    new=current.replace(
        "        sections.add(dx, text='  DX7 bank  ')",
        "        sections.add(dx, text='  DX7 bank  ')\n"
        "        drums = ttk.Frame(sections, padding=12)\n"
        "        sections.add(drums, text='  16 Drum Kit (offline)  ')",1)
    new=new.replace(
        "        self.sections = sections",
        "        self.sections = sections\n"
        "        import bboy_beta124_drum_ui as drum_ui\n"
        "        drum_ui.attach(self, drums)",1)
    ast.parse(new,filename="bboy_beta120_banks.py")
    need(new.count("drum_ui.attach(self, drums)")==1 and
         new.count("bass_ui.attach(self, dx)")==1,
         "new drum UI disturbed the FM812 Bass integration")
    return new

def inspect(source,dest):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink(),"working full FM812 Companion not found")
    need(dest.suffix==".app",
         "destination must end in .app: "+str(dest))
    need(dest.parent.is_dir() and not dest.parent.is_symlink(),
         "destination parent folder missing or symlinked: "+str(dest.parent))
    need(not dest.is_symlink(),
         "destination is a symlink; refusing to follow it: "+str(dest))
    need(source.resolve()!=dest.resolve(),
         "source and destination cannot be the same Companion app")
    info=plistlib.loads((source/"Contents/Info.plist").read_bytes())
    executable=info.get("CFBundleExecutable")
    bundle=info.get("CFBundleIdentifier")
    need(isinstance(executable,str) and
         (source/"Contents/MacOS"/executable).is_file(),
         "full native Companion launcher not found")
    need(isinstance(bundle,str) and bundle and not bundle.endswith(SUFFIX),
         "invalid existing bundle identifier")
    rt=runtime(source)
    need(not rt.is_symlink(),"runtime symlink not allowed")
    need("BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER" in
         (rt/"bboy_companion.py").read_text(),
         "this must be the full Companion, never a standalone drum editor")
    need((rt/"bboy_dx7_wire_legacy.py").is_file() and
         (rt/"bboy_beta123_bass_bank.py").is_file() and
         (rt/"BBOY_Bass10_seed.bin").is_file(),
         "FM812 DX7/Bass runtime incomplete")
    current=(rt/"bboy_beta120_banks.py").read_text(encoding="utf-8")
    updated=changes_for_ui(current)
    for module in ADDED:
        src=ROOT/"companion"/module
        need(src.is_file() and not src.is_symlink(),"missing module "+module)
        ast.parse(src.read_text(encoding="utf-8"),filename=module)
    need((ROOT/"scripts/beta124_drums.py").is_file(),
         "drum packer CLI missing")
    return source,dest,info,updated

def verify_existing_clone(dest, info, expected_bank_transfer):
    """READ ONLY: existing destination must be this exact full Beta124 clone.

    Do not delete, update, overwrite or execute any .app. Returning a PASS
    means it has the expected contents from this repository, not that it
    has launched successfully on the owner's Mac.
    """
    need(dest.is_dir() and not dest.is_symlink(),
         "destination already exists but is not a normal .app directory: "+str(dest))
    plist=dest/"Contents/Info.plist"
    need(plist.is_file() and not plist.is_symlink(),
         "existing .app lacks a normal Info.plist; do not overwrite it")
    meta=plistlib.loads(plist.read_bytes())
    need(meta.get("CFBundleIdentifier")==info["CFBundleIdentifier"]+SUFFIX,
         "existing .app has a different bundle identifier; do not overwrite it")
    need(meta.get("CFBundleName")=="B-Boy Companion Beta 1.2.4 FM812 Drum Lab",
         "existing .app is not the expected Beta124 clone")
    executable=meta.get("CFBundleExecutable")
    need(isinstance(executable,str) and
         (dest/"Contents/MacOS"/executable).is_file(),
         "existing clone lacks its full native Companion executable")
    rt=runtime(dest)
    need(not rt.is_symlink(),
         "existing Companion runtime is a symlink")
    bank_file=rt/"bboy_beta120_banks.py"
    need(bank_file.is_file() and not bank_file.is_symlink() and
         bank_file.read_text(encoding="utf-8")==expected_bank_transfer,
         "existing clone has stale/changed Bank Transfer code; do not overwrite")
    need("BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER" in
         (rt/"bboy_companion.py").read_text(encoding="utf-8"),
         "existing app is not the complete FM812 Companion")
    need((rt/"bboy_beta123_bass_bank.py").is_file() and
         (rt/"bboy_dx7_wire_legacy.py").is_file() and
         (rt/"BBOY_Bass10_seed.bin").is_file(),
         "existing clone lost DX7/Bass features")
    for module in ADDED:
        current=rt/module
        expected=ROOT/"companion"/module
        need(current.is_file() and not current.is_symlink(),
             "existing clone lacks module "+module)
        need(current.read_bytes()==expected.read_bytes(),
             "existing clone contains a different version of "+module)
    return True

def codesign(app):
    if sys.platform!="darwin":return
    ent=app/"Contents/Resources/AudioInput.entitlements"
    cmd=["/usr/bin/codesign","--force","--deep","--sign","-"]
    if ent.is_file():cmd+=["--entitlements",str(ent)]
    cmd.append(str(app))
    for action in (cmd,["/usr/bin/codesign","--verify","--deep","--strict",str(app)]):
        out=subprocess.run(action,capture_output=True,text=True,timeout=120)
        need(out.returncode==0,"native macOS codesign failed: "+out.stderr[-900:])

def install(src,dest,info,updated):
    need(not dest.exists() and not dest.is_symlink(),
         "destination already exists: "+str(dest)+
         ". Reuse the verified clone, or select a different new --destination-app path.")
    root=Path(tempfile.mkdtemp(prefix=".bboy-beta124-",dir=dest.parent))
    staged=root/dest.name
    try:
        shutil.copytree(src,staged,symlinks=True)
        rt=runtime(staged)
        (rt/"bboy_beta120_banks.py").write_text(updated,encoding="utf-8")
        for module in ADDED:
            from_path=ROOT/"companion"/module
            to_path=rt/module
            need(not to_path.exists(),"new module unexpectedly exists: "+module)
            shutil.copyfile(from_path,to_path)
            need(hashlib.sha256(to_path.read_bytes()).digest()==
                 hashlib.sha256(from_path.read_bytes()).digest(),
                 "module copy changed: "+module)
        meta=dict(info)
        meta["CFBundleIdentifier"]=info["CFBundleIdentifier"]+SUFFIX
        meta["CFBundleName"]="B-Boy Companion Beta 1.2.4 FM812 Drum Lab"
        meta["CFBundleDisplayName"]=meta["CFBundleName"]
        with (staged/"Contents/Info.plist").open("wb") as f:plistlib.dump(meta,f)
        codesign(staged)
        need(not dest.exists(),"destination appeared while installing")
        os.rename(staged,dest)
    finally:
        shutil.rmtree(root,ignore_errors=True)
    return dest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    m=p.add_mutually_exclusive_group(required=True)
    m.add_argument("--check",action="store_true")
    m.add_argument("--install",action="store_true")
    p.add_argument("--source-app",type=Path,default=SOURCE)
    p.add_argument("--destination-app",type=Path,default=DEST)
    a=p.parse_args()
    try:
        src,dst,info,updated=inspect(a.source_app,a.destination_app)
        print("PASS: FULL FM812 Companion, DX7 and Bass retained")
        print("PASS: 16-pad offline drum-kit tab patch parsed")
        if a.install:
            need(not dst.exists() and not dst.is_symlink(),
                 "target .app already exists: "+str(dst)+
                 " — will NOT overwrite. Run --check to verify it, "
                 "or choose a new --destination-app path.")
            print("INSTALLED full Companion clone:",install(src,dst,info,updated))
            print("Existing FM812 Companion untouched")
        elif dst.exists():
            verify_existing_clone(dst,info,updated)
            print("PASS: existing Beta124 full Companion clone verified:",dst)
            print("Do not rerun --install over an existing app. Use open to launch this clone.")
            print("READ-ONLY CHECK: no Companion/USB/NOR/firmware modifications")
        else:
            print("PASS: destination available for NEW complete Companion clone:",dst)
            print("READ-ONLY CHECK: no Companion/USB/NOR/firmware modifications")
        return 0
    except (OSError,ValueError,RuntimeError,plistlib.InvalidFileException) as exc:
        print("STOP BETA124 Companion:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
