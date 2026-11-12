#!/usr/bin/env python3
"""READ ONLY: FM814 full Companion transport compatibility before NOR restore.

M-UPGRADE is confirmed to invalidate all four owner sound banks.
FM812's backup contains combined BK11+BBS1 (50 DX7 + 10 Bass).
The historical checked-in bboy_dx7_wire.py rejects the non-FF BBS1
tail; cloning the full app does not prove its *INSTALLED* wire module
was modified to accept BBS1. This gate checks the actual FM814 app
against exact physical pre-flash backup files BEFORE any MIDI write.
No mido import, MIDI port open, BIN write, flash, or GUI is performed.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta124_fm813_recovery_readiness as recovery
import beta124_fm813_prepare_manual_trial as fm813
import beta124_fm814_prepare_manual_trial as fm814
import install_beta124_fm814_companion as installer

APP=installer.DEST
BACKUP= fm814.DEST/fm814.SOUNDS
PINS=fm813.PRE_TRIAL_HASHES

class Stop(RuntimeError):pass
def need(v,message):
    if not v:raise Stop("STOP FM814 read-only restore preflight: "+message)
def sha(blob):return hashlib.sha256(blob).hexdigest()

def audit(backup=BACKUP,app=APP):
    backup=Path(backup).expanduser()
    app=Path(app).expanduser()
    protected=recovery.verify_backup(backup)
    need(all(protected["banks"][key]["sha256"]==hashvalue
             for key,hashvalue in PINS.items()),
         "fresh double-read 7 Nov physical backup no longer matches four approved SHA digests")
    prior,original,metadata,changed=installer.identify(installer.SOURCE,app)
    need(original==app and installer.verify(original,metadata,changed),
         "installed FULL FM814 Companion identity/modules invalid")
    runtime=installer.fm813.runtime(app)
    wire_file=runtime/"bboy_dx7_wire.py"
    need(wire_file.is_file() and not wire_file.is_symlink(),
         "installed FM814 DX7 wire module missing")
    old=(backup/"dx7_bass_bank.bin").read_bytes()
    need(len(old)==8192 and sha(old)==PINS["dx7_bass_bank.bin"],
         "DX7+Bass backup changed")
    # runpy on the isolated installed wire source does NOT invoke any
    # transport: it loads definitions and then calls file/byte validators.
    # Guard against module-level imports of device/USB host libraries.
    source=wire_file.read_text(encoding="utf-8")
    need("mido.open_output" not in source and
         "mido.open_input" not in source and
         "subprocess." not in source,
         "wire module has unexpected import-time/hardware code")
    # The installed FM814 wire may delegate its BK11 codec to
    # bboy_dx7_wire_legacy.py, which belongs to the app's own runtime.
    # runpy does NOT automatically add a script's directory to sys.path.
    # The earlier preflight erroneously produced ModuleNotFoundError here
    # despite the verified full app containing that legacy module.
    legacy=runtime/"bboy_dx7_wire_legacy.py"
    need(legacy.is_file() and not legacy.is_symlink(),
         "FULL FM814 app is missing its own legacy DX7 codec helper")
    existing=sys.modules.get("bboy_dx7_wire_legacy")
    if existing is not None:
        origin=getattr(existing,"__file__",None)
        need(origin is not None and Path(origin).resolve()==legacy.resolve(),
             "foreign legacy DX7 helper already loaded; refusing ambiguous validation")
    before=list(sys.path)
    try:
        # Keep this scope during BOTH import and function calls in case a
        # validator lazily imports the installed legacy helper.
        sys.path.insert(0,str(runtime))
        try:
            symbols=runpy.run_path(str(wire_file))
            inspect=symbols.get("inspect_bank")
            read=symbols.get("read_bank")
            need(callable(inspect) and callable(read),
                 "installed DX7 0x04 file validator/read function absent")
            info=inspect(old)
            loaded=read(backup/"dx7_bass_bank.bin")
        except (ValueError,RuntimeError,KeyError) as exc:
            raise Stop(
                "installed FM814 Companion's DX7 wire module REJECTS the combined "
                "50 DX7 + 10 Bass BK11+BBS1 backup: "+str(exc)+". "
                "DO NOT ATTEMPT DX7/BASS RESTORE YET. "
                "A separate, audited full-app BBS1-compatible client is required."
            ) from exc
    finally:
        sys.path[:]=before
        # The gate is a one-shot inspection, not a running Companion.
        # Avoid leaving an imported app-local codec in this process.
        if existing is None:
            sys.modules.pop("bboy_dx7_wire_legacy",None)
    need(loaded==old,
         "FM814 wire transport reloaded a non-byte-exact DX7+Bass backup")
    need(isinstance(info,dict) and info.get("image_sha256")==sha(old),
         "wire inspector did not return exact SHA of combined DX7+Bass bank")
    need(info.get("voice_slots",info.get("dx7_voices"))==50 and
         info.get("bass_voices",10)==10,
         "installed wire validator reported wrong DX7/Bass count")
    # Run old module's read path in isolation and static-check the installed
    # DX7 client uses it; do not open any MIDI ports in this preflight.
    dx7_file=runtime/"beta110_dx7_swap.py"
    ui_file=runtime/"bboy_beta120_banks.py"
    need(dx7_file.is_file() and not dx7_file.is_symlink() and
         ui_file.is_file() and not ui_file.is_symlink(),
         "installed transfer module or Bank Transfer tab missing")
    dx7_src=dx7_file.read_text(encoding="utf-8")
    ui_src=ui_file.read_text(encoding="utf-8")
    need("import bboy_dx7_wire as wire" in dx7_src and
         "wire.read_bank(" in dx7_src and
         "wire.inspect_bank" in dx7_src and
         "dx7.inspect_file(" in ui_src and "dx7.send(" in ui_src,
         "installed Bank Transfer DX7 client does not route to checked wire validator")
    # Sample client validates exact saved byte files and MUST gate on FM814
    sample=runtime/"beta100_sample_swap.py"
    need(sample.is_file() and not sample.is_symlink() and
         "IDENTITY='FM-1_814'" in sample.read_text(encoding="utf-8"),
         "A/B/C upload client not pinned to actual FM-1_814 identity")
    print("PASS FM814 READ-ONLY FULL FOUR-BANK RESTORE PREFLIGHT")
    for filename,meta in protected["banks"].items():
        print(filename,meta["bytes"],"SHA256",meta["sha256"])
    print("Installed FM814 wire accepts and byte-reloads combined 50 DX7 + 10 Bass bank.")
    print("The original custom BBD1 Kick is in firmware app.bin and is NOT a restore target.")
    print("Ready for individually confirmed A/B/C then DX7+Bass uploads with physical readback.")
    print("NO MIDI, NO FIRMWARE UPDATE, NO NOR WRITES")
    return True

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup-dir",type=Path,default=BACKUP)
    parser.add_argument("--app",type=Path,default=APP)
    args=parser.parse_args(argv)
    try:
        audit(args.backup_dir,args.app)
        return 0
    except (RuntimeError,ValueError,ImportError,KeyError,OSError) as exc:
        print("STOP FM814 restore preflight:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
