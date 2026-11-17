#!/usr/bin/env python3
"""B167 FM821 audio profiler, owner-review-only, no FWSC or physical writes.

On EXACT owner-native-B164/FM821 C:
- instrument synchronous phase ticks per 256-frame bb_fm_render:
  four 64-frame (a) voice+control+MSFA blocks and (b) per-sample
  mixer/drum/chop/compressor/delay/output path;
- retain original total FMUS max and count late *render durations*
  >=5805us. This is NOT a DMA underrun/overrun count.
- display latched S/M/L in unused synth-performance guidance line;
  keep existing VPEK/HPEK/FMUS and instrument reset on peak resets.
Do not alter any audio arithmetic, IRQ/Timer5, USB or drum NOR writer.
All timer instrumentation has overhead and runs in the audio callback.
A native link PASS does NOT establish performance or flash approval.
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
import beta164_fm821_drum_velocity_cpu_review as parent
import beta138_fm816_led_lcd_audit as audit
import beta136_fm816_mpc_review as base

DEST=ROOT/"hardware/ac791n/build/beta167_fm821_audio_profile_review"
SOURCE_NAME="B167_FM821_AUDIO_PHASE_PROFILE_REVIEW_ONLY_DO_NOT_FLASH.c"
PARENT_C_SHA="37c9b63aae15b249e9391582832760f2f62f9938c4ff0fa6a70ec3a615c37b12"
PARENT_NATIVE_SHA="23fae5e14dfd69e0903410bcc7953a271b9d058a33a7801d072d4cc72ec4593d"
PARENT_NATIVE_BYTES=345904
PARENT_FREE_RAM=10800
PARENT_FAST_CODE=10572
PARENT_BANK_GAP=6064
LATE_RENDER_US=5805
NEW_RAM_COUNTER_BYTES=24

def need(ok,reason):
    if not ok:raise base.Stop("STOP B167 FM821 profiler: "+reason)

def once(src,old,new,reason):
    count=src.count(old)
    need(count==1,reason+" requires one unchanged anchor, found "+str(count))
    return src.replace(old,new,1)

def parent_source():
    source=parent.candidate_source(parent.parent_source())
    need(base.sha(source.encode())==PARENT_C_SHA,
         "owner verified real B164 C SHA changed")
    return source

def add_counters(source):
    anchor="static volatile uint32_t bb_fm_peak_us;"
    source=once(source,anchor,anchor+"""
/* B167: last-reset HIGH-WATER per-component execution times.
 * L counts render durations >=5805us, NOT DMA underruns.
 * Profiler includes fm1_ticks overhead: never treat as production timing. */
static volatile uint32_t bb167_synth_peak_us,bb167_mix_peak_us,bb167_late_render_count;
""","audio profiler counters")
    anchor="static uint32_t bb591_drawn_us=0xFFFFFFFFu;"
    source=once(source,anchor,anchor+"""
static uint32_t bb167_drawn_synth=0xFFFFFFFFu,bb167_drawn_mix=0xFFFFFFFFu,
                bb167_drawn_late=0xFFFFFFFFu;
""","LCD drawn-peak state")
    return source

def instrument_render(source):
    old=audit.function_source(source,"bb_fm_render")
    need("bb690_fm_voice_sync();" in old and
         "bb59_track_voice_peaks(active);" in old and
         "for(i=0u;i<BB_MSFA_N;i++,pos++)" in old and
         "if(handoff)bb_fm_commit_pending();" in old and
         "bb_msfa_voice_compute(&bb58_voice6,bb58_block6);" in old and
         "bb77_delay_mix((int64_t)s);" in old,
         "six FM voices or original phase ordering drifted")
    new=once(old,
       "    const int32_t master=(int32_t)bb_master_q12;",
       """    const int32_t master=(int32_t)bb_master_q12;
    uint32_t bb167_synth_ticks=0u,bb167_mix_ticks=0u,bb167_t;""",
       "render local phase counters")
    new=once(new,
        "    for(b=0u;b<BB_HALF_FRAMES/BB_MSFA_N;b++){\n        bb690_fm_voice_sync();",
        """    for(b=0u;b<BB_HALF_FRAMES/BB_MSFA_N;b++){
        bb167_t=fm1_ticks();
        bb690_fm_voice_sync();""",
        "block synthesizer start")
    new=once(new,
        "        bb59_track_voice_peaks(active);",
        """        bb59_track_voice_peaks(active);
        bb167_synth_ticks+=fm1_ticks()-bb167_t;
        bb167_t=fm1_ticks();""",
        "block oscillator end")
    new=once(new,
        "        if(handoff)bb_fm_commit_pending();\n    }\n}",
        """        if(handoff)bb_fm_commit_pending();
        bb167_mix_ticks+=fm1_ticks()-bb167_t;
    }
    {uint32_t v=bb167_synth_ticks/FM1_TICKS_PER_US;
     uint32_t m=bb167_mix_ticks/FM1_TICKS_PER_US;
     if(v>bb167_synth_peak_us)bb167_synth_peak_us=v;
     if(m>bb167_mix_peak_us)bb167_mix_peak_us=m;}
}""",
        "finish total 256-frame mix block")
    need(new.count("bb167_synth_ticks+=")==1 and
         new.count("bb167_mix_ticks+=")==1 and
         new.count("bb_msfa_voice_compute(")==old.count("bb_msfa_voice_compute("),
         "phase instrumentation was duplicated or musical synthesis changed")
    return once(source,old,new,"single authentic B164 audio render definition")

def instrument_service(source):
    old=audit.function_source(source,"bb_audio_service")
    need("us = (fm1_ticks() - t0) / FM1_TICKS_PER_US;" in old and
         "bb_fm_last_us = us; if (us > bb_fm_peak_us) bb_fm_peak_us = us;" in old and
         "bb_audio_ack_half(); bb_audio_halves++;" in old,
         "audio callback FMUS/deadline/ack ordering drifted")
    new=once(old,
        "    bb_fm_last_us = us; if (us > bb_fm_peak_us) bb_fm_peak_us = us;",
        """    bb_fm_last_us = us; if (us > bb_fm_peak_us) bb_fm_peak_us = us;
    /* Over-budget render durations are NOT confirmed DMA underruns. */
    if(us>=5805u && bb167_late_render_count!=0xFFFFFFFFu)
        bb167_late_render_count++;""",
        "late render counter")
    return once(source,old,new,"original FM821 audio-service function")

def add_display(source):
    controls=audit.function_source(source,"bb49_perf_controls")
    need("bb591_drawn_us!=bb_fm_peak_us) &&" in controls and
         "bb903_mark(BB903_STATUS_MASK);" in controls,
         "FM performance diagnostic LCD guard drifted")
    ctrl=once(controls,
         "bb591_drawn_us!=bb_fm_peak_us) &&",
         """(bb591_drawn_us!=bb_fm_peak_us ||
            bb167_drawn_synth!=bb167_synth_peak_us ||
            bb167_drawn_mix!=bb167_mix_peak_us ||
            bb167_drawn_late!=bb167_late_render_count)) &&""",
         "drawn profiler peak guard")
    ctrl=once(ctrl,
         "bb_fm_peak_us=0u;bb59_peak_active=0u;",
         """bb_fm_peak_us=0u;bb167_synth_peak_us=0u;
         bb167_mix_peak_us=0u;bb167_late_render_count=0u;
         bb59_peak_active=0u;""",
         "FMUS reset by K1 MODE control")
    source=once(source,controls,ctrl,"FM synth performance control")
    renderer=audit.function_source(source,"bb49_render_perf")
    need('bb903_text(px,sy,8u,201u,"HOLD 2-6 KEYS + SEL USER",BB_GREEN,1);' in renderer and
         "bb591_drawn_us=bb_fm_peak_us;" in renderer and
         'bb903_text(px,sy,144u,220u,"FMUS",BB_GREEN,1);' in renderer,
         "FM performance footer/guidance moved")
    ui=once(renderer,
        '    bb903_text(px,sy,8u,201u,"HOLD 2-6 KEYS + SEL USER",BB_GREEN,1);',
        """    /* B167: S=MSFA voice+control peak, M=sample/mixer/FX peak,
     * L=number of render calls >=5805us since last peak reset.
     * Peaks may come from different buffers; don't add them. */
    {char status[17]="S0000 M0000 L000";
     uint32_t v=bb167_synth_peak_us,m=bb167_mix_peak_us,l=bb167_late_render_count;
     if(v>9999u)v=9999u;if(m>9999u)m=9999u;if(l>999u)l=999u;
     status[1]=(char)('0'+(v/1000u)%10u);
     status[2]=(char)('0'+(v/100u)%10u);
     status[3]=(char)('0'+(v/10u)%10u);
     status[4]=(char)('0'+v%10u);
     status[7]=(char)('0'+(m/1000u)%10u);
     status[8]=(char)('0'+(m/100u)%10u);
     status[9]=(char)('0'+(m/10u)%10u);
     status[10]=(char)('0'+m%10u);
     status[13]=(char)('0'+(l/100u)%10u);
     status[14]=(char)('0'+(l/10u)%10u);
     status[15]=(char)('0'+l%10u);
     bb903_text(px,sy,8u,201u,status,BB_GREEN,1);}
""",
        "synth performance diagnostic line")
    ui=once(ui,"             bb591_drawn_us=bb_fm_peak_us;",
        """             bb591_drawn_us=bb_fm_peak_us;
             bb167_drawn_synth=bb167_synth_peak_us;
             bb167_drawn_mix=bb167_mix_peak_us;
             bb167_drawn_late=bb167_late_render_count;""",
        "status drawn acknowledgment")
    source=once(source,renderer,ui,"synth performance renderer")
    note=audit.function_source(source,"bb_fm_from_keys")
    note=once(note,
         "if (pressed && bb_prev_notes == 0u && !bb_fm_voice_active()) bb_fm_peak_us = 0;",
         """if (pressed && bb_prev_notes == 0u && !bb_fm_voice_active()){
        bb_fm_peak_us=0u;bb167_synth_peak_us=0u;
        bb167_mix_peak_us=0u;bb167_late_render_count=0u;
    }""",
         "automatic FMUS reset on idle->new notes")
    source=once(source,audit.function_source(source,"bb_fm_from_keys"),
                note,"FM note-change peak reset")
    source=once(source,
         "    bb_fm_peak_us = 0;\n    bb_last_key = 0xFFu;",
         """    bb_fm_peak_us = 0;
    bb167_synth_peak_us=0u;bb167_mix_peak_us=0u;
    bb167_late_render_count=0u;
    bb_last_key = 0xFFu;""",
         "boot-time peak reset")
    return source

def guards(old,new):
    permitted={"bb_fm_render","bb_audio_service","bb49_perf_controls",
               "bb49_render_perf","bb_fm_from_keys"}
    for name in audit.PROTECTED:
        if name not in permitted:
            need(audit.function_source(new,name)==audit.function_source(old,name),
                 "untouched audio/LED/LCD/USB/transport source changed: "+name)
    for name in ("bb_sample_start_now","bb_sample_mix_one",
        "bb77_delay_mix","bb77_delay_tap_bus","bb87_process",
        "bb75_filter_bus","bb76_crush_sample","bb76_crush_prepare",
        "bb686_gain_sample","bb690_apply","bb690_fm_voice_sync",
        "bb52_render","bb430_set_leds","bb74_fx_press",
        "bb430_render_seq","bb65_render_seq","bb40_preview_mix_one"):
        need(audit.function_source(new,name)==audit.function_source(old,name),
             "untouched effects, FM synthesis or drum function drifted: "+name)
    for marker in (
      "bb_msfa_voice_compute(&bb58_voice5,bb58_block5);",
      "bb_msfa_voice_compute(&bb58_voice6,bb58_block6);",
      "bb_sample_mix_one(s);","bb_chop_mix_one(s);",
      "bb77_delay_mix((int64_t)s);",
      "#define FM1_GLOW_NS 6000u","bb145_timer5_begin();",
      "bb152_irq_dim[i]=fm1_led_dim[i];","b126_usb_service()",
      "b124_drum_boot_mount()"):
        need(old.count(marker)==new.count(marker),
             "six FM voices, Timer5 or original transfer service missing: "+marker)
    need(new.count("bb167_synth_ticks+=fm1_ticks()-bb167_t;")==1 and
         new.count("bb167_mix_ticks+=fm1_ticks()-bb167_t;")==1 and
         new.count("bb167_late_render_count++")==1 and
         new.count("S0000 M0000 L000")==1 and
         new.count("bb167_synth_peak_us")>=4 and
         new.count("bb167_mix_peak_us")>=4,
         "required separated phase counters missing or duplicated")
    need('section(".ram_text")' not in audit.function_source(new,"bb_fm_render"),
         "blocked B163 SRAM relocation attempted again")

def candidate_source(source):
    original=source
    source=add_counters(source)
    source=instrument_render(source)
    source=instrument_service(source)
    source=add_display(source)
    guards(original,source)
    return source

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
         "content-addressed output symlink")
    out.mkdir(parents=True,exist_ok=True)
    sourcepath=out/SOURCE_NAME
    base.safe_write(sourcepath,source.encode())
    result={
      "format":"B167 FM821 PHASE-RESOLVED AUDIO PROFILER REVIEW",
      "status":"SOURCE ONLY; NO FWSC; NO DEVICE ACCESS",
      "parent_linked_B164_C_sha256":PARENT_C_SHA,
      "parent_linked_B164_native_sha256":PARENT_NATIVE_SHA,
      "source_sha256":base.sha(source.encode()),
      "profile_interval":"complete 256-frame audio callback; 4 x 64 frame phases",
      "synth_scope":"FM sync + 7 MSFA voice computation + block control",
      "mix_scope":"FM envelopes + mix + sampler/chop/drums + FX + output",
      "late_counter_definition":"measured render duration >= 5805us, NOT confirmed DMA underrun",
      "latched_synth_and_mix_peaks_are_not_simultaneous":True,
      "uses_extra_timer_reads_and_changes_observed_timings":True,
      "original_6fm_voices_bass_drums_fx_intact":True,
      "existing_FMUS_unchanged_except_profiling_overhead":True,
      "RAM_counters_nominal_bytes":NEW_RAM_COUNTER_BYTES,
      "CPU_improvement_measured":False,
      "hardware_access":False,"physical_writes":False,"flash_approved":False
    }
    if link:
        pinned,_=parent.b162.parent.b147.verified_parent()[:2]
        vendor=origin.previous.stage_fm812_validator(ROOT,out,source)
        need(vendor==pinned.get("DX7_Bass_validator_sha256"),
             "DX7/Bass old ROM validator SHA drifted")
        linked={}
        linker.actual_link(ROOT,out,sourcepath,linked)
        need(linked.get("result")=="JIELI LINK PASS — REVIEW ONLY — NO FLASH",
             "genuine Mac JieLi link not passed")
        nativepath=out/origin.LINKED
        native=nativepath.read_bytes()
        need(base.sha(native)==linked.get("linked_app_sha256") and
             native.count(b"FM-1_994")==2 and
             native.count(origin.MARK)==1 and
             native.count(origin.previous.BRIDGE_MARK)==1,
             "native sound/transport identity or hash drifted")
        elf=out/"StageBK9_FM808_REVIEW_ONLY.elf"
        sections=parse_sections(compiler.tc("common/bin/objdump","-h",elf))
        symbols=parse_symbols(compiler.tc("common/bin/objdump","-t",elf))
        def unique(name,section):
            hits=[x for x in symbols if x["symbol"]==name]
            need(len(hits)==1 and hits[0]["section"]==section,
                 "protected native symbol moved: "+name)
            return hits[0]
        unique("bb_fm_render",".text")
        unique("bb145_timer5_irq",".ram_text")
        unique("fm1_input_tick",".ram_text")
        need(any(x["symbol"]=="bb903_strip" and x["bytes"]==15360
                 for x in symbols),
             "dual 16-row LCD strip buffer changed")
        need(sections.get(".ram_text",{}).get("bytes")==PARENT_FAST_CODE,
             "Timer5 fast SRAM unexpectedly altered")
        free=linked.get("ram_remaining")
        gap=origin.BASE-origin.APP-len(native)
        need(type(free) is int and free>=3072 and gap>=4096,
             "FM821 test RAM or BBD1 bank safety margin exceeded")
        result.update({
          "status":"NATIVE JIELI LINK PASS; PROFILER REVIEW ONLY; NO FWSC",
          "linked_native_sha256":base.sha(native),
          "linked_native_bytes":len(native),
          "static_ram_free_bytes":free,
          "drum_BBD1_gap_bytes":gap,
          "ram_text_bytes":sections[".ram_text"]["bytes"],
          "delta_linked_native_vs_B164":len(native)-PARENT_NATIVE_BYTES,
          "delta_static_RAM_vs_B164":free-PARENT_FREE_RAM,
          "sections":{k:v["bytes"] for k,v in sections.items()}
        })
    receipt=out/("Beta167_FM821_Profiling_"+("Link" if link else "Source")+"_Review.json")
    base.safe_write(receipt,(json.dumps(result,sort_keys=True,indent=2)+"\n").encode())
    if link:
        parts=(sourcepath,nativepath,elf,receipt)
        need(all(p.is_file() and not p.is_symlink() for p in parts),
             "real C/linked BIN/ELF/receipt missing")
        bundle=out/"Beta167_FM821_Audio_Phase_Profiler_Native_Review_Bundle.zip"
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w",compression=zipfile.ZIP_DEFLATED) as z:
            for item in parts:z.writestr(item.name,item.read_bytes())
        base.safe_write(bundle,b.getvalue())
        with zipfile.ZipFile(io.BytesIO(bundle.read_bytes())) as z:
            need(z.namelist()==[p.name for p in parts] and
                 all(z.read(p.name)==p.read_bytes() for p in parts),
                 "review ZIP failed byte-equivalent readback")
        print("UPLOAD NATIVE REVIEW ZIP:",bundle.relative_to(ROOT))
    return result,receipt

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--source-only",action="store_true")
    g.add_argument("--link-review",action="store_true")
    a=p.parse_args(argv)
    try:
        report,receipt=build(link=a.link_review)
        print("PASS B167:",report["status"])
        print("REVIEW:",receipt.relative_to(ROOT))
        print("NO FWSC / NO USB / NO MIDI / NO M-UPGRADE / NO DEVICE ACCESS")
        return 0
    except (base.Stop,ValueError,RuntimeError,KeyError,ImportError,OSError,TypeError) as e:
        print("STOP:",e,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
