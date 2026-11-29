#!/usr/bin/env python3
"""Install full Companion 1.3.22 from signed FM823 1.3.20. No device access."""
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
import install_beta193_fm823_fast_restore_v1321 as b193
p=prior.prev
SOURCE=prior.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.22 FM823 Quick Restore.app"
DISPLAY=DEST.stem
SUFFIX=".fm823quick1322"
SHA="5f35628cb9e4c2a694b0a1420890f7c439954475a498d1b59ae50cec67f009f6"
MODULE="bboy_beta194_crc_restore.py"
UI="bboy_beta185_selective_restore_ui.py"
ENTRY=p.ENTRY
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B194 installer: "+msg)
WRITERS=("bboy_beta130_fm816_sample_restore.py","bboy_beta130_fm816_dx7_restore.py")
def patch_writer(s,name):
    return p.once(s,"time.sleep(.006)","time.sleep(.001)",name)
def patch_ui(s):
    s=b193.patch_ui(s)
    def change(a,b):
        nonlocal s
        need(s.count(a)==1,"UI anchor drift: "+a[:80]);s=s.replace(a,b,1)
    change("import bboy_beta193_fast_restore as restore","import bboy_beta194_crc_restore as restore")
    change("FM823: compare checksums first; back up and verify changed banks only.",
           "FM823 · B194 Quick Restore: checksum comparison, one backup read, device CRC verification.")
    change("Full independent post-restore audit (slower)","Full independent before/after audit (slow)")
    change("Standard: CRC matches skip unchanged sounds; full audit compares every byte. Drum changes use full audit.",
           "Quick: CRC comparison, one verified backup read and device CRC after writing. Full audit reads every bank; required for drum changes.")
    change("Reading current state — no writes","B194: checking selected state — no writes")
    change('                    plan=value.summary()\n                    fast="comparison_scope" in plan',
           '                    plan=value.summary()\n                    if plan.get("drum_audit_required"):\n                        others=[k for k in plan["changes"] if k!="drums"]\n                        if not others:\n                            release();messagebox.showinfo("Drum difference detected","Quick comparison found differing raw drum sectors. No sounds written. To restore drums, reopen with Full independent before/after audit enabled.",parent=root);return\n                        if not messagebox.askyesno("Drum difference detected","Raw drum sectors differ. Restoring drums needs the slower full audit. Leave drums untouched and restore only the other selected differences?",parent=win):\n                            release();return\n                        value=restore.without_drums(value);plan=value.summary()\n                    fast="comparison_scope" in plan')
    change('else "\\nVerification: changed banks only (writer readback).")',
           'else ("\\nVerification: one CRC-validated backup and device CRC after writing." if fast else "\\nVerification: changed banks only (writer readback)."))')
    change('else "\\n\\nChanged banks passed byte-exact readback. Skipped CRC-matching banks were not independently reread.")',
           'else ("\\n\\nChanged banks passed device CRC verification. No second download or byte-exact final readback." if value.get("changed_components_crc_verified") else "\\n\\nChanged banks passed byte-exact readback. Skipped CRC-matching banks were not independently reread."))')
    change('message+=" Reboot the FM-1 before playback."',
           'message+=" Reboot the FM-1 before playback."\n                            if value.get("changed_components_crc_verified"):\n                                message+="\\nTiming log: transfer-timing.jsonl in the backup folder."')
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
    need(not (rt/MODULE).exists(),"unexpected existing B194 module")
    changes={UI:patch_ui((rt/UI).read_text()),
             ENTRY:p.once((rt/ENTRY).read_text(),"Companion 1.3.20","Companion 1.3.22",ENTRY),
             MODULE:(ROOT/"companion"/MODULE).read_text()}
    for name in WRITERS:changes[name]=patch_writer((rt/name).read_text(),name)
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
    with tempfile.TemporaryDirectory(prefix=".bboy-b194-",dir=dest.parent) as td:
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
