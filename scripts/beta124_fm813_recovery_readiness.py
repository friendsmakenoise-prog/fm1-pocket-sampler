#!/usr/bin/env python3
"""Beta124/FM813 final OFF-DEVICE recovery-readiness gate (NEVER FLASH).

Combines the already passed independent FM813 firmware package review
with an exact one-custom-Kick kit proof, a FOUR-bank double-read FM812
restore archive and an installed, complete FM813 recovery Companion.

This never opens a MIDI port, accesses physical NOR, invokes M-UPGRADE,
approves a flash or mutates an existing archive/firmware/application.
A PASS says recoverability is prepared OFF-DEVICE, not that any actual
FM813 boot or full NOR restore has been tested on hardware.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import bboy_beta124_drum_bank as drums
import bboy_beta123_bass_bank as bass
import beta124_fm813_independent_preflight as fwcheck
import install_beta124_fm813_companion as companion

EXPECTED_FILES={"A.ulaw":76800,"B.ulaw":76800,
                "C.ulaw":76800,"dx7_bass_bank.bin":8192}
SCHEMA="BBOY-FM812-POSTRESTORE-NOR-BACKUP-V1"

class Stop(RuntimeError):pass
def need(ok,reason):
    if not ok:raise Stop("STOP FM813 recovery readiness: "+reason)
def sha(raw):return hashlib.sha256(raw).hexdigest()

def verify_backup(directory):
    """Validate four real MAC backup files & their original double-read report."""
    folder=Path(directory).expanduser()
    need(folder.is_dir() and not folder.is_symlink(),
         "four-bank NOR backup folder missing or symlinked")
    m=folder/"manifest.json"
    need(m.is_file() and not m.is_symlink() and m.stat().st_size<=20000,
         "bounded four-bank physical backup manifest missing")
    manifest=json.loads(m.read_text(encoding="utf-8"))
    need(manifest.get("schema")==SCHEMA and
         manifest.get("firmware")=="FM-1_812" and
         manifest.get("physical_double_read_verified") is True and
         manifest.get("device_modified") is False and
         manifest.get("read_only") is True,
         "backup not authenticated as physical double-read FM812 snapshot")
    checks=manifest.get("content")
    need(isinstance(checks,dict) and set(checks)==set(EXPECTED_FILES),
         "exact 4-bank manifest required")
    results={}
    for filename,size in EXPECTED_FILES.items():
        p=folder/filename
        need(p.is_file() and not p.is_symlink() and p.stat().st_size==size,
             "missing/symlinked/wrong-size restore asset: "+filename)
        data=p.read_bytes()
        meta=checks[filename]
        digest=sha(data)
        need(isinstance(meta,dict) and meta.get("bytes")==size and
             meta.get("sha256")==digest,
             "recorded double-read hash mismatch: "+filename)
        results[filename]={"bytes":size,"sha256":digest}
    bank=(folder/"dx7_bass_bank.bin").read_bytes()
    layout=bass.inspect_bank(bank,require_bass=True)
    need(layout.get("dx7_voices")==50 and layout.get("bass_voices")==10 and
         layout.get("format")=="BK11+BBS1" and
         manifest.get("dx7_voices")==50 and manifest.get("bass_voices")==10 and
         manifest.get("dx7_format")=="BK11+BBS1",
         "backup must contain all 50 DX7 + original 10 Bass voices")
    return {"backup_folder":str(folder),"original_physical_double_read":True,
            "banks":results,"dx7_voices":50,"bass_voices":10}

def verify_one_kick_kit(path,reference):
    """Require 15 untouched original ROM voices and only key 01 Kick changed."""
    kit=drums.Kit.load(Path(path).expanduser())
    rom=drums.canonical_samples(Path(reference).expanduser())
    need(drums.KEY_TO_VOICE[0]==7 and
         len(kit.samples)==len(rom.samples)==16,
         "original physical pad routing/voice count changed")
    changed=[i for i in range(16) if kit.samples[i]!=rom.samples[i]]
    need(changed==[7],
         "review-only trial must contain ONLY edited physical pad 01 KICK; changed "+repr(changed))
    need(0<len(kit.samples[7])<=drums.CAPACITY[7],
         "custom Kick exceeds fixed 16 kHz voice capacity")
    data=drums.image_from_kit(kit)
    need(len(data)==229376 and len(drums.inspect_image(data)["pads"])==16,
         "edited BBD1 drum image failed full integrity check")
    return {"edited_physical_key":1,"internal_voice":7,
            "other_15_sounds_original_byte_exact":True,
            "custom_kick_bytes":len(kit.samples[7]),
            "custom_kick_sha256":sha(kit.samples[7]),
            "image_sha256":sha(data)}

def verify_full_recovery_companion():
    # This invokes only the clone installer's READ-ONLY app filesystem
    # validator; it NEVER calls .install, .open or any USB action.
    source,target,metadata,changed=companion.inspect(
        companion.SOURCE,companion.DEST)
    need(target.is_dir() and not target.is_symlink(),
         "FULL FM813 recovery Companion not yet installed; "
         "run scripts/install_beta124_fm813_companion.py --install")
    need(companion.verify_existing(target,metadata,changed),
         "FULL FM813 recovery Companion clone verification failed")
    need(len(changed)==4,
         "four complete Companion FM813 identity updates required")
    return str(target)

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup-dir",type=Path,required=True,
                        help="previous FM812 physical double-read 4-bank snapshot directory")
    parser.add_argument("--kit",type=Path,required=True,
                        help="original Companion one-kick edited .bbdk archive")
    args=parser.parse_args(argv)
    try:
        backup=verify_backup(args.backup_dir)
        kick=verify_one_kick_kit(args.kit,
            ROOT/"hardware/ac791n/reference/FM793_verified_source.c")
        installed=verify_full_recovery_companion()
        # Always independently re-open + decrypt final FM813 FWSC
        # and original FM812 parent and prove all 16 original ROMs.
        firmware=fwcheck.check(ROOT)
        need(firmware.get("drum_bank_sha256")==kick["image_sha256"],
             "verified FM813 FWSC contains a DIFFERENT drum kit")
        need(firmware.get("flash_approved") is False and
             firmware.get("runtime_drum_write_enabled") is False and
             firmware.get("fallback_rom_drums_retained") is True,
             "candidate lost review-only no-write guard")
        print("PASS OFF-DEVICE FM813 RECOVERY READINESS")
        print("Four double-read backed-up physical FM812 banks verified:",backup["backup_folder"])
        for name,meta in backup["banks"].items():
            print(name,meta["bytes"],"SHA256",meta["sha256"])
        print("FM813 full recovery Companion verified:",installed)
        print("Physical pad 01 custom Kick SHA256:",kick["custom_kick_sha256"])
        print("Embedded BBD1 image SHA256:",kick["image_sha256"])
        print("FM812 parent and FM813 candidate review integrity: PASS")
        print("WARNING: this snapshot may not reflect any newer changes on physical FM812.")
        print("WARNING: historical M-UPGRADE required restoration of all four user sound banks.")
        print("NOT FLASH APPROVED / NO USB / NO NOR WRITE / NO M-UPGRADE")
        return 0
    except (Stop,OSError,ValueError,RuntimeError,ImportError,KeyError) as exc:
        print("STOP FM813 OFF-DEVICE RECOVERY:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
