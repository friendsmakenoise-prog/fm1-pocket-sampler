#!/usr/bin/env python3
"""Install full Companion 1.3.21 from signed FM823 1.3.20. No device access."""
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
import install_beta192_fm823_companion_v1320 as prior
p=prior.prev
SOURCE=prior.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.21 FM823 Faster Restore.app"
DISPLAY=DEST.stem
SUFFIX=".fm823fast1321"
SHA="5f35628cb9e4c2a694b0a1420890f7c439954475a498d1b59ae50cec67f009f6"
MODULE="bboy_beta193_fast_restore.py"
UI="bboy_beta185_selective_restore_ui.py"
ENTRY=p.ENTRY
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B193 installer: "+msg)
def patch_ui(s):
    def replace(a,b):
        nonlocal s
        need(s.count(a)==1,"UI anchor drift: "+a[:80]);s=s.replace(a,b,1)
    replace("import bboy_beta185_selective_restore as restore","import bboy_beta193_fast_restore as restore")
    replace("FM823: packed verified backup before writes; identical sounds skipped. Existing song-only controls below.",
            "FM823: compare checksums first; back up and verify changed banks only.")
    replace("Standard: verify changed banks; drum changes always use full audit.",
            "Standard: CRC matches skip unchanged sounds; full audit compares every byte. Drum changes use full audit.")
    replace("Stop playback and recording; release keys and save the current song snapshot on HOME. ",
            "Stop playback and recording; release keys. Save on HOME if you want the current song preserved. ")
    replace("A backup will be saved before any writes. Continue to read-only preflight?",
            "Standard mode backs up changed banks before writing; a missing song is allowed. Continue?")
    replace('p=(restore.prepare_song_only(target,port,folder,progress)\n               if selected==("song",) else restore.prepare(target,selected,port,folder,progress))',
            'p=restore.prepare(target,selected,port,folder,progress,full_audit=full_audit)')
    replace('text=("Write: "+(", ".join(LABELS[k] for k in plan["changes"]) or "Nothing")+',
            'fast="comparison_scope" in plan\n                    text=("Write: "+(", ".join(LABELS[k] for k in plan["changes"]) or "Nothing")+')
    replace('"\\nSkip identical: "+', '("\\nSkip (CRC matches / identical song): " if fast else "\\nSkip identical: ")+')
    replace('"\\n\\nVerified Before Restore backup:\\n"+plan["backup"])',
            '("\\n\\nBackup folder (changed banks saved before writes):\\n" if fast else "\\n\\nVerified Before Restore backup:\\n")+plan["backup"])\n                    if fast:\n                        text+="\\nCRC equality is not byte-exact proof for skipped sounds."\n                        if plan["unknown_banks"]:\n                            text+="\\nUnknown bank state: "+", ".join(LABELS[k] for k in plan["unknown_banks"])+". Device must independently approve provisioning or replacement."')
    replace("Changed banks passed writer readback. Unchanged banks were not independently reread.",
            "Changed banks passed byte-exact readback. Skipped CRC-matching banks were not independently reread.")
    replace("recall the previous song from the backup explicitly.","recall the previous song from the backup folder (Before Song.bboyproj in standard mode) explicitly.")
    ast.parse(s);return s
def prepare(source,dest):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink() and dest.suffix==".app" and dest.parent.is_dir() and
         not dest.parent.is_symlink() and not dest.exists() and not dest.is_symlink(),"unsafe source/destination")
    meta=plistlib.loads((source/"Contents/Info.plist").read_bytes())
    need(meta.get("CFBundleName")==meta.get("CFBundleDisplayName")==prior.DISPLAY and
         meta.get("CFBundleIdentifier","").endswith(prior.SUFFIX),"expected installed FM823 1.3.20")
    exe=meta["CFBundleExecutable"]
    need(isinstance(exe,str) and exe and "/" not in exe and "\\" not in exe,"unsafe launcher")
    print(p.base.verify_parent_signature(source,source/"Contents/MacOS"/exe))
    rt=p.runtime(source);p.base.check_assets(source)
    asset=rt/prior.ASSET/prior.pkg.CANDIDATE
    need(asset.is_file() and not asset.is_symlink() and p.sha(asset.read_bytes())==SHA,"wrong FM823 firmware asset")
    for name in (UI,ENTRY,prior.READER,"bboy_beta184_selective_restore.py",
                 "bboy_beta130_fm816_sample_restore.py","bboy_beta130_fm816_dx7_restore.py"):
        need((rt/name).is_file() and not (rt/name).is_symlink(),"missing module "+name)
    for name in (prior.READER,"bboy_beta184_selective_restore.py",
                 "bboy_beta130_fm816_sample_restore.py","bboy_beta130_fm816_dx7_restore.py"):
        need("FM-1_823" in (rt/name).read_text(),"wrong live runtime "+name)
    need(not (rt/MODULE).exists(),"unexpected existing B193 module")
    changes={UI:patch_ui((rt/UI).read_text()),
             ENTRY:p.once((rt/ENTRY).read_text(),"Companion 1.3.20","Companion 1.3.21",ENTRY),
             MODULE:(ROOT/"companion"/MODULE).read_text()}
    for name,text in changes.items():ast.parse(text,filename=name)
    return source,dest,meta,changes
def verify(source,clone,meta,changes,signed=False):
    a=p.runtime(source);b=p.runtime(clone)
    old={f.name:f.read_bytes() for f in a.glob("*.py")}
    new={f.name:f.read_bytes() for f in b.glob("*.py")}
    need(set(new)==set(old)|{MODULE},"unexpected module set")
    for name,raw in new.items():need(raw==(changes[name].encode() if name in changes else old[name]),"unexpected module content "+name)
    p.base.check_assets(clone)
    asset=Path(prior.ASSET)/prior.pkg.CANDIDATE
    need((a/asset).read_bytes()==(b/asset).read_bytes() and p.sha((b/asset).read_bytes())==SHA,"firmware asset changed")
    info=dict(meta);info["CFBundleName"]=info["CFBundleDisplayName"]=DISPLAY;info["CFBundleIdentifier"]+=SUFFIX
    need(plistlib.loads((clone/"Contents/Info.plist").read_bytes())==info,"plist mismatch")
    exe=meta["CFBundleExecutable"]
    if signed:need(p.base.b179.verify_signed_native_host(source,clone,exe)["macOS_signed_host_verified"],"signature failed")
    else:need((source/"Contents/MacOS"/exe).read_bytes()==(clone/"Contents/MacOS"/exe).read_bytes(),"native host changed")
def install(source,dest,meta,changes):
    with tempfile.TemporaryDirectory(prefix=".bboy-b193-",dir=dest.parent) as td:
        clone=Path(td)/dest.name;shutil.copytree(source,clone,symlinks=True)
        rt=p.runtime(clone)
        for name,text in changes.items():(rt/name).write_text(text)
        info=dict(meta);info["CFBundleName"]=info["CFBundleDisplayName"]=DISPLAY;info["CFBundleIdentifier"]+=SUFFIX
        (clone/"Contents/Info.plist").write_bytes(plistlib.dumps(info))
        p.base.prior.prior.prior.remove_only_staged_bytecode_cache(clone)
        verify(source,clone,meta,changes)
        p.old.signer()(clone)
        verify(source,clone,meta,changes,signed=True)
        need(not dest.exists() and not dest.is_symlink(),"destination appeared")
        os.rename(clone,dest)
    return dest
def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    g=ap.add_mutually_exclusive_group(required=True);g.add_argument("--install",action="store_true");g.add_argument("--preflight",action="store_true")
    ap.add_argument("--source",type=Path,default=SOURCE);ap.add_argument("--dest",type=Path,default=DEST)
    a=ap.parse_args(argv)
    try:
        job=prepare(a.source,a.dest)
        print("PASS: signed FM823 parent, exact firmware and fast restore UI")
        if a.install:print("Installed NEW full Companion:",install(*job))
        print("No device access or firmware writes");return 0
    except Exception as exc:print("STOP:",exc,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
