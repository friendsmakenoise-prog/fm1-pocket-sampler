#!/usr/bin/env python3
"""B184 full Companion clone from signed B183 1.3.16; no device access."""
from __future__ import annotations
import argparse
import ast
from pathlib import Path
import os
import plistlib
import re
import shutil
import sys
import tempfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta183_fm821_complete_companion_v1316 as previous

SOURCE=previous.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.17 FM821 Selective Restore.app"
DISPLAY="B-Boy Companion Beta 1.3.17 FM821 Selective Restore"
SUFFIX=".fm821selective1317"
ENTRY=previous.ENTRY
NEW_FILES=("bboy_beta184_selective_restore.py","bboy_beta184_selective_restore_ui.py")
OLD=previous.ADD_IMPORT
NEW="import bboy_beta184_selective_restore_ui as complete_projects"
TITLE_RE=r'root\.title\("B-BOY // THE CRATE · Companion [^"\n]+"\)'
TITLE='root.title("B-BOY // THE CRATE · Companion 1.3.17 · FM-1_821")'
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B184 Companion: "+msg)
def runtime(app):return previous.prior.runtime(app)
def patch_entry(text):
    need(text.count(OLD)==1 and text.count(previous.CALL)==1 and NEW not in text,
         "expected B183 complete-project UI entry")
    matches=list(re.finditer(TITLE_RE,text))
    need(len(matches)==1,"expected one existing Crate version title")
    old_title=matches[0].group()
    changed=text.replace(OLD,NEW,1).replace(old_title,TITLE,1)
    ast.parse(changed)
    need(changed.replace(NEW,OLD,1).replace(TITLE,old_title,1)==text,
         "unexpected source changes")
    return changed

def inspect(source=SOURCE,dest=DEST):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink() and dest.suffix==".app" and
         dest.parent.is_dir() and not dest.parent.is_symlink() and
         not dest.exists() and not dest.is_symlink(),"missing parent or unsafe destination")
    info=source/"Contents/Info.plist"
    need(info.is_file() and not info.is_symlink(),"parent Info.plist missing")
    meta=plistlib.loads(info.read_bytes())
    need(meta.get("CFBundleName")==previous.DISPLAY and meta.get("CFBundleDisplayName")==previous.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and meta["CFBundleIdentifier"].endswith(previous.SUFFIX),
         "expected exact installed B183 1.3.16")
    exe=meta.get("CFBundleExecutable")
    need(isinstance(exe,str) and exe and "/" not in exe and "\\" not in exe,
         "unsafe executable")
    host=source/"Contents/MacOS"/exe
    need(host.is_file() and not host.is_symlink(),"native host missing")
    sig=previous.verify_parent_signature(source,host)
    rt=runtime(source)
    previous.b166.audit_runtime(rt);previous.check_assets(source)
    boot=rt/previous.prior.prior.prior.BOOT_ENTRY
    need(boot.is_file() and not boot.is_symlink() and
         boot.read_text(encoding="utf-8").count("_bboy_b180_sys.dont_write_bytecode = True")==1,
         "inherited bytecode prevention missing")
    for name in previous.NEW_FILES:
        p=rt/name
        need(p.is_file() and not p.is_symlink() and
             p.read_bytes()==(ROOT/"companion"/name).read_bytes(),"B183 parent module changed: "+name)
    for name,body in previous.prior.modules().items():
        p=rt/name
        need(p.is_file() and not p.is_symlink() and p.read_text()==body,
             "B182 parent module changed: "+name)
    patched=patch_entry((rt/ENTRY).read_text())
    added={}
    for name in NEW_FILES:
        p=ROOT/"companion"/name
        need(p.is_file() and not p.is_symlink() and not (rt/name).exists() and not (rt/name).is_symlink(),
             "new module missing or already present: "+name)
        added[name]=p.read_text();ast.parse(added[name],filename=name)
    print(sig)
    return source,dest,meta,patched,added

def verify(source,dest,meta,patched,added,signed=False):
    old,new=runtime(source),runtime(dest)
    a={p.name:p.read_bytes() for p in old.glob("*.py")}
    b={p.name:p.read_bytes() for p in new.glob("*.py")}
    need(set(b)==set(a)|set(NEW_FILES),"inherited module set changed")
    for name,raw in a.items():
        need(b[name]==(patched.encode() if name==ENTRY else raw),"inherited Python changed: "+name)
    for name,body in added.items():need(b[name]==body.encode(),"new module changed: "+name)
    previous.check_assets(dest);previous.b166.audit_runtime(new)
    expected=dict(meta);expected["CFBundleName"]=expected["CFBundleDisplayName"]=DISPLAY
    expected["CFBundleIdentifier"]+=SUFFIX
    need(plistlib.loads((dest/"Contents/Info.plist").read_bytes())==expected,"new plist differs")
    exe=meta["CFBundleExecutable"]
    if signed:
        need(previous.b179.verify_signed_native_host(source,dest,exe)["macOS_signed_host_verified"],
             "new signed host failed")
    else:
        need((source/"Contents/MacOS"/exe).read_bytes()==(dest/"Contents/MacOS"/exe).read_bytes(),
             "native executable changed before signing")

def install(source,dest,meta,patched,added):
    with tempfile.TemporaryDirectory(prefix=".bboy-b184-",dir=dest.parent) as folder:
        clone=Path(folder)/dest.name
        shutil.copytree(source,clone,symlinks=True)
        rt=runtime(clone)
        (rt/ENTRY).write_text(patched)
        for name,body in added.items():
            with (rt/name).open("x") as stream:stream.write(body)
        info=dict(meta);info["CFBundleName"]=info["CFBundleDisplayName"]=DISPLAY
        info["CFBundleIdentifier"]+=SUFFIX
        (clone/"Contents/Info.plist").write_bytes(plistlib.dumps(info))
        previous.prior.prior.prior.remove_only_staged_bytecode_cache(clone)
        verify(source,clone,meta,patched,added)
        previous.b166.signer()(clone)
        verify(source,clone,meta,patched,added,signed=True)
        need(not dest.exists() and not dest.is_symlink(),"destination appeared during install")
        os.rename(clone,dest)
    return dest

def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--preflight",action="store_true");g.add_argument("--install",action="store_true")
    p.add_argument("--source",type=Path,default=SOURCE);p.add_argument("--dest",type=Path,default=DEST)
    args=p.parse_args()
    try:
        job=inspect(args.source,args.dest)
        print("PASS B184 signed parent, writer/runtime and firmware assets")
        if args.install:print("Installed NEW full Companion:",install(*job))
        print("No device access or firmware writes from installer")
        return 0
    except Exception as exc:
        print("STOP:",exc,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
