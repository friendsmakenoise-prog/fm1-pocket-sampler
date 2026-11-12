#!/usr/bin/env python3
"""Clone the FULL installed FM813 Companion into distinct FM814 recovery app.

The M-UPGRADE updater can refuse same-identity packages. Once the
version-collision fix gives the drum firmware FM-1_814 identity, its
working FM813 Companion's write gates intentionally reject it.
This clones the COMPLETE app; ONLY the FOUR original verified
identity-bearing A/B/C, DX7+Bass and Bank Transfer module gates
are changed from FM-1_813 -> FM-1_814. NO USB or device writes here.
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
sys.path.insert(0,str(ROOT/"scripts"))
import install_beta124_fm813_companion as fm813

OLD="FM-1_813"
NEW="FM-1_814"
SOURCE=fm813.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.2.4 FM814 Drum Bridge.app"
SUFFIX=".fm814.distinct"
DISPLAY="B-Boy Companion Beta 1.2.4 FM814 Drum Bridge"
FILENAMES=tuple(fm813.FILES)
REQUIRED_FILES=("bboy_companion.py","bboy_beta123_bass_bank.py",
                "bboy_beta124_drum_bank.py","bboy_beta124_drum_ui.py",
                "bboy_dx7_wire_legacy.py","BBOY_Bass10_seed.bin")

class Stop(RuntimeError):pass
def need(v,msg):
    if not v:raise Stop("STOP full FM814 Companion: "+msg)

def identify(source,destination):
    source,destination=Path(source).expanduser(),Path(destination).expanduser()
    need(source.is_dir() and not source.is_symlink(),
         "verified full FM813 Companion missing")
    need(destination.suffix==".app" and destination.parent.is_dir() and
         not destination.parent.is_symlink() and
         not destination.is_symlink() and source.resolve()!=destination.resolve(),
         "target must be a DIFFERENT, new .app within existing directory")
    meta_path=source/"Contents/Info.plist"
    need(meta_path.is_file() and not meta_path.is_symlink(),
         "full FM813 Companion Info.plist missing")
    info=plistlib.loads(meta_path.read_bytes())
    need(info.get("CFBundleIdentifier","").endswith(fm813.SUFFIX),
         "source is not the individually installed FM813 recovery Companion")
    native=info.get("CFBundleExecutable")
    need(isinstance(native,str) and
         (source/"Contents/MacOS"/native).is_file(),
         "source native FM813 Mac launcher missing")
    runtime=fm813.runtime(source)
    need(not runtime.is_symlink(),"FM813 full runtime is symlinked")
    for file in REQUIRED_FILES:
        need((runtime/file).is_file() and not (runtime/file).is_symlink(),
             "full Companion module missing: "+file)
    need("BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER" in
         (runtime/"bboy_companion.py").read_text(),
         "source does not contain complete Companion tabs")
    changes={}
    for name in FILENAMES:
        path=runtime/name
        need(path.is_file() and not path.is_symlink(),
             "identity client missing in FM813 Companion: "+name)
        text=path.read_text(encoding="utf-8")
        need(text.count(OLD)>=1 and NEW not in text,
             "FM813 identity gate missing/drift: "+name)
        if name=="bboy_beta120_banks.py":
            need(text.count("bass_ui.attach(self, dx)")==1 and
                 text.count("drum_ui.attach(self, drums)")==1,
                 "full integrated Bass and 16 Drum Kit editors missing")
        changed=text.replace(OLD,NEW).replace("FM813","FM814")
        ast.parse(changed,filename=name)
        need(OLD not in changed and changed.count(NEW)>=1,
             "FM814 gated-module identity transform incomplete: "+name)
        changes[name]=changed
    return source,destination,info,changes

def verify(destination,original,changes):
    dest=Path(destination).expanduser()
    need(dest.is_dir() and not dest.is_symlink(),
         "new FM814 recovery Companion is not installed")
    p=dest/"Contents/Info.plist"
    need(p.is_file() and not p.is_symlink(),
         "cloned macOS identity plist missing")
    info=plistlib.loads(p.read_bytes())
    need(info.get("CFBundleIdentifier")==original["CFBundleIdentifier"]+SUFFIX and
         info.get("CFBundleName")==DISPLAY and
         info.get("CFBundleDisplayName")==DISPLAY,
         "FM814 clone has wrong bundle identity")
    executable=info.get("CFBundleExecutable")
    need(isinstance(executable,str) and
         (dest/"Contents/MacOS"/executable).is_file(),
         "native executable missing from FM814 clone")
    rt=fm813.runtime(dest)
    need(not rt.is_symlink(),"FM814 runtime cannot be a symlink")
    for name,expected in changes.items():
        p=rt/name
        need(p.is_file() and not p.is_symlink() and
             p.read_text(encoding="utf-8")==expected,
             "FM814 firmware identity client differs from verified source: "+name)
    for name in REQUIRED_FILES:
        need((rt/name).is_file() and not (rt/name).is_symlink(),
             "FM814 full Companion module missing: "+name)
    need("BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER" in
         (rt/"bboy_companion.py").read_text(),
         "not the full Companion Bank Transfer app")
    return True

def install(source,dest,info,changes):
    need(not dest.exists() and not dest.is_symlink(),
         "FM814 recovery Companion already exists; no overwrite allowed")
    stage=Path(tempfile.mkdtemp(prefix=".bboy-fm814-",dir=dest.parent))
    out=stage/dest.name
    try:
        shutil.copytree(source,out,symlinks=True)
        rt=fm813.runtime(out)
        for name,body in changes.items():
            target=rt/name
            need(not target.is_symlink(),"FM814 target identity gate symlinked")
            target.write_text(body,encoding="utf-8")
        data=dict(info)
        data["CFBundleIdentifier"]=info["CFBundleIdentifier"]+SUFFIX
        data["CFBundleName"]=DISPLAY
        data["CFBundleDisplayName"]=DISPLAY
        with (out/"Contents/Info.plist").open("wb") as handle:
            plistlib.dump(data,handle)
        fm813.codesign(out) # existing, already-tested macOS ad-hoc signing
        verify(out,info,changes)
        need(not dest.exists() and not dest.is_symlink(),
             "destination app appeared while cloning; never overwrite")
        os.rename(out,dest)
    finally:
        shutil.rmtree(stage,ignore_errors=True)
    return dest

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    actions=p.add_mutually_exclusive_group(required=True)
    actions.add_argument("--check",action="store_true")
    actions.add_argument("--install",action="store_true")
    p.add_argument("--source-app",type=Path,default=SOURCE)
    p.add_argument("--destination-app",type=Path,default=DEST)
    args=p.parse_args(argv)
    try:
        source,dest,info,changes=identify(args.source_app,args.destination_app)
        print("PASS: complete FM813 Companion source, A/B/C + DX7/Bass + 16 drums")
        print("PASS: FOUR FM814 identity client transformations prepared")
        if args.install:
            print("PASS: new full FM814 Companion installed:",install(source,dest,info,changes))
            print("Original FM812 and FM813 Companion apps untouched.")
        elif dest.exists():
            verify(dest,info,changes)
            print("PASS: already installed full FM814 recovery Companion verified:",dest)
        else:
            print("PASS: separate full FM814 Companion destination available:",dest)
        print("NO USB/MIDI OR PHYSICAL NOR WRITES / NO FIRMWARE INSTALL")
        return 0
    except (OSError,ValueError,RuntimeError,plistlib.InvalidFileException) as e:
        print("STOP FM814 Companion:",e,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
