#!/usr/bin/env python3
"""B330 exact two-site CPU0 TIMER relocate first voice -> link->join.

SOURCE ONLY / NO FIRMWARE. Original B313 FM/drum/mixer/FX preserved.
No new data, CPU1 fields, USB/MIDI, NOR or hardware timing claim.
"""
from __future__ import annotations
import argparse,difflib,hashlib,json,pathlib,zipfile

ROOT=pathlib.Path(__file__).resolve().parents[1]
B313_NAME="B313_NATIVE_TIMER_PROBE_EMULATOR_PREFLIGHT_REVIEW_ONLY.zip"
B313_SHA="80fc4c09781ddcecd542e3aeaadb45b7210f84951f598c679b49ef4d2fad9a32"
B326_NAME="B326_B323_GAIN_B317_C0HX_COMPACT_NATIVE_EMULATOR_REVIEW_ONLY.zip"
B326_SHA="327183a2917350d20a0232a621727995735cd14fab2dad7dbe5e310c0fa7c2ec"
HEADER_SHA="a7e1e4ebbd254e41b25ca1bdc3ddcd30e34bb539ad83c68b13b82bcf3dd34ba5"
OVERLAY_SHA="f4a59e566d821044779fe7df5710ed18cff718e42ea65a16b7c2769d97bd7fb2"
OUTPUT="B330_CPU0_JOIN_WAIT_TIMER_SOURCE_REVIEW_ONLY.zip"
OLD_VOICE=("    if(sent)b313_voice_begin();\n"
           "    b250_voice(v[0],o[0]);\n"
           "    if(sent)b313_voice_end();")
NEW_VOICE="    b250_voice(v[0],o[0]);"
OLD_JOIN="        result=link->join(link->ctx,&digest);"
NEW_JOIN=("        b313_voice_begin();\n"
          "        result=link->join(link->ctx,&digest);\n"
          "        b313_voice_end();")
OLD_LABEL='current==B265_ON?"C0HX"'
NEW_LABEL='current==B265_ON?"J0HX"'
def sha(x:bytes)->str:return hashlib.sha256(x).hexdigest()
def need(ok,why):
    if not ok:raise ValueError("STOP B330: "+why)
def patch_header(original:bytes)->bytes:
    need(sha(original)==HEADER_SHA,"original B313 native b250 header SHA drift")
    s=original.decode()
    need(s.count(OLD_VOICE)==1 and s.count(OLD_JOIN)==1,
         "original two exact CPU0 timing anchors changed")
    t=s.replace(OLD_VOICE,NEW_VOICE,1).replace(OLD_JOIN,NEW_JOIN,1)
    need(t.replace(NEW_JOIN,OLD_JOIN,1).replace(NEW_VOICE,OLD_VOICE,1)==s and
         t.count("b313_voice_begin();")==1 and t.count("b313_voice_end();")==1 and
         t.count("result=link->join(")==1,
         "not a reversible timing-only instrument change")
    return t.encode()
def patch_overlay(original:bytes)->bytes:
    need(sha(original)==OVERLAY_SHA,"original accepted B326 source SHA drift")
    s=original.decode()
    need(s.count(OLD_LABEL)==1,"CPU1 ON footer name missing")
    t=s.replace(OLD_LABEL,NEW_LABEL,1)
    need(t.replace(NEW_LABEL,OLD_LABEL,1)==s,
         "other launch, flash/audio retirement or FX changed")
    return t.encode()
def locate(name,digest,explicit):
    paths=([explicit] if explicit else [])+[
        ROOT/"hardware/ac791n/build"/name,
        pathlib.Path.home()/"Downloads"/name,
        pathlib.Path("/mnt/data")/name]
    for p in paths:
        if p is not None and p.is_file() and not p.is_symlink() and sha(p.read_bytes())==digest:
            return p
    raise ValueError("STOP B330 missing exact owner accepted ZIP "+name)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--b313-zip",type=pathlib.Path)
    p.add_argument("--b326-zip",type=pathlib.Path)
    p.add_argument("--out",type=pathlib.Path)
    args=p.parse_args()
    a=locate(B313_NAME,B313_SHA,args.b313_zip)
    b=locate(B326_NAME,B326_SHA,args.b326_zip)
    with zipfile.ZipFile(a) as za,zipfile.ZipFile(b) as zb:
        need(za.testzip() is None and zb.testzip() is None,
             "accepted ZIP CRC failed")
        h=za.read("b250_render.h")
        o=zb.read("b265_live.c")
        hh=patch_header(h);oo=patch_overlay(o)
    receipt=dict(
        status="PASS B330 EXACT HEADER/FOOTER SOURCE-ONLY / NO FWSC",
        original_B313_zip_sha256=B313_SHA,original_B326_zip_sha256=B326_SHA,
        new_join_wait_header_sha256=sha(hh),new_J0HX_footer_sha256=sha(oo),
        existing_CPU0_B313_TIMER_BSS_reused=True,
        original_FM_and_CPU1_job_behaviour_unchanged=True,
        original_sounds_project_and_FX_unchanged=True,
        actual_CPU1_job_total_time_proven=False,
        actual_sample_C_postjoin_mix_timed=False,
        native_compiled=False,emulator_cases_run=0,
        firmware_generated=False,flash_approved=False,device_access=False)
    out=args.out or ROOT/"hardware/ac791n/build"/OUTPUT
    out.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("receipt.json",json.dumps(receipt,sort_keys=True,indent=2)+"\n")
        z.writestr("b250_render_B330_JOIN_WAIT_REVIEW_ONLY.h",hh)
        z.writestr("b265_live_B330_J0HX_REVIEW_ONLY.c",oo)
        for name,before,after in [
            ("B330_LINK_RELOCATION_ONLY.patch",h,hh),
            ("B330_FOOTER_RENAME_ONLY.patch",o,oo)]:
            z.writestr(name,"".join(difflib.unified_diff(
                before.decode().splitlines(keepends=True),
                after.decode().splitlines(keepends=True),
                fromfile="ACCEPTED_ORIGINAL",tofile="B330_REVIEW_ONLY")))
        z.writestr("README_NO_FLASH.txt",
            "Source-only optional join-wait TIMER experiment, no FWSC. "
            "Run native JieLi compiler and nine-case emulator as a separate gate. "
            "No M-Flasher or bootloader change; FM857 remains installed.\n")
    with zipfile.ZipFile(out) as z:need(z.testzip() is None,"output CRC failed")
    print(receipt["status"],"UPLOAD:",out)
if __name__=="__main__":main()
