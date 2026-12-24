#!/usr/bin/env python3
"""B317 experimental raw-Hex CPU0 TIMER compact AUTO overlay — DO NOT FLASH.

Reuse B316's authenticated eight-file source/ABI/9-hook/emulator/FWSC safety
pipeline, but switch ONLY the display footer and small C inlining choices.
The new C0HX footer is BASE-16 raw TIMER ticks 00000..FFFFF (0..1048575),
NOT decimal; OVER! means larger; ----- means no recorded first FM voice.
The WORK reason is also shown in five hex digits (same raw reason code).
No DSP, sound, filter math, mailbox layout, storage or transport edits.

No candidate may overwrite a single non-FF byte of original FM857's suffix;
only a <=185180B PI32v2 native program AND 9/9 emulator parity may proceed to
offline FM858 FWSC packaging. Every output is review-only.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta314_owner_visible_timer_pretrial_review as b314
import beta316_compact_fm858_pretrial_review as b316

OUTPUT="B317_HEX_TIMER_COMPACT_FM858_FWSC_REVIEW_ONLY.zip"
FWSC="FM858_B317_HEX_TIMER_REVIEW_ONLY_DO_NOT_FLASH.fwsc"
B314_HEADER_SHA="5c252056698a51de2bb40c38edc55777a44d53b9b5d02230869a21ddbbd4d755"
B317_HEX_FOOTER=r'''/* B317: BASE-16 CPU0 TIMER ticks, exact 20-bit value, not microseconds.
 * Existing status labels remain; the WORK reason is also shown as hex.
 * No calls/data in audio or IRQ. Redraw cadence remains B314 unchanged. */
void __attribute__((noinline,used)) b265_footer(uint16_t *px,uint32_t sy,int32_t x,int32_t y,const char *s,uint16_t color,uint32_t scale){
    if(x==144||x==185){bb903_text(px,sy,x,y,s,color,scale);return;}
    if(x!=75&&x!=114)return;
    unsigned current=state();
    if(x==75){
        const char *label=current==B265_ON?"C0HX":
            current==B265_FLASH?"FLASH":
            current==B265_WORK?"WORK":
            current==B265_AUDIO?"AUDIO":
            current==B265_POWER?"POWER":"SING";
        bb903_text(px,sy,75,220,label,current==B265_ON?0x07e0u:0xffe0u,1);
    }else{
        char digits[6];
        const char *value=b317_footer_hex5(digits,
            current==B265_ON?b313_peak_voice_ticks:gate()[6],
            (current==B265_ON&&b313_voice_count!=0u)||current==B265_WORK);
        bb903_text(px,sy,114,220,value,0xffffu,1);
    }
}
'''
# Order by most conservative C semantic changes, then targeted noinline
# directives on pure control-flow helpers (all safety conditions remain).
# Original 185180-byte FM857 program limit is never relaxed.
VARIANTS=(
  ("oz_hex","-Oz",False,False,True),
  ("oz_hex_launch","-Oz",True,False,True),
  ("oz_hex_quiet","-Oz",False,True,True),
  ("oz_hex_launch_quiet","-Oz",True,True,True),
  ("oz_hex_writer","-Oz",False,False,True),
  ("oz_hex_perf","-Oz",False,False,True),
  ("oz_hex_launch_writer","-Oz",True,False,True),
  ("oz_hex_launch_perf","-Oz",True,False,True),
  ("os_hex","-Os",False,False,True),
  ("os_hex_launch","-Os",True,False,True),
  ("os_hex_quiet","-Os",False,True,True),
  ("os_hex_launch_quiet","-Os",True,True,True),
)
QUALIFIERS={
  "launch":"static void launch(void){",
  "quiet":"static int quiet_music(void){",
  "writer":"static int writer_active(void){",
  "perf":"static int perf_page(void){",
}
def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()
def need(ok:bool,msg:str):
    if not ok:raise ValueError("STOP B317: "+msg)
def display_transform(original:bytes,launch:bool,quiet:bool,label:str="")->bytes:
    need(sha(original)==b316.B314_B265_SHA,
         "exact B314 accepted source SHA drift")
    source=original.decode("utf-8")
    need(source.count(b314.NEW_FOOTER)==1 and
         source.count("void __attribute__((noinline,used)) b265_poll(")==1,
         "B314 native display source anchor changed")
    amended=source.replace(b314.NEW_FOOTER,B317_HEX_FOOTER,1)
    selected={
        "launch":launch,
        "quiet":quiet,
        "writer":"writer" in label,
        "perf":"perf" in label,
    }
    for key,do in selected.items():
        if not do:continue
        anchor=QUALIFIERS[key]
        need(amended.count(anchor)==1,
             "missing exact B313/B314 control-flow helper "+key)
        amended=amended.replace(anchor,
             anchor.replace("static ","static __attribute__((noinline)) ",1),1)
    inverse=amended
    for key,do in selected.items():
        if not do:continue
        anchor=QUALIFIERS[key]
        inverse=inverse.replace(
             anchor.replace("static ","static __attribute__((noinline)) ",1),
             anchor,1)
    inverse=inverse.replace(B317_HEX_FOOTER,b314.NEW_FOOTER,1)
    need(inverse==source,
         "C0HX formatter changed unrelated music/control/safety program bytes")
    for marker in (
        "bb_audio_service();",
        "b314_footer_due(",
        "bb903_dirty_mask|=0x6000u;",
        "b259_power(",
        "b251_quiet();",
        "bb_audio_stop();",
        "b251_start_review()",
        "bb_audio_init();",
        "retired_clean()",
        "void __attribute__((noinline,used)) b265_footer(",
        "void __attribute__((noinline,used)) b265_poll("):
        need(amended.count(marker)==source.count(marker),
             "source semantic marker drift "+marker)
    need(amended.count("b317_footer_hex5(")==1 and
         amended.count('"C0HX"')==1 and
         "bb903_text(px,sy,x,y,s,color,scale);" in amended,
         "hex value or original FMUS pass-through missing")
    return amended.encode("utf-8")
def telemetry_header(_hex_flag:bool)->bytes:
    need(_hex_flag is True,"B317 must not silently revert to decimal")
    prior=ROOT/"hardware/ac791n/review/b314/b314_telemetry.h"
    original=prior.read_bytes()
    need(sha(original)==B314_HEADER_SHA,"original B314 timer policy header changed")
    new=(ROOT/"hardware/ac791n/review/b317/b317_hex_telemetry.h").read_bytes()
    boundary=b"static inline void b314_footer_decimal5"
    need(original.count(boundary)==1 and
         new.startswith(original[:original.index(boundary)]) and
         new.count(b"b317_footer_hex5")==1 and
         b"if(peak>0xfffffu)return \"OVER!\";" in new and
         b"if(!valid)return \"-----\";" in new and
         b"#define B314_REFRESH_PHASES 24u" in new,
         "B317 header not exact original refresh policy + hex-only codec")
    return new
def main()->int:
    need(all(row[1] in ("-Oz","-Os") and row[4] is True for row in VARIANTS),
         "native compiler and hexadecimal flags not pinned")
    b316.VARIANTS=VARIANTS
    b316.OUTPUT=OUTPUT
    b316.REVIEW_FWSC=FWSC
    b316.display_transform=display_transform
    b316.telemetry_header=telemetry_header
    return b316.main()
if __name__=="__main__":raise SystemExit(main())
