#!/usr/bin/env python3
"""Make a separate FULL FM813 Companion recovery clone from full Beta124/FM812.

This is required before any owner-authorised FM813 trial: M-UPGRADE
previously invalidated A/B/C and shared DX7+Bass NOR banks, and FM812
transfer modules strictly refuse a different firmware identity.

Only the four already-audited FM812 identity gates in the COMPLETE
Bank Transfer/ABC/recovery/DX7 client are changed to FM-1_813.
No firmware image, USB, NOR write, or GUI launch is invoked here.
The working FM812 Companion, current four NOR archives and Beta124
drum editor are never overwritten.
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
SOURCE=Path.home()/"Applications/B-Boy Companion Beta 1.2.4 FM812 Drum Lab.app"
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.2.4 FM813 Drum Bridge.app"
OLD="FM-1_812"
NEW="FM-1_813"
SUFFIX=".fm813.readonlyappdrum"
FILES={
    "beta100_sample_swap.py":"IDENTITY='FM-1_812'",
    "beta101_recovery.py":"IDENTITY='FM-1_812'",
    "beta110_dx7_swap.py":"IDENTITY = 'FM-1_812'",
    "bboy_beta120_banks.py":"drum_ui.attach(self, drums)",
}
RUNTIME_CANDIDATES=(
    "Contents/Resources/CompanionRuntime","Contents/Resources")

def need(cond,msg):
    if not cond:raise RuntimeError("STOP FM813 complete Companion: "+msg)
def sha(b):return hashlib.sha256(b).hexdigest()

def runtime(app):
    for name in RUNTIME_CANDIDATES:
        rt=app/name
        if all((rt/p).is_file() for p in FILES) and (rt/"bboy_companion.py").is_file():
            return rt
    raise RuntimeError("STOP FM813 complete Companion: full FM812 runtime not found")

def patches(rt):
    changed={}
    for name,anchor in FILES.items():
        source=rt/name
        need(source.is_file() and not source.is_symlink(),
             "missing or linked FM812 module: "+name)
        text=source.read_text(encoding="utf-8")
        need(text.count(anchor)==1 and text.count(OLD)>=1,
             "FM812 original identity/patch anchor mismatch: "+name)
        if name=="bboy_beta120_banks.py":
            need(text.count("bass_ui.attach(self, dx)")==1 and
                 text.count("drum_ui.attach(self, drums)")==1 and
                 "16 Drum Kit (offline)" in text,
                 "not full Bank Transfer with existing DX7/Bass + drums")
        new=text.replace(OLD,NEW).replace("FM812","FM813")
        ast.parse(new,filename=name)
        need(OLD not in new and new.count(NEW)>=1,
             "FM812 identity survived in modified module "+name)
        changed[name]=new
    for name in ("bboy_beta123_bass_bank.py","bboy_beta124_drum_bank.py",
                 "bboy_beta124_drum_ui.py","bboy_dx7_wire_legacy.py",
                 "BBOY_Bass10_seed.bin"):
        need((rt/name).is_file() and not (rt/name).is_symlink(),
             "full FM812 Bass/Drum/legacy wire module missing: "+name)
    main=(rt/"bboy_companion.py").read_text(encoding="utf-8")
    need("BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER" in main,
         "source is not the complete B-Boy Companion")
    return changed

def inspect(source,dest):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink(),
         "working full FM812 Drum Lab app missing: "+str(source))
    need(dest.suffix==".app" and dest.parent.is_dir() and
         not dest.parent.is_symlink() and not dest.is_symlink(),
         "destination must be a safe .app path under an existing directory")
    need(source.resolve()!=dest.resolve(),
         "source and destination are the same Companion; refuse overwrite")
    plist=source/"Contents/Info.plist"
    need(plist.is_file() and not plist.is_symlink(),
         "original FM812 native Info.plist absent")
    info=plistlib.loads(plist.read_bytes())
    launcher=info.get("CFBundleExecutable")
    bundle=info.get("CFBundleIdentifier")
    need(isinstance(launcher,str) and (source/"Contents/MacOS"/launcher).is_file(),
         "original full native Companion executable missing")
    need(isinstance(bundle,str) and bundle and not bundle.endswith(SUFFIX),
         "source bundle identity invalid")
    rt=runtime(source)
    need(not rt.is_symlink(),"linked Companion runtime directory prohibited")
    return source,dest,info,patches(rt)

def verify_existing(dest,info,changed):
    need(dest.is_dir() and not dest.is_symlink(),
         "existing destination isn't an ordinary .app directory")
    plist=dest/"Contents/Info.plist"
    need(plist.is_file() and not plist.is_symlink(),
         "existing destination has no trustworthy native Info.plist")
    meta=plistlib.loads(plist.read_bytes())
    need(meta.get("CFBundleIdentifier")==info["CFBundleIdentifier"]+SUFFIX and
         meta.get("CFBundleName")=="B-Boy Companion Beta 1.2.4 FM813 Drum Bridge",
         "existing app is not this exact full FM813 bridge clone")
    launcher=meta.get("CFBundleExecutable")
    need(isinstance(launcher,str) and
         (dest/"Contents/MacOS"/launcher).is_file(),
         "existing clone native launcher missing")
    rt=runtime(dest)
    need("BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER" in
         (rt/"bboy_companion.py").read_text(encoding="utf-8"),
         "clone is not the complete Companion")
    for name,expected in changed.items():
        f=rt/name
        need(f.is_file() and not f.is_symlink() and
             f.read_text(encoding="utf-8")==expected,
             "existing clone has stale/modified transfer module: "+name)
    for name in ("bboy_beta123_bass_bank.py","bboy_beta124_drum_ui.py",
                 "bboy_beta124_drum_bank.py","bboy_dx7_wire_legacy.py",
                 "BBOY_Bass10_seed.bin"):
        need((rt/name).is_file() and not (rt/name).is_symlink(),
             "existing FM813 clone lacks retained module: "+name)
    return True

def codesign(app):
    if sys.platform!="darwin":return
    ent=app/"Contents/Resources/AudioInput.entitlements"
    cmd=["/usr/bin/codesign","--force","--deep","--sign","-"]
    if ent.is_file():cmd+=["--entitlements",str(ent)]
    cmd.append(str(app))
    for action in (cmd,["/usr/bin/codesign","--verify","--deep","--strict",str(app)]):
        completed=subprocess.run(action,capture_output=True,text=True,timeout=120)
        need(completed.returncode==0,
             "macOS codesign or verify failed: "+completed.stderr[-1200:])

def install(src,dest,meta,changed):
    need(not dest.exists() and not dest.is_symlink(),
         "destination app already exists; will not overwrite")
    staging=Path(tempfile.mkdtemp(prefix=".bboy-fm813-",dir=dest.parent))
    out=staging/dest.name
    try:
        shutil.copytree(src,out,symlinks=True)
        rt=runtime(out)
        for name,text in changed.items():
            target=rt/name
            target.write_text(text,encoding="utf-8")
            need(target.read_text(encoding="utf-8")==text,
                 "runtime patch writeback failed: "+name)
        info=dict(meta)
        info["CFBundleIdentifier"]=meta["CFBundleIdentifier"]+SUFFIX
        info["CFBundleName"]="B-Boy Companion Beta 1.2.4 FM813 Drum Bridge"
        info["CFBundleDisplayName"]=info["CFBundleName"]
        with (out/"Contents/Info.plist").open("wb") as f:
            plistlib.dump(info,f)
        codesign(out)
        verify_existing(out,meta,changed)
        need(not dest.exists() and not dest.is_symlink(),
             "destination appeared while source was cloned")
        os.rename(out,dest)
    finally:
        shutil.rmtree(staging,ignore_errors=True)
    return dest

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    m=p.add_mutually_exclusive_group(required=True)
    m.add_argument("--check",action="store_true")
    m.add_argument("--install",action="store_true")
    p.add_argument("--source-app",type=Path,default=SOURCE)
    p.add_argument("--destination-app",type=Path,default=DEST)
    a=p.parse_args(argv)
    try:
        src,dest,info,changed=inspect(a.source_app,a.destination_app)
        print("PASS: full FM812 Companion with A/B/C, DX7/Bass and 16-drum editor")
        print("PASS: FOUR verified transfer clients prepared for FM-1_813 (offline)")
        if a.install:
            need(not dest.exists() and not dest.is_symlink(),
                 "destination already exists; use --check, or choose a new --destination-app")
            print("INSTALLED NEW full FM813 recovery Companion:",install(src,dest,info,changed))
            print("Existing FM812 Companion untouched")
        elif dest.exists():
            verify_existing(dest,info,changed)
            print("PASS: existing full FM813 clone exactly verified:",dest)
        else:
            print("PASS: new full FM813 Companion destination available:",dest)
        print("NO USB / NO NOR DEVICE WRITES / NO M-UPGRADE")
        return 0
    except (OSError,ValueError,RuntimeError,plistlib.InvalidFileException) as e:
        print("STOP FM813 Companion:",e,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
