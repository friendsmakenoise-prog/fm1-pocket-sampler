#!/usr/bin/env python3
"""B164: FM821 flash-resident real-time drum velocity fast path, REVIEW ONLY.

B163's attempted audio-render relocation cannot link across PI32v2
RAM-to-flash relative jump range. DO NOT reattempt relocation or hide
linker errors. Derive exact native linked B162 source (FM820 ancestry)
and leave all existing audio code in its proven original sections.

Avoid the legacy 64-bit /127 in bb_sample_mix_one:
 * For steady samples (Q15 gain 32767) cache the EXACT velocity-scale
   quotient when each drum pad starts/retriggers, then reuse per frame.
 * For edge fades/retrigger fades (gain !=32767) use mathematically
   identical bounded 32-bit multiply/divide instead of 64-bit.
The velocity source has 8 bits and the gain range 0..32767, so
max product = 32767 * 255 = 8,355,585 (< INT32_MAX).
Cached uint32_t[16] permits full 8-bit semantics, no truncation.

No voice, DSP, audio layout, patch, project, source sample, ROM,
storage, FM/Bass, sidechain, Timer5, LED or USB change.
NO FWSC, USB, MIDI, M-UPGRADE, NOR, physical writes, or device access.
No performance gain is claimed until later real hardware FMUS A/B.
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

DEST=ROOT/"hardware/ac791n/build/beta164_fm821_drum_velocity_review"
SOURCE_NAME="B164_FM821_DRUM_VELOCITY_CPU_REVIEW_ONLY_DO_NOT_FLASH.c"
PARENT_SOURCE_SHA="772bce20134bfc7b0b212ee845ad9d8613896172d2e94eb0549ce2bbfd878d7e"
PARENT_NATIVE_SHA="cbd4c79ef87e1e4102ee75be82aefbc3585e4a8e4878865ed5a05e52cd145016"
PARENT_NATIVE_BYTES=345952
PARENT_RAM_FREE=10864
PARENT_RAM_TEXT_BYTES=10572
PARENT_BBD1_GAP=6016
PAD_COUNT=16
CACHE_RAM_BYTES=PAD_COUNT*4
MAX_GAIN=32767
MAX_VELOCITY=255

def need(ok,reason):
    if not ok:
        raise base.Stop("STOP B164 FM821 drum CPU review: "+reason)

def once(raw,before,after,why):
    need(raw.count(before)==1,why+" anchor count "+str(raw.count(before))+" !=1")
    return raw.replace(before,after,1)

def parent_source():
    old=b162.candidate_source(b162.parent_source())
    need(base.sha(old.encode())==PARENT_SOURCE_SHA,
         "owner's actual linked B162 source SHA changed; refusing historical fixture")
    return old

def candidate_source(source):
    need(source.count("#define BB_SAMPLE_PAD_COUNT 16u")==1 and
         source.count("#define BB_SAMPLE_EDGE_FADE 32u")==1 and
         source.count("#define BB_SAMPLE_RETRIGGER_FADE 64u")==1 and
         source.count("bb162_crush_target[6]")==1 and
         source.count("if(raw[j]==0 && !bb55_fade_left[j])")==1,
         "sixteen drum pads, bounded gain, B162 DSP edits no longer exact")

    state="static uint8_t bb52_pad_pending_velocity[BB_SAMPLE_PAD_COUNT];"
    source=once(source,state,state+"""
/* B164: exact full-gain velocity quotient for each active pad.
 * uint32_t retains entire inherited 0..255 velocity interpretation.
 * Written at bb_sample_start_now, including mid-render retrigger. */
static uint32_t bb164_velocity_full_q15[BB_SAMPLE_PAD_COUNT];
""","16-pad cached velocity state")

    starter=audit.function_source(source,"bb_sample_start_now")
    need("bb52_pad_velocity[pad]=bb52_pad_pending_velocity[pad];" in starter and
         "v->active = 1u;" in starter,
         "every drum start/retrigger must update active pad velocity")
    patched=once(starter,
        "    bb52_pad_velocity[pad]=bb52_pad_pending_velocity[pad];",
        """    bb52_pad_velocity[pad]=bb52_pad_pending_velocity[pad];
    /* Identical to steady sample: (32767 * velocity) / 127.
     * Even velocity 255 remains within uint32_t/int32_t. */
    bb164_velocity_full_q15[pad]=
        (32767u*(uint32_t)bb52_pad_velocity[pad])/127u;""",
        "cache exact full-Q15 per-hit velocity")
    source=once(source,starter,patched,"one drum start function")

    mixer=audit.function_source(source,"bb_sample_mix_one")
    before="        gain_q15 = (int32_t)(((int64_t)gain_q15 * bb52_pad_velocity[pad]) / 127);"
    after="""        /* B164: most sustained pad frames are steady Q15. Reuse the
         * per-trigger exact integer quotient; no new rounding.
         * Edge/retrigger fades keep their own gain and truncation. */
        if(gain_q15==32767)
            gain_q15=(int32_t)bb164_velocity_full_q15[pad];
        else
            gain_q15=(gain_q15*(int32_t)bb52_pad_velocity[pad])/127;"""
    need("int32_t gain_q15 = 32767;" in mixer and
         "if (idx < BB_SAMPLE_EDGE_FADE)" in mixer and
         "if (left < BB_SAMPLE_EDGE_FADE)" in mixer and
         "if (v->pending)" in mixer and
         "BB_SAMPLE_RETRIGGER_FADE" in mixer and
         "bb_sample_start_now(pad, v->pending_step_q16);" in mixer and
         "bb53_gain_i32(sample24,4u);" in mixer and
         "bb76_insert_bus(4u,drum_bus)" in mixer,
         "drum velocity gain envelope, retrigger, send or routing drifted")
    mixer2=once(mixer,before,after,"per-pad audio-rate velocity division")
    source=once(source,mixer,mixer2,"one drum audio mix function")
    need(source.count("bb164_velocity_full_q15")==3 and
         source.count("gain_q15==32767")==1 and
         source.count("gain_q15=(gain_q15*(int32_t)bb52_pad_velocity[pad])/127;")==1 and
         source.count("bb164_velocity_full_q15[pad]=")==1,
         "bounded per-hit cache read/write or fade expression ambiguous")

    # Every other DSP and device function remains EXACT B162 source.
    for name in audit.PROTECTED:
        need(audit.function_source(source,name)==audit.function_source(
            source.replace(after,before,1).replace(
                "    /* Identical to steady sample: (32767 * velocity) / 127.\n"
                "     * Even velocity 255 remains within uint32_t/int32_t. */\n"
                "    bb164_velocity_full_q15[pad]=\n"
                "        (32767u*(uint32_t)bb52_pad_velocity[pad])/127u;","",1),
            name),
            "protected LCD/Timer5/audio service unexpectedly changed: "+name)
    return source

def source_guards(old,new):
    changes={"bb_sample_start_now","bb_sample_mix_one"}
    for name in audit.PROTECTED:
        need(audit.function_source(new,name)==audit.function_source(old,name),
             "protected hardware function changed: "+name)
    for name in (
        "bb_audio_service","bb_fm_render","bb690_apply",
        "bb76_crush_prepare","bb76_crush_sample","bb77_delay_mix",
        "bb77_delay_tap_bus","bb87_process","bb87_update",
        "bb75_filter_bus","bb76_insert_bus","bb_chop_mix_one",
        "bb50_priority_mask","bb47_poly_keys","bb53_mixer_keys",
        "bb74_fx_press","bb430_set_leds","bb52_render",
        "bb430_render_seq","bb65_render_seq","bb40_preview_mix_one",
    ):
        need(audit.function_source(new,name)==audit.function_source(old,name),
             "unrelated six-voice/audio/LED/NOR/USB function changed: "+name)
    for name in changes:
        need(audit.function_source(new,name)!=audit.function_source(old,name),
             "expected drum velocity improvement absent: "+name)
    for marker in (
        "#define FM1_GLOW_NS 6000u","bb145_timer5_begin();",
        "bb145_led_publish();","bb152_irq_dim[i]=fm1_led_dim[i];",
        "b126_usb_service()","b124_drum_boot_mount()",
        "fm1_input_tick();",
    ):
        need(old.count(marker)==new.count(marker),
             "original firmware writer or Timer5 scanner marker changed: "+marker)
    need("section(\".ram_text\")" not in
         audit.function_source(new,"bb_fm_render"),
         "blocked B163 XIP-to-SRAM relocation has returned")

def output_folder(source):
    return DEST/("source-"+base.sha(source.encode()))

def build(link=False):
    import beta126_fm816_drum_writer as origin
    import stagebk9_factory_free as linker
    import build_beta01 as compiler
    from beta135_fm816_linked_symbols import parse_sections,parse_symbols

    old=parent_source()
    source=candidate_source(old)
    source_guards(old,source)
    out=output_folder(source)
    need(not any(p.is_symlink() for p in (DEST,out,out.parent)),
         "unsafe content-addressed link directory")
    out.mkdir(parents=True,exist_ok=True)
    path=out/SOURCE_NAME
    base.safe_write(path,source.encode())
    report={
        "format":"B164 FM821 DRUM VOICE EXACT GAIN CPU REVIEW",
        "status":"SOURCE ONLY; EXPERIMENTAL; NO FWSC",
        "parent_b162_source_sha256":PARENT_SOURCE_SHA,
        "parent_b162_native_sha256":PARENT_NATIVE_SHA,
        "source_sha256":base.sha(source.encode()),
        "future_trial_identity":"FM-1_821",
        "native_link_placeholder_identity":"FM-1_994",
        "audio_renderer_remains_in_flash":True,
        "max_product":MAX_GAIN*MAX_VELOCITY,
        "cache_ram_bytes_added":CACHE_RAM_BYTES,
        "drum_steady_gain_q15":32767,
        "velocity_divisor":127,
        "drum_pad_count":PAD_COUNT,
        "edge_retrigger_gain_and_rounding_exact":True,
        "six_fm_voices_bass_crush_delay_comp_unchanged":True,
        "b163_cross_region_jump_blocker_not_reintroduced":True,
        "timer5_led_usb_project_bbd1_unchanged":True,
        "CPU_cycles_measured":False,
        "hardware_access":False,
        "physical_writes":False,
        "flash_approved":False,
    }
    if link:
        pinned,_=b162.parent.b147.verified_parent()[:2]
        vendor=origin.previous.stage_fm812_validator(ROOT,out,source)
        need(vendor==pinned.get("DX7_Bass_validator_sha256"),
             "DX7+Bass app validator modified")
        linked={}
        linker.actual_link(ROOT,out,path,linked)
        need(linked.get("result")=="JIELI LINK PASS — REVIEW ONLY — NO FLASH",
             "native PI32v2 link did not complete")
        nativepath=out/origin.LINKED
        native=nativepath.read_bytes()
        need(base.sha(native)==linked.get("linked_app_sha256") and
             native.count(b"FM-1_994")==2 and
             native.count(origin.MARK)==1 and
             native.count(origin.previous.BRIDGE_MARK)==1,
             "identity or trusted native USB/sound app marker changed")
        elf=out/"StageBK9_FM808_REVIEW_ONLY.elf"
        sections=parse_sections(compiler.tc("common/bin/objdump","-h",elf))
        symbols=parse_symbols(compiler.tc("common/bin/objdump","-t",elf))
        def require_symbol(name,section):
            found=[s for s in symbols if s["symbol"]==name]
            need(len(found)==1 and found[0]["section"]==section,
                 "symbol must remain unique in "+section+": "+name)
            return found[0]
        require_symbol("bb_fm_render",".text")
        require_symbol("bb145_timer5_irq",".ram_text")
        require_symbol("fm1_input_tick",".ram_text")
        cached=require_symbol("bb164_velocity_full_q15",".bss")
        need(cached["bytes"]==CACHE_RAM_BYTES,
             "cache array RAM amount must be exactly 64 bytes")
        need(sections.get(".ram_text",{}).get("bytes")==PARENT_RAM_TEXT_BYTES,
             "fast SRAM code unexpectedly changed; no relocation permitted")
        need(any(s["symbol"]=="bb152_irq_dim" and
                 s["section"] in (".data",".bss") for s in symbols),
             "Timer5 LED dim buffer no longer SRAM-backed")
        need(any(s["symbol"]=="bb903_strip" and s["bytes"]==15360
                 for s in symbols),"dual LCD buffers unexpectedly changed")
        free=linked.get("ram_remaining")
        gap=origin.BASE-origin.APP-len(native)
        need(type(free) is int and free>=3072 and gap>=4096,
             "static RAM or bank/code safety reserve exhausted")
        report.update({
            "status":"JIELI LINK PASS; EXPERIMENTAL REVIEW ONLY; NO FWSC",
            "native_sha256":base.sha(native),
            "native_app_bytes":len(native),
            "free_static_ram":free,
            "gap_to_BBD1":gap,
            "delta_native_bytes_vs_B162":len(native)-PARENT_NATIVE_BYTES,
            "delta_static_ram_vs_B162":free-PARENT_RAM_FREE,
            "delta_bank_gap_vs_B162":gap-PARENT_BBD1_GAP,
            "native_sram_code_bytes":sections[".ram_text"]["bytes"],
            "cache_symbol_bytes":cached["bytes"],
            "sections":{k:v["bytes"] for k,v in sections.items()},
        })
    receipt=out/("Beta164_FM821_Drum_"+("Link" if link else "Source")+"_Review.json")
    base.safe_write(receipt,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
    if link:
        artifacts=(path,nativepath,elf,receipt)
        need(all(p.is_file() and not p.is_symlink() for p in artifacts),
             "source/native/ELF/report file missing or symlinked")
        archive=out/"Beta164_FM821_Drum_CPU_Native_Link_Review_Bundle.zip"
        need(not archive.is_symlink(),"ZIP path symlink")
        outbuf=io.BytesIO()
        with zipfile.ZipFile(outbuf,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for item in artifacts:
                z.writestr(item.name,item.read_bytes())
        base.safe_write(archive,outbuf.getvalue())
        with zipfile.ZipFile(io.BytesIO(archive.read_bytes())) as z:
            need(z.namelist()==[item.name for item in artifacts] and
                 all(z.read(item.name)==item.read_bytes() for item in artifacts),
                 "real native ZIP failed independent byte comparison")
        print("UPLOAD NATIVE REVIEW ZIP:",archive.relative_to(ROOT))
    return report,receipt

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--source-only",action="store_true")
    g.add_argument("--link-review",action="store_true")
    a=p.parse_args(argv)
    try:
        report,path=build(link=a.link_review)
        print("PASS B164",report["status"])
        print(" REVIEW:",path.relative_to(ROOT))
        if a.link_review:
            print(" Native bytes:",report["native_app_bytes"],
                  "static RAM free:",report["free_static_ram"],
                  "BBD1 gap:",report["gap_to_BBD1"])
        print("NO FWSC / NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO FLASH")
        return 0
    except (base.Stop,ValueError,RuntimeError,KeyError,OSError,
            ImportError,TypeError) as e:
        print("STOP:",e,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
