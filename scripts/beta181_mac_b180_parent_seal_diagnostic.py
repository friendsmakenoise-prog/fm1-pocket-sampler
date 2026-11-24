#!/usr/bin/env python3
"""B181 READ-ONLY audit for the exact installed COMPLETE B180 Mac 1.3.13 app.

An already opened .app can fail the *full* Apple resource seal when Python
generates bytecode inside it. Do NOT bypass signing: first try fully strict
codesign. On failure, only accept an Apple-verified signed native executable
AND an independently SHA256-verified signed CodeResources envelope where the
ONLY discrepancy is under Resources/**/__pycache__/*.pyc. Original non-cache
resources, .py, FWSC, Info.plist, original writers and unsigned executable
files are NOT exempted. Unknown drift always STOPs.

Reuses B180's already-tested strict independent resource audit, but checks
the EXACT B180 1.3.13 identity, not the previous B179 1.3.12 identity.
Never edit/delete/re-sign the original app or touch FM821.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import plistlib
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta180_mac_parent_seal_diagnostic as resource_audit
import install_beta180_fm821_complete_companion_v1313 as parent

SOURCE=parent.DEST
SCHEMA="BBOY-FM821-B181-MAC-1313-PARENT-CACHE-SEAL-V1"

class Stop(RuntimeError):pass
def need(valid,why):
    if not valid:raise Stop("STOP B181 signed 1.3.13 parent audit: "+why)

def inspect(source=SOURCE):
    app=Path(source).expanduser()
    need(app.is_dir() and not app.is_symlink(),
         "original complete Companion 1.3.13 app missing")
    info=app/"Contents/Info.plist"
    need(info.is_file() and not info.is_symlink(),
         "original 1.3.13 Info.plist missing")
    meta=plistlib.loads(info.read_bytes())
    need(meta.get("CFBundleName")==parent.DISPLAY and
         meta.get("CFBundleDisplayName")==parent.DISPLAY and
         type(meta.get("CFBundleIdentifier")) is str and
         meta["CFBundleIdentifier"].endswith(parent.SUFFIX),
         "source is NOT the exact complete signed B180 1.3.13 app")
    exe=meta.get("CFBundleExecutable")
    need(type(exe) is str and len(exe)>0 and
         "/" not in exe and "\\" not in exe,
         "invalid original complete native Mac host name")
    host=app/"Contents/MacOS"/exe
    need(host.is_file() and not host.is_symlink(),
         "original signed native executable missing")
    rt=parent.runtime(app)
    root=app/"Contents/Resources"
    need(rt in (root,root/"CompanionRuntime") and
         rt.is_dir() and not rt.is_symlink() and
         (rt/"bboy_companion.py").is_file() and
         not (rt/"bboy_companion.py").is_symlink(),
         "original B166-approved full runtime not found")
    # Do not weaken the physical runtime/firmware checks even on macOS
    # where only bytecode drift might be allowed.
    originals=parent.prior.parent.audit_runtime(rt)
    need(originals["current_physical_identity"]=="FM-1_821" and
         originals["current_drum_fwsc_sha256"]==
         parent.prior.parent.FW_SHA,
         "original FM821 runtime, writer or FWSC failed")
    boot=(rt/parent.BOOT_ENTRY).read_text(encoding="utf-8")
    need(boot.count("_bboy_b180_sys.dont_write_bytecode = True")==1,
         "original early Python bytecode suppression was modified")
    for name,source_text in parent.read_modules().items():
        path=rt/name
        need(path.is_file() and not path.is_symlink() and
             path.read_text(encoding="utf-8")==source_text,
             "original B180 read-only module changed: "+name)
    # On macOS, validate Mach-O before trying even the strict full check.
    if sys.platform=="darwin":
        with host.open("rb") as fd:magic=fd.read(4)
        need(magic in parent.prior.MACHO_MAGICS,
             "original B180 native host is not a known Mach-O")
    else:
        # The signed-parent policy cannot be proven on non-macOS machines.
        # Existing synthetic tests use mock verifier for virtual .apps only.
        return {"schema":SCHEMA,
                "status":"NON_MAC_READONLY_SOURCE_INSPECTION",
                "source_macOS_strict_signature_verified":False,
                "source_macOS_native_signature_verified":False,
                "source_cache_only_drift_verified":False,
                "accepted_for_macOS_clone":False,
                "source_modified":False,"physical_access":False}
    full,reason=resource_audit._codesign(app,False)
    if full:
        return {"schema":SCHEMA,"status":"PASS_B180_1313_FULL_STRICT_SIGNATURE",
                "source_macOS_strict_signature_verified":True,
                "source_macOS_native_signature_verified":True,
                "source_cache_only_drift_verified":False,
                "accepted_for_macOS_clone":True,
                "original_python_modules_AST_checked":
                    originals["full_python_modules_ast_checked"],
                "source_modified":False,"physical_access":False,
                "B177_flash_approved":False}
    native,detail=resource_audit._codesign(app,True)
    need(native,"signed native host/Info.plist failed --ignore-resources: "+detail)
    try:
        sealed=resource_audit.audit_resource_envelope(app)
    except resource_audit.Stop as exc:
        raise Stop("non-cache resource seal failure: "+str(exc)) from exc
    need(sealed["changed_signed_bytecode"] or
         sealed["new_unsigned_bytecode"],
         "full strict code signature failed but discrepancy is NOT "
         "proven cache-only: "+reason)
    return {
        "schema":SCHEMA,
        "status":"PASS_B180_1313_SIGNED_NATIVE_AND_NONCACHE_SEAL__PYC_ONLY_DRIFT",
        "source_macOS_strict_signature_verified":False,
        "source_macOS_native_signature_verified":True,
        "source_cache_only_drift_verified":True,
        "accepted_for_macOS_clone":True,
        "sealed_resources_count":sealed["sealed_resources_count"],
        "signed_resource_sha256_checks":sealed["sha256_resources_checked"],
        "original_python_modules_AST_checked":
            originals["full_python_modules_ast_checked"],
        "changed_signed_bytecode_count":len(sealed["changed_signed_bytecode"]),
        "new_generated_bytecode_count":len(sealed["new_unsigned_bytecode"]),
        "changed_non_cache_resources_count":0,
        "unexpected_unsigned_risky_files_count":0,
        "original_codesign_failure":reason[-600:],
        "source_modified":False,"physical_access":False,
        "B177_flash_approved":False
    }

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path,default=SOURCE)
    args=p.parse_args(argv)
    try:
        print(json.dumps(inspect(args.source),indent=2,sort_keys=True))
        return 0
    except (Stop,resource_audit.Stop,parent.Stop,
            OSError,ValueError,KeyError,TypeError,RuntimeError,
            ImportError,plistlib.InvalidFileException) as exc:
        print("STOP:",exc,file=sys.stderr)
        print("Original 1.3.13 and backups intact / no device / no FWSC",
              file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
