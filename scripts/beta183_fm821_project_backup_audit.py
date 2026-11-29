#!/usr/bin/env python3
"""Audit existing portable song + sound snapshot; no device or file writes."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_projectfile as projects
import bboy_projectsync as sync
import bboy_fxproject_783 as fx
import bboy_beta179_fm821_readonly_backup as backup

# Independently inspected exact owner B183 generated C (line 6341):
# static const uint8_t bb71_bank[32] = {...}; not a runtime hash of NOR.
B183_SOURCE_SHA="22e444f74148446ef4695d4d4814816979337a0b4d69b69bc66fe12798afbe27"
B183_FIXED_BANK_TAG="d8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4"

def classify_bank_tag(project_tag,abc_hash):
    return {
        "B183_native_fixed_bank_tag":B183_FIXED_BANK_TAG,
        "B183_native_source_sha256":B183_SOURCE_SHA,
        "project_matches_B183_fixed_bank_tag":project_tag==B183_FIXED_BANK_TAG,
        "project_fingerprint_matches_snapshot_ABC_bytes":project_tag==abc_hash,
        "fixed_tag_proves_actual_audio_match":False,
        "original_project_audio_pairing_independently_proven":False,
    }

def inspect(project, snapshot):
    project=Path(project).expanduser()
    snapshot=Path(snapshot).expanduser()
    if not project.is_file() or project.is_symlink() or project.suffix!=".bboyproj" or not 0<project.stat().st_size<=2_000_000:
        raise ValueError("select a saved ordinary .bboyproj file")
    manifest=backup.verify_snapshot(snapshot)
    record,meta=projects.open_file(project)
    parsed=sync.parse_bbp1(record)
    effects=fx.inspect_record(record,parsed["sections"])
    digest=hashlib.sha256()
    for name in ("A.ulaw","B.ulaw","C.ulaw"):
        data=(snapshot/name).read_bytes()
        if hashlib.sha256(data).hexdigest()!=manifest["files"][name]["sha256"]:
            raise ValueError("snapshot changed during audit")
        digest.update(data)
    abc=digest.hexdigest()
    return {"status":"OFFLINE PROJECT ARCHIVE VALIDATED",
        "project_archive_sha256":hashlib.sha256(project.read_bytes()).hexdigest(),
        "project_record_sha256":parsed["sha256"],
        "record_bytes":parsed["length"],"record_generation":parsed["generation"],
        "sections":parsed["sections"],"fx":effects,
        "project_bank_fingerprint":parsed["bank_sha256"],
        "snapshot_ABC_concatenated_sha256":abc,
        **classify_bank_tag(parsed["bank_sha256"],abc),
        "embedded_ABC_bank":bool(meta.get("embedded_bank")),
        "project_current_device_match_proven":False,
        "target_firmware_restore_proven":False,
        "bootloader_recovery_proven":False,
        "flash_approved":False,"device_access":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot",type=Path,required=True)
    p.add_argument("--project",type=Path,required=True)
    a=p.parse_args()
    try:
        print(json.dumps(inspect(a.project,a.snapshot),indent=2,sort_keys=True))
        return 0
    except (ValueError,RuntimeError,OSError,KeyError,TypeError,zipfile.BadZipFile) as e:
        print("STOP B183 project audit:",e,file=sys.stderr)
        return 1
if __name__=="__main__":raise SystemExit(main())
