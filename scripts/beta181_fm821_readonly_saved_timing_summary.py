#!/usr/bin/env python3
"""B181: verify and print the EXISTING finished backup's timing.

READ-ONLY. Does not call USB/MIDI, run Companion, alter a backup, sign an
app or touch FM821. Useful when installed 1.3.14 GUI's success popup was
lost due to the missing REPORT_FILE attribute. The original seven sound
files AND B180/B181 performance JSON must pass the existing strict
on-disk verifier before reporting 'VERIFIED'. No retransfer necessary.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta181_fm821_abc_readonly as b181
import bboy_beta179_fm821_readonly_backup as b179

class Stop(RuntimeError): pass

def need(condition,message):
    if not condition: raise Stop("STOP B181 offline summary: "+message)

def verify_latest(root,profile):
    root,initialized=b179._folder(root)
    need(initialized,"backup library has no saved profiles")
    need(type(profile) is str and b179.NAME.fullmatch(profile) is not None and
         profile not in (".",".."),"unsafe profile name")
    folder=root/"profiles"/profile/"snapshots"
    need(folder.is_dir() and not folder.is_symlink(),
         "no saved snapshots for this profile")
    snapshots=sorted(folder.iterdir(),key=lambda p:p.name,reverse=True)
    need(bool(snapshots),"no snapshots in selected profile")
    latest=snapshots[0]
    need(latest.is_dir() and not latest.is_symlink() and
         b179.STAMP.fullmatch(latest.name) is not None,
         "latest snapshot folder not recognised")
    # Raises on missing files, checksum drift, wrong identity, invalid
    # editable drum bank, wrong B181 note counters or invalid timing JSON.
    result=b181.verify_snapshot(latest)
    return latest,result

def summary_lines(folder,result):
    perf=result["performance"]
    sections=perf["sections"]
    def sec(name):
        value=sections[name]["elapsed_seconds"]
        return f"{value:.1f}s"
    sample=perf["b181_sample_0x03"]
    return [
        "PASS VERIFIED B181 FM821 existing backup (all 7 sound files + timing)",
        f"Snapshot: {folder}",
        f"Sample A: {sec('sample_A')} | B: {sec('sample_B')} | C: {sec('sample_C')}",
        f"DX7+Bass: {sec('dx7_bass')} | Drum BBD1: {sec('drums_BBD1')}",
        "Capture total: "+sec("capture_total_including_double_reads"),
        "B181 A/B/C mean reply wait: "+
            str(sample["overall"]["mean_read_reply_wait_ms"])+" ms",
        "Sample read replies: "+str(sample["overall"]["read_replies"])+
            " | Empty polls: "+str(sample["overall"]["empty_polls"])+
            " | Retries: "+str(sample["overall"]["retries"]),
        "Drum mean reply wait: "+
            str(perf["drum_0x05_ack_stats"]["mean_reply_wait_ms"])+" ms",
        "Drum empty polls: "+
            str(perf["drum_0x05_ack_stats"]["empty_polls"])+
            " | Retries: "+str(perf["drum_0x05_ack_stats"]["retries"]),
        "Timing file: "+str(folder/b181.REPORT_FILE),
        "Sounds only; projects, boot flash and VM are NOT in this backup.",
        "NO writes / no USB / no firmware / B177 remains DO NOT FLASH",
    ]

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root",type=Path,required=True,
                    help="selected EMPTY FM821 backup library folder")
    ap.add_argument("--profile",default="Main")
    args=ap.parse_args(argv)
    try:
        folder,report=verify_latest(args.root.expanduser(),args.profile)
        print("\n".join(summary_lines(folder,report)))
        return 0
    except (Stop,b179.Stop,OSError,ValueError,KeyError,RuntimeError,
            TypeError,ImportError) as exc:
        print("STOP:",str(exc),file=sys.stderr)
        print("No backup edited. No physical firmware or device accessed.",
              file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
