#!/usr/bin/env python3
"""B155 FM819: refine actual FM818 owner-reviewed UX, source/native link only.

Owner reports FM818 boots, full BAR/STEP text is visible and LEDs are stable;
functional dim glow is just too faint, FX is dark on some usable pages,
and Mixer/FX cannot cycle back to DRUM without detouring through HOME.

1. Native Sloop 10kHz Timer5 glow pulse: 4us -> 6us, same one scanner.
2. FX dim landmark: follow actual global FX dispatch on all non-HOME,
   non-SEQ pages, even when instrument LFO/ENV/EDIT overlays are open.
3. Mixer-origin FX quick cycle: DELAY -> CRUSH -> DRUM. Quick FX from
   DRUM/SYNTH/BASS/SAMPLER still returns to its original page.

No firmware updater, no MIDI/USB/NOR, no actual FM819 FWSC assembled.
Runs against exact 907e1a... B152 linked-source fingerprint, not FM793.
Physical stable FM818 and all restored owner sounds remain untouched.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta152_fm818_seq_led_dim_lab as b152
import beta147_fm816_timer5_shared_inline_lab as b147
import beta138_fm816_led_lcd_audit as audit
import beta136_fm816_mpc_review as base

DEST=ROOT/"hardware/ac791n/build/beta155_fm819_fx_return_glow_review"
SOURCE_NAME="B155_FM819_FX_RETURN_GLOW_REVIEW_ONLY_DO_NOT_FLASH.c"
B152_SOURCE_SHA="907e1a2f837506766b9ee709693666407b9f26213a0790aa5ffa9763c9758080"
B152_NATIVE_SHA="d23c8166e0b34b397edb14bbd1b5fcce686bf39d01958325db1f5d5b4e4ce097"
B152_NATIVE_BYTES=345920
B152_FREE_RAM=10896
B152_BANK_GAP=6048
GLOW_NS_PREVIOUS=4000
GLOW_NS_TRIAL=6000
PAGE_RETURN="MIXER Quick FX: DELAY > CRUSH > DRUM"
IDENTITY="FM-1_819"  # only future FWSC; native C retains FM-1_994


def need(condition,message):
    if not condition:
        raise base.Stop("STOP B155 FX/LED review: "+message)


def once(text,old,new,reason):
    need(text.count(old)==1,
         reason+" source anchor missing/duplicated ("+str(text.count(old))+")")
    return text.replace(old,new,1)


def parent_source():
    """Use the actual already physically working FM818 source as parent."""
    previous=b152.candidate_source(b152.parent_source())
    need(base.sha(previous.encode())==B152_SOURCE_SHA,
         "actual successful B152 source differs from verified Mac review")
    return previous


def adjust_glow(source):
    """HAL has #ifndef FM1_GLOW_NS; override only for its one include."""
    need(source.count('#include "fm1_input.h"')==1 and
         source.count('#include "fm1_time.h"')==1,
         "pinned single Sloop timer/input HAL include changed")
    need("FM1_GLOW_NS" not in source,
         "source now defines glow elsewhere; refusing ambiguous override")
    source=once(source,
        "#define fm1_ticks() FM1_T4_CNT\n",
        "#define fm1_ticks() FM1_T4_CNT\n"
        "/* B155: the owner's 4us FM818 dim pulses are too faint. Keep\n"
        " * exact 10kHz Timer5 scan and TIMER4 counter; only 6us glow. */\n"
        "#define FM1_GLOW_NS 6000u\n",
        "native per-frame dim pulse only")
    source=once(source,
        "#undef fm1_ticks\nstatic volatile __typeof__(bb145_irq_in) fm1_in;",
        "#undef fm1_ticks\n#undef FM1_GLOW_NS\n"
        "static volatile __typeof__(bb145_irq_in) fm1_in;",
        "restore scoped HAL macro")
    need(source.count("#define FM1_GLOW_NS 6000u")==1 and
         source.count("#undef FM1_GLOW_NS")==1 and
         source.index('#include "fm1_time.h"')<
         source.index("#define FM1_GLOW_NS 6000u")<
         source.index('#include "fm1_input.h"')<
         source.index("#undef FM1_GLOW_NS") and
         source.count("fm1_input_tick();")==1 and
         source.count("bb145_timer5_begin();")==1,
         "glow macro escaped IRQ HAL scope or Timer5 scanner changed")
    return source


def correct_fx_cycle(source):
    """Mixer is the FX hub; after CRUSH return to DRUM, never HOME.

    Opening FX on any other instrument preserves the original return
    page. Existing DELAY->CRUSH->return progression and overlays remain.
    """
    old=audit.function_source(source,"bb74_fx_press")
    need("bb74_fx_active=1u;bb74_fx_return_page=bb430_page;" in old and
         "else if(bb74_layer==BB74_DELAY)bb74_layer=BB74_CRUSH;" in old and
         "bb430_page=bb74_fx_return_page;bb74_layer=bb74_fx_return_layer;" in old,
         "original FX quick-cycle and its state restore no longer recognised")
    new=once(old,
       "bb74_fx_active=1u;bb74_fx_return_page=bb430_page;",
       "bb74_fx_active=1u;\n"
       "        /* FX quick-cycle reached from the Mixer tile should end\n"
       "         * at playable DRUM, not strand the user on Mixer. All\n"
       "         * instrument-origin FX hops return to their origin. */\n"
       "        bb74_fx_return_page=(uint8_t)(\n"
       "            bb430_page==BB430_PAGE_MIXER ?\n"
       "            BB430_PAGE_DRUM : bb430_page);",
       "restore DRUM after final Mixer FX click")
    need("bb430_page=BB430_PAGE_MIXER;bb74_layer=BB74_DELAY;" in new and
         "else if(bb74_layer==BB74_DELAY)bb74_layer=BB74_CRUSH;" in new and
         "bb430_page=bb74_fx_return_page;bb74_layer=bb74_fx_return_layer;" in new and
         "bb690_open=bb74_return_env;bb686_page=bb74_return_lfo;" in new and
         "bb430_silence_input_edges(notes);bb53_mixer_prev=notes;" in new,
         "FX state machine, overlays or input edge reset unexpectedly changed")
    return source.replace(old,new,1)


def correct_fx_led(source):
    """Keep current active FX full while showing all usable FX entries dim.

    Matches the GLOBAL FX dispatcher exactly: any page except HOME, SEQ,
    BASS_SEQ opens FX first, even over the ENV/LFO/EDIT overlay. Sequencer
    FX instead has its own quantize/dim mask; HOME FX is intentionally off.
    """
    old=audit.function_source(source,"bb430_set_leds")
    needle="""        if(bb430_page==BB430_PAGE_SAMPLER && bb410_active_track<3u)
            fm1_led_key(14u+24u+(uint32_t)bb410_active_track,1u);
    }"""
    add=needle+"""
    /* Mirror the global FX dispatcher, including instrument overlays.
     * The separate FULL LED mask always wins over this dim landmark.
     * No FX glow on HOME; SEQ/BASS_SEQ retain APPLY-Q availability. */
    if(bb430_page!=BB430_PAGE_HOME &&
       bb430_page!=BB430_PAGE_SEQ &&
       bb430_page!=BB65_PAGE_BASS_SEQ)
        bb152_stage_led_dim_key(BB430_BTN_FX,1u);"""
    new=once(old,needle,add,"FX button global glow on operable pages")
    need("fm1_led_key(BB430_BTN_FX,bb430_page==BB430_PAGE_MIXER" in new and
         "for(k=0u;k<14u;k++)if(avail&(1u<<k))bb152_stage_led_dim_key(k,1u);" in new and
         "if(bb430_page!=BB430_PAGE_HOME &&" in new and
         "bb430_page!=BB65_PAGE_BASS_SEQ)" in new and
         "bb152_stage_led_dim_key(BB430_BTN_FX,1u);" in new and
         "bb152_irq_dim[i]=fm1_led_dim[i];" in source,
         "existing full-bright FX, native dim publication or page mask lost")
    return source.replace(old,new,1)


def candidate_source(parent):
    result=adjust_glow(parent)
    result=correct_fx_cycle(result)
    result=correct_fx_led(result)
    changed={"bb430_set_leds"}
    for func in audit.PROTECTED:
        if func in changed:
            continue
        need(audit.function_source(parent,func)==audit.function_source(result,func),
             "unrelated protected audio/USB/LCD/sequencer function edited: "+func)
    for func in ("bb74_fx_press","bb430_set_leds"):
        need(audit.function_source(parent,func)!=audit.function_source(result,func),
             "required FX patch did not affect "+func)
    for marker in ("bb145_timer5_begin();","fm1_input_tick();",
                   "bb145_led_publish();","bb152_irq_dim[i]=fm1_led_dim[i];",
                   "fm1_input_scan(); /* fail-closed boot fallback */",
                   "b126_usb_service()","b124_drum_boot_mount()"):
        need(parent.count(marker)==result.count(marker),
             "verified Timer5, physical transfer or drum-boot invariant changed: "+
             marker)
    need(result.count('#include "fm1_input.h"')==1 and
         result.count("#define FM1_GLOW_NS 6000u")==1 and
         result.count("bb152_stage_led_dim_key(BB430_BTN_FX,1u);")==1 and
         result.count("BB430_PAGE_DRUM : bb430_page);")==1,
         "unexpected duplicate dim/FX destination source transformation")
    return result


def out_dir(source):
    return DEST/("source-"+base.sha(source.encode()))


def build(link=False):
    import beta126_fm816_drum_writer as origin
    import stagebk9_factory_free as linker
    import build_beta01 as compiler
    from beta135_fm816_linked_symbols import parse_sections,parse_symbols

    parent=parent_source()
    source=candidate_source(parent)
    output=out_dir(source)
    need(not any(p.is_symlink() for p in (DEST,output,output.parent)),
         "unsafe output link directory")
    output.mkdir(parents=True,exist_ok=True)
    path=output/SOURCE_NAME
    base.safe_write(path,source.encode())
    report={
        "format":"B155 FM819 FX RETURN + VISIBLE LED DIM REVIEW",
        "status":"SOURCE ONLY; NO FWSC OR FLASH",
        "parent_fm818_source_sha256":B152_SOURCE_SHA,
        "parent_fm818_native_sha256":B152_NATIVE_SHA,
        "source_sha256":base.sha(source.encode()),
        "source_identity":"FM-1_994 (native build; future FWSC FM-1_819)",
        "target_trial_identity":IDENTITY,
        "parent_glow_ns":GLOW_NS_PREVIOUS,
        "trial_glow_ns":GLOW_NS_TRIAL,
        "glow_same_fast_timer5_hz":10000,
        "fx_short_cycle":PAGE_RETURN,
        "global_fx_dim_landmark_on_non_home_non_seq":True,
        "fm818_original_code_and_project_storage_unchanged":True,
        "flash_approved":False,"device_access":False,"physical_writes":False,
    }
    if link:
        parent_baseline,_=b147.verified_parent()[:2]
        vendor=origin.previous.stage_fm812_validator(ROOT,output,source)
        need(vendor==parent_baseline.get("DX7_Bass_validator_sha256"),
             "protected DX7+Bass app validator changed")
        linked={}
        linker.actual_link(ROOT,output,path,linked)
        need(linked.get("result")=="JIELI LINK PASS — REVIEW ONLY — NO FLASH",
             "actual JieLi native app linker did not pass")
        native=(output/origin.LINKED).read_bytes()
        need(base.sha(native)==linked.get("linked_app_sha256") and
             native.count(b"FM-1_994")==2 and
             native.count(origin.MARK)==1 and
             native.count(origin.previous.BRIDGE_MARK)==1,
             "native identity/USB/drum protected symbols no longer linked")
        elf=output/"StageBK9_FM808_REVIEW_ONLY.elf"
        segments=parse_sections(compiler.tc("common/bin/objdump","-h",elf))
        symbols=parse_symbols(compiler.tc("common/bin/objdump","-t",elf))
        for name in ("bb145_timer5_irq","fm1_input_tick"):
            item=[v for v in symbols if v["symbol"]==name]
            need(len(item)==1 and item[0]["section"]==".ram_text",
                 "fast Timer5 ISR/scan relocated away from SRAM: "+name)
        need(len([v for v in symbols if v["symbol"]=="bb152_irq_dim"
                  and v["section"] in (".bss",".data")])==1,
             "native dim/bright IRQ buffer not in SRAM")
        strip=[row for row in symbols if row["symbol"]=="bb903_strip"]
        need(len(strip)==1 and strip[0]["bytes"]==15360,
             "15x16x240 dual LCD strip buffer geometry changed")
        need(segments.get(".ram_text",{}).get("bytes",0)<=24576,
             "Timer5 scanner fast SRAM overflow")
        for name in ("fm1__led_lines","fm1__sr_word","fm1__frame",
                     "fm1__keys","fm1__sr_latch","fm1__rows"):
            need(not [v for v in symbols if v["symbol"]==name],
                 "scanner helper not inlined into fast RAM: "+name)
        free=linked.get("ram_remaining")
        gap=origin.BASE-origin.APP-len(native)
        need(type(free) is int and free>=3072 and gap>=4096,
             "static RAM or application-to-BBD1 drum gap insufficient")
        report.update({
            "status":"JIELI LINK PASS; EXPERIMENTAL REVIEW ONLY; NO FWSC",
            "native_sha256":base.sha(native),
            "native_app_bytes":len(native),
            "free_static_ram":free,
            "gap_to_BBD1":gap,
            "delta_native_bytes_vs_fm818":len(native)-B152_NATIVE_BYTES,
            "delta_free_ram_bytes_vs_fm818":free-B152_FREE_RAM,
            "delta_BBD1_gap_bytes_vs_fm818":gap-B152_BANK_GAP,
            "dim_irq_symbol_section":[v for v in symbols
                  if v["symbol"]=="bb152_irq_dim"][0]["section"],
            "sections":{k:v["bytes"] for k,v in segments.items()},
        })
    fname="Beta155_FX_Glow_"+("Link" if link else "Source")+"_Review.json"
    receipt=output/fname
    base.safe_write(receipt,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
    return report,receipt


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source-only",action="store_true")
    mode.add_argument("--link-review",action="store_true")
    args=parser.parse_args(argv)
    try:
        report,p=build(link=args.link_review)
        print("PASS B155",report["status"])
        print(" Review:",p.relative_to(ROOT))
        if args.link_review:
            print(" Native app:",report["native_app_bytes"],
                  "free RAM:",report["free_static_ram"],
                  "BBD1 gap:",report["gap_to_BBD1"])
        print("NO FWSC / NO USB / NO MIDI / NO NOR / NO FLASH")
        return 0
    except (base.Stop,RuntimeError,OSError,ValueError,
            KeyError,ImportError,TypeError) as e:
        print("STOP:",e,file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
