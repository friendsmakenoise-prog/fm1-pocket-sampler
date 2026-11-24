#!/usr/bin/env python3
"""B182 read-only signature audit of owner's exact B181 1.3.14 Complete.app.

Existing 1.3.14 may carry cache-only .pyc changes after launch. Never
ignore code signing without independently checking the signed native
executable and ALL non-cache CodeResources SHA256 hashes. Source integrity
is pinned to the two reviewed B181 release variants (original owner
1.3.14 and the subsequent popup source fix); do not modify the app.
No USB/device/firmware writes or codesign --force.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import plistlib
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta180_mac_parent_seal_diagnostic as seal
import install_beta181_fm821_complete_companion_v1314 as parent

SOURCE=parent.DEST
SCHEMA="BBOY-FM821-B182-EXACT-1314-SIGNED-PARENT-V1"
# Git blob hashes independently taken from reviewed B181 original owner
# app source at PR #54 base and subsequent bugfix source at head.
ACCEPTED_B181_GIT_BLOBS={
    "bboy_beta181_fm821_abc_readonly.py":frozenset((
        "e2bc3d2232be39ea0a32dec508f1d267e5243175",
        "ff5919610187117f743ce2f379812db79a06a32b")),
    "bboy_beta181_fm821_backup_ui.py":frozenset((
        "f3290d8c549539e5e5fda79badd81d7292d72ae4",
        "77f7128955609913af9036fb300a585b1af54010")),
}

class Stop(RuntimeError):pass
def need(cond,msg):
    if not cond:raise Stop("STOP B182 signed 1.3.14 parent audit: "+msg)

def git_blob_hash(raw):
    return hashlib.sha1(
        b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()

def inspect(source=SOURCE):
    app=Path(source).expanduser()
    need(app.is_dir() and not app.is_symlink(),
         "original B181 complete 1.3.14 app missing")
    info=app/"Contents/Info.plist"
    need(info.is_file() and not info.is_symlink(),
         "original B181 Info.plist missing")
    meta=plistlib.loads(info.read_bytes())
    need(meta.get("CFBundleName")==parent.DISPLAY and
         meta.get("CFBundleDisplayName")==parent.DISPLAY and
         type(meta.get("CFBundleIdentifier")) is str and
         meta["CFBundleIdentifier"].endswith(parent.SUFFIX),
         "not the exact complete B181 1.3.14 signed app")
    exe=meta.get("CFBundleExecutable")
    need(type(exe) is str and bool(exe) and
         "/" not in exe and "\\" not in exe,
         "unsafe owner native executable name")
    host=app/"Contents/MacOS"/exe
    need(host.is_file() and not host.is_symlink(),
         "owner B181 signed Mac executable missing")
    rt=parent.runtime(app)
    resources=app/"Contents/Resources"
    need(rt in (resources,resources/"CompanionRuntime") and
         rt.is_dir() and not rt.is_symlink() and
         (rt/"bboy_companion.py").is_file() and
         not (rt/"bboy_companion.py").is_symlink(),
         "original B166-approved B181 full runtime missing")
    audit=parent.prior.prior.parent.audit_runtime(rt)
    need(audit["current_physical_identity"]=="FM-1_821" and
         audit["current_drum_fwsc_sha256"]==
         parent.prior.prior.parent.FW_SHA,
         "original physical FM821 runtime/FWSC audit failed")
    boot=rt/parent.prior.BOOT_ENTRY
    need(boot.is_file() and not boot.is_symlink() and
         boot.read_text(encoding="utf-8").count(
             "_bboy_b180_sys.dont_write_bytecode = True")==1,
         "original signed runtime Python cache prevention missing")
    # Both release variants are explicitly known, not guessed from names.
    for name,allowed in ACCEPTED_B181_GIT_BLOBS.items():
        path=rt/name
        need(path.is_file() and not path.is_symlink() and
             git_blob_hash(path.read_bytes()) in allowed,
             "B181 installed source differs from reviewed versions: "+name)
    for name,contents in parent.prior.read_modules().items():
        path=rt/name
        need(path.is_file() and not path.is_symlink() and
             path.read_text(encoding="utf-8")==contents,
             "B180 inherited sound backup module differs: "+name)
    # These files have long proven exact review releases, but the strict
    # signed resource envelope still authenticates every .py.
    for name in parent.prior.prior.NEW_FILES:
        path=rt/name
        need(path.is_file() and not path.is_symlink(),
             "inherited B179 full sound backup module missing: "+name)
    for stage in parent.prior.prior.parent.RETAINED_STAGES:
        f=stage.resource_path(app)
        need(f.is_file() and not f.is_symlink() and
             hashlib.sha256(f.read_bytes()).hexdigest()==stage.FW_SHA,
             "historical FM821 rollback firmware asset modified")
    fw=parent.prior.prior.parent.resource_path(app)
    need(fw.is_file() and not fw.is_symlink() and
         hashlib.sha256(fw.read_bytes()).hexdigest()==
         parent.prior.prior.parent.FW_SHA,
         "original full FM821 firmware FWSC SHA mismatch")
    if sys.platform!="darwin":
        return {
            "schema":SCHEMA,"status":"NON_MAC_HOST_SYNTHETIC_REVIEW",
            "macOS_parent_full_signature_verified":False,
            "macOS_parent_signed_native_verified":False,
            "parent_cache_only_seal_drift_verified":False,
            "accepted_for_mac_clone":False,
            "source_modified":False,"device_access":False,
            "B177_flash_approved":False}
    with host.open("rb") as f:magic=f.read(4)
    need(magic in parent.prior.prior.MACHO_MAGICS,
         "owner native host not Mach-O")
    full,summary=seal._codesign(app,False)
    if full:
        return {
            "schema":SCHEMA,
            "status":"PASS_B181_1314_FULL_STRICT_MACOS_SIGNATURE",
            "macOS_parent_full_signature_verified":True,
            "macOS_parent_signed_native_verified":True,
            "parent_cache_only_seal_drift_verified":False,
            "accepted_for_mac_clone":True,
            "source_modified":False,"device_access":False,
            "B177_flash_approved":False}
    native,error=seal._codesign(app,True)
    need(native,"signed native host/Info.plist FAILED: "+error)
    try:
        envelope=seal.audit_resource_envelope(app)
    except seal.Stop as exc:
        raise Stop("non-cache signed resource changed: "+str(exc)) from exc
    need(envelope["changed_signed_bytecode"] or
         envelope["new_unsigned_bytecode"],
         "full seal failed but no proven cache-only discrepancy: "+summary)
    return {
        "schema":SCHEMA,
        "status":"PASS_B181_1314_SIGNED_NATIVE_AND_NONCACHE_SHA__PYC_ONLY_DRIFT",
        "macOS_parent_full_signature_verified":False,
        "macOS_parent_signed_native_verified":True,
        "parent_cache_only_seal_drift_verified":True,
        "accepted_for_mac_clone":True,
        "sealed_resources_count":envelope["sealed_resources_count"],
        "resource_hashes_checked":envelope["sha256_resources_checked"],
        "changed_signed_pycs":len(envelope["changed_signed_bytecode"]),
        "new_unsigned_pycs":len(envelope["new_unsigned_bytecode"]),
        "source_modified":False,"device_access":False,
        "B177_flash_approved":False}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,default=SOURCE)
    args=p.parse_args(argv)
    try:
        print(json.dumps(inspect(args.source),indent=2,sort_keys=True))
        return 0
    except (Stop,seal.Stop,OSError,ValueError,KeyError,TypeError,
            RuntimeError,ImportError,plistlib.InvalidFileException) as exc:
        print("STOP:",exc,file=sys.stderr)
        print("Original 1.3.14, verified banks and FM821 untouched",
              file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
