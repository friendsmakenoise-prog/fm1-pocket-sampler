#!/usr/bin/env python3
"""Clone exact signed full B185 1.3.18 into FM822 1.3.19. No device I/O.
Retarget known live routes only; preserve historical archive schemas.
Use exact B188 owner-audited FWSC for drum planning, not an old FM821 asset.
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
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta185_fm821_complete_companion_v1318 as previous
import beta188_fm822_packed_review_package as pkg
base=previous.base
old=base.b166
SOURCE=previous.DEST
DEST=Path.home()/"Applications/B-Boy Companion Beta 1.3.19 FM822 Complete.app"
DISPLAY="B-Boy Companion Beta 1.3.19 FM822 Complete"
SUFFIX=".fm822complete1319"
OLD_ID="FM-1_821"
NEW_ID="FM-1_822"
SHA="a0140dbe282af57af341e6bd0edced116a51172554b12e1328f77967ee575541"
BANK_SHA="64858b732e41c8f587c6b20a53a40fa961f356c4ab727ee6e3be29f98e1fd8ce"
ASSET="fm822_verified"
RECEIPTS="Beta189_FM822_Drum_Backups"
ENTRY=previous.ENTRY
LIVE=tuple(old.LIVE)
EXTRA=tuple(dict.fromkeys(tuple(old.PATCHED)+(
    "bboy_beta179_fm821_readonly_backup.py","bboy_beta179_fm821_backup_ui.py",
    "bboy_beta183_complete_capture.py","bboy_beta183_complete_project_ui.py",
    "bboy_beta184_selective_restore.py","bboy_beta185_selective_restore.py",
    "bboy_beta185_selective_restore_ui.py")))
NEW_FILES=("bboy_beta183_drum_bulk_wire.py","bboy_beta183_packed128_codec.py",
           "bboy_beta183_packed128_wire.py","bboy_beta183_packed128_read.py",
           "bboy_beta183_drum_bulk_read.py","bboy_beta185_packed_capture_review.py",
           "bboy_beta186_packed_bank_review.py","bboy_beta187_checksum_review.py",
           "bboy_beta189_fm822_packed_reader.py")
def need(ok,msg):
    if not ok:raise RuntimeError("STOP FM822 Companion 1.3.19: "+msg)
def once(s,a,b,name):
    need(s.count(a)==1,name+": missing/repeated patch anchor "+a[:90])
    return s.replace(a,b,1)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def runtime(app):return previous.runtime(app)
def verified_firmware(path=None):
    default=pkg.DEST/("fwsc-"+SHA+".zip")
    path=Path(path).expanduser() if path else default
    need(path.is_file() and not path.is_symlink() and path.stat().st_size<4_000_000,
         "B188 exact review ZIP or candidate FWSC missing; use --firmware")
    if path.suffix==".zip":
        with zipfile.ZipFile(path) as z:
            need(z.namelist().count(pkg.CANDIDATE)==1 and
                 z.getinfo(pkg.CANDIDATE).file_size==699956,"wrong candidate in review ZIP")
            raw=z.read(pkg.CANDIDATE)
    else:raw=path.read_bytes()
    need(len(raw)==699956 and sha(raw)==SHA,"not exact owner-approved FM822 FWSC")
    _,parts=pkg.p.fw.parse(raw,NEW_ID)
    plain=pkg.p.fw.decrypt_flash(parts[0]["raw"])
    pkg.p.layout(plain)
    code=plain[pkg.p.APP:pkg.p.APP+161488]
    need(code.count(NEW_ID.encode())==2 and sha(code.replace(NEW_ID.encode(),pkg.p.PLACE))==
         pkg.PIN["StageBK9_FM808_APP_LINK_ONLY.bin"] and
         plain[pkg.p.APP+161488:pkg.p.BANK]==b"\xff"*190480 and
         sha(plain[pkg.p.BANK:pkg.p.END])==BANK_SHA,"candidate native/bank mismatch")
    pkg.p.recovery.validated_bbd1(plain[pkg.p.BANK:pkg.p.END])
    return raw

def patch(name,s):
    need(name in EXTRA,"unapproved module "+name)
    before=s
    if name in ("bboy_beta129_profiles.py","bboy_beta130_restore_profile.py"):
        hist='"FM-1_816","FM-1_817","FM-1_818","FM-1_819","FM-1_820",IDENTITY'
        need(s.count(hist)==(2 if name.endswith("profiles.py") else 1),"archive history drift")
        s=s.replace(hist,hist.replace(",IDENTITY",',"FM-1_821",IDENTITY'))
    if name=="bboy_beta179_fm821_readonly_backup.py":
        # Archive schema/library filenames remain V1; actual device identity and
        # transport provenance are separate fields. Old FM821 files stay valid.
        s=once(s,'d.get("device_identity")==IDENTITY','d.get("device_identity") in ("FM-1_821",IDENTITY)',name)
        s=once(s,'d.get("source")=="device_USB_03_04_05_read_only"',
               '((d.get("device_identity")=="FM-1_821" and d.get("source")=="device_USB_03_04_05_read_only") or\n          (d.get("device_identity")==IDENTITY and d.get("source") in ("device_USB_03_04_05_read_only","device_USB_07_packed_read_only")))',name)
        s=once(s,'"source":"device_USB_03_04_05_read_only",',
               '"source":data.get("transport_source","device_USB_03_04_05_read_only"),',name)
        # Route original sound-only backup UI through packed read; retain old
        # legacy read implementation for auditing, not automatic fallback.
        s=once(s,'def read_connected(input_name,output_name=None,progress=None):',
               'def legacy_read_connected(input_name,output_name=None,progress=None):',name)
        s+='\n\ndef read_connected(input_name,output_name=None,progress=None):\n    from bboy_beta189_fm822_packed_reader import read_connected as packed_read\n    return packed_read(input_name,output_name,progress)\n'
        s=once(s,'IDENTITY="FM-1_821"','IDENTITY="FM-1_822"',name)
        return s
    # Replace exact old firmware asset paths BEFORE retargeting display/identity
    # strings: the old FWSC filename itself contains "FM821".
    # Keep strict single-occurrence checks; never accept an arbitrary image.
    if name in ("bboy_beta127_workflow.py","bboy_beta126_drum_ui.py"):
        s=once(s,old.ASSET_DIR,ASSET,name)
        s=once(s,old.FW_NAME,pkg.CANDIDATE,name)
    # Preserve historical identity tuples inserted above (do not broad-replace
    # the old identity literal within those tuples).
    sentinel='"__B189_HISTORICAL_821__"'
    s=s.replace('"FM-1_821",IDENTITY',sentinel+',IDENTITY')
    s=s.replace(OLD_ID,NEW_ID).replace("FM821","FM822")
    s=s.replace(sentinel,'"FM-1_821"')
    if name=="bboy_beta126_drum_plan.py":
        s=once(s,old.FW_SHA,SHA,name)
        s=once(s,old.BANK_SHA,BANK_SHA,name)
        s=once(s,"drums.inspect_image(plain[BANK_START:BANK_END])",
               "neutral.inspect_compatible(plain[BANK_START:BANK_END])",name)
    if name=="bboy_beta127_workflow.py":
        s=once(s,old.FW_SHA,SHA,name)
    s=s.replace(old.CURRENT_DRUM_RECEIPTS,RECEIPTS).replace("Beta166_FM822_Drum_Backups",RECEIPTS)
    if name==ENTRY:
        s=once(s,"Companion 1.3.18","Companion 1.3.19",name)
        s=once(s,"import bboy_beta182_fm821_backup_ui as recovery",
               "import bboy_beta179_fm821_backup_ui as recovery",name)
    if name=="bboy_beta184_selective_restore.py":
        s=once(s,'import bboy_beta182_fm821_drum_readonly as reader',
               'import bboy_beta189_fm822_packed_reader as reader',name)
        s=once(s,'manifest["sound_source_identity"]==IDENTITY',
               'manifest["sound_source_identity"] in ("FM-1_821",IDENTITY)',name)
    if name=="bboy_beta183_complete_capture.py":
        s=once(s,'import bboy_beta182_fm821_drum_readonly as sound',
               'import bboy_beta189_fm822_packed_reader as sound',name)
    if name=="bboy_beta185_selective_restore_ui.py":
        s=s.replace("FM822: verified backup before writes; identical sounds skipped.",
                    "FM822: packed verified backup before writes; identical sounds skipped.")
    if name=="bboy_beta179_fm821_backup_ui.py":
        s=s.replace("Reading FM822 only — no device changes.","Reading FM822 packed sound banks — no device changes.")
    if name=="bboy_beta183_complete_project_ui.py":
        s=s.replace("Open Complete Project / Restore Preview to inspect it.","Open Complete Project / Restore to recall it.")
        s=once(s,"import threading","import threading\nimport time",name)
        s=once(s,'    def worker():\n        try:events.put(("saved",capture.capture(target,port,port,progress)))',
               '    started=time.monotonic()\n    def worker():\n        try:events.put(("saved",capture.capture(target,port,port,progress)))',name)
        s=once(s,'+target+\n                        "\\n\\nUse Open Complete Project',
               '+target+f"\\n\\nTotal capture: {time.monotonic()-started:.1f}s."+\n                        "\\n\\nUse Open Complete Project',name)
    if name in LIVE:need(NEW_ID in s,"live identity not retargeted "+name)
    ast.parse(s,filename=name)
    return s

def prepare(source,dest,firmware=None):
    source,dest=Path(source).expanduser(),Path(dest).expanduser()
    need(source.is_dir() and not source.is_symlink() and dest.suffix==".app" and
         dest.parent.is_dir() and not dest.parent.is_symlink() and not dest.exists() and
         not dest.is_symlink(),"missing parent or unsafe destination")
    meta=plistlib.loads((source/"Contents/Info.plist").read_bytes())
    need(meta.get("CFBundleName")==meta.get("CFBundleDisplayName")==previous.DISPLAY and
         meta.get("CFBundleIdentifier","").endswith(previous.SUFFIX),"expected installed B185 1.3.18")
    exe=meta["CFBundleExecutable"]
    need(isinstance(exe,str) and exe and "/" not in exe and "\\" not in exe,"unsafe launcher")
    print(base.verify_parent_signature(source,source/"Contents/MacOS"/exe))
    rt=runtime(source);old.audit_runtime(rt);base.check_assets(source)
    for name in previous.NEW_FILES+previous.previous.NEW_FILES+base.NEW_FILES:
        need((rt/name).read_bytes()==(ROOT/"companion"/name).read_bytes(),"signed parent module mismatch "+name)
    changes={}
    failures=[]
    for name in EXTRA:
        try:
            path=rt/name
            need(path.is_file() and not path.is_symlink(),"missing known full app module "+name)
            text=path.read_text()
            updated=patch(name,text)
            ast.parse(updated,filename=name)
            if updated!=text:changes[name]=updated
        except (RuntimeError,OSError,ValueError,SyntaxError) as exc:
            failures.append(name+": "+str(exc))
    need(not failures,"full source preflight mismatch:\n - "+"\n - ".join(failures))
    added={}
    for name in NEW_FILES:
        path=ROOT/"companion"/name
        need(path.is_file() and not path.is_symlink() and not (rt/name).exists(),"missing or duplicate packed module "+name)
        added[name]=path.read_text();ast.parse(added[name],filename=name)
    return source,dest,meta,changes,added,verified_firmware(firmware)

def verify(source,clone,meta,changes,added,firmware,*,signed=False):
    original,rt=runtime(source),runtime(clone)
    a={p.name:p.read_bytes() for p in original.glob("*.py")}
    b={p.name:p.read_bytes() for p in rt.glob("*.py")}
    need(set(b)==set(a)|set(added),"full Companion module set changed")
    for name,raw in a.items():need(b[name]==(changes[name].encode() if name in changes else raw),"unexpected module change "+name)
    for name,body in added.items():need(b[name]==body.encode(),"packed module mismatch "+name)
    for name in LIVE:need(NEW_ID.encode() in b[name],"wrong live writer "+name)
    for name in ("bboy_beta129_profiles.py","bboy_beta130_restore_profile.py"):
        need(b'"FM-1_821",IDENTITY' in b[name],"FM821 historical archive support lost")
    need(b'IDENTITY="FM-1_822"' in b["bboy_beta184_selective_restore.py"] and
         b'SUPPORTED_WRITE_IDENTITY="FM-1_822"' in b["bboy_beta143_fm816_ram_restore.py"] and
         b"bboy_beta189_fm822_packed_reader" in b["bboy_beta184_selective_restore.py"] and
         b"bboy_beta189_fm822_packed_reader" in b["bboy_beta183_complete_capture.py"],
         "complete capture/restore identity drift")
    need((rt/ASSET/pkg.CANDIDATE).read_bytes()==firmware,"new exact firmware asset differs")
    base.check_assets(clone)
    expected=dict(meta);expected["CFBundleName"]=expected["CFBundleDisplayName"]=DISPLAY
    expected["CFBundleIdentifier"]+=SUFFIX
    need(plistlib.loads((clone/"Contents/Info.plist").read_bytes())==expected,"plist mismatch")
    exe=meta["CFBundleExecutable"]
    if signed:need(base.b179.verify_signed_native_host(source,clone,exe)["macOS_signed_host_verified"],"new signed host failed")
    else:need((source/"Contents/MacOS"/exe).read_bytes()==(clone/"Contents/MacOS"/exe).read_bytes(),"native host changed")
def install(source,dest,meta,changes,added,firmware):
    with tempfile.TemporaryDirectory(prefix=".bboy-b189-",dir=dest.parent) as folder:
        clone=Path(folder)/dest.name;shutil.copytree(source,clone,symlinks=True)
        rt=runtime(clone)
        for name,body in changes.items():(rt/name).write_text(body)
        for name,body in added.items():
            with (rt/name).open("x") as f:f.write(body)
        (rt/ASSET).mkdir()
        with (rt/ASSET/pkg.CANDIDATE).open("xb") as f:f.write(firmware)
        info=dict(meta);info["CFBundleName"]=info["CFBundleDisplayName"]=DISPLAY
        info["CFBundleIdentifier"]+=SUFFIX
        (clone/"Contents/Info.plist").write_bytes(plistlib.dumps(info))
        base.prior.prior.prior.remove_only_staged_bytecode_cache(clone)
        verify(source,clone,meta,changes,added,firmware)
        old.signer()(clone)
        verify(source,clone,meta,changes,added,firmware,signed=True)
        need(not dest.exists() and not dest.is_symlink(),"destination appeared during signing")
        os.rename(clone,dest)
    return dest
def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    g=ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--install",action="store_true");g.add_argument("--preflight",action="store_true")
    ap.add_argument("--source",type=Path,default=SOURCE);ap.add_argument("--dest",type=Path,default=DEST)
    ap.add_argument("--firmware",type=Path)
    a=ap.parse_args(argv)
    try:
        job=prepare(a.source,a.dest,a.firmware)
        print("PASS: exact signed FM821 parent, FM822 live routes and historical archive compatibility")
        if a.install:print("Installed NEW full Companion:",install(*job))
        print("No device access or firmware writes")
        return 0
    except Exception as exc:
        print("STOP:",exc,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
