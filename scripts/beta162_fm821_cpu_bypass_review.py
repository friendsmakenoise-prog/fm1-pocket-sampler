#!/usr/bin/env python3
"""B162 FM821: first bounded real-time audio CPU experiment, review-only.

Based ONLY on actual owner-tested FM820 B158 generated source.
Two optimisations, preserving sample mathematics and six FM voices:
  1. Calculate 6 crusher wet targets once per 64-frame render block,
     not for every 44.1kHz bus sample. The wet ramp and peak follower
     are unchanged, including when effect is bypassed.
  2. For zero-valued FM samples with no continuity fade, avoid a redundant
     envelope multiplier/voice mixer update; still clear last_sample.
Neither changes any voice allocation, actual sound bank, delay tail,
compressor, sidechain, sequencer, Timer5 LED, nor USB/project flow.

This builds source and optionally a REAL Mac JieLi native link for audit.
NO FWSC, USB, MIDI, M-UPGRADE, NOR, physical writes, or device access.
A link PASS does NOT demonstrate cycle savings; compare real-device FMUS
after a later, separately authorised candidate and repeatable project.
"""
from __future__ import annotations

import argparse
import io
import json
from pathlib import Path
import zipfile
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta158_fm820_fx_context_seq_glow_review as parent
import beta138_fm816_led_lcd_audit as audit
import beta136_fm816_mpc_review as base

DEST=ROOT/"hardware/ac791n/build/beta162_fm821_cpu_bypass_review"
SOURCE_NAME="B162_FM821_CPU_BYPASS_REVIEW_ONLY_DO_NOT_FLASH.c"
PARENT_SHA="a05b0cd597af0907a928d7eb891c9cb016fe3c90dc69fd1206d98e4b3d99964e"
PARENT_NATIVE_SHA="2fe577532a2568ea63345396d31a90369b63b5d5f45f74fe4e0b740d8ac3c3c4"
PARENT_NATIVE_BYTES=346016
PARENT_FREE_RAM=10896
PARENT_BBD1_GAP=5952
TARGET_IDENTITY="FM-1_821"
CACHE_SIZE_BYTES=24

def need(ok,message):
    if not ok:
        raise base.Stop("STOP B162 FM821 CPU review: "+message)

def once(raw,old,new,why):
    need(raw.count(old)==1,why+" anchor count "+str(raw.count(old))+" !=1")
    return raw.replace(old,new,1)

def parent_source():
    # Build from B158 / actual tested FM820 lineage, NOT outdated FM793.
    src=parent.candidate_source(parent.parent_source())
    need(base.sha(src.encode())==PARENT_SHA,
         "exact owner-installed FM820 C source SHA is not the recorded B158")
    return src

def cache_crusher_targets(src):
    """Preserve original per-sample wet/envelope logic, precompute six targets."""
    declaration="static uint8_t bb761_bits=10u,bb76_hold_frames=8u;"
    replacement=declaration+"""
/* B162: 6 signed 32-bit wet targets, updated once per 64 audio frames.
 * UI controls execute between audio render blocks, not in its inner loop. */
static int32_t bb162_crush_target[6];
"""
    src=once(src,declaration,replacement,"crush target cache declaration")
    prepare=audit.function_source(src,"bb76_crush_prepare")
    need("bb761_bits=(uint8_t)(16u-(c*12u+50u)/100u);" in prepare and
         "bb76_hold_frames=(uint8_t)(1u+(c*31u+50u)/100u);" in prepare,
         "pinned crusher character/rate preparation drifted")
    new=once(prepare,
       "    uint32_t c=(uint32_t)bb74_crush_character;",
       "    uint32_t c=(uint32_t)bb74_crush_character;\n"
       "    uint32_t i;",
       "crusher prepare locals")
    new=once(new,
       "    bb76_hold_frames=(uint8_t)(1u+(c*31u+50u)/100u);",
       "    bb76_hold_frames=(uint8_t)(1u+(c*31u+50u)/100u);\n"
       "    for(i=0u;i<6u;i++)\n"
       "        bb162_crush_target[i]=((int32_t)bb74_crush[i]*32767)/100;",
       "crusher control-rate targets")
    src=once(src,prepare,new,"single crusher preparation function")
    sample=audit.function_source(src,"bb76_crush_sample")
    need('if(channel>=6u)return input;' in sample and
         'wet=(int32_t)bb76_wet[channel];' in sample and
         'bb761_peak[channel]=peak;' in sample and
         'bb76_rem[channel]=0u;' in sample,
         "crusher wet smoothing, peak history or bypass semantics drifted")
    candidate=once(sample,
       "    target=((int32_t)bb74_crush[channel]*32767)/100;",
       "    target=bb162_crush_target[channel];",
       "per-frame crusher wet target")
    src=once(src,sample,candidate,"single crusher audio function")
    need(src.count("bb162_crush_target[6]")==1 and
         src.count("bb162_crush_target[i]=")==1 and
         src.count("target=bb162_crush_target[channel];")==1,
         "crusher target cache missing or duplicated")
    return src

def skip_empty_fm_lane(src):
    """No math changes; zero raw + zero fade contributes exactly zero."""
    apply=audit.function_source(src,"bb690_apply")
    need("if(e->bypass)return raw;" in apply and
         "return (int32_t)(((int64_t)raw*e->level)>>15);" in apply and
         "bb690_env_t *e=&bb690_voice[index];" in apply,
         "FM raw zero is not known to map exactly to zero")
    render=audit.function_source(src,"bb_fm_render")
    need("bb55_last_sample[j]=bb690_voice[j].bypass?raw[j]:(int32_t)v;" in render and
         "if(bb55_fade_left[j]){" in render and
         "sum+=v;" in render and
         "bb59_track_voice_peaks(active);" in render and
         "bb_msfa_voice_compute(&bb58_voice6,bb58_block6);" in render,
         "FM six-voice mix/fade telemetry no longer matches pinned design")
    before="""            for(j=0u;j<BB55_POLY_VOICES;j++){
                int64_t v=(int64_t)bb690_apply(raw[j],j);"""
    after="""            for(j=0u;j<BB55_POLY_VOICES;j++){
                int64_t v;
                /* Zero sample + no fade: the original lane also contributes
                 * exactly zero and sets last_sample=0. Preserve all six
                 * envelope/tail computations and continuity fade state. */
                if(raw[j]==0 && !bb55_fade_left[j]){
                    bb55_last_sample[j]=0;
                    continue;
                }
                v=(int64_t)bb690_apply(raw[j],j);"""
    fixed=once(render,before,after,"FM six-voice mixer inner loop")
    need(fixed.count("bb55_fade_left[j]")==4 and
         fixed.count("bb55_last_sample[j]=0;")==1 and
         fixed.count("bb690_apply(raw[j],j)")==1 and
         fixed.count("sum+=v;")==1,
         "FM mixer fade, zero and sum continuity drifted")
    src=once(src,render,fixed,"single FM render function")
    return src

def candidate_source(old):
    src=cache_crusher_targets(old)
    src=skip_empty_fm_lane(src)
    need(src!=old and
         src.count("bb162_crush_target")==3 and
         src.count("if(raw[j]==0 && !bb55_fade_left[j])")==1 and
         src.count("bb76_crush_prepare();")==1 and
         src.count("for(b=0u;b<BB_HALF_FRAMES/BB_MSFA_N;b++)")==1 and
         src.count("#define FM1_GLOW_NS 6000u")==1 and
         src.count("bb145_timer5_begin();")==1 and
         src.count("fm1_input_tick();")==1,
         "two optimisations or original 10kHz scanner/render schedule missing")
    permitted={"bb_fm_render"}
    for name in audit.PROTECTED:
        if name in permitted:
            continue
        need(audit.function_source(src,name)==audit.function_source(old,name),
             "unrelated protected LCD/LED/USB/audio scheduling function changed: "+name)
    # All other original signal and ownership functions stay bit-exact.
    for name in (
        "bb_audio_service","bb_sample_mix_one","bb_chop_mix_one",
        "bb77_delay_mix","bb77_delay_tap_bus","bb87_process",
        "bb87_update","bb76_insert_bus","bb75_filter_bus",
        "bb690_apply","bb50_priority_mask","bb47_poly_keys",
        "bb53_mixer_keys","bb74_fx_press","bb430_set_leds",
        "bb430_render_seq","bb65_render_seq","bb52_render",
        "bb440_click_mix_one","bb40_preview_mix_one",
    ):
        need(audit.function_source(src,name)==audit.function_source(old,name),
             "unrelated FX/voice/USB/LED/transport function modified: "+name)
    for name in (
        "b126_usb_service()","b124_drum_boot_mount()",
        "fm1_input_scan(); /* fail-closed boot fallback */",
        "bb145_led_publish();","bb152_irq_dim[i]=fm1_led_dim[i];",
    ):
        need(src.count(name)==old.count(name),
             "device bank or IRQ publication changed: "+name)
    return src

def output_folder(source):
    return DEST/("source-"+base.sha(source.encode()))

def build(link=False):
    import beta126_fm816_drum_writer as origin
    import stagebk9_factory_free as linker
    import build_beta01 as compiler
    from beta135_fm816_linked_symbols import parse_sections,parse_symbols

    old=parent_source()
    source=candidate_source(old)
    out=output_folder(source)
    need(not any(p.is_symlink() for p in (DEST,out,out.parent)),
         "unsafe content-addressed source/link output folder")
    out.mkdir(parents=True,exist_ok=True)
    path=out/SOURCE_NAME
    base.safe_write(path,source.encode())
    report={
        "format":"B162 FM821 TWO BOUNDED CPU AUDIO OPTIMISATIONS REVIEW",
        "status":"SOURCE ONLY; EXPERIMENTAL; NO FWSC",
        "source_sha256":base.sha(source.encode()),
        "parent_fm820_source_sha256":PARENT_SHA,
        "parent_fm820_native_sha256":PARENT_NATIVE_SHA,
        "future_trial_identity":TARGET_IDENTITY,
        "native_link_placeholder_identity":"FM-1_994",
        "crush_wet_target_update":"once per 64 frames / 6 buses",
        "crush_peak_wet_ramp_and_bypass_unchanged":True,
        "fm_silent_zero_lane_skips":"only raw=0 and fade=0",
        "six_voice_polyphony_unchanged":True,
        "sample_drums_bass_delay_comp_sidechain_unchanged":True,
        "timer5_led_lcd_ui_save_usb_project_unchanged":True,
        "ram_cache_bytes_added":CACHE_SIZE_BYTES,
        "cpu_cycle_reduction_measured":False,
        "flash_approved":False,
        "physical_writes":False,
        "device_access":False,
    }
    if link:
        pinned,_=parent.b147.verified_parent()[:2]
        vendor=origin.previous.stage_fm812_validator(ROOT,out,source)
        need(vendor==pinned.get("DX7_Bass_validator_sha256"),
             "DX7+Bass native app validator drifted")
        linked={}
        linker.actual_link(ROOT,out,path,linked)
        need(linked.get("result")=="JIELI LINK PASS — REVIEW ONLY — NO FLASH",
             "real Mac JieLi link failed")
        native=(out/origin.LINKED).read_bytes()
        need(base.sha(native)==linked.get("linked_app_sha256") and
             native.count(b"FM-1_994")==2 and
             native.count(origin.MARK)==1 and
             native.count(origin.previous.BRIDGE_MARK)==1,
             "linked image transport, identity or sound bank marker drifted")
        elf=out/"StageBK9_FM808_REVIEW_ONLY.elf"
        sections=parse_sections(compiler.tc("common/bin/objdump","-h",elf))
        symbols=parse_symbols(compiler.tc("common/bin/objdump","-t",elf))
        for name in ("bb145_timer5_irq","fm1_input_tick"):
            found=[x for x in symbols if x["symbol"]==name]
            need(len(found)==1 and found[0]["section"]==".ram_text",
                 "Timer5/input ISR no longer in SRAM: "+name)
        need(any(x["symbol"]=="bb152_irq_dim" and
                 x["section"] in (".bss",".data") for x in symbols),
             "LED dim mask no longer SRAM backed")
        need(sections.get(".ram_text",{}).get("bytes",0)<=24576,
             "protected Timer5 fast RAM budget exceeded")
        need(any(x["symbol"]=="bb903_strip" and x["bytes"]==15360
                 for x in symbols),"LCD 16-row strip buffers changed")
        free=linked.get("ram_remaining")
        gap=origin.BASE-origin.APP-len(native)
        need(type(free) is int and free>=3072 and gap>=4096,
             "linked RAM or BBD1 bank gap would be unsafe")
        report.update({
            "status":"JIELI LINK PASS; EXPERIMENTAL REVIEW ONLY; NO FWSC",
            "native_sha256":base.sha(native),
            "native_app_bytes":len(native),
            "free_static_ram":free,
            "gap_to_BBD1":gap,
            "delta_app_bytes_vs_FM820":len(native)-PARENT_NATIVE_BYTES,
            "delta_ram_free_vs_FM820":free-PARENT_FREE_RAM,
            "delta_bank_gap_vs_FM820":gap-PARENT_BBD1_GAP,
            "ram_text_bytes":sections[".ram_text"]["bytes"],
            "sections":{k:v["bytes"] for k,v in sections.items()},
        })
    name="Beta162_FM821_CPU_"+("Link" if link else "Source")+"_Review.json"
    receipt=out/name
    base.safe_write(receipt,(json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
    if link:
        # A complete audit bundle of actual source, linked PI32v2 image and
        # ELF, but NEVER an FWSC: this is not a flashable release candidate.
        entries=(path,out/origin.LINKED,elf,receipt)
        need(all(p.is_file() and not p.is_symlink() for p in entries),
             "real Mac source/native/ELF/receipt missing or unsafe")
        archive=out/"Beta162_FM821_CPU_Native_Link_Review_Bundle.zip"
        need(not archive.is_symlink(),"link-review ZIP path is a symlink")
        memory=io.BytesIO()
        with zipfile.ZipFile(memory,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for p in entries:
                z.writestr(p.name,p.read_bytes())
        base.safe_write(archive,memory.getvalue())
        with zipfile.ZipFile(io.BytesIO(archive.read_bytes())) as z:
            need(z.namelist()==[p.name for p in entries] and
                 all(z.read(p.name)==p.read_bytes() for p in entries),
                 "native audit ZIP did not roundtrip actual linked bytes")
        print("NATIVE SOURCE / ELF / BINARY REVIEW ZIP:",archive.relative_to(ROOT))
    return report,receipt

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--source-only",action="store_true")
    group.add_argument("--link-review",action="store_true")
    args=parser.parse_args(argv)
    try:
        report,path=build(link=args.link_review)
        print("PASS B162 FM821",report["status"])
        print(" REVIEW:",path.relative_to(ROOT))
        if args.link_review:
            print(" Linked app:",report["native_app_bytes"],
                  "free static RAM:",report["free_static_ram"],
                  "BBD1 gap:",report["gap_to_BBD1"])
        print("NO FWSC / NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO FLASH")
        return 0
    except (base.Stop,ValueError,RuntimeError,KeyError,OSError,
            ImportError,TypeError) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
