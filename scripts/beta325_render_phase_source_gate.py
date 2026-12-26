#!/usr/bin/env python3
"""B325 SHA-pinned B313 render phase source guard, REVIEW ONLY, no FWSC.

The full independently executed source audit (including B324 source trace and
negative test cases) is bundled in the owner's B325 read-only ZIP.
This condensed repository gate makes the source dependency mechanically
checkable without pulling native toolchains or changing the application.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]
ORIGINAL="B313_NATIVE_TIMER_PROBE_EMULATOR_PREFLIGHT_REVIEW_ONLY.zip"
ZIP_SHA="80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32"
MAIN_SHA="87a9d81c7df1a3d89ae649ae05734170b3250459db2dae573aae40a45c8aad98"

def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def need(ok,why):
    if not ok:raise ValueError("STOP B325: "+why)
def phase(main:bytes,render:bytes,transport:bytes,msfa:bytes)->dict:
    need(sha(main)==MAIN_SHA,"original native main C source SHA")
    m=main.decode();h=render.decode();t=transport.decode();core=msfa.decode()
    need("#define BB_HALF_FRAMES 256u" in m and
         "#define BB_MSFA_N 64u" in core and
         "((BB_HALF_FRAMES * 1000000u) / 44100u)" in m,
         "source frame geometry changed")
    start=m.index("static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)")
    end=m.index('#include "beta203_boot_audio.inc"',start)
    body=m[start:end]
    parts=("bb212_work[0]+=now-stamp;stamp=now;",
           "b250_render(active251,v250,o250)",
           "bb212_work[1]+=now-stamp;stamp=now;",
           "s=bb_sample_mix_one(s);","s=bb_chop_mix_one(s);",
           "bb77_delay_mix((int64_t)s)",
           "bb212_work[2]+=fm1_ticks()-stamp;")
    need(all(part in body for part in parts),
         "CTL/OPS/MIX original CPU0 source stage missing")
    offsets=[body.index(part) for part in parts]
    need(offsets==sorted(offsets) and body.count("s=bb_chop_mix_one(s);")==2,
         "join and A/B/C chop no longer follow original counter order")
    need(all(x in h for x in ("b250_voice(v[0],o[0]);",
                             "result=link->join(link->ctx,&digest);",
                             "for(unsigned i=b312_prejoin;i<7u;i++)")) and
         h.index("b250_voice(v[0],o[0]);")<
         h.index("result=link->join(link->ctx,&digest);")<
         h.index("for(unsigned i=b312_prejoin;i<7u;i++)"),
         "original CPU0 join ordering drift")
    need("v.next_voice_wcet_ticks=0u;" in t and
         "v.join_reserve_ticks=0u;" in t,
         "unknown calibration no longer disables extra FM voice")
    need("b275_worker();" in t and "SYNC();M.ack=seq;SYNC();" in t,
         "CPU1 detached-drum worker and ACK ordering drift")
    need('if(us>BB_AUDIO_HALF_US && bb212_late!=0xffffffffu)bb212_late++;' in m,
         "audio late/deadline check changed")
    return dict(status="PASS B325 B313 SOURCE PHASE GUARD / NO FWSC",
        frames_per_half=256,frames_per_block=64,blocks_per_half=4,
        nominal_half_us_integer=5804,
        ops_includes_CPU1_join_if_active=True,
        mix_includes_post_join_sample_C_and_FX=True,
        new_adaptive_cpu0_voice_enabled=False,
        firmware_generated=False,hardware_timing_calibrated=False,
        flash_approved=False,device_access=False)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--b313-zip",type=Path)
    args=p.parse_args()
    places=[args.b313_zip,ROOT/"hardware/ac791n/build"/ORIGINAL,
            Path.home()/"Downloads"/ORIGINAL]
    path=next((p for p in places if p is not None and p.is_file()
               and sha(p.read_bytes())==ZIP_SHA),None)
    need(path is not None,"exact owner B313 archive missing; no unpinned substitute")
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        need(z.testzip() is None and len(names)==len(set(names)) and
             all(not n.startswith("/") and ".." not in n.split("/") for n in names),
             "ZIP CRC/duplicate/path")
        receipt=json.loads(z.read("receipt.json"))
        need(receipt.get("guards_pass") is True and
             receipt.get("emulator_cases_passed")==9 and
             receipt.get("flash_approved") is False,
             "B313 acceptance changed")
        result=phase(z.read("main_b300.c"),z.read("b250_render.h"),
                     z.read("b251_transport.c"),z.read("bboy_msfa_core.h"))
    print(json.dumps(result,sort_keys=True,indent=2))
    return 0
if __name__=="__main__":raise SystemExit(main())
