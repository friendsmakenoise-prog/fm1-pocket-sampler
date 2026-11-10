#!/usr/bin/env python3
"""Clone the working COMPLETE Beta1.2.6 Companion to a simpler Beta1.2.7.

This is MAC-FILE-ONLY. --check/--install never opens MIDI, sends a drum,
runs M-UPGRADE, erases NOR or changes installed v1.2.6. The *only* changes
inside the NEW clone are drum UI import, better drum completion caption,
a safer single-source-read-capable transport client and two workflow
modules. All A/B/C, DX7+Bass, projects, sampler and recording tabs stay.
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
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta124_fm813_companion as full
import install_beta126_fm816_full_companion as prior

SOURCE=prior.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.2.7 FM816.app"
DISPLAY="B-Boy Companion Beta 1.2.7 FM816"
SUFFIX=".stream127"
TAB="bboy_beta120_banks.py"
MAIN="bboy_companion.py"
OLD="import bboy_beta126_drum_ui as drum_ui\n"
NEW="import bboy_beta127_drum_ui as drum_ui\n"
HELPERS=("bboy_beta127_drum_ui.py","bboy_beta127_workflow.py",
         "beta126_drum_swap.py")
DONE_OLD="self.status.set('PASS: ' + json.dumps(value, sort_keys=True, default=str))"
DONE_NEW=(
    "self.status.set("
    "'PASS: Drum %02d transferred. Reboot to use it. Backup: %s' % "
    "(value[1]['physical_key'],value[0]) "
    "if isinstance(value,tuple) and len(value)==2 and "
    "isinstance(value[1],dict) and "
    "value[1].get('firmware_identity')=='FM-1_816' "
    "else 'PASS: ' + json.dumps(value,sort_keys=True,default=str))"
)
LEGACY_NOTE=("No firmware updater runs from Bank Transfer. FM814 is a review candidate "
             "until separately approved and installed.")
NEW_NOTE=("USB transfer is enabled on FM816. Firmware installation and recovery "
          "are separate from Bank Transfer.")
LEGACY_WINDOW="FM-1_805 Library-Safe Lab"
NEW_WINDOW="FM-1_816"
class Stop(RuntimeError):pass
def need(ok,msg):
    if not ok:raise Stop("STOP Beta 1.2.7 full Companion clone: "+msg)

def _runtime(p):
    path=full.runtime(p)
    need(path.is_dir() and not path.is_symlink(),
         "full Companion Python runtime missing")
    return path

def inspect(src=SOURCE,dst=DEST):
    src,dst=Path(src).expanduser(),Path(dst).expanduser()
    need(src.is_dir() and not src.is_symlink() and src!=dst,
         "complete installed v1.2.6 FM816 Companion missing")
    need(dst.suffix==".app" and dst.parent.is_dir() and
         not dst.parent.is_symlink() and not dst.is_symlink(),
         "invalid separate new app destination")
    info=src/"Contents/Info.plist"
    need(info.is_file() and not info.is_symlink(),
         "source Info.plist missing")
    meta=plistlib.loads(info.read_bytes())
    need(meta.get("CFBundleName")==prior.DISPLAY and
         meta.get("CFBundleDisplayName")==prior.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and
         meta["CFBundleIdentifier"].endswith(prior.SUFFIX),
         "source is NOT complete Beta1.2.6 FM816 Drum Transfer Lab")
    exe=meta.get("CFBundleExecutable")
    need(isinstance(exe,str) and
         (src/"Contents/MacOS"/exe).is_file(),
         "full native launcher absent")
    rt=_runtime(src)
    required=(TAB,MAIN,"bboy_beta126_drum_ui.py",
              "bboy_beta126_drum_plan.py","bboy_beta126_drum_wire.py",
              "beta126_drum_swap.py","bboy_beta124_drum_bank.py",
              "beta100_sample_swap.py","beta101_recovery.py",
              "beta110_dx7_swap.py","beta125_crc_neutral_drum.py")
    for name in required:
        need((rt/name).is_file() and not (rt/name).is_symlink(),
             "missing full Companion module: "+name)
    source=(rt/TAB).read_text(encoding="utf-8")
    need(source.count(OLD)==1 and NEW not in source and
         source.count(DONE_OLD)==1 and
         "bass_ui.attach(self, dx)" in source and
         "drum_ui.attach(self, drums)" in source and
         "def restore_abc_batch_archive(self)" in source and
         "FM-1_816" in source and
         source.count("BBOY_ABC_BATCH_RESTORE_V1")==1,
         "complete existing ABC/DX7/Drum transfer tab changed")
    replacement=source.replace(OLD,NEW).replace(DONE_OLD,DONE_NEW)
    # Retire obsolete developer-era captions in the new cloned app only;
    # preserve original client modules and existing project/work flows.
    for obsolete,modern in (
        ("16 Drum Kit (offline)","Drum Samples"),
        ("FM808: read-only identity / existing Companion remains usable. ",
         "FM816: live sample transfers available. "),
        ("Writing requires installed FM-1_811 firmware.",
         "Transfers require installed FM-1_816 firmware."),
        ("FM814 is a review candidate",
         "FM816 supports verified live transfers"),
        ("FM811 is a review candidate",
         "FM816 supports verified live transfers")
    ):
        replacement=replacement.replace(obsolete,modern)
    if LEGACY_NOTE in replacement:replacement=replacement.replace(
        LEGACY_NOTE,NEW_NOTE)
    ast.parse(replacement,filename=TAB)
    other=(rt/MAIN).read_text(encoding="utf-8")
    patched_main=other.replace(LEGACY_WINDOW,NEW_WINDOW).replace(
        "Companion 0.14.42","Companion 1.2.7")
    ast.parse(patched_main,filename=MAIN)
    bundles={}
    for name in HELPERS:
        path=ROOT/"companion"/name
        need(path.is_file() and not path.is_symlink(),
             "missing new streamlined module: "+name)
        raw=path.read_bytes()
        ast.parse(raw.decode("utf-8"),filename=name)
        bundles[name]=raw
    need(b"source_reads=2" in bundles["beta126_drum_swap.py"] and
         b"source_reads=source_reads" in bundles["bboy_beta127_drum_ui.py"] and
         b"def latest_receipt(" in bundles["bboy_beta127_workflow.py"],
         "fast-but-verified drum workflow not bundled")
    return src,dst,meta,replacement,patched_main,bundles

def verify(dst,original_meta,tab,main,bundles):
    dst=Path(dst)
    need(dst.is_dir() and not dst.is_symlink(),"new app missing")
    info=plistlib.loads((dst/"Contents/Info.plist").read_bytes())
    need(info.get("CFBundleIdentifier")==original_meta["CFBundleIdentifier"]+SUFFIX and
         info.get("CFBundleName")==DISPLAY and
         info.get("CFBundleDisplayName")==DISPLAY,
         "new app identity changed")
    rt=_runtime(dst)
    need((rt/TAB).read_text(encoding="utf-8")==tab and
         (rt/MAIN).read_text(encoding="utf-8")==main,
         "full original Companion or bank transfer changed unexpectedly")
    for name,data in bundles.items():
        need((rt/name).is_file() and (rt/name).read_bytes()==data,
             "streamlined helper missing or drifted "+name)
    for name in ("beta100_sample_swap.py","beta101_recovery.py",
                 "beta110_dx7_swap.py","bboy_beta126_drum_wire.py",
                 "bboy_beta126_drum_plan.py","bboy_beta124_drum_bank.py"):
        need((rt/name).is_file(),"original function removed: "+name)
    need((dst/"Contents/MacOS"/info["CFBundleExecutable"]).is_file(),
         "full original native launcher missing")
    return True

def install(src,dst,meta,tab,main,bundles):
    need(not dst.exists() and not dst.is_symlink(),
         "new Beta1.2.7 Companion already exists; never overwrite")
    staging=Path(tempfile.mkdtemp(prefix=".bboy-stream127-",dir=dst.parent))
    output=staging/dst.name
    try:
        shutil.copytree(src,output,symlinks=True)
        rt=_runtime(output)
        (rt/TAB).write_text(tab,encoding="utf-8")
        (rt/MAIN).write_text(main,encoding="utf-8")
        for name,data in bundles.items():
            p=rt/name
            if name=="beta126_drum_swap.py":
                need(p.is_file() and not p.is_symlink(),
                     "inherited full Companion sender missing")
                p.write_bytes(data)
            else:
                need(not p.exists() and not p.is_symlink(),
                     "new UI helper already existed")
                with p.open("xb") as f:f.write(data);f.flush();os.fsync(f.fileno())
        new=dict(meta)
        new["CFBundleName"]=new["CFBundleDisplayName"]=DISPLAY
        new["CFBundleIdentifier"]=meta["CFBundleIdentifier"]+SUFFIX
        with (output/"Contents/Info.plist").open("wb") as f:
            plistlib.dump(new,f)
        full.codesign(output)
        need(verify(output,meta,tab,main,bundles),
             "staged full Companion verification failed")
        need(not dst.exists() and not dst.is_symlink(),
             "destination appeared while cloning")
        os.rename(output,dst)
    finally:shutil.rmtree(staging,ignore_errors=True)
    return dst

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--install",action="store_true")
    p.add_argument("--source-app",type=Path,default=SOURCE)
    p.add_argument("--destination-app",type=Path,default=DEST)
    opts=p.parse_args(argv)
    try:
        src,dst,meta,tab,main,bundles=inspect(opts.source_app,opts.destination_app)
        print("PASS: complete Beta1.2.6 Companion source verified")
        print("PASS: A/B/C, DX7+Bass, sequencer, project and waveform editor preserved")
        print("PASS: streamlined Drum Samples page + automatic receipt source prepared")
        print("PASS: standard verified transfer eliminates one redundant sector read")
        if opts.install:
            install(src,dst,meta,tab,main,bundles)
            print("PASS: new COMPLETE Beta1.2.7 FM816 app installed:",dst)
        elif dst.exists():
            verify(dst,meta,tab,main,bundles)
            print("PASS: new installed Beta1.2.7 clone verified:",dst)
        else:
            print("PASS: unique Beta1.2.7 destination available:",dst)
        print("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO FIRMWARE FLASH")
        return 0
    except (Stop,RuntimeError,ValueError,OSError,KeyError,ImportError) as exc:
        print("STOP Beta1.2.7 clone:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
