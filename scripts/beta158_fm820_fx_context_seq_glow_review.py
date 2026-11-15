#!/usr/bin/env python3
"""B158 FM820: correct Mixer/Drum FX return; show FX=quantize availability.

Based strictly on owner-flashed FM819 B155 source. Two targeted edits:
- preserve the exact page that opened Quick FX, including Mixer itself
- SEQ/BASS_SEQ FX dim means Apply Quantize; hide it if Tools intercepts FX
Existing 6us glow, full-bright active FX, 10kHz Timer5, audio, BBD1,
save/load, MIDI/USB, project, and native display are unchanged.

This script ONLY creates source/native JieLi review artifacts.
NO FWSC, USB/MIDI/NOR, updater, or hardware operation.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta155_fm819_fx_return_glow_review as b155
import beta152_fm818_seq_led_dim_lab as b152
import beta147_fm816_timer5_shared_inline_lab as b147
import beta138_fm816_led_lcd_audit as audit
import beta136_fm816_mpc_review as base

DEST=ROOT/"hardware/ac791n/build/beta158_fm820_fx_context_seq_glow_review"
SOURCE_NAME="B158_FM820_FX_CONTEXT_SEQ_GLOW_REVIEW_ONLY_DO_NOT_FLASH.c"
PARENT_SHA="657f56b55b6446bfd67130068a695f7945cd103ebc93c8eaa9bb62714f066ad8"
PARENT_NATIVE_SHA="5c6815c8efbb40065f630cf0566c48ea4701f1347b113023473e981938d9e9c7"
PARENT_NATIVE_BYTES=346000
PARENT_FREE_RAM=10896
PARENT_BBD1_GAP=5968
TARGET_IDENTITY="FM-1_820"


def need(cond,message):
    if not cond:
        raise base.Stop("STOP B158 FM820 FX context review: "+message)


def once(raw,old,new,why):
    need(raw.count(old)==1,why+" anchor missing/duplicated, count="+str(raw.count(old)))
    return raw.replace(old,new,1)


def parent_source():
    # Do not regenerate from the unrelated FM793 source fixture. The
    # physical owner-linked FM819 source is independently pinned.
    old=b155.candidate_source(b155.parent_source())
    need(base.sha(old.encode())==PARENT_SHA,
         "owner-flashed B155 source SHA changed; refuse unreviewed native baseline")
    return old


def fix_quick_fx_return(src):
    """Original page owns return (Mixer→Mixer, Drum→Drum, others→origin)."""
    fx=audit.function_source(src,"bb74_fx_press")
    old="""        /* FX quick-cycle reached from the Mixer tile should end
         * at playable DRUM, not strand the user on Mixer. All
         * instrument-origin FX hops return to their origin. */
        bb74_fx_return_page=(uint8_t)(
            bb430_page==BB430_PAGE_MIXER ?
            BB430_PAGE_DRUM : bb430_page);"""
    new="""        /* Return to the page that launched Quick FX. Mixer remains
         * Mixer; Drum remains Drum; other instruments remain theirs. */
        bb74_fx_return_page=bb430_page;"""
    repaired=once(fx,old,new,"FM819 Mixer-only forced DRUM return")
    need("bb74_fx_active=1u;" in repaired and
         "bb74_fx_return_page=bb430_page;" in repaired and
         "bb74_fx_return_layer=bb74_layer;" in repaired and
         "bb430_page=BB430_PAGE_MIXER;bb74_layer=BB74_DELAY;" in repaired and
         "else if(bb74_layer==BB74_DELAY)bb74_layer=BB74_CRUSH;" in repaired and
         "bb430_page=bb74_fx_return_page;bb74_layer=bb74_fx_return_layer;" in repaired and
         "bb690_open=bb74_return_env;bb686_page=bb74_return_lfo;" in repaired and
         "bb691_open=bb74_return_edit;" in repaired and
         "bb430_silence_input_edges(notes);bb53_mixer_prev=notes;" in repaired,
         "three-stage FX, original layering or overlay return changed")
    need("BB430_PAGE_DRUM : bb430_page" not in repaired and
         "bb74_fx_return_page=BB430_PAGE_DRUM" not in repaired,
         "forced Drum destination survived")
    return src.replace(fx,repaired,1)


def sync_sequencer_fx_glow(src):
    """Dim FX=QUANTIZE only when its real sequencer handler is reachable."""
    leds=audit.function_source(src,"bb430_set_leds")
    old="""        for(k=0u;k<14u;k++)if(avail&(1u<<k))bb152_stage_led_dim_key(k,1u);"""
    new="""        /* FX=APPLY QUANTIZE on SEQ, not an Effects shortcut.
         * Quantize is unavailable during Tools, recording or count-in:
         * mirror both lane handlers' early-return conditions exactly. */
        if((bb430_page==BB430_PAGE_SEQ &&
            (bb440_tools_open || bb440_recording_active || bb440_countin_active)) ||
           (bb430_page==BB65_PAGE_BASS_SEQ &&
            (bb66_tools_open || bb66_recording || bb440_countin_active)))
            avail&=~(1u<<BB430_BTN_FX);
        for(k=0u;k<14u;k++)if(avail&(1u<<k))bb152_stage_led_dim_key(k,1u);"""
    repaired=once(leds,old,new,"page availability mask publication")
    need("case BB430_PAGE_SEQ:" in repaired and
         "case BB65_PAGE_BASS_SEQ:" in repaired and
         "(1u<<BB430_BTN_FX)" in repaired and
         "fm1_led_key(BB430_BTN_FX,bb430_page==BB430_PAGE_MIXER" in repaired and
         "bb152_stage_led_dim_key(BB430_BTN_FX,1u);" in repaired and
         "bb152_irq_dim[i]=fm1_led_dim[i];" in src,
         "FX quantise, bright FX, non-seq glow or Timer5 dim-buffer publisher missing")
    # Assert we didn't accidentally modify the real handlers, which
    # quantise on press in both flavours of sequencer.
    need('if (p&(1u<<BB430_BTN_FX)) { bb440_quantize_current(); return; }' in src and
         'if(p&(1u<<BB430_BTN_FX)){bb66_quantise();return;}' in src and
         "if (bb440_tools_open) return;" in src and
         "if(bb66_tools_open)return;" in src and
         "if (t>=BB430_SEQ_TRACKS || bb440_recording_active || bb440_countin_active) return;" in src and
         "if(bb66_recording || bb440_countin_active || !per)return;" in src,
         "quantize behaviour or Tools-shortcut guards unexpectedly modified")
    return src.replace(leds,repaired,1)


def candidate_source(parent):
    new=fix_quick_fx_return(parent)
    new=sync_sequencer_fx_glow(new)
    need(new.count("#define FM1_GLOW_NS 6000u")==1 and
         new.count("#undef FM1_GLOW_NS")==1 and
         new.count("#define fm1_ticks() FM1_T4_CNT")==1 and
         new.count("bb145_timer5_begin();")==1 and
         new.count("fm1_input_tick();")==1,
         "native 6us single-Timer5 scanner changed")
    for name in audit.PROTECTED:
        if name=="bb430_set_leds":
            continue
        need(audit.function_source(new,name)==audit.function_source(parent,name),
             "unrelated protected sequencer/audio/NOR/USB/display function changed: "+name)
    for n in ("bb52_render","bb430_render_seq","bb65_render_seq","bb53_mixer_keys"):
        need(audit.function_source(new,n)==audit.function_source(parent,n),
             "drum/seq/mixer rendering or input lane unexpectedly changed: "+n)
    for name in ("b126_usb_service()","b124_drum_boot_mount()",
                 "fm1_input_scan(); /* fail-closed boot fallback */",
                 "bb145_led_publish();","bb152_irq_dim[i]=fm1_led_dim[i];"):
        need(new.count(name)==parent.count(name),
             "physical writer, drum boot or Timer5 publication drift: "+name)
    need(new.count("bb74_fx_return_page=bb430_page;")==1 and
         new.count("avail&=~(1u<<BB430_BTN_FX);")==1 and
         new.count("bb152_stage_led_dim_key(BB430_BTN_FX,1u);")==1,
         "ambiguous physical FX state, sequencer dim or nonseq mask")
    return new


def output_folder(source):
    return DEST/("source-"+base.sha(source.encode()))


def build(link=False):
    import beta126_fm816_drum_writer as origin
    import stagebk9_factory_free as linker
    import build_beta01 as compiler
    from beta135_fm816_linked_symbols import parse_sections,parse_symbols

    previous=parent_source()
    source=candidate_source(previous)
    out=output_folder(source)
    need(not any(p.is_symlink() for p in (DEST,out,out.parent)),
         "unsafe content-addressed link folder")
    out.mkdir(parents=True,exist_ok=True)
    path=out/SOURCE_NAME
    base.safe_write(path,source.encode())
    report={
        "format":"B158 FM820 FX CONTEXT RETURN + SEQUENCER QUANTIZE GLOW REVIEW",
        "status":"SOURCE ONLY; NO FWSC OR FLASH",
        "parent_fm819_source_sha256":PARENT_SHA,
        "parent_fm819_native_sha256":PARENT_NATIVE_SHA,
        "source_sha256":base.sha(source.encode()),
        "source_identity":"FM-1_994 native placeholders",
        "future_trial_identity":TARGET_IDENTITY,
        "mixer_fx_cycle":"MIXER > DELAY > CRUSH > MIXER",
        "drum_fx_cycle":"DRUM > DELAY > CRUSH > DRUM",
        "other_fx_cycle":"INSTRUMENT > DELAY > CRUSH > SAME INSTRUMENT",
        "sequencer_fx_button":"APPLY QUANTIZE (not effects shortcut)",
        "bass_sequencer_fx_button":"APPLY QUANTIZE (not effects shortcut)",
        "sequencer_fx_dark_when_tools_open":True,
        "sequencer_fx_dark_when_recording_or_countin":True,
        "glow_ns_unchanged":6000,
        "native_timer5_single_scanner_unchanged":True,
        "audio_save_load_usb_project_unchanged":True,
        "flash_approved":False,
        "device_access":False,
        "physical_writes":False,
    }
    if link:
        parent_baseline,_=b147.verified_parent()[:2]
        vendor=origin.previous.stage_fm812_validator(ROOT,out,source)
        need(vendor==parent_baseline.get("DX7_Bass_validator_sha256"),
             "DX7+Bass native app validator drifted")
        linked={}
        linker.actual_link(ROOT,out,path,linked)
        need(linked.get("result")=="JIELI LINK PASS — REVIEW ONLY — NO FLASH",
             "native JieLi link failed")
        native=(out/origin.LINKED).read_bytes()
        need(base.sha(native)==linked.get("linked_app_sha256") and
             native.count(b"FM-1_994")==2 and
             native.count(origin.MARK)==1 and
             native.count(origin.previous.BRIDGE_MARK)==1,
             "native protected sound transport or identity anchors lost")
        elf=out/"StageBK9_FM808_REVIEW_ONLY.elf"
        seg=parse_sections(compiler.tc("common/bin/objdump","-h",elf))
        syms=parse_symbols(compiler.tc("common/bin/objdump","-t",elf))
        for name in ("bb145_timer5_irq","fm1_input_tick"):
            found=[x for x in syms if x["symbol"]==name]
            need(len(found)==1 and found[0]["section"]==".ram_text",
                 "Timer5 ISR/scan no longer in SRAM: "+name)
        need(len([x for x in syms if x["symbol"]=="bb152_irq_dim"
                  and x["section"] in (".bss",".data")])==1,
             "dim LED IRQ mask no longer in SRAM")
        strips=[x for x in syms if x["symbol"]=="bb903_strip"]
        need(len(strips)==1 and strips[0]["bytes"]==15360,
             "16-row LCD dual buffer unexpectedly changed")
        need(seg.get(".ram_text",{}).get("bytes",0)<=24576,
             "fast RAM scanner overflow")
        for name in ("fm1__led_lines","fm1__sr_word","fm1__frame",
                     "fm1__keys","fm1__sr_latch","fm1__rows"):
            need(not [x for x in syms if x["symbol"]==name],
                 "LED HAL helper unexpectedly out-of-line: "+name)
        free=linked.get("ram_remaining")
        gap=origin.BASE-origin.APP-len(native)
        need(type(free) is int and free>=3072 and gap>=4096,
             "RAM/app-to-BBD1 bank reserves exceeded")
        report.update({
            "status":"JIELI LINK PASS; EXPERIMENTAL REVIEW ONLY; NO FWSC",
            "native_sha256":base.sha(native),
            "native_app_bytes":len(native),
            "free_static_ram":free,
            "gap_to_BBD1":gap,
            "delta_app_bytes_vs_FM819":len(native)-PARENT_NATIVE_BYTES,
            "delta_ram_free_vs_FM819":free-PARENT_FREE_RAM,
            "delta_bank_gap_vs_FM819":gap-PARENT_BBD1_GAP,
            "dim_irq_symbol_section":[x for x in syms if x["symbol"]=="bb152_irq_dim"][0]["section"],
            "sections":{k:v["bytes"] for k,v in seg.items()},
        })
    name="Beta158_FX_Context_"+("Link" if link else "Source")+"_Review.json"
    receipt=out/name
    base.safe_write(receipt,(json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
    return report,receipt


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--source-only",action="store_true")
    group.add_argument("--link-review",action="store_true")
    args=parser.parse_args(argv)
    try:
        report,path=build(link=args.link_review)
        print("PASS B158",report["status"])
        print("  Review:",path.relative_to(ROOT))
        if args.link_review:
            print("  Native bytes:",report["native_app_bytes"],
                  "free RAM:",report["free_static_ram"],
                  "BBD1 gap:",report["gap_to_BBD1"])
        print("NO FWSC / NO USB / NO MIDI / NO NOR / NO FLASH")
        return 0
    except (base.Stop,ValueError,RuntimeError,KeyError,OSError,
            ImportError,TypeError) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
