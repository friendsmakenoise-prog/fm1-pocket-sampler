#!/usr/bin/env python3
"""B163: separate FM821 full-audio-renderer SRAM relocation comparison.

First B162 CPU optimisations are unmodified. Move ONLY the exact
bb_fm_render function definition from XIP .text to existing .ram_text.
V14 M-VAVE FM1 Open's audio residency pattern is a reference, not a
ported runtime. Genuine Mac JieLi link must measure size/section space.
NO FWSC, USB/MIDI/NOR, device operations, or flash permission.
"""
from __future__ import annotations
import argparse
import io
import json
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta162_fm821_cpu_bypass_review as b162
import beta138_fm816_led_lcd_audit as audit
import beta136_fm816_mpc_review as base

DEST=ROOT/"hardware/ac791n/build/beta163_fm821_sram_render_review"
SOURCE_NAME="B163_FM821_SRAM_RENDER_REVIEW_ONLY_DO_NOT_FLASH.c"
PARENT_SOURCE_SHA="772bce20134bfc7b0b212ee845ad9d8613896172d2e94eb0549ce2bbfd878d7e"
PARENT_NATIVE_SHA="cbd4c79ef87e1e4102ee75be82aefbc3585e4a8e4878865ed5a05e52cd145016"
PARENT_NATIVE_BYTES=345952
PARENT_RAM_FREE=10864
PARENT_RAM_TEXT_BYTES=10572
PARENT_BBD1_GAP=6016
RENDER_FUNC="bb_fm_render"
OLD='static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)\n{'
NEW='static __attribute__((noinline,used,section(".ram_text"))) void bb_fm_render(int32_t *out)\n{'

def need(ok,message):
    if not ok:
        raise base.Stop("STOP B163 FM821 SRAM renderer review: "+message)

def parent_source():
    # Physical owner-linked FM820 -> owner-linked B162. No old FM793 stand-in.
    src=b162.candidate_source(b162.parent_source())
    need(base.sha(src.encode())==PARENT_SOURCE_SHA,
         "uploaded B162 native source SHA / current source lineage differs")
    return src

def candidate_source(source):
    need(source.count(OLD)==1 and NEW not in source,
         "one exact B162 renderer signature not found")
    need("bb162_crush_target[6]" in source and
         "if(raw[j]==0 && !bb55_fade_left[j])" in source and
         "bb59_track_voice_peaks(active);" in source,
         "B162 two CPU changes / six voice telemetry not intact")
    candidate=source.replace(OLD,NEW,1)
    need(candidate.replace(NEW,OLD,1)==source,
         "SRAM attribute is not exactly reversible to B162")
    a=audit.function_source(candidate,RENDER_FUNC)
    b=audit.function_source(source,RENDER_FUNC)
    need(a.replace(NEW,OLD,1)==b,"renderer function body changed unexpectedly")
    for name in audit.PROTECTED:
        if name!=RENDER_FUNC:
            need(audit.function_source(candidate,name)==audit.function_source(source,name),
                 "unrelated audio/LED/LCD/USB protected C changed: "+name)
    for name in (
        "bb_audio_service","bb_sample_mix_one","bb_chop_mix_one",
        "bb77_delay_mix","bb77_delay_tap_bus","bb87_process",
        "bb87_update","bb76_crush_prepare","bb76_crush_sample",
        "bb76_insert_bus","bb75_filter_bus","bb690_apply",
        "bb50_priority_mask","bb47_poly_keys","bb430_set_leds",
        "bb74_fx_press","bb52_render","bb903_lcd_ready",
    ):
        need(audit.function_source(candidate,name)==audit.function_source(source,name),
             "function unrelated to SRAM placement changed: "+name)
    for marker in (
        "#define FM1_GLOW_NS 6000u","bb145_timer5_begin();",
        "bb145_led_publish();","bb152_irq_dim[i]=fm1_led_dim[i];",
        "b126_usb_service()","b124_drum_boot_mount()",
        "fm1_input_tick();",
    ):
        need(source.count(marker)==candidate.count(marker),
             "Timer5, USB or bank feature marker changed: "+marker)
    need(candidate.count(NEW)==1 and candidate.count(OLD)==0,
         "SRAM render relocation missing/duplicated")
    return candidate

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
         "unsafe content-addressed native link folder")
    out.mkdir(parents=True,exist_ok=True)
    path=out/SOURCE_NAME
    base.safe_write(path,source.encode())
    report={
        "format":"B163 FM821 FAST SRAM 256-FRAME RENDERER COMPARISON",
        "status":"SOURCE ONLY; EXPERIMENTAL; NO FWSC",
        "source_sha256":base.sha(source.encode()),
        "parent_b162_source_sha256":PARENT_SOURCE_SHA,
        "parent_b162_native_sha256":PARENT_NATIVE_SHA,
        "future_trial_identity":"FM-1_821",
        "native_link_placeholder_identity":"FM-1_994",
        "exact_change":"ONLY bb_fm_render section(.ram_text) placement",
        "cpu_audio_arithmetic_unchanged_from_B162":True,
        "six_voice_polyphony_dynamics_delay_drums_bass_unchanged":True,
        "timer5_led_lcd_usb_project_unchanged":True,
        "audio_deadline_or_CPU_gain_measured":False,
        "hardware_access":False,"physical_writes":False,"flash_approved":False,
    }
    if link:
        pinned,_=b162.parent.b147.verified_parent()[:2]
        vendor=origin.previous.stage_fm812_validator(ROOT,out,source)
        need(vendor==pinned.get("DX7_Bass_validator_sha256"),
             "DX7+Bass validator drifted")
        linked={}
        linker.actual_link(ROOT,out,path,linked)
        need(linked.get("result")=="JIELI LINK PASS — REVIEW ONLY — NO FLASH",
             "actual JieLi PI32v2 link did not pass")
        native_path=out/origin.LINKED
        native=native_path.read_bytes()
        need(base.sha(native)==linked.get("linked_app_sha256") and
             native.count(b"FM-1_994")==2 and
             native.count(origin.MARK)==1 and
             native.count(origin.previous.BRIDGE_MARK)==1,
             "linked native audio/USB/identity marker SHA changed unexpectedly")
        elf=out/"StageBK9_FM808_REVIEW_ONLY.elf"
        sections=parse_sections(compiler.tc("common/bin/objdump","-h",elf))
        symbols=parse_symbols(compiler.tc("common/bin/objdump","-t",elf))
        def one(name,section):
            found=[x for x in symbols if x["symbol"]==name]
            need(len(found)==1 and found[0]["section"]==section,
                 name+" must be unique in "+section)
            return found[0]
        renderer=one(RENDER_FUNC,".ram_text")
        need(renderer["bytes"]>=3000 and renderer["bytes"]<=8192,
             "unexpected renderer function size in SRAM")
        for name in ("bb145_timer5_irq","fm1_input_tick"):
            one(name,".ram_text")
        one("bb162_crush_target",".bss")
        need(any(x["symbol"]=="bb152_irq_dim" and
                 x["section"] in (".bss",".data") for x in symbols),
             "Timer5 LED dim buffer changed residence")
        need(any(x["symbol"]=="bb903_strip" and x["bytes"]==15360
                 for x in symbols),"16-row dual LCD DMA buffers changed")
        need(sections.get(".ram_text",{}).get("bytes",0)>PARENT_RAM_TEXT_BYTES and
             sections[".ram_text"]["bytes"]<=24576,
             "SRAM relocation absent or fast code exceeds 24KiB")
        need(sections.get(".text",{}).get("bytes",0)>0,
             "main XIP flash application text missing")
        free=linked.get("ram_remaining")
        gap=origin.BASE-origin.APP-len(native)
        need(type(free) is int and free>=3072 and gap>=4096,
             "static RAM or preserved BBD1 drum-bank gap exhausted")
        report.update({
            "status":"JIELI LINK PASS; SRAM EXPERIMENT REVIEW ONLY; NO FWSC",
            "native_sha256":base.sha(native),
            "native_app_bytes":len(native),
            "free_static_ram":free,
            "gap_to_BBD1":gap,
            "delta_native_app_bytes_vs_B162":len(native)-PARENT_NATIVE_BYTES,
            "delta_ram_free_vs_B162":free-PARENT_RAM_FREE,
            "delta_bank_gap_vs_B162":gap-PARENT_BBD1_GAP,
            "ram_text_bytes":sections[".ram_text"]["bytes"],
            "delta_ram_text_bytes_vs_B162":sections[".ram_text"]["bytes"]-PARENT_RAM_TEXT_BYTES,
            "render_function_bytes_in_sram":renderer["bytes"],
            "sections":{k:v["bytes"] for k,v in sections.items()},
        })
    receipt=out/("Beta163_FM821_SRAM_"+("Link" if link else "Source")+"_Review.json")
    base.safe_write(receipt,(json.dumps(report,sort_keys=True,indent=2)+"\n").encode())
    if link:
        entries=(path,native_path,elf,receipt)
        need(all(p.is_file() and not p.is_symlink() for p in entries),
             "native source, linked app, ELF or receipt missing")
        archive=out/"Beta163_FM821_SRAM_Native_Link_Review_Bundle.zip"
        need(not archive.is_symlink(),"audit ZIP path symlink")
        memory=io.BytesIO()
        with zipfile.ZipFile(memory,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for p in entries:
                z.writestr(p.name,p.read_bytes())
        base.safe_write(archive,memory.getvalue())
        with zipfile.ZipFile(io.BytesIO(archive.read_bytes())) as z:
            need(z.namelist()==[p.name for p in entries] and
                 all(z.read(p.name)==p.read_bytes() for p in entries),
                 "native audit ZIP fails independent reopen/byte compare")
        print("UPLOAD NATIVE AUDIT ZIP:",archive.relative_to(ROOT))
    return report,receipt

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--source-only",action="store_true")
    group.add_argument("--link-review",action="store_true")
    args=parser.parse_args(argv)
    try:
        report,receipt=build(link=args.link_review)
        print("PASS B163",report["status"])
        print(" REVIEW:",receipt.relative_to(ROOT))
        if args.link_review:
            print(" Native bytes:",report["native_app_bytes"],
                  "SRAM code:",report["ram_text_bytes"],
                  "free static RAM:",report["free_static_ram"],
                  "BBD1 margin:",report["gap_to_BBD1"])
        print("NO FWSC / NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO FLASH")
        return 0
    except (base.Stop,ValueError,RuntimeError,KeyError,OSError,
            ImportError,TypeError) as exc:
        print("STOP:",exc,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
