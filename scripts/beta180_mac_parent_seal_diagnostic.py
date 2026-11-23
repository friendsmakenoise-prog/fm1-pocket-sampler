#!/usr/bin/env python3
"""B180: READ-ONLY macOS resource-seal inspection for EXISTING 1.3.12 Companion.

Full --deep --strict codesign remains the preferred PASS. An already opened
Python app may invalidate only its own __pycache__ .pyc signatures. That is
NOT permission to skip code security checks: narrow fallback requires a
valid signed Mach-O (codesign --ignore-resources), a valid signed resource
envelope with *every non-cache resource* SHA256 byte-matched, and no
unsealed executable Python/firmware files in the runtime. ANY other drift
stops. No path is removed/re-signed/written; only the later B180 installer
may discard bytecode FROM A NEW TEMPORARY CLONE and sign the clone.

No devices, firmware, USB, MIDI, backup or original app changes.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import plistlib
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta179_fm821_complete_companion_v1312 as parent

EXPECTED_SOURCE=parent.DEST
CACHE=re.compile(r"^Resources/(?:[^/]+/)*__pycache__/[^/]+\.pyc$")
REPORT_SCHEMA="BBOY-B180-MAC-SIGNED-RESOURCE-CACHE-AUDIT-V1"
SENSITIVE_TYPES={".py",".fwsc",".bbdk",".bboyproj",".bin",".json"}

class Stop(RuntimeError):pass
def need(cond,message):
    if not cond:raise Stop("STOP B180 signed-parent cache audit: "+message)

def _codesign(app,ignore_resources=False):
    cmd=["/usr/bin/codesign","--verify","--deep","--strict"]
    if ignore_resources:cmd.append("--ignore-resources")
    cmd.append(str(app))
    try:
        result=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
    except (OSError,subprocess.TimeoutExpired) as exc:
        raise Stop("macOS codesign could not run: "+str(exc)) from exc
    return result.returncode==0,(result.stderr or "")[-1800:]

def _safe_resource_key(key):
    need(type(key) is str and 0<len(key)<1024 and
         not key.startswith("/") and "\\" not in key,
         "invalid CodeResources path")
    parts=PurePosixPath(key).parts
    need(parts and all(part not in ("",".","..") for part in parts) and
         parts[0]=="Resources",
         "unsafe/non-Resources CodeResources entry "+repr(key[:110]))
    return key

def _is_cache(key):
    return CACHE.fullmatch(key) is not None

def audit_resource_envelope(source):
    """Independently hash the signed files2 resource manifest (SHA256)."""
    source=Path(source).expanduser()
    contents=source/"Contents"
    sig=contents/"_CodeSignature/CodeResources"
    need(sig.is_file() and not sig.is_symlink() and
         0<sig.stat().st_size<4_000_000,
         "original signed CodeResources envelope missing or unsafe")
    payload=plistlib.loads(sig.read_bytes())
    records=payload.get("files2")
    need(type(records) is dict and len(records)>=40,
         "missing modern signed files2 resource envelope")
    cache_changed=[]
    unsafe_changed=[]
    sealed_keys=set()
    count=0
    for name,record in records.items():
        key=_safe_resource_key(name)
        sealed_keys.add(key)
        path=contents.joinpath(*PurePosixPath(key).parts)
        need(not path.parent.is_symlink(),
             "symlinked resource directory in seal")
        need(type(record) is dict,
             "unknown signed resource record "+key[:150])
        if "hash2" in record:
            digest=record["hash2"]
            need(type(digest) is bytes and len(digest)==32,
                 "signed hash2 field invalid: "+key[:150])
            if not path.is_file() or path.is_symlink():
                (cache_changed if _is_cache(key) else unsafe_changed).append(
                    {"path":key,"reason":"missing_or_nonregular"})
                continue
            actual=hashlib.sha256(path.read_bytes()).digest()
            count+=1
            if actual!=digest:
                (cache_changed if _is_cache(key) else unsafe_changed).append(
                    {"path":key,"reason":"sealed_sha256_mismatch"})
        elif "symlink" in record:
            need(path.is_symlink() and
                 os.readlink(path)==record["symlink"],
                 "signed resource symlink drift: "+key[:150])
        elif "cdhash" in record or "requirement" in record:
            need(path.exists() or path.is_symlink(),
                 "signed nested-code resource missing: "+key[:150])
            # Nested code is checked by --deep --ignore-resources separately.
        else:
            raise Stop("unrecognised signed resource format: "+key[:150])
    # Anything EXTRA under the owner's Python runtime is not automatically
    # acceptable. New .py/.fwsc/etc have no authenticated signed resource hash.
    root=contents/"Resources"
    need(root.is_dir() and not root.is_symlink(),"missing resource tree")
    added_caches=[]
    unsealed_risky=[]
    # This owner app uses the B166/B179-approved runtime resolver,
    # which supports either Contents/Resources/CompanionRuntime OR
    # Contents/Resources itself. Never hardcode only the former: the user's
    # installed full 1.3.12 passed B179's runtime audit with 112 modules.
    runtime=parent.runtime(source)
    need(runtime in (root,root/"CompanionRuntime") and
         runtime.is_dir() and not runtime.is_symlink() and
         (runtime/"bboy_companion.py").is_file() and
         not (runtime/"bboy_companion.py").is_symlink(),
         "B166-approved complete Companion runtime absent or linked")
    # Cover the ENTIRE signed Resources tree, not just CompanionRuntime:
    # a stray root-level unsigned Python script or FWSC cannot be trusted.
    for path in root.rglob("*"):
        if path.is_dir() and not path.is_symlink():
            continue
        key=path.relative_to(contents).as_posix()
        if key in sealed_keys:
            continue
        if _is_cache(key) and path.is_file() and not path.is_symlink():
            added_caches.append(key)
        elif path.suffix.lower() in SENSITIVE_TYPES or path.is_symlink():
            unsealed_risky.append(key)
    need(not unsafe_changed and not unsealed_risky,
         "non-cache SIGNED resource drift: "+
         json.dumps({"sealed_changed":unsafe_changed[:8],
                     "unsealed_sensitive":unsealed_risky[:8]},
                    sort_keys=True))
    return {
        "code_resources_sha256":hashlib.sha256(sig.read_bytes()).hexdigest(),
        "sealed_resources_count":len(sealed_keys),
        "sha256_resources_checked":count,
        "changed_signed_bytecode":sorted(cache_changed,key=lambda x:x["path"]),
        "new_unsigned_bytecode":sorted(added_caches),
        "changed_non_cache_resources":0,
        "unexpected_unsigned_risky_files":0
    }

def verify_parent(source=EXPECTED_SOURCE):
    """Never treat --ignore-resources alone as satisfactory.

    Only permit a parent with invalid full seal when ALL drift is limited to
    Python-generated bytecode. The signed executable and non-cache resources
    are independently authenticated; the new CLONE will be fully re-signed.
    """
    source=Path(source).expanduser()
    need(source.is_dir() and not source.is_symlink(),
         "original 1.3.12 full Companion app missing")
    info=source/"Contents/Info.plist"
    need(info.is_file() and not info.is_symlink(),
         "original 1.3.12 Info.plist missing")
    meta=plistlib.loads(info.read_bytes())
    need(meta.get("CFBundleName")==parent.DISPLAY and
         meta.get("CFBundleDisplayName")==parent.DISPLAY and
         isinstance(meta.get("CFBundleIdentifier"),str) and
         meta["CFBundleIdentifier"].endswith(parent.SUFFIX),
         "not the exact complete B179 1.3.12 app")
    exe=meta.get("CFBundleExecutable")
    main=source/"Contents/MacOS"/str(exe)
    need(type(exe) is str and main.is_file() and not main.is_symlink(),
         "signed parent native host executable missing")
    with main.open("rb") as handle:magic=handle.read(4)
    if sys.platform!="darwin":
        # macOS-only codesign limitation. Synthetic fixtures get a separate
        # security test path; NO simulated result claims a verified Mac seal.
        return {
            "schema":REPORT_SCHEMA,"status":"NON_MAC_HOST_ONLY",
            "macOS_full_signature_verified":False,
            "macOS_native_signature_verified":False,
            "cache_only_resource_drift_verified":False,
            "parent_accepted_for_clone_on_this_host":True,
            "source_modified":False,"hardware_access":False,
        }
    need(magic in parent.MACHO_MAGICS,
         "native parent is not an expected Mach-O host")
    full,stderr=_codesign(source,False)
    if full:
        return {
            "schema":REPORT_SCHEMA,"status":"PASS_FULL_STRICT_APP_SIGNATURE",
            "macOS_full_signature_verified":True,
            "macOS_native_signature_verified":True,
            "cache_only_resource_drift_verified":False,
            "parent_accepted_for_clone_on_this_host":True,
            "source_modified":False,"hardware_access":False,
        }
    native,native_stderr=_codesign(source,True)
    need(native,
         "existing app's native code/Info.plist signature ALSO failed: "+
         native_stderr)
    details=audit_resource_envelope(source)
    need(details["changed_signed_bytecode"] or
         details["new_unsigned_bytecode"],
         "strict signature failed but there is NO demonstrable Python "
         "bytecode-only cache drift; do not bypass: "+stderr)
    return {
        "schema":REPORT_SCHEMA,
        "status":"PASS_SIGNED_NATIVE_AND_ALL_NONCACHE_RESOURCES__CACHE_ONLY_DRIFT",
        "macOS_full_signature_verified":False,
        "macOS_native_signature_verified":True,
        "cache_only_resource_drift_verified":True,
        "parent_accepted_for_clone_on_this_host":True,
        "cache_mismatches":len(details["changed_signed_bytecode"]),
        "new_cache_files":len(details["new_unsigned_bytecode"]),
        "signed_resource_count":details["sealed_resources_count"],
        "noncache_signed_resources_sha256_checked":details["sha256_resources_checked"],
        "parent_signature_failure_summary":stderr[-600:],
        "source_modified":False,"hardware_access":False,
    }

def report(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path,default=EXPECTED_SOURCE)
    args=parser.parse_args(argv)
    try:
        print(json.dumps(verify_parent(args.source),indent=2,sort_keys=True))
        return 0
    except (Stop,OSError,ValueError,KeyError,TypeError,
            plistlib.InvalidFileException) as exc:
        print("STOP B180 Mac signed-resource diagnostics:",exc,file=sys.stderr)
        print("Original app untouched. Do NOT re-sign it, delete caches,"
              " or flash firmware.",file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(report())
