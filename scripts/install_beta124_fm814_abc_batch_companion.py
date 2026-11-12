#!/usr/bin/env python3
"""Install A+B+C batch restore INTO a NEW COMPLETE FM814 Companion clone.

The OWNER's working FM814 Companion is preserved unchanged. The new
Beta 1.2.5 application includes ALL existing Companion tabs and firmware
transfers, with only the Bank Transfer tab edited to add a verified
one-folder A/B/C batch restore control and one new small offline helper.

No firmware flash, MIDI, NOR writes, project writes or GUI launches.
Mac app is ad-hoc signed/verified in the existing proven manner.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import os
from pathlib import Path
import plistlib
import shutil
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta124_fm813_companion as base
import install_beta124_fm814_companion as prior
import beta124_fm814_abc_ui_patch as ui

SOURCE=prior.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.2.5 FM814 ABC Batch Restore.app"
DISPLAY="B-Boy Companion Beta 1.2.5 FM814 ABC Batch Restore"
SUFFIX=".abc-batch125"
MODULE="bboy_beta124_abc_batch_restore.py"
TAB="bboy_beta120_banks.py"
MODULE_SOURCE=ROOT/"companion"/MODULE
FULL_MODULES=("bboy_companion.py",
              "bboy_beta123_bass_bank.py",
              "bboy_beta124_drum_bank.py",
              "bboy_beta124_drum_ui.py",
              "bboy_dx7_wire_legacy.py",
              "BBOY_Bass10_seed.bin",
              "beta100_sample_swap.py","beta101_recovery.py",
              "beta110_dx7_swap.py","bboy_dx7_wire.py")
class Stop(RuntimeError):pass

def need(ok,description):
    if not ok:raise Stop("STOP complete FM814 ABC batch Companion: "+description)

def sha(raw):return hashlib.sha256(raw).hexdigest()

def inspect(source=SOURCE,destination=DEST):
    src,dst=Path(source).expanduser(),Path(destination).expanduser()
    need(src.is_dir() and not src.is_symlink(),
         "original installed FM814 full Companion is missing")
    need(dst.suffix==".app" and dst.parent.is_dir() and
         not dst.parent.is_symlink() and
         not dst.is_symlink() and src.resolve()!=dst.resolve(),
         "destination must be a different .app in an existing safe directory")
    # The source must be the COMPLETE, previously verified FM814 identity clone.
    full_prior,_,prior_metadata,changes=prior.identify(prior.SOURCE,src)
    need(prior.verify(src,prior_metadata,changes),
         "installed FM814 transfer identity clone verification failed")
    # Use the ACTUAL installed FM814 Info.plist as the parent for our new
    # complete app, not the FM813 parent's plist returned by identify().
    # Otherwise the new bundle ID loses the verified FM814 suffix.
    own_plist=src/"Contents/Info.plist"
    need(own_plist.is_file() and not own_plist.is_symlink(),
         "FM814 source application Info.plist missing")
    metadata=plistlib.loads(own_plist.read_bytes())
    need(metadata.get("CFBundleIdentifier")==
         prior_metadata["CFBundleIdentifier"]+prior.SUFFIX,
         "actual FM814 app Info.plist drifted from verified identity clone")
    rt=base.runtime(src)
    need(not rt.is_symlink(),"source full runtime cannot be a symlink")
    for name in FULL_MODULES:
        need((rt/name).is_file() and not (rt/name).is_symlink(),
             "missing complete Companion module "+name)
    need(not (rt/MODULE).exists() and not (rt/MODULE).is_symlink(),
         "original FM814 app already contains custom A/B/C helper")
    need((rt/TAB).is_file() and not (rt/TAB).is_symlink(),
         "original Bank Transfer tab missing")
    original=(rt/TAB).read_text(encoding="utf-8")
    need(ui.MARKER not in original,
         "original Bank Transfer tab was already changed; no overwrite")
    patched=ui.patch_tab(original)
    need(patched!=original and ui.MARKER in patched,
         "new batch UI code not added")
    need(MODULE_SOURCE.is_file() and not MODULE_SOURCE.is_symlink(),
         "new ABC module missing from source repository")
    helper=MODULE_SOURCE.read_bytes()
    ast.parse(helper,filename=MODULE)
    need(b"restore_three(" in helper and
         b"physical" in helper.lower(),
         "A/B/C helper missing tested guarded transfer logic")
    return src,dst,metadata,patched,helper

def verify(destination,metadata,patched,helper):
    dest=Path(destination).expanduser()
    need(dest.is_dir() and not dest.is_symlink(),
         "installed new full ABC Companion is missing")
    info_path=dest/"Contents/Info.plist"
    need(info_path.is_file() and not info_path.is_symlink(),
         "new app Info.plist missing")
    meta=plistlib.loads(info_path.read_bytes())
    need(meta.get("CFBundleIdentifier")==
         metadata["CFBundleIdentifier"]+SUFFIX and
         meta.get("CFBundleName")==DISPLAY and
         meta.get("CFBundleDisplayName")==DISPLAY,
         "new full app has wrong macOS identity")
    executable=meta.get("CFBundleExecutable")
    need(isinstance(executable,str) and
         (dest/"Contents/MacOS"/executable).is_file(),
         "new full app lacks original native launcher")
    rt=base.runtime(dest)
    need(not rt.is_symlink(),"new full app runtime cannot be a symlink")
    tab=rt/TAB
    need(tab.is_file() and not tab.is_symlink() and
         tab.read_text(encoding="utf-8")==patched,
         "new Bank Transfer tab is not exact guarded patch")
    addon=rt/MODULE
    need(addon.is_file() and not addon.is_symlink() and
         addon.read_bytes()==helper,
         "new ABC restore helper is not the exact audited source")
    for name in FULL_MODULES:
        need((rt/name).is_file() and not (rt/name).is_symlink(),
             "new full Companion module missing: "+name)
    fullmain=(rt/"bboy_companion.py").read_text(encoding="utf-8")
    need("BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER" in fullmain and
         "bass_ui.attach(self, dx)" in patched and
         "drum_ui.attach(self, drums)" in patched and
         "FM-1_814" in patched and
         "self._run_job('Restoring A+B+C from verified backup', work)" in patched,
         "not the complete verified FM814 Companion with guarded batch restore")
    return True

def install(source,destination,metadata,patched,helper):
    src,dst=Path(source),Path(destination)
    need(not dst.exists() and not dst.is_symlink(),
         "new version already exists; no overwrite allowed")
    staging=Path(tempfile.mkdtemp(prefix=".bboy-fm814-abc-batch-",dir=dst.parent))
    output=staging/dst.name
    try:
        shutil.copytree(src,output,symlinks=True)
        rt=base.runtime(output)
        tab=rt/TAB
        need(not tab.is_symlink(),"cloned Bank Transfer file is a symlink")
        tab.write_text(patched,encoding="utf-8")
        with (rt/MODULE).open("xb") as handle:
            handle.write(helper)
            handle.flush()
            os.fsync(handle.fileno())
        meta=dict(metadata)
        meta["CFBundleIdentifier"]=metadata["CFBundleIdentifier"]+SUFFIX
        meta["CFBundleName"]=DISPLAY
        meta["CFBundleDisplayName"]=DISPLAY
        with (output/"Contents/Info.plist").open("wb") as handle:
            plistlib.dump(meta,handle)
        base.codesign(output)
        verify(output,metadata,patched,helper)
        need(not dst.exists() and not dst.is_symlink(),
             "new app destination appeared while staging")
        os.rename(output,dst)
    finally:
        shutil.rmtree(staging,ignore_errors=True)
    return dst

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--install",action="store_true")
    parser.add_argument("--source-app",type=Path,default=SOURCE)
    parser.add_argument("--destination-app",type=Path,default=DEST)
    args=parser.parse_args(argv)
    try:
        source,dest,meta,patched,helper=inspect(args.source_app,args.destination_app)
        print("PASS: verified complete FM814 Companion source is intact")
        print("PASS: original A/B/C, DX7+Bass, 16-drum editor and all tabs preserved")
        print("PASS: one-folder ABC button + per-slot physical guards prepared")
        if args.install:
            need(not dest.exists() and not dest.is_symlink(),
                 "destination already installed; --check instead of overwrite")
            install(source,dest,meta,patched,helper)
            print("PASS: NEW complete FM814 ABC batch Companion installed:",dest)
            print("Original full FM814 Companion untouched:",source)
        elif dest.exists():
            verify(dest,meta,patched,helper)
            print("PASS: installed complete ABC batch Companion exactly verified:",dest)
        else:
            print("PASS: new full Companion version destination available:",dest)
        print("New offline ABC helper SHA256:",sha(helper))
        print("NO MIDI / NO NOR / NO FIRMWARE FLASH / NO M-UPGRADE")
        return 0
    except (OSError,ValueError,RuntimeError,plistlib.InvalidFileException,ImportError) as exc:
        print("STOP full FM814 ABC batch Companion:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
