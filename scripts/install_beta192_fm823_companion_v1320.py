#!/usr/bin/env python3
"""Paired FM823 package + full Companion 1.3.20, no device access.
Clone the working signed B189 app; only retarget known current live routes.
Both the exact audited B191 native and B188 parent are required.
"""
from pathlib import Path
import argparse
import ast
import os
import plistlib
import shutil
import sys
import tempfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta189_fm822_complete_companion_v1319 as prev
import beta192_fm823_project_repair_package as pkg
SOURCE=prev.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.20 FM823 Complete.app"
DISPLAY=DEST.stem
SUFFIX=".fm823complete1320"
ASSET="fm823_verified"
RECEIPTS="Beta192_FM823_Drum_Backups"
OLD_ID=prev.NEW_ID
NEW_ID=pkg.IDENTITY
READER="bboy_beta189_fm822_packed_reader.py"
EXTRA=tuple(dict.fromkeys(prev.EXTRA+(READER,)))
def need(ok,msg):
    if not ok:raise RuntimeError("STOP FM823 Companion: "+msg)
def patch(name,s,digest):
    need(name in EXTRA,"unknown live module "+name)
    if name in ("bboy_beta127_workflow.py","bboy_beta126_drum_ui.py"):
        s=prev.once(s,prev.ASSET,ASSET,name)
        s=prev.once(s,prev.pkg.CANDIDATE,pkg.CANDIDATE,name)
    if name in ("bboy_beta127_workflow.py","bboy_beta126_drum_plan.py"):
        s=prev.once(s,prev.SHA,digest,name)
    s=s.replace(prev.RECEIPTS,RECEIPTS)
    s=s.replace(OLD_ID,NEW_ID).replace("FM822","FM823")
    if name in ("bboy_beta129_profiles.py","bboy_beta130_restore_profile.py"):
        a='"FM-1_821",IDENTITY'
        need(s.count(a)==(2 if name.endswith("profiles.py") else 1),"historical profile identity drift")
        s=s.replace(a,'"FM-1_821","FM-1_822",IDENTITY')
    if name=="bboy_beta179_fm821_readonly_backup.py":
        # Older manifests remain readable without authorizing older live devices.
        s=prev.once(s,'d.get("device_identity") in ("FM-1_821",IDENTITY)',
                    'd.get("device_identity") in ("FM-1_821","FM-1_822",IDENTITY)',name)
        s=prev.once(s,'(d.get("device_identity")==IDENTITY and d.get("source") in',
                    '(d.get("device_identity") in ("FM-1_822",IDENTITY) and d.get("source") in',name)
    if name=="bboy_beta184_selective_restore.py":
        s=prev.once(s,'manifest["sound_source_identity"] in ("FM-1_821",IDENTITY)',
                    'manifest["sound_source_identity"] in ("FM-1_821","FM-1_822",IDENTITY)',name)
    if name==prev.ENTRY:s=prev.once(s,"Companion 1.3.19","Companion 1.3.20",name)
    if name in prev.LIVE or name==READER:need(NEW_ID in s,"missing FM823 live identity "+name)
    ast.parse(s,filename=name)
    return s

def prepare(source,dest,firmware):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink() and dest.suffix==".app" and
         dest.parent.is_dir() and not dest.parent.is_symlink() and not dest.exists() and not dest.is_symlink(),
         "missing parent or unsafe destination")
    meta=plistlib.loads((source/"Contents/Info.plist").read_bytes())
    need(meta.get("CFBundleName")==meta.get("CFBundleDisplayName")==prev.DISPLAY and
         meta.get("CFBundleIdentifier","").endswith(prev.SUFFIX),"expected installed B189 1.3.19")
    exe=meta["CFBundleExecutable"]
    need(isinstance(exe,str) and exe and "/" not in exe and "\\" not in exe,"unsafe launcher")
    print(prev.base.verify_parent_signature(source,source/"Contents/MacOS"/exe))
    rt=prev.runtime(source);prev.base.check_assets(source)
    old_asset=rt/prev.ASSET/prev.pkg.CANDIDATE
    need(old_asset.is_file() and not old_asset.is_symlink() and prev.sha(old_asset.read_bytes())==prev.SHA,
         "B189 exact FM822 firmware asset changed")
    for name in prev.NEW_FILES:
        path=rt/name
        need(path.is_file() and not path.is_symlink() and
             path.read_bytes()==(ROOT/"companion"/name).read_bytes(),"B189 packed module drift "+name)
    digest=prev.sha(firmware)
    changes={};errors=[]
    for name in EXTRA:
        try:
            path=rt/name
            need(path.is_file() and not path.is_symlink(),"missing module "+name)
            text=path.read_text();updated=patch(name,text,digest)
            if updated!=text:changes[name]=updated
        except (OSError,ValueError,RuntimeError,SyntaxError) as exc:errors.append(name+": "+str(exc))
    need(not errors,"full preflight mismatch:\n - "+"\n - ".join(errors))
    return source,dest,meta,changes,firmware

def verify(source,clone,meta,changes,firmware,signed=False):
    a=prev.runtime(source);b=prev.runtime(clone)
    old={p.name:p.read_bytes() for p in a.glob("*.py")}
    new={p.name:p.read_bytes() for p in b.glob("*.py")}
    need(set(old)==set(new),"full app module set changed")
    for name,raw in old.items():
        need(new[name]==(changes[name].encode() if name in changes else raw),"unexpected source change "+name)
    for name in prev.LIVE+(READER,):
        need(NEW_ID.encode() in new[name],"wrong live firmware "+name)
    for name in ("bboy_beta129_profiles.py","bboy_beta130_restore_profile.py"):
        need(b'"FM-1_821","FM-1_822",IDENTITY' in new[name],"historical archive gate lost")
    need(b'IDENTITY="FM-1_823"' in new["bboy_beta184_selective_restore.py"] and
         b'SUPPORTED_WRITE_IDENTITY="FM-1_823"' in new["bboy_beta143_fm816_ram_restore.py"] and
         b'IDENTITY="FM-1_823"' in new[READER],"project or packed identity mismatch")
    prev.base.check_assets(clone)
    need((b/prev.ASSET/prev.pkg.CANDIDATE).read_bytes()==(a/prev.ASSET/prev.pkg.CANDIDATE).read_bytes() and
         (b/ASSET/pkg.CANDIDATE).read_bytes()==firmware,"firmware asset mismatch")
    info=dict(meta);info["CFBundleName"]=info["CFBundleDisplayName"]=DISPLAY
    info["CFBundleIdentifier"]+=SUFFIX
    need(plistlib.loads((clone/"Contents/Info.plist").read_bytes())==info,"plist mismatch")
    exe=meta["CFBundleExecutable"]
    if signed:
        need(prev.base.b179.verify_signed_native_host(source,clone,exe)["macOS_signed_host_verified"],"signed host failed")
    else:
        need((source/"Contents/MacOS"/exe).read_bytes()==(clone/"Contents/MacOS"/exe).read_bytes(),"native host changed")
def install(source,dest,meta,changes,firmware):
    with tempfile.TemporaryDirectory(prefix=".bboy-b192-",dir=dest.parent) as td:
        clone=Path(td)/dest.name;shutil.copytree(source,clone,symlinks=True)
        rt=prev.runtime(clone)
        for name,text in changes.items():(rt/name).write_text(text)
        (rt/ASSET).mkdir()
        with (rt/ASSET/pkg.CANDIDATE).open("xb") as f:f.write(firmware)
        info=dict(meta);info["CFBundleName"]=info["CFBundleDisplayName"]=DISPLAY
        info["CFBundleIdentifier"]+=SUFFIX
        (clone/"Contents/Info.plist").write_bytes(plistlib.dumps(info))
        prev.base.prior.prior.prior.remove_only_staged_bytecode_cache(clone)
        verify(source,clone,meta,changes,firmware)
        prev.old.signer()(clone)
        verify(source,clone,meta,changes,firmware,signed=True)
        need(not dest.exists() and not dest.is_symlink(),"destination appeared during signing")
        os.rename(clone,dest)
    return dest
def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--install",action="store_true",required=True)
    ap.add_argument("--source",type=Path,default=SOURCE);ap.add_argument("--dest",type=Path,default=DEST)
    ap.add_argument("--native",type=Path)
    ap.add_argument("--parent",type=Path,default=pkg.old.DEST/("fwsc-"+pkg.PARENT_SHA+".zip"))
    args=ap.parse_args(argv)
    try:
        result=pkg.build(args.parent,args.native or pkg.find_native())
        output=pkg.publish(*result)
        print("UPLOAD:",output,flush=True)
        job=prepare(args.source,args.dest,result[0])
        print("Installed NEW full Companion:",install(*job))
        print("NO DEVICE ACCESS / FIRMWARE REVIEW ONLY / DO NOT FLASH")
        return 0
    except Exception as exc:
        print("STOP:",exc,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
