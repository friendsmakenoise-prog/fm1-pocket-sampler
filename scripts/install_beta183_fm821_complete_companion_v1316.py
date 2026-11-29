#!/usr/bin/env python3
"""New signed full Companion 1.3.16, preserving 1.3.15; no device access."""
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
import install_beta182_fm821_complete_companion_v1315 as prior
import beta180_mac_parent_seal_diagnostic as seal
b179=prior.prior.prior.prior
b166=b179.parent
SOURCE=prior.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.16 FM821 Complete Projects.app"
DISPLAY="B-Boy Companion Beta 1.3.16 FM821 Complete Projects"
SUFFIX=".fm821projects1316"
ENTRY=prior.ENTRY
NEW_FILES=("bboy_beta183_complete_project.py","bboy_beta183_complete_capture.py",
           "bboy_beta183_complete_project_ui.py")
IMPORT="import bboy_beta182_fm821_backup_ui as recovery"
ADD_IMPORT="import bboy_beta183_complete_project_ui as complete_projects"
ANCHOR="        self.recovery=recovery.RecoveryPanel(notebook,companion,self.navigate)"
CALL='        complete_projects.install_project_controls(self.tabs["projects"],self)'
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B183 Companion: "+msg)
def sha(data):return hashlib.sha256(data).hexdigest()
def patch_entry(text):
    need(text.count(IMPORT)==1 and text.count(ANCHOR)==1 and
         ADD_IMPORT not in text and CALL not in text,"Crate entry anchors changed")
    result=text.replace(IMPORT,IMPORT+"\n"+ADD_IMPORT,1).replace(ANCHOR,ANCHOR+"\n"+CALL,1)
    ast.parse(result)
    need(result.replace("\n"+ADD_IMPORT,"",1).replace("\n"+CALL,"",1)==text,
         "unexpected Crate source delta")
    return result
def verify_parent_signature(app,host):
    """Same narrow resource audit as the owner-proven B180/B182 installers."""
    need(sys.platform=="darwin","owner Mac required")
    with host.open("rb") as stream:magic=stream.read(4)
    need(magic in b179.MACHO_MAGICS,"native parent is not Mach-O")
    full,reason=seal._codesign(app,False)
    if full:
        return "PASS full strict parent signature"
    native,detail=seal._codesign(app,True)
    need(native,"signed parent native host/Info.plist failed: "+detail)
    envelope=seal.audit_resource_envelope(app)
    need(envelope["changed_signed_bytecode"] or envelope["new_unsigned_bytecode"],
         "strict signature failed without proven cache-only drift: "+reason)
    return ("PASS parent signed native + non-cache resource audit; "
            f"cache-only drift: {len(envelope['changed_signed_bytecode'])} changed, "
            f"{len(envelope['new_unsigned_bytecode'])} new .pyc files")
def assets(app):
    return [(stage.resource_path(app),stage.FW_SHA) for stage in b166.RETAINED_STAGES]+[(b166.resource_path(app),b166.FW_SHA)]
def check_assets(app):
    for path,digest in assets(app):
        need(path.is_file() and not path.is_symlink() and sha(path.read_bytes())==digest,
             "current or historical FWSC differs: "+path.name)
def inspect(source=SOURCE,dest=DEST):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink() and dest.suffix==".app" and
         dest.parent.is_dir() and not dest.parent.is_symlink() and
         not dest.exists() and not dest.is_symlink(),"original app missing or new destination unsafe")
    info=source/"Contents/Info.plist"
    need(info.is_file() and not info.is_symlink(),"parent plist missing")
    meta=plistlib.loads(info.read_bytes())
    need(meta.get("CFBundleName")==prior.DISPLAY and meta.get("CFBundleDisplayName")==prior.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and meta["CFBundleIdentifier"].endswith(prior.SUFFIX),
         "expected exact 1.3.15 B182 parent")
    exe=meta.get("CFBundleExecutable")
    need(isinstance(exe,str) and exe and "/" not in exe and "\\" not in exe and
         (source/"Contents/MacOS"/exe).is_file() and not (source/"Contents/MacOS"/exe).is_symlink(),
         "native host missing")
    signature=verify_parent_signature(source,source/"Contents/MacOS"/exe)
    rt=prior.runtime(source)
    b166.audit_runtime(rt)
    check_assets(source)
    boot=rt/prior.prior.prior.BOOT_ENTRY
    need(boot.is_file() and not boot.is_symlink() and
         boot.read_text(encoding="utf-8").count("_bboy_b180_sys.dont_write_bytecode = True")==1,
         "inherited bytecode prevention entry changed")
    for name,body in prior.modules().items():
        need((rt/name).is_file() and not (rt/name).is_symlink() and
             (rt/name).read_text()==body,"B182 source module differs: "+name)
    text=(rt/ENTRY).read_text()
    patched=patch_entry(text)
    added={}
    for name in NEW_FILES:
        p=ROOT/"companion"/name
        need(p.is_file() and not p.is_symlink() and not (rt/name).exists() and not (rt/name).is_symlink(),
             "new module missing or already installed: "+name)
        added[name]=p.read_text();ast.parse(added[name],filename=name)
    print(signature)
    return source,dest,meta,patched,added
def verify(source,dest,meta,patched,added,signed=False):
    old,new=prior.runtime(source),prior.runtime(dest)
    a={p.name:p.read_bytes() for p in old.glob("*.py")}
    b={p.name:p.read_bytes() for p in new.glob("*.py")}
    need(set(b)==set(a)|set(NEW_FILES),"inherited runtime set differs")
    for name,value in a.items():
        need(b[name]==(patched.encode() if name==ENTRY else value),"inherited module changed: "+name)
    for name,value in added.items():need(b[name]==value.encode(),"new module differs: "+name)
    check_assets(dest);b166.audit_runtime(new)
    info=plistlib.loads((dest/"Contents/Info.plist").read_bytes())
    expected=dict(meta);expected["CFBundleName"]=expected["CFBundleDisplayName"]=DISPLAY
    expected["CFBundleIdentifier"]+=SUFFIX
    need(info==expected,"unexpected plist changes")
    exe=meta["CFBundleExecutable"]
    if signed:
        need(b179.verify_signed_native_host(source,dest,exe)["macOS_signed_host_verified"],
             "new signed host invalid")
    else:
        need((source/"Contents/MacOS"/exe).read_bytes()==(dest/"Contents/MacOS"/exe).read_bytes(),
             "native host changed before signing")
def install(source,dest,meta,patched,added):
    with tempfile.TemporaryDirectory(prefix=".bboy-b183-",dir=dest.parent) as folder:
        clone=Path(folder)/dest.name
        shutil.copytree(source,clone,symlinks=True)
        rt=prior.runtime(clone)
        (rt/ENTRY).write_text(patched)
        for name,body in added.items():
            with (rt/name).open("x") as stream:stream.write(body)
        info=dict(meta);info["CFBundleName"]=info["CFBundleDisplayName"]=DISPLAY
        info["CFBundleIdentifier"]+=SUFFIX
        (clone/"Contents/Info.plist").write_bytes(plistlib.dumps(info))
        prior.prior.prior.remove_only_staged_bytecode_cache(clone)
        verify(source,clone,meta,patched,added)
        b166.signer()(clone)
        verify(source,clone,meta,patched,added,signed=True)
        need(not dest.exists() and not dest.is_symlink(),"new app already exists")
        os.rename(clone,dest)
    return dest
def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--preflight",action="store_true");g.add_argument("--install",action="store_true")
    p.add_argument("--source",type=Path,default=SOURCE);p.add_argument("--dest",type=Path,default=DEST)
    a=p.parse_args()
    try:
        args=inspect(a.source,a.dest)
        print("PASS B183 full Companion parent signature, source and firmware assets")
        if a.install:print("Installed NEW complete Companion:",install(*args))
        print("No firmware or device changes; selective restore preview only")
        return 0
    except Exception as exc:
        print("STOP:",exc,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
