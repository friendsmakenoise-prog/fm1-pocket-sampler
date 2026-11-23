#!/usr/bin/env python3
"""B180: READ-ONLY FM821 backup workload model and offline snapshot verifier.

Does not send MIDI, contact FM821, build FWSC, modify backups or flash firmware.
--model requires no owner files. --verify examines an existing B179 or
B180 physical sound backup FOLDER without changing its contents.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta179_fm821_readonly_backup as base
import bboy_beta180_fm821_speed_profile as timed

def run(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    action=ap.add_mutually_exclusive_group(required=True)
    action.add_argument("--model",action="store_true",
                        help="show source-verified 29,248 read workload, no device")
    action.add_argument("--verify",type=Path,
                        help="offline verify existing B179 or B180 snapshot folder")
    args=ap.parse_args(argv)
    try:
        if args.model:
            result={
                "status":"PASS B180 source-only backup workload",
                "read_only":True,
                "firmware_modified":False,
                "FM821_hardware_speedup_measured":False,
                "workload":timed.expected_work(),
                "decision":"NO FIRMWARE / NO HARDWARE CHANGE"
            }
        else:
            folder=args.verify.expanduser()
            base.need(folder.is_dir() and not folder.is_symlink(),
                      "must be an existing ordinary FM821 backup snapshot")
            additional=folder/timed.REPORT_FILE
            if additional.exists() or additional.is_symlink():
                output=timed.verify_snapshot(folder)
                report=output["bank_manifest"]
                perf=output["performance"]
                result={
                    "status":"PASS B180 verified existing 7-file sound snapshot",
                    "device_identity":report["device_identity"],
                    "read_only":True,
                    "includes_sound_banks_only":True,
                    "timing_report_present":True,
                    "captured_elapsed_seconds":
                        perf.get("total_elapsed_seconds"),
                    "performance_sections":perf.get("sections"),
                    "hardware_speedup_vs_B179_proven":False,
                    "bootloader_flash_recovery_proven":False,
                }
            else:
                report=base.verify_snapshot(folder)
                result={
                    "status":"PASS B179 verified existing 7-file sound snapshot",
                    "device_identity":report["device_identity"],
                    "read_only":True,
                    "includes_sound_banks_only":True,
                    "timing_report_present":False,
                    "historical_elapsed_time_recoverable":False,
                    "bootloader_flash_recovery_proven":False,
                }
        print(json.dumps(result,indent=2,sort_keys=True))
        return 0
    except (base.Stop,ValueError,OSError,RuntimeError,ImportError,
            KeyError,TypeError) as exc:
        print("STOP B180 read-only model/backup verification:",exc,file=sys.stderr)
        print("NO USB / NO FWSC / NO FLASH / NO DATA MODIFIED",file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(run())
