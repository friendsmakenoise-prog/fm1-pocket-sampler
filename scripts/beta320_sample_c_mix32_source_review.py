#!/usr/bin/env python3
"""B320 exact-source chop arithmetic experiment. REVIEW ONLY, NO FWSC.

Replaces only *four* 64-bit per-sample multiplications in the B313
three-track A/B/C chop voice. Unchanged: CPU1 mailbox/worker, FM synthesizer,
filter algorithm, phase/reverse/loop/edge fades, sample decoding, all audio
mix gains, NOR/journal and mixer user controls.

This is an exact-C-source and portable-host candidate, NOT native PI32v2
timing/size/ELF/emulator acceptance. Don't flash or assume speed improvement.
"""
from __future__ import annotations
import argparse
import difflib
import hashlib
import json
import pathlib
import zipfile

ROOT=pathlib.Path(__file__).resolve().parents[1]
INPUT="B313_NATIVE_TIMER_PROBE_EMULATOR_PREFLIGHT_REVIEW_ONLY.zip"
ZIP_SHA="80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32"
MAIN_SHA="87a9d81c7df1a3d89ae649ae05734170b3250459db2dae573aae40a45c8aad98"
OUT="B320_SAMPLE_C_MIX32_SOURCE_AND_HOST_REVIEW_ONLY.zip"
START="static int32_t bb_chop_render_voice("
END="\nstatic __attribute__((noinline,used)) uint32_t bb410_chop_active_count("
REPLACEMENTS=(
 ("    x = s0 + (int32_t)(((int64_t)(s1 - s0) * (int64_t)frac) >> 16);",
  "    x = b320_interp32(s0,s1,frac);"),
 ("""    gain_q15 = (int32_t)(((int64_t)gain_q15 * extra_gain_q15) >> 15);
    gain_q15 = (int32_t)(((int64_t)gain_q15 * (int64_t)v->gain_q15) >> 15);""",
  """    /* Signed 64-bit multiplies replaced with bound-verified unsigned 32-bit. */
    gain_q15 = (int32_t)(((uint32_t)gain_q15 * (uint32_t)extra_gain_q15) >> 15);
    gain_q15 = (int32_t)(((uint32_t)gain_q15 * (uint32_t)v->gain_q15) >> 15);"""),
 ("    return (int32_t)(((int64_t)x * gain_q15) >> BB_CHOP_MIX_SHIFT);",
  "    return b320_output32(x,(uint32_t)gain_q15);"),
)
HEADER='#include "b320_chop32.h"\n'
def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def need(b,msg):
    if not b:raise ValueError("STOP B320: "+msg)
def patch(original:bytes)->bytes:
    need(sha(original)==MAIN_SHA,"original B313 main source SHA changed")
    s=original.decode("utf-8")
    need(s.count(START)==1 and s.count(END)==1,"original function bounds changed")
    need(s.count("#define BB40_GAIN_MAX 65534u")==1 and
         s.count("if (v > 131068u) v = 131068u;")==1 and
         s.count("BB_CHOP_MIX_SHIFT 9")==1 and
         s.count("static const int16_t BB420_ULAW_DECODE[256] = {")==1,
         "native sample range/gain bounds changed")
    mixer=s[s.index("static int32_t bb_chop_mix_one("):
            s.index("static void bb_irq_quiet(",s.index("static int32_t bb_chop_mix_one("))]
    need(s.count("bb_chop_render_voice(")==3 and
         s.count("bb_chop_render_voice(t, &bb_chop_current[t], 32767)")==1 and
         s.count("bb_chop_render_voice(t, &bb_chop_tail[t], g)")==1 and
         mixer.count("g = (int32_t)(r << 9);")==1 and
         mixer.count("if (r > BB_CHOP_CROSSFADE) r = BB_CHOP_CROSSFADE;")==1,
         "unknown extra-gain call or crossfade bound changed")
    i=s.index(START);j=s.index(END,i)
    f=s[i:j]
    updated=f
    for old,new in REPLACEMENTS:
        need(updated.count(old)==1,"original instruction missing "+old[:65])
        updated=updated.replace(old,new,1)
    need(f!=updated and updated.count("(int64_t)")==0,
         "64-bit per-frame operations not fully replaced")
    changed=s[:i]+HEADER+updated+s[j:]
    inverse=changed.replace(HEADER,"",1)
    for old,new in reversed(REPLACEMENTS):
        need(inverse.count(new)==1,"nonunique inverse operation")
        inverse=inverse.replace(new,old,1)
    need(inverse==s,"unrelated CPU0/CPU1/audio source changed")
    return changed.encode()
def main()->int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--b313-zip",type=pathlib.Path,default=None)
    ap.add_argument("--out",type=pathlib.Path,default=None)
    args=ap.parse_args()
    roots=[ROOT/"hardware/ac791n/build"/INPUT,
           pathlib.Path.home()/"Downloads"/INPUT,
           pathlib.Path("/mnt/data")/INPUT]
    if args.b313_zip is not None:roots.insert(0,args.b313_zip)
    matches=[p for p in roots if p.is_file() and sha(p.read_bytes())==ZIP_SHA]
    need(bool(matches),"B313 owner archive with exact SHA is missing; use --b313-zip")
    path=matches[0]
    with zipfile.ZipFile(path) as z:
        need(z.testzip() is None,"B313 source ZIP CRC damaged")
        original=z.read("main_b300.c")
    edited=patch(original)
    header=(ROOT/"hardware/ac791n/review/b320/b320_chop32.h").read_bytes()
    need(b"b320_interp32" in header and b"b320_output32" in header,
         "bounded arithmetic header missing")
    text=original.decode().splitlines(keepends=True)
    diff="".join(difflib.unified_diff(text,edited.decode().splitlines(keepends=True),
        fromfile="B313/main_b300.c",tofile="B320_REVIEW_ONLY/main_b300.c"))
    need(diff.count("b320_interp32")==1 and diff.count("b320_output32")==1,
         "unexpected source diff")
    receipt=dict(status="PASS B320 EXACT-SOURCE INVERSE / REVIEW ONLY",
                 source_zip_sha256=ZIP_SHA,source_main_sha256=MAIN_SHA,
                 candidate_main_sha256=sha(edited),
                 full_firmware_generated=False,native_compiled=False,
                 emulator_cases_run=0,hardware_timing_measured=False,
                 physical_sample_C_glitch_fixed=False,flash_approved=False,
                 device_access=False,firmware_generated=False,
                 cpu1_worker_changed=False,filter_algorithm_changed=False,
                 sound_bank_changed=False)
    target=args.out or ROOT/"hardware/ac791n/build"/OUT
    target.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("receipt.json",json.dumps(receipt,indent=2,sort_keys=True)+"\n")
        z.writestr("B320_NATIVE_MAIN_REVIEW_ONLY_DO_NOT_FLASH.c",edited)
        z.writestr("b320_chop32.h",header)
        z.writestr("B320_EXACT_SOURCE_DELTA.patch",diff)
        z.writestr("README_REVIEW_ONLY.txt",
             "Pure CPU0 A/B/C slice inner-loop arithmetic experiment.\n"
             "No native PI32v2 ELF, no parallel emulator acceptance, NO FWSC.\n"
             "Never flash. Verify physical timing and 9-case audio parity before\n"
             "considering a future approved firmware candidate.\n")
    print(receipt["status"],"UPLOAD:",target)
    return 0
if __name__=="__main__":
    raise SystemExit(main())
