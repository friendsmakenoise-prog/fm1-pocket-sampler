#!/usr/bin/env python3
"""Install B-Boy Companion 1.3.3 firmware-neutral READ-ONLY Projects backup.

Clones the already installed COMPLETE Companion 1.3.2 into a new .app;
does not overwrite or modify 1.3.2. Only the Projects READ call is
redirected to a format-validated, identity-independent READ-only client.

The existing "Send project to FM-1" / destructive RAM upload and all
sound/sample/drum/DX7 transfer and restore clients remain byte-identical.
No MIDI, NOR, device access, M-UPGRADE or firmware flashing in installer.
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
import install_beta132_quick_compare_companion as previous

SOURCE=previous.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.3 Project Backup FM816.app"
DISPLAY="B-Boy Companion Beta 1.3.3 Project Backup FM816"
SUFFIX=".projectbackup133"
CRATE="bboy_beta128b_crate.py"
PROJECT_UI="bboy_projectui.py"
HELPER="bboy_beta137_project_backup.py"
OLD_TITLE="Companion 1.3.2"
NEW_TITLE="Companion 1.3.3"
OLD_IMPORT="import bboy_projectfile as projects\n"
NEW_IMPORT=OLD_IMPORT+"import bboy_beta137_project_backup as future_project_backup\n"
OLD_CALL="rec,_=sync.get_from_device(inp,out,lambda a,b:self.queue.put(('progress',(a,b))))"
NEW_CALL="rec,_=future_project_backup.get_from_device(inp,out,lambda a,b:self.queue.put(('progress',(a,b))))"

class Stop(RuntimeError):
    pass

def need(ok,why):
    if not ok:
        raise Stop("STOP Companion 1.3.3 project backup: "+why)

def runtime(app):
    return previous.runtime(app)

def inspect(source=SOURCE,dest=DEST):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink() and source!=dest,
         "complete installed Companion 1.3.2 source app missing")
    need(dest.suffix==".app" and dest.parent.is_dir() and
         not dest.parent.is_symlink() and not dest.is_symlink(),
         "destination must be a different .app in an existing safe folder")
    plist=source/"Contents/Info.plist"
    need(plist.is_file() and not plist.is_symlink(),
         "source app Info.plist missing")
    info=plistlib.loads(plist.read_bytes())
    need(info.get("CFBundleName")==previous.DISPLAY and
         info.get("CFBundleDisplayName")==previous.DISPLAY and
         isinstance(info.get("CFBundleIdentifier"),str) and
         info["CFBundleIdentifier"].endswith(previous.SUFFIX),
         "source is not complete 1.3.2 Companion")
    exe=info.get("CFBundleExecutable")
    need(isinstance(exe,str) and
         (source/"Contents/MacOS"/exe).is_file(),
         "source native executable missing")
    rt=runtime(source)
    for file in (CRATE,PROJECT_UI,"bboy_projectsync.py","bboy_projectfile.py",
                 "bboy_fxproject_783.py","bboy_usb.py",
                 "bboy_beta132_quick_ui.py","bboy_beta132_quick_compare.py",
                 "bboy_beta130_restore_profile.py","bboy_beta131_portable_profile.py",
                 "beta126_drum_swap.py","beta110_dx7_swap.py"):
        obj=rt/file
        need(obj.is_file() and not obj.is_symlink(),
             "existing full Companion module unavailable: "+file)
    ui=(rt/PROJECT_UI).read_text(encoding="utf-8")
    need(ui.count(OLD_IMPORT)==1 and ui.count(OLD_CALL)==1 and
         "def upload(self):" in ui and "sync.send_to_device(" in ui and
         "projects.save_file(" in ui and NEW_IMPORT not in ui,
         "original Projects read/write workflow not recognised")
    patched_ui=ui.replace(OLD_IMPORT,NEW_IMPORT,1).replace(OLD_CALL,NEW_CALL,1)
    ast.parse(patched_ui,filename=PROJECT_UI)
    crate=(rt/CRATE).read_text(encoding="utf-8")
    need(crate.count(OLD_TITLE)==1 and NEW_TITLE not in crate,
         "original Companion 1.3.2 title anchor changed")
    patched_crate=crate.replace(OLD_TITLE,NEW_TITLE,1)
    ast.parse(patched_crate,filename=CRATE)
    helper=ROOT/"companion"/HELPER
    need(helper.is_file() and not helper.is_symlink()
         and not (rt/HELPER).exists() and not (rt/HELPER).is_symlink(),
         "new read-only Projects helper missing or already installed")
    code=helper.read_text(encoding="utf-8")
    ast.parse(code,filename=HELPER)
    # Match executable source only; the module docstring explains which
    # legacy WRITE helpers are deliberately not called.
    need("from __future__ import annotations" in code,
         "project helper source header missing")
    executable=code.split("from __future__ import annotations",1)[1]
    need("def get_from_device(" in executable and
         "_read_only_exchange(" in executable and
         "ALLOWED_READ_OPCODES = (READ_STATUS, READ_CHUNK)" in executable and
         "sync.parse_bbp1(record, bank)" in executable and
         "fx.inspect_record(record, parsed[\"sections\"])" in executable and
         "original != afterwards" in executable and
         "sync.send_to_device(" not in executable and
         "sync._upload(" not in executable,
         "project helper lacks strict READ-only format/identity gates")
    return source,dest,info,{PROJECT_UI:patched_ui,CRATE:patched_crate,HELPER:code}

def verify(source,dest,info,patches):
    source,dest=Path(source),Path(dest)
    need(dest.is_dir() and not dest.is_symlink(),
         "installed 1.3.3 app absent")
    plist=plistlib.loads((dest/"Contents/Info.plist").read_bytes())
    need(plist.get("CFBundleName")==DISPLAY and
         plist.get("CFBundleDisplayName")==DISPLAY and
         plist.get("CFBundleIdentifier")==info["CFBundleIdentifier"]+SUFFIX and
         plist.get("CFBundleExecutable")==info["CFBundleExecutable"],
         "installed bundle identity/executable changed")
    a=runtime(source);b=runtime(dest)
    for name,expected in patches.items():
        p=b/name
        need(p.is_file() and not p.is_symlink() and
             p.read_text(encoding="utf-8")==expected,
             "1.3.3 project patch differs from reviewed source: "+name)
    # Strong no-regression check: all original Python/asset modules preserved
    # exactly, including the legacy WRITE/BEGIN project uploader.
    before={p.name:p.read_bytes() for p in a.iterdir()
            if p.is_file() and not p.is_symlink()
            and p.name not in (PROJECT_UI,CRATE)}
    after={p.name:p.read_bytes() for p in b.iterdir()
           if p.is_file() and not p.is_symlink()
           and p.name not in (PROJECT_UI,CRATE,HELPER)}
    need(before==after,
         "original FM816 sample, FX, projects, writer or restoration module modified")
    need((dest/"Contents/MacOS"/plist["CFBundleExecutable"]).is_file(),
         "cloned native executable not present")
    return True

def install(source,dest,info,patches):
    need(not dest.exists() and not dest.is_symlink(),
         "new 1.3.3 app already exists; never overwrite")
    staging=Path(tempfile.mkdtemp(prefix=".bboy-project133-",dir=dest.parent))
    staged=staging/dest.name
    try:
        shutil.copytree(source,staged,symlinks=True)
        rt=runtime(staged)
        for name,text in patches.items():
            mode="x" if name==HELPER else "w"
            with (rt/name).open(mode,encoding="utf-8") as f:
                f.write(text);f.flush();os.fsync(f.fileno())
        meta=dict(info)
        meta["CFBundleIdentifier"]=info["CFBundleIdentifier"]+SUFFIX
        meta["CFBundleName"]=meta["CFBundleDisplayName"]=DISPLAY
        with (staged/"Contents/Info.plist").open("wb") as f:
            plistlib.dump(meta,f)
        previous.prior.previous.previous.prior.base.codesign(staged)
        need(verify(source,staged,info,patches),
             "new staged Companion differs from approved copy")
        need(not dest.exists() and not dest.is_symlink(),
             "destination appeared during installation; stop")
        os.rename(staged,dest)
    finally:
        shutil.rmtree(staging,ignore_errors=True)
    return dest

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true")
    mode.add_argument("--install",action="store_true")
    parser.add_argument("--source-app",type=Path,default=SOURCE)
    parser.add_argument("--destination-app",type=Path,default=DEST)
    args=parser.parse_args(argv)
    try:
        src,dst,info,patches=inspect(args.source_app,args.destination_app)
        if args.install:
            install(src,dst,info,patches)
            print("PASS: installed complete separate Companion 1.3.3:",dst)
        elif dst.exists():
            verify(src,dst,info,patches)
            print("PASS: existing 1.3.3 Companion integrity verified:",dst)
        else:
            print("PASS: complete 1.3.2 source verified; separate 1.3.3 destination available")
        print("PROJECT BACKUP: read-only firmware-neutral BBP1 verified download")
        print("PROJECT UPLOAD: original restrictive compatibility gates unchanged")
        print("NO MIDI / NO USB / NO NOR / NO FWSC / NO M-UPGRADE / NO WRITES")
        return 0
    except (Stop,ValueError,OSError,RuntimeError,KeyError,ImportError) as e:
        print("STOP:",e,file=sys.stderr);return 1

if __name__=="__main__":
    raise SystemExit(main())
