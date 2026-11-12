#!/usr/bin/env python3
"""Create separate full Beta1.2.9 Companion with physical first-use backups.

Source: installed COMPLETE Beta1.2.8B. Preserve all its functional
modules and physical sender byte-for-byte. Only inject the new subclass
of existing Restore Sounds UI using one import substitution in the
existing Crate. Adds read-only physical profile snapshot module. No
MIDI/device/firmware/NOR activity occurs when running this installer.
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
import install_beta128b_practical_companion as previous
import install_beta124_fm813_companion as base

SOURCE=previous.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.2.9 Profiles FM816.app"
DISPLAY="B-Boy Companion Beta 1.2.9 Profiles FM816"
SUFFIX=".profiles129"
CRATE="bboy_beta128b_crate.py"
OLD="import bboy_beta128b_recovery as recovery"
NEW="import bboy_beta129_backup_ui as recovery"
MODULES=("bboy_beta129_profiles.py","bboy_beta129_backup_ui.py")
REQUIRED=("bboy_companion.py","bboy_beta128b_recovery.py",
          "bboy_beta128b_crate.py","bboy_beta120_banks.py",
          "bboy_beta124_abc_batch_restore.py",
          "bboy_beta124_drum_bank.py","bboy_beta127_workflow.py",
          "bboy_onecopy_wire.py","beta100_sample_swap.py","beta110_dx7_swap.py",
          "beta126_drum_swap.py","bboy_beta126_drum_wire.py",
          "bboy_beta123_bass_bank.py","bboy_dx7_wire.py",
          "bboy_projectui.py","stageaz_fwsc.py",
          "beta125_crc_neutral_drum.py")
class Stop(RuntimeError):pass
def need(ok,reason):
    if not ok:raise Stop("STOP Beta1.2.9 Profiles full Companion: "+reason)

def runtime(app):return previous.runtime(app)

def inspect(src=SOURCE,dst=DEST):
    src,dst=Path(src).expanduser(),Path(dst).expanduser()
    need(src.is_dir() and not src.is_symlink() and src!=dst,
         "working full Beta1.2.8B Companion missing")
    need(dst.suffix==".app" and dst.parent.is_dir() and
         not dst.parent.is_symlink() and not dst.is_symlink(),
         "new app destination must be separate inside existing Applications")
    meta_path=src/"Contents/Info.plist"
    need(meta_path.is_file() and not meta_path.is_symlink(),
         "source Info.plist missing")
    meta=plistlib.loads(meta_path.read_bytes())
    need(meta.get("CFBundleName")==previous.DISPLAY and
         meta.get("CFBundleDisplayName")==previous.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and
         meta["CFBundleIdentifier"].endswith(previous.SUFFIX),
         "not the complete installed 1.2.8B Companion")
    exe=meta.get("CFBundleExecutable")
    need(isinstance(exe,str) and bool(exe) and
         (src/"Contents/MacOS"/exe).is_file(),
         "source native executable missing")
    rt=runtime(src)
    for name in REQUIRED:
        item=rt/name
        need(item.is_file() and not item.is_symlink(),
             "working full Companion module missing: "+name)
    main=(rt/"bboy_companion.py").read_text(encoding="utf-8")
    need("BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER" in main and
         "from bboy_beta128b_crate import CrateHome" in main,
         "complete musician editor and CrateHome integration missing")
    original=(rt/CRATE).read_text(encoding="utf-8")
    need(original.count(OLD)==1 and NEW not in original and
         "self.recovery=recovery.RecoveryPanel(" in original,
         "old Restore Sounds page ownership changed unexpectedly")
    patched=original.replace(OLD,NEW)
    ast.parse(patched,filename=CRATE)
    bundled={}
    for name in MODULES:
        path=ROOT/"companion"/name
        need(path.is_file() and not path.is_symlink() and
             not (rt/name).exists() and not (rt/name).is_symlink(),
             "new profile module missing/already present: "+name)
        data=path.read_bytes()
        ast.parse(data.decode("utf-8"),filename=name)
        bundled[name]=data
    backup=bundled["bboy_beta129_profiles.py"]
    ui=bundled["bboy_beta129_backup_ui.py"]
    need(b"read_connected(" in backup and b"save_snapshot(" in backup and
         b"def decrypt_drum_raw(" in backup and
         b"drum._read_sector(" in backup and b"abc._read(" in backup and
         b"dx7._read_bank(" in backup and
         b"Restore" in ui and b"list_named_profiles(" in ui and
         b"Back Up Connected FM-1" in ui and
         b"threading.Thread(" in ui and
         b"old.RecoveryPanel" in ui,
         "new read-only user profile workflow incomplete")
    for forbidden in ("drum_wire.BEGIN","drum_wire.DATA","drum_wire.SELECT",
                      "abc_wire.BEGIN","dx_wire.BEGIN","drum_wire.SEAL",
                      "drum_wire.VERIFY","M-UPGRADE --flash"):
        need(forbidden.encode() not in backup,
             "disallowed physical write action in read-only backup module")
    return src,dst,meta,patched,bundled

def verify(src,dst,meta,patched,bundled):
    src,dst=Path(src),Path(dst)
    need(dst.is_dir() and not dst.is_symlink(),"new installed app missing")
    info=plistlib.loads((dst/"Contents/Info.plist").read_bytes())
    need(info.get("CFBundleIdentifier")==meta["CFBundleIdentifier"]+SUFFIX and
         info.get("CFBundleName")==DISPLAY and
         info.get("CFBundleDisplayName")==DISPLAY and
         info.get("CFBundleExecutable")==meta.get("CFBundleExecutable"),
         "new Profiles app identity changed")
    a=runtime(src);b=runtime(dst)
    need((b/CRATE).read_text(encoding="utf-8")==patched,
         "new Crate's Restore Sounds import drifted")
    for name,data in bundled.items():
        need((b/name).is_file() and not (b/name).is_symlink() and
             (b/name).read_bytes()==data,
             "Profiles module differs from exact approved source: "+name)
    before={f.name:f.read_bytes() for f in a.iterdir()
            if f.is_file() and not f.is_symlink() and f.name!=CRATE}
    after={f.name:f.read_bytes() for f in b.iterdir()
           if f.is_file() and not f.is_symlink()
           and f.name not in MODULES and f.name!=CRATE}
    need(before==after,
         "some original full Companion samples/drums/banks/projects/restore source was changed")
    need((dst/"Contents/MacOS"/info["CFBundleExecutable"]).is_file(),
         "original full native launcher missing")
    return True

def install(src,dst,meta,patched,bundled):
    need(not dst.exists() and not dst.is_symlink(),
         "separate Beta1.2.9 app already exists; do not overwrite")
    staging=Path(tempfile.mkdtemp(prefix=".bboy-profiles129-",dir=dst.parent))
    new=staging/dst.name
    try:
        shutil.copytree(src,new,symlinks=True)
        rt=runtime(new)
        (rt/CRATE).write_text(patched,encoding="utf-8")
        for name,data in bundled.items():
            with (rt/name).open("xb") as f:
                f.write(data);f.flush();os.fsync(f.fileno())
        updated=dict(meta)
        updated["CFBundleName"]=updated["CFBundleDisplayName"]=DISPLAY
        updated["CFBundleIdentifier"]=meta["CFBundleIdentifier"]+SUFFIX
        with (new/"Contents/Info.plist").open("wb") as f:
            plistlib.dump(updated,f)
        base.codesign(new)
        need(verify(src,new,meta,patched,bundled),
             "full Clone verification failed before install")
        need(not dst.exists() and not dst.is_symlink(),
             "another app already appeared at destination")
        os.rename(new,dst)
    finally:
        shutil.rmtree(staging,ignore_errors=True)
    return dst

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--install",action="store_true")
    p.add_argument("--source-app",type=Path,default=SOURCE)
    p.add_argument("--destination-app",type=Path,default=DEST)
    options=p.parse_args(argv)
    try:
        src,dst,meta,crate,bundled=inspect(options.source_app,options.destination_app)
        print("PASS: complete original 1.2.8B Companion preserved")
        print("PASS: FM816 read-only first-backup, empty folder and named profile modules ready")
        print("PASS: prior A/B/C, DX7+Bass, Drum and Project senders unchanged")
        if options.install:
            install(src,dst,meta,crate,bundled)
            print("PASS: new Beta1.2.9 Profiles Companion installed:",dst)
        elif dst.exists():
            verify(src,dst,meta,crate,bundled)
            print("PASS: already installed Beta1.2.9 Profiles verified:",dst)
        else:
            print("PASS: separate Beta1.2.9 destination available:",dst)
        print("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO FIRMWARE FLASH")
        return 0
    except (Stop,RuntimeError,OSError,ValueError,KeyError,ImportError) as exc:
        print("STOP Beta1.2.9 clone:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
