#!/usr/bin/env python3
"""B181: OFFLINE, READ-ONLY analyse existing B180/B181 timing JSON.

No USB, MIDI, hardware or backup file modification. Never claim a fixed
2ms->1ms drum speedup: poll count/scheduling could change on actual Mac.
The input file contains only aggregate counts/timing, not sample bytes.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

EXPECTED_REPLIES=56*128*2
EXPECTED_READ_BYTES=EXPECTED_REPLIES*32
DRUM_POLL_S=.002

class Stop(RuntimeError):pass
def need(cond,why):
    if not cond:raise Stop("STOP B181 offline drum timing diagnostic: "+why)

def inspect(report):
    need(type(report) is dict and
         report.get("schema")=="BBOY-FM821-B180-READONLY-PERFORMANCE-V1" and
         report.get("firmware_identity")=="FM-1_821" and
         report.get("read_only") is True and
         report.get("device_modified") is False and
         report.get("physical_double_read_required") is True and
         report.get("ROM_light_B177_approved") is False,
         "not a verified-format read-only FM821 B180 timing record")
    s=report.get("drum_0x05_ack_stats")
    need(type(s) is dict and
         type(s.get("replies")) is int and
         s["replies"]==EXPECTED_REPLIES and
         type(s.get("requested_bytes")) is int and
         s["requested_bytes"]==EXPECTED_READ_BYTES and
         type(s.get("empty_polls")) is int and
         s["empty_polls"]>=0 and
         type(s.get("retries")) is int and
         0<=s["retries"]<=EXPECTED_REPLIES and
         type(s.get("observed_reply_wait_seconds")) in (int,float) and
         0<=s["observed_reply_wait_seconds"]<=36000,
         "bad B180 complete double-read / ACK poll counters")
    sections=report.get("sections")
    need(type(sections) is dict and
         type(sections.get("drums_BBD1")) is dict and
         type(sections["drums_BBD1"].get("elapsed_seconds")) in (int,float) and
         sections["drums_BBD1"]["elapsed_seconds"]>0 and
         type(report.get("poll_interval_seconds")) in (int,float) and
         report["poll_interval_seconds"]==DRUM_POLL_S,
         "invalid original B180 read-only drum poll interval/timing")
    elapsed=sections["drums_BBD1"]["elapsed_seconds"]
    waits=s["empty_polls"]
    slept=waits*DRUM_POLL_S
    # Do not assert OS's real sleep equals requested duration. In reality
    # scheduling jitter may extend wall-clock sleep beyond 2ms each time.
    return {
        "status":"PASS B181 offline original B180 drum reply timing",
        "firmware_identity":"FM-1_821",
        "original_B180_drum_phase_seconds":round(elapsed,4),
        "accepted_32byte_read_replies":EXPECTED_REPLIES,
        "total_double_read_drum_bytes":EXPECTED_READ_BYTES,
        "observed_ack_reply_wait_seconds":
            round(s["observed_reply_wait_seconds"],4),
        "observed_average_reply_wait_ms":
            round(1000*s["observed_reply_wait_seconds"]/EXPECTED_REPLIES,3),
        "observed_empty_polls":waits,
        "observed_retries":s["retries"],
        "requested_2ms_idle_sleep_seconds":round(slept,4),
        "hypothetical_1ms_poll_reduction_if_poll_count_unchanged_seconds":
            round(.001*waits,4),
        "is_speedup_guarantee":False,
        "is_new_firmware_protocol":False,
        "all_B179_B180_archives_unmodified":True,
        "device_access":False,
        "B177_flash_approved":False,
        "interpretation":"2ms->1ms is host-poll-only modelling; shorter polls may "
           "change poll count, USB/MIDI scheduling, CPU and effective delay. "
           "32-byte drum READ requires 14336 physical replies; a major "
           "reduction needs a separately recovery-gated firmware protocol."
    }

def run(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--timing-json",required=True,type=Path)
    args=p.parse_args(argv)
    path=args.timing_json.expanduser()
    try:
        need(path.is_file() and not path.is_symlink() and
             0<path.stat().st_size<12000,
             "select an existing ordinary B180 read performance JSON")
        data=json.loads(path.read_text(encoding="utf-8"))
        print(json.dumps(inspect(data),indent=2,sort_keys=True))
        return 0
    except (Stop,OSError,ValueError,KeyError,TypeError) as exc:
        print("STOP:",exc,file=sys.stderr)
        print("Timing file unchanged / no device / no firmware",
              file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(run())
