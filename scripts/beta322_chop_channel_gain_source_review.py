#!/usr/bin/env python3
"""B322 exact original source chop-channel gain optimization. REVIEW ONLY.

B321 native result proved that rewriting native pair-wise signed 64-bit
multiplications as generic uint32/abs branches can INCREASE target code
(+14 bytes/+8 instructions). Do not promote B321 to firmware.

Here only bb53_gain_i32(input,channel) is changed. It is called solely
from the A/B/C chop mixer for current and fading tail voices (max 6
calls/frame). Current C code uses SIGNED int64 multiply and divide by 100
for every non-muted track voice. Its input is bounded to ±8388352 by
the chop renderer, and the user's level is uint8 (<=255). Thus
8388352*255=2139029760 <= INT32_MAX. Signed 32-bit product/division
is EXACT and uses native PI32's 32-bit arithmetic. Signed /100 truncates
towards zero exactly as original. Two alternative shortcuts exploit
100% volume and preserve other levels and the existing mute semantics.

No FIR/resonant filter, DX7, Sample A/B/C decoder, drum, transport,
voice/phase state, NOR/project bank or firmware identity change.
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
OUTPUT="B322_SAMPLE_C_CHOP_CHANNEL_GAIN_REVIEW_ONLY.zip"
MAX_RENDER_ABS=(32768*131068+511)//512
MAX_PRODUCT=MAX_RENDER_ABS*255
assert MAX_RENDER_ABS==8388352 and MAX_PRODUCT==2139029760 and MAX_PRODUCT<2**31
ORIGINAL="""static inline int32_t bb53_gain_i32(int32_t input,uint32_t channel)
{
    return bb53_mute[channel]?0:(int32_t)(((int64_t)input*(int64_t)bb53_level[channel])/100);
}"""
VARIANTS={
  "signed32":"""static inline int32_t bb53_gain_i32(int32_t input,uint32_t channel)
{
    if(bb53_mute[channel])return 0;
    int32_t level=(int32_t)bb53_level[channel];
    return (input*level)/100;
}""",
  "signed32_fast100":"""static inline int32_t bb53_gain_i32(int32_t input,uint32_t channel)
{
    if(bb53_mute[channel])return 0;
    int32_t level=(int32_t)bb53_level[channel];
    if(level==100)return input;
    return (input*level)/100;
}""",
  "signed32_fast100_zero":"""static inline int32_t bb53_gain_i32(int32_t input,uint32_t channel)
{
    if(bb53_mute[channel])return 0;
    int32_t level=(int32_t)bb53_level[channel];
    if(level==100)return input;
    if(level==0)return 0;
    return (input*level)/100;
}""",
  "signed64_fast100":"""static inline int32_t bb53_gain_i32(int32_t input,uint32_t channel)
{
    if(bb53_mute[channel])return 0;
    int32_t level=(int32_t)bb53_level[channel];
    if(level==100)return input;
    return (int32_t)(((int64_t)input*(int64_t)level)/100);
}""",
}
def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def need(ok:bool,msg:str):
    if not ok:raise ValueError("STOP B322: "+msg)
def patch(raw:bytes,variant:str)->bytes:
    need(sha(raw)==MAIN_SHA,"exact accepted native B313 main source SHA drift")
    need(variant in VARIANTS,"unapproved chop gain variant")
    s=raw.decode()
    need(s.count(ORIGINAL)==1 and s.count("bb53_gain_i32(")==3,
         "original sample gain function and two chop callers changed")
    need(s.count("static volatile uint8_t bb53_level[5]")==1 and
         s.count("static uint8_t bb53_mute[5]")==1,
         "original uint8 level and mute bounds changed")
    need(s.count("if (v > 131068u) v = 131068u;")==1 and
         s.count("static int32_t bb_chop_render_voice(")==1 and
         s.count("static const int16_t BB420_ULAW_DECODE[256] = {")==1,
         "chop gain/sample maximum bound cannot be proven")
    head=s.index("static int32_t bb_chop_mix_one(")
    tail=s.index("static void bb_irq_quiet(",head)
    mix=s[head:tail]
    need(mix.count("bb53_gain_i32(")==2 and
         mix.count("bb_chop_render_voice(")==2 and
         mix.count("bb76_insert_bus(t,bus)")==1,
         "sample C mixer current/tail/filter flow changed")
    edit=s.replace(ORIGINAL,VARIANTS[variant],1)
    need(edit.replace(VARIANTS[variant],ORIGINAL,1)==s,
         "source inverse changed unrelated CPU0/CPU1/FX code")
    return edit.encode()
def main()->int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--b313-zip",type=pathlib.Path,default=None)
    ap.add_argument("--out",type=pathlib.Path,default=None)
    args=ap.parse_args()
    root=ROOT/"hardware/ac791n/build"
    paths=(([args.b313_zip] if args.b313_zip is not None else [])+
           [root/INPUT,pathlib.Path.home()/"Downloads"/INPUT,
            pathlib.Path("/mnt/data")/INPUT])
    src=next((p for p in paths if p is not None and p.is_file() and
               sha(p.read_bytes())==ZIP_SHA),None)
    need(src is not None,"original owner B313 SHA-pinned ZIP missing")
    with zipfile.ZipFile(src) as z:
        need(z.testzip() is None,"original B313 ZIP corrupt")
        original=z.read("main_b300.c")
    edits={name:patch(original,name) for name in VARIANTS}
    receipt=dict(status="PASS B322 FOUR EXACT CHOP GAIN SOURCE VARIANTS / NO FWSC",
       guard_source_sha256=MAIN_SHA,reference_zip_sha256=ZIP_SHA,
       compiled_native=False,native_savings_proven=False,
       sample_C_active_emulator_passed=False,hardware_deadlines_measured=False,
       firmware_generated=False,flash_approved=False,device_access=False,
       original_volume_function_exactly_reversible=True,
       maximum_input_absolute=MAX_RENDER_ABS,
       maximum_abs_signed32_product=MAX_PRODUCT,
       variants={k:sha(v) for k,v in edits.items()})
    output=args.out or root/OUTPUT
    output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("receipt.json",json.dumps(receipt,sort_keys=True,indent=2)+"\n")
        z.writestr("README_REVIEW_ONLY.txt",
            "Four reversible A/B/C chop-channel gain C source variants. "
            "All original musical DSP, sample playback state, CPU1 worker, "
            "filters and firmware banks remain unchanged. No PI32v2 native "
            "build, emulator, firmware or flash authorization. The original "
            "64-bit multiply/divide by 100 is compared against bounded "
            "32-bit and exact 100%-volume fast paths. No user audio in ZIP.\n")
        for name,data in edits.items():
            z.writestr(f"B322_{name}_MAIN_REVIEW_ONLY.c",data)
            z.writestr(f"B322_{name}_INVERSE_SOURCE.patch",
                "".join(difflib.unified_diff(
                   original.decode().splitlines(keepends=True),
                   data.decode().splitlines(keepends=True),
                   fromfile="B313/main_b300.c",
                   tofile=f"B322/{name}/main_b300.c")))
    print(receipt["status"])
    print("UPLOAD:",output)
    return 0
if __name__=="__main__":raise SystemExit(main())
