#!/usr/bin/env python3
"""Install COMPLETE Companion 1.3.4 with FM816-only RAM project restore.

Clones the owner-working 1.3.3 into a SEPARATE, new signed .app.
Keeps all sound/ABC/drum/DX7, portable profiles, Quick Compare, and
firmware-neutral read-only Projects backup byte-for-byte unchanged.
Patches only Projects' "Send project to FM-1" method to the FM816-only
bank-verified BBP1 RAM writer. Does not access any device or write NOR.
"""
from __future__ import annotations

import argparse
import ast
import os
import plistlib
import shutil
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta137_future_project_backup_companion as previous

SOURCE=previous.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.4 FM816 RAM Restore.app"
DISPLAY="B-Boy Companion Beta 1.3.4 FM816 RAM Restore"
SUFFIX=".fm816ram134"
UI="bboy_projectui.py"
CRATE="bboy_beta128b_crate.py"
CLIENT="bboy_beta143_fm816_ram_restore.py"
OLD_IMPORT="import bboy_beta137_project_backup as future_project_backup\n"
NEW_IMPORT=OLD_IMPORT+"import bboy_beta143_fm816_ram_restore as fm816_ram_restore\n"
OLD_WRITE="sync.send_to_device(inp,out,record,lambda a,b:self.queue.put(('progress',(a,b))))"
NEW_WRITE="fm816_ram_restore.send_to_device(inp,out,record,lambda a,b:self.queue.put(('progress',(a,b))))"
OLD_SUCCESS="'Song validated and recalled on FM-1 RAM.'"
NEW_SUCCESS="'FM816 project recalled to RAM. Onboard FLASH SAVE/LOAD is not repaired.'"
OLD_TITLE="Companion 1.3.3"
NEW_TITLE="Companion 1.3.4"


class Stop(RuntimeError):
    pass


def need(ok,msg):
    if not ok: raise Stop("STOP Companion 1.3.4 FM816 recovery: "+msg)


def runtime(app):
    return previous.runtime(app)


def inspect(source=SOURCE,dest=DEST):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink()
         and source!=dest and not dest.is_symlink(),
         "independent source Companion 1.3.3 missing/unsafe")
    need(dest.suffix==".app" and dest.parent.is_dir()
         and not dest.parent.is_symlink(),
         "destination must be separate .app under existing folder")
    plist=source/"Contents/Info.plist"
    need(plist.is_file() and not plist.is_symlink(),
         "1.3.3 source app missing Info.plist")
    info=plistlib.loads(plist.read_bytes())
    need(info.get("CFBundleName")==previous.DISPLAY
         and info.get("CFBundleDisplayName")==previous.DISPLAY
         and isinstance(info.get("CFBundleIdentifier"),str)
         and info["CFBundleIdentifier"].endswith(previous.SUFFIX),
         "source app isn't the approved 1.3.3 project-backup Companion")
    need((source/"Contents/MacOS"/info.get("CFBundleExecutable","")).is_file(),
         "source NativeHost executable missing")
    rt=runtime(source)
    required=(UI,CRATE,"bboy_projectsync.py","bboy_projectfile.py",
              "bboy_fxproject_783.py","bboy_beta137_project_backup.py",
              "bboy_usb.py","bboy_beta132_quick_ui.py",
              "bboy_beta132_quick_compare.py",
              "bboy_beta130_restore_profile.py",
              "bboy_beta131_portable_profile.py",
              "beta126_drum_swap.py","beta110_dx7_swap.py")
    for name in required:
        f=rt/name
        need(f.is_file() and not f.is_symlink(),
             "complete 1.3.3 runtime module missing: "+name)
    ui=(rt/UI).read_text(encoding="utf-8")
    need(ui.count(OLD_IMPORT)==1
         and ui.count(OLD_WRITE)==1
         and ui.count(previous.NEW_CALL)==1
         and ui.count(OLD_SUCCESS)==1
         and "projects.open_file(self.current_path)" in ui
         and "messagebox.askyesno('Replace FM-1 RAM song?'" in ui
         and NEW_WRITE not in ui,
         "original verified Projects read/write flows differ from approved 1.3.3")
    next_ui=ui.replace(OLD_IMPORT,NEW_IMPORT,1).replace(
        OLD_WRITE,NEW_WRITE,1).replace(OLD_SUCCESS,NEW_SUCCESS,1)
    ast.parse(next_ui,filename=UI)
    need(next_ui.count(previous.NEW_CALL)==1
         and "sync.send_to_device(" not in next_ui,
         "FM816 upload bypassed only intended legacy UI call")
    crate=(rt/CRATE).read_text(encoding="utf-8")
    need(crate.count(OLD_TITLE)==1,
         "source CrateHome title isn't supported 1.3.3")
    next_crate=crate.replace(OLD_TITLE,NEW_TITLE,1)
    ast.parse(next_crate,filename=CRATE)
    helper=ROOT/"companion"/CLIENT
    need(helper.is_file() and not helper.is_symlink()
         and not (rt/CLIENT).exists() and not (rt/CLIENT).is_symlink(),
         "FM816 recovery helper missing or already present")
    code=helper.read_text(encoding="utf-8")
    ast.parse(code,filename=CLIENT)
    executable=code.split("from __future__ import annotations",1)
    need(len(executable)==2 and
         'SUPPORTED_WRITE_IDENTITY="FM-1_816"' in executable[1] and
         'sync._upload(rx,tx,record,bank,progress)' in executable[1] and
         'sync.exchange(rx,tx,BBP1_STATUS,nonce,allow_empty=True)' in executable[1] and
         'need(device_bank==bank,' in executable[1] and
         'sync.send_to_device(' not in executable[1] and
         'sync._open(' not in executable[1] and
         'bboy_usb.probe_identity(' in executable[1] and
         'BBP1_STATUS=0x10' in executable[1],
         "FM816 upload lacks identity/CRC/bank and no-flash safeguards")
    return source,dest,info,{UI:next_ui,CRATE:next_crate,CLIENT:code}


def verify(source,dest,info,changes):
    source,dest=Path(source),Path(dest)
    need(dest.is_dir() and not dest.is_symlink(),
         "new 1.3.4 app missing or symlinked")
    new=plistlib.loads((dest/"Contents/Info.plist").read_bytes())
    need(new.get("CFBundleIdentifier")==info["CFBundleIdentifier"]+SUFFIX
         and new.get("CFBundleName")==DISPLAY
         and new.get("CFBundleDisplayName")==DISPLAY
         and new.get("CFBundleExecutable")==info["CFBundleExecutable"],
         "installed 1.3.4 bundle identity/executable differs")
    a,b=runtime(source),runtime(dest)
    for name,value in changes.items():
        need((b/name).is_file() and not (b/name).is_symlink()
             and (b/name).read_text(encoding="utf-8")==value,
             "installed 1.3.4 resource differs: "+name)
    before={p.name:p.read_bytes() for p in a.iterdir()
            if p.is_file() and not p.is_symlink()
            and p.name not in (UI,CRATE)}
    after={p.name:p.read_bytes() for p in b.iterdir()
           if p.is_file() and not p.is_symlink()
           and p.name not in (UI,CRATE,CLIENT)}
    need(before==after,
         "sound restoration / project download / old USB write source was modified")
    need((dest/"Contents/MacOS"/new["CFBundleExecutable"]).is_file(),
         "installed native Mac executable absent")
    return True


def install(source,dest,info,changes):
    need(not dest.exists() and not dest.is_symlink(),
         "new recovery app already exists; NEVER overwrite")
    folder=Path(tempfile.mkdtemp(prefix=".bboy-ram134-",dir=dest.parent))
    stage=folder/dest.name
    try:
        shutil.copytree(source,stage,symlinks=True)
        rt=runtime(stage)
        for name,data in changes.items():
            mode="x" if name==CLIENT else "w"
            with (rt/name).open(mode,encoding="utf-8") as f:
                f.write(data);f.flush();os.fsync(f.fileno())
        meta=dict(info)
        meta["CFBundleIdentifier"]+=SUFFIX
        meta["CFBundleName"]=meta["CFBundleDisplayName"]=DISPLAY
        with (stage/"Contents/Info.plist").open("wb") as f:
            plistlib.dump(meta,f)
        # Proven sign/verify helper reused from full 1.3.3 installer.
        previous.previous.prior.previous.previous.prior.base.codesign(stage)
        need(verify(source,stage,info,changes),
             "staged complete app did not pass byte-identical checks")
        need(not dest.exists() and not dest.is_symlink(),
             "destination appeared during staged install")
        os.rename(stage,dest)
    finally:
        shutil.rmtree(folder,ignore_errors=True)
    return dest


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    g=parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--check",action="store_true")
    g.add_argument("--install",action="store_true")
    parser.add_argument("--source-app",type=Path,default=SOURCE)
    parser.add_argument("--destination-app",type=Path,default=DEST)
    args=parser.parse_args(argv)
    try:
        src,dst,meta,files=inspect(args.source_app,args.destination_app)
        if args.install:
            install(src,dst,meta,files)
            print("PASS: separate complete Companion 1.3.4 installed:",dst)
        elif dst.exists():
            verify(src,dst,meta,files)
            print("PASS: existing 1.3.4 project-recovery app byte-exact verified:",dst)
        else:
            print("PASS: owner-working Companion 1.3.3 verified; separate 1.3.4 destination ready")
        print("PROJECT BACKUP: current read-only FM816/future FM-1 BBP1 path preserved")
        print("PROJECT UPLOAD: explicit-confirmation FM816 only; volatile RAM, bank-matched BBP1")
        print("ONBOARD FLASH SAVE/LOAD IS NOT REPAIRED OR TOUCHED")
        print("NO DEVICE ACCESS / NO MIDI / NO NOR / NO FWSC / NO M-UPGRADE")
        return 0
    except (Stop,ValueError,OSError,KeyError,RuntimeError,ImportError) as exc:
        print("STOP:",exc,file=sys.stderr);return 1


if __name__=="__main__":
    raise SystemExit(main())
