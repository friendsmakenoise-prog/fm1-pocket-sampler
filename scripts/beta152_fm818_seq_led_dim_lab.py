#!/usr/bin/env python3
"""Beta152 FM818 sequencer glyph + native 910Hz glow LED source/link review.

Uses exact owner-proven B147 combined native C as the source parent.
*Corrects Drum SEQ BAR/STEP text clipped by 16-row LCD strip mapping.*
Enables the pinned Sloop Timer5 HAL's built-in 4us-per-frame DIM pulse:
available page buttons glow, selected/current action buttons remain full.
Never drives a second LED scanner or modifies hardware in this script.

SOURCE-ONLY / JIELI LINK REVIEW ONLY. NO FWSC, USB, MIDI, NOR or FLASH.
Owner's working FM817 and Companion/restore assets are unchanged.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta147_fm816_timer5_shared_inline_lab as b147
import beta136_fm816_mpc_review as parent
import beta138_fm816_led_lcd_audit as audit

DEST=ROOT/"hardware/ac791n/build/beta152_fm818_seq_led_dim_review"
SOURCE_NAME="B152_FM818_Seq_LED_DIM_REVIEW_ONLY_DO_NOT_FLASH.c"
EXPECTED_B147_SOURCE="a03ca801dd61dc2cd4690f53ba93aa15fdff07b7372b05e8fe15535df39184bd"
EXPECTED_B147_NATIVE="fdfe12a7946fc50a6973408b009f26c4a9badf86cbf3d34bb02993071e6b628c"
BASE_NATIVE_BYTES=345864
BASE_RAM_FREE=10928
BASE_GAP=6104


def need(ok,msg):
    if not ok:
        raise parent.Stop("STOP B152 SEQ/LED review: "+msg)


def once(src,old,new,label):
    need(src.count(old)==1,label+" unexpectedly absent or duplicated")
    return src.replace(old,new,1)


def parent_source():
    _,_,base=b147.verified_parent()
    b147._pin_hal()
    previous=b147.variants(base,"combined")
    need(parent.sha(previous.encode())==EXPECTED_B147_SOURCE,
         "owner-proven B147 combined source changed")
    # The native artifact is owner-verified evidence only, no build
    # dependency on the older transient content-addressed output.
    return previous


def patch_sequencer(src):
    """Fix only the Drum SEQ y29 navigation row with 16px-high strips."""
    fn=audit.function_source(src,"bb52_render")
    need("#define BB903_STRIP_H 16u" in src and
         "bb903_text(px,sy,8,29,\"BAR\",BB_DIM,1);" in fn and
         "bb903_text(px,sy,88,29,\"STEP\",BB_DIM,1);" in fn,
         "expected drum 16px-strip navigation anchors missing")
    old="if(sy<168u && sy+BB903_STRIP_H>44u){"
    new="if(sy<168u && sy+BB903_STRIP_H>29u){"
    need(fn.count(old)==1,"drum navigation remains incorrectly gated at grid y44")
    # The NAV line begins at y29, occupies rows 29-35 and spans the
    # 16..31 and 32..47 physical strips. The old y44 test skips strip 16,
    # leaving the top 3 glyph rows missing. Keep grid y44 unchanged.
    result=src.replace(fn,fn.replace(old,new,1),1)
    for other in ("bb430_render_seq","bb65_render_seq"):
        need(audit.function_source(src,other)==audit.function_source(result,other),
             "other sequencer lane layout unexpectedly modified: "+other)
    return result


def patch_led_driver(src):
    """Stage both full+dim masks; copy them to IRQ-owned SRAM atomically."""
    src=once(src,
        "#define fm1_led bb145_irq_led\n",
        "#define fm1_led bb145_irq_led\n"
        "#define fm1_led_dim bb152_irq_dim\n",
        "Sloop dim layer aliases IRQ SRAM")
    # The pinned fm1_time.h defines fm1_ticks() as a merely
    # 'static inline' TIMER4 register accessor. The new glow branch of
    # fm1_input_tick() causes JieLi -Os to emit an OUT-OF-LINE flash call.
    # A RAM tick cannot use that 23-bit long jump across XIP/RAM space.
    # For the HAL include ONLY, read the exact same volatile TIMER4 CNT
    # register directly; no function call, no changed clock/timer state.
    # fm1_time.h is already included earlier in the verified C source.
    need(src.count('#include "fm1_time.h"')==1,
         "pinned TIMER4 register definition/header not present")
    src=once(src,
        "#define fm1_led_dim bb152_irq_dim\n",
        "#define fm1_led_dim bb152_irq_dim\n"
        "/* Only while importing the Sloop input HAL. Keep TIMER4 reads\n"
        " * directly in the RAM timer ISR; do not out-line fm1_ticks(). */\n"
        "#define fm1_ticks() FM1_T4_CNT\n",
        "inline TIMER4 counter access in ISR; no XIP helper call")
    src=once(src,
        "#undef fm1_led\nstatic volatile __typeof__(bb145_irq_in) fm1_in;",
        "#undef fm1_led\n#undef fm1_led_dim\n#undef fm1_ticks\n"
        "static volatile __typeof__(bb145_irq_in) fm1_in;",
        "restore foreground aliases after Sloop header")
    need(src.count("#define fm1_ticks() FM1_T4_CNT")==1
         and src.count("#undef fm1_ticks")==1
         and src.index('#include "fm1_time.h"')<
             src.index("#define fm1_ticks() FM1_T4_CNT")<
             src.index('#include "fm1_input.h"')<
             src.index("#undef fm1_ticks"),
         "TIMER4 accessor alias escaped its HAL-only boundary")
    src=once(src,
        "static uint8_t fm1_led[FM1_NCOL];               /* foreground LED staging */",
        "static uint8_t fm1_led[FM1_NCOL];               /* foreground LED staging */\n"
        "static uint8_t fm1_led_dim[FM1_NCOL];           /* foreground glow masks */",
        "double staging preserves stable scan frames")
    need("static void bb145_stage_led_key(uint32_t id,int on)" in src,
         "full brightness key map changed")
    helper="""/* Sloop Timer5 HAL native 4us glow pulses are per-key, not slow blinking.
 * This helper edits only the FOREGROUND staging mask; the IRQ reads its
 * own published array bb152_irq_dim. Full lit mask wins in fm1_input_tick. */
static void bb152_stage_led_dim_key(uint32_t id,int on)
{
    uint32_t p,r;
    if(id>=FM1_NKEY)return;
    for(p=0u;p<FM1_NCOL;p++)for(r=1u;r<5u;r++)
        if(FM1_KEYMAP[r][p]==(int8_t)id){
            if(on)fm1_led_dim[p]|=(uint8_t)(1u<<r);
            else fm1_led_dim[p]&=(uint8_t)~(1u<<r);
        }
}
"""
    src=once(src,
        "#define fm1_led_key bb145_stage_led_key\n#include \"fm1_timer.h\"",
        helper+"#define fm1_led_key bb145_stage_led_key\n#include \"fm1_timer.h\"",
        "add foreground-only dim key helper")
    src=once(src,
        "for(i=0u;i<FM1_NCOL;i++)bb145_irq_led[i]=fm1_led[i];",
        "for(i=0u;i<FM1_NCOL;i++){\n"
        "        bb145_irq_led[i]=fm1_led[i];\n"
        "        bb152_irq_dim[i]=fm1_led_dim[i];\n"
        "    }",
        "atomic two-layer LED publication")
    return src


def patch_page_leds(src):
    """Reclassify every AVAILABLE control as dim; active controls stay full."""
    original=audit.function_source(src,"bb430_set_leds")
    latest=original
    latest=once(latest,
        "for(p=0u;p<FM1_NCOL;p++)fm1_led[p]=0u;",
        "for(p=0u;p<FM1_NCOL;p++){\n"
        "        fm1_led[p]=0u;\n"
        "        fm1_led_dim[p]=0u;\n"
        "    }",
        "clear both staging layers once per logical page update")
    latest=once(latest,
        """        if(bb430_page==BB430_PAGE_DRUM ||
           (bb430_page==BB430_PAGE_SEQ && bb430_seq_track==BB430_TRACK_DR)){
            fm1_led_key(14u+k, (p==bb52_selected_pad) && !bb52_mute[p]);""",
        """        if(bb430_page==BB430_PAGE_DRUM ||
           (bb430_page==BB430_PAGE_SEQ && bb430_seq_track==BB430_TRACK_DR)){
            bb152_stage_led_dim_key(14u+k,1u);
            fm1_led_key(14u+k, (p==bb52_selected_pad) && !bb52_mute[p]);""",
        "drum pads dim available, selected full")
    latest=once(latest,
        """            case BB65_PAGE_BASS_SEQ:
                avail|=(1u<<BB430_BTN_SEQ)|(1u<<BB430_BTN_REC); break;""",
        """            case BB65_PAGE_BASS_SEQ:
                /* Bass SEQ has the same usable GLO/ARP/FX/OCT/SEL actions
                 * as the primary sequencer; formerly only SEQ+REC lit. */
                avail|=(1u<<BB430_BTN_SEQ)|(1u<<BB430_BTN_REC)|
                       (1u<<BB430_BTN_SEL)|(1u<<BB430_BTN_FX)|
                       (1u<<BB440_BTN_ARP)|(1u<<BB440_BTN_GLO)|
                       (1u<<BB40_BTN_OCT_DOWN)|(1u<<FM1_BTN_OCT_UP);
                break;""",
        "Bass sequencer physical action availability")
    latest=once(latest,
        "for(k=0u;k<14u;k++)if(avail&(1u<<k))fm1_led_key(k,1u);",
        "for(k=0u;k<14u;k++)if(avail&(1u<<k))bb152_stage_led_dim_key(k,1u);",
        "available control glow not always-on full brightness")
    latest=once(latest,
        """    if(bb430_page==BB430_PAGE_SAMPLER || (bb430_page==BB430_PAGE_SEQ && bb430_seq_track<3u))
        for(k=24u;k<27u;k++)fm1_led_key(14u+k,1u);""",
        """    if(bb430_page==BB430_PAGE_SAMPLER || (bb430_page==BB430_PAGE_SEQ && bb430_seq_track<3u)){
        for(k=24u;k<27u;k++)bb152_stage_led_dim_key(14u+k,1u);
        if(bb430_page==BB430_PAGE_SAMPLER && bb410_active_track<3u)
            fm1_led_key(14u+24u+(uint32_t)bb410_active_track,1u);
    }""",
        "track A/B/C unselected dim, focused track full")
    need("fm1_led_key(BB430_BTN_SEQ,bb430_page==BB430_PAGE_SEQ" in latest
         and "fm1_led_key(BB430_BTN_PLAY,bb430_seq_running" in latest
         and "fm1_led_key(BB430_BTN_REC," in latest
         and "fm1_led_key(BB430_BTN_HOME,bb430_page==BB430_PAGE_HOME)" in latest,
         "active/focused hardware controls must retain full brightness")
    return src.replace(original,latest,1)


def candidate_source(previous):
    result=patch_sequencer(previous)
    result=patch_led_driver(result)
    result=patch_page_leds(result)
    modified=("bb52_render","bb430_set_leds")
    for fn in audit.PROTECTED:
        if fn in modified or fn in ("bb64_input_scan","normal_loop",
                                   "bb430_render_seq","bb65_render_seq"):
            continue
        need(audit.function_source(previous,fn)==audit.function_source(result,fn),
             "unrelated audio/project/LED/LCD function modified: "+fn)
    for marker in ("b126_usb_service()","b124_drum_boot_mount()"):
        need(previous.count(marker)==result.count(marker),
             "sound/boot function callsite drift: "+marker)
    need(result.count("fm1_input_tick();")==1
         and result.count("bb145_timer5_begin();")==1
         and result.count("bb145_led_publish();")==1
         and result.count("bb152_irq_dim[i]=fm1_led_dim[i];")==1
         and result.count("fm1_input_scan(); /* fail-closed boot fallback */")==1,
         "Timer5 scanner or foreground/IRQ ownership altered")
    return result


def output_folder(source):
    return DEST/("source-"+parent.sha(source.encode()))


def build(link=False):
    import beta126_fm816_drum_writer as original
    import stagebk9_factory_free as linker
    import build_beta01 as tool
    from beta135_fm816_linked_symbols import parse_sections,parse_symbols

    previous=parent_source()
    source=candidate_source(previous)
    out=output_folder(source)
    need(not any(x.is_symlink() for x in (DEST,out,out.parent)),
         "unsafe link review output")
    out.mkdir(parents=True,exist_ok=True)
    source_path=out/SOURCE_NAME
    parent.safe_write(source_path,source.encode())
    review={
      "format":"B152 FM818 SEQUENCER GLYPH + DIM LED NATIVE REVIEW",
      "parent_b147_source_sha256":EXPECTED_B147_SOURCE,
      "parent_b147_native_sha256":EXPECTED_B147_NATIVE,
      "source_sha256":parent.sha(source.encode()),
      "identity_in_linked_C":"FM-1_994 (pre-FWSC retag)",
      "target_trial_identity":"FM-1_818",
      "lcd_strip_rows":16,
      "drum_navigation_y":29,
      "drum_grid_y":44,
      "timer5_stable_single_scanner":True,
      "hal_native_glow_ns":4000,
      "active_controls_full_others_dim":True,
      "sample_waveform_audio_project_usb_unchanged":True,
      "flash_approved":False,"device_access":False,"physical_writes":False,
      "status":"SOURCE ONLY; OFFLINE; NOT FLASH APPROVED",
    }
    if link:
        baseline,_=b147.verified_parent()[:2]
        digest=original.previous.stage_fm812_validator(ROOT,out,source)
        need(digest==baseline.get("DX7_Bass_validator_sha256"),
             "DX7+Bass bank validation source changed")
        link_info={}
        linker.actual_link(ROOT,out,source_path,link_info)
        need(link_info.get("result")=="JIELI LINK PASS — REVIEW ONLY — NO FLASH",
             "native JieLi linked app did not pass")
        binary=(out/original.LINKED).read_bytes()
        need(parent.sha(binary)==link_info.get("linked_app_sha256")
             and binary.count(b"FM-1_994")==2
             and binary.count(original.MARK)==1
             and binary.count(original.previous.BRIDGE_MARK)==1,
             "linked app lost identity or protected sound transfer markers")
        elf=out/"StageBK9_FM808_REVIEW_ONLY.elf"
        sections=parse_sections(tool.tc("common/bin/objdump","-h",elf))
        syms=parse_symbols(tool.tc("common/bin/objdump","-t",elf))
        strip=[row for row in syms if row["symbol"]=="bb903_strip"]
        need(len(strip)==1 and strip[0]["bytes"]==15360,
             "LCD buffer no longer 15x16x240 RGB565 double buffer")
        for name in ("bb145_timer5_irq","fm1_input_tick"):
            hits=[v for v in syms if v["symbol"]==name]
            need(len(hits)==1 and hits[0]["section"]==".ram_text",
                 "TIMER5 ISR/scan is no longer in fast SRAM: "+name)
        for name in ("fm1__led_lines","fm1__sr_word","fm1__frame",
                     "fm1__keys","fm1__sr_latch","fm1__rows"):
            need(not [v for v in syms if v["symbol"]==name],
                 "input helper escaped inlining: "+name)
        dim=[v for v in syms if v["symbol"]=="bb152_irq_dim"]
        need(len(dim)==1 and dim[0]["section"] in (".bss",".data"),
             "ISR dim staging buffer not in SRAM")
        need(sections.get(".ram_text",{}).get("bytes",0)<=24576,
             "timer scanner SRAM overflow")
        free=link_info.get("ram_remaining")
        gap=original.BASE-original.APP-len(binary)
        need(type(free) is int and free>=3072 and gap>=4096,
             "native RAM or app-to-drum bank gap inadequate")
        review.update({
          "status":"JIELI LINK PASS; EXPERIMENTAL HW TRIAL NOT AUTOMATICALLY APPROVED",
          "native_app_bytes":len(binary),
          "delta_native_vs_verified_B147":len(binary)-BASE_NATIVE_BYTES,
          "free_static_ram":free,
          "delta_ram_vs_verified_B147":free-BASE_RAM_FREE,
          "gap_to_BBD1":gap,
          "delta_gap_vs_verified_B147":gap-BASE_GAP,
          "native_sha256":parent.sha(binary),
          "sections":{k:v["bytes"] for k,v in sections.items()},
          "dim_irq_symbol_section":dim[0]["section"],
        })
    name="Beta152_Seq_LED_DIM_"+("Link" if link else "Source")+"_Review.json"
    target=out/name
    parent.safe_write(target,(json.dumps(review,indent=2,sort_keys=True)+"\n").encode())
    return review,target


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    group=ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--source-only",action="store_true")
    group.add_argument("--link-review",action="store_true")
    args=ap.parse_args(argv)
    try:
        report,where=build(link=args.link_review)
        print("PASS B152",report["status"])
        print("  Review:",where.relative_to(ROOT))
        if args.link_review:
            print("  Native bytes:",report["native_app_bytes"],
                  "free RAM:",report["free_static_ram"],
                  "bank gap:",report["gap_to_BBD1"])
        print("NO FWSC / NO USB / NO MIDI / NO NOR / NO FLASH")
        return 0
    except (parent.Stop,RuntimeError,ValueError,OSError,
            KeyError,ImportError) as e:
        print("STOP:",e,file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
