#!/usr/bin/env python3
"""B147 native-link review: place pinned Timer5 scanner and tables in SRAM; NO FLASH.

Strictly no FWSC, MIDI, USB or physical NOR operations. Two native-link
candidates are deliberately separate, never overwrite B138:
  ui       changes only sequencer header accents and UI neutral contrast
  irq      tests a Timer5-driven combined LED+button scan bridge on B138 UI
  combined applies both (for linked resource deltas only)

CRITICAL: IRQ candidates are NOT hardware-safe until RAM ISR callgraph,
NOR/XIP interruption, recovery, USB flash writer and input latency audits.
Do NOT flash any generated candidate. The physically verified FM816 and
B138 link-only binaries remain unchanged.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta136_fm816_mpc_review as parent
import beta138_fm816_led_lcd_audit as audit

B138=ROOT/"hardware/ac791n/build/beta138_fm816_mpc_ui_review/combined"
DEST=ROOT/"hardware/ac791n/build/beta147_fm816_timer5_shared_inline_review"
VARIANTS=("ui","irq","combined")
EXPECTED_B138_NATIVE="220c3ce6dba6512e12baaca9151b623ff9d8ceec1ccd805119b1bca84576ac14"
SOURCE_TEMPLATE="B147_FM816_{variant}_REVIEW_ONLY_DO_NOT_FLASH.c"


def need(ok,why):
    if not ok:
        raise parent.Stop("STOP B147 UI/LED review: "+why)


def once(src,old,new,label):
    need(src.count(old)==1,label+" source anchor missing/ambiguous")
    return src.replace(old,new,1)


def source_with_ui(source: str)->str:
    """MPC design consistency: same clear orange SEQ header, no grid edits."""
    need(source.count("#define BB_DIM    0x39E7u")==1,
         "noncritical palette anchor drift")
    source=once(source,"#define BB_DIM    0x39E7u",
                "#define BB_DIM    0x528Au",
                "higher contrast neutral captions")
    # One exact 5-pixel top rule inside each sequencer UI. The grids,
    # waveforms, note colors, transport logic and labels remain intact.
    for name in ("bb52_render","bb430_render_seq","bb65_render_seq"):
        body=audit.function_source(source,name)
        before="bb903_rect(px,sy,0,0,240,5,BB_GREEN);"
        need(body.count(before)==1,"sequence header accent drift "+name)
        after=body.replace(before,
                           "bb903_rect(px,sy,0,0,240,5,BB40_ORANGE);",1)
        source=once(source,body,after,"sequence header "+name)
    need(source.count('bb903_text(px,sy,8,10,"B-BOY // THE CRATE"')==1
         and 'bb903_render_wave' in source
         and 'bb903_render_edit' in source
         and "bb136_map_dirty" in source,
         "MPC Home/wave/chop integration changed")
    return source


def source_with_irq(source: str)->str:
    """Compile-only Timer5 bridge using the EXACT pinned Sloop input HAL.

    This intentionally changes shared input/LED scanning, so unlike the
    UI-only candidate it may NOT be shipped without special physical
    recovery + RAM/XIP audit. An ISR must own *both* column IO and keys:
    running a foreground key scan alongside an LED timer would conflict
    over the same 74HC595 and key matrix.
    """
    old='''#define FM1_INPUT_IDLE() bb_audio_service()
#include "fm1_input.h"
#include "fm1_adc.h"'''
    new='''/* B147 EXPERIMENT ONLY: TIMER5 IRQ owns the 74HC595 matrix; never
 * drive columns from a second foreground routine while IRQ is active.
 * The pinned Sloop input HAL already supplies fm1_input_tick(). */
#define FM1_INPUT_IDLE() bb_audio_service()
#define fm1_in bb145_irq_in
#define fm1_led bb145_irq_led
/* The column/keyboard scanner and its helper callgraph must execute
 * from fast RAM during flash XIP disruption; objdump audit mandatory. */
/* B147: IRQ-only tick in SRAM, shared GPIO/key helpers ALWAYS_INLINE.
 * B146 proved that putting shared helpers in fast RAM causes a different
 * linker STOP: flash-resident fm1_input_scan calls fm1__led_lines in RAM.
 * Force helpers into BOTH callers rather than using a flash->RAM call.
 * This preserves boot recovery and the Timer5-unavailable polled fallback.
 * Only the tick body is explicitly placed in .ram_text.
 * Header/source checksum and linker ELF guards remain mandatory.
 * LINK FEASIBILITY ONLY: no NOR/XIP, IRQ ownership or timing approval. */
/* Keep the timer scanner as a real, inspectable out-of-line function.
 * Otherwise -Os may inline it into the interrupt and garbage-collect
 * its named symbol, making the ELF gate ambiguous. */
#define BB147_FAST_FN __attribute__((section(".ram_text"),noinline,used))
#define BB147_INLINE_FN __attribute__((always_inline))
#define BB147_RAM_TABLE __attribute__((section(".data")))
static void fm1__led_lines(uint32_t) BB147_INLINE_FN;
static void fm1__sr_bit(uint32_t,uint32_t) BB147_INLINE_FN;
static void fm1__sr_latch(void) BB147_INLINE_FN;
static void fm1__sr_word(uint32_t) BB147_INLINE_FN;
static uint32_t fm1__rows(void) BB147_INLINE_FN;
static void fm1__key(uint32_t,uint32_t) BB147_INLINE_FN;
static void fm1__keys(uint32_t) BB147_INLINE_FN;
static void fm1__frame(void) BB147_INLINE_FN;
static void fm1_input_tick(void) BB147_FAST_FN;
/* Exact array dimensions of pinned Sloop HAL d691ba7. These
 * redeclarations keep the ISR read-only lookup tables in SRAM. */
static const int8_t FM1_KEYMAP[6][11] BB147_RAM_TABLE;
static const uint8_t FM1_ENC[7][4] BB147_RAM_TABLE;
static const int8_t FM1_LED_PORT[6] BB147_RAM_TABLE;
static const uint8_t FM1_LED_BIT[6] BB147_RAM_TABLE;
#include "fm1_input.h"
#undef BB147_FAST_FN
#undef BB147_INLINE_FN
#undef BB147_RAM_TABLE
#undef fm1_in
#undef fm1_led
static volatile __typeof__(bb145_irq_in) fm1_in; /* stable foreground view */
static uint8_t fm1_led[FM1_NCOL];               /* foreground LED staging */
static uint8_t bb145_t5_running;
static void bb145_stage_led_key(uint32_t id,int on)
{
    uint32_t p,r;
    if(id>=FM1_NKEY)return;
    for(p=0u;p<FM1_NCOL;p++)for(r=1u;r<5u;r++)
        if(FM1_KEYMAP[r][p]==(int8_t)id){
            if(on)fm1_led[p]|=(uint8_t)(1u<<r);
            else fm1_led[p]&=(uint8_t)~(1u<<r);
        }
}
#define fm1_led_key bb145_stage_led_key
#include "fm1_timer.h"
static __attribute__((section(".ram_text"),interrupt(""))) void bb145_timer5_irq(void)
{
    fm1_timer5_ack();
    fm1_input_tick(); /* exactly one pin/keyboard scanner */
}
static void bb145_timer5_begin(void)
{
    /* A firmware or another HAL already owning TIMER5 is a hard stop.
     * This prototype has NO approved NOR/OTA isolation yet. */
    if(FM1_T5_CON & 0x0001u)return;
    fm1_timer5_start(bb145_timer5_irq,5u);
    bb145_t5_running=1u;
    fm1_irq_enable_all();
}
static void bb145_led_publish(void)
{
    uint32_t i;
    /* Never let the ISR observe the old clear-then-fill LED frame. */
    __asm__ volatile("cli" ::: "memory");
    for(i=0u;i<FM1_NCOL;i++)bb145_irq_led[i]=fm1_led[i];
    __asm__ volatile("csync\\n\\tsti" ::: "memory");
}
#include "fm1_adc.h"'''
    source=once(source,old,new,"replace combined scan HAL with ISR/foreground split")
    beginning=source.index("static void bb64_input_scan(void)")
    ending=source.index("\nstatic void bb65_stop_note(",beginning)
    body=source[beginning:ending]
    need(body.count("fm1__sr_word(")==1
         and body.count("fm1__frame();")==1
         and body.count("fm1__keys(p);")==1,
         "old LED/key scan has unexpected hardware ownership")
    replacement='''/* B147: atomic snapshot of timer-derived note/button/encoder state.
 * UI code continues to consume the original fm1_in struct unchanged.
 * Only raw matrix scanning moves into the TIMER5 ISR. */
static void bb64_input_scan(void)
{
    uint32_t e;
    if(!bb145_t5_running)fm1_input_scan(); /* fail-closed boot fallback */
    __asm__ volatile("cli" ::: "memory");
    fm1_in.notes=bb145_irq_in.notes;
    fm1_in.buttons=bb145_irq_in.buttons;
    fm1_in.pressed|=bb145_irq_in.pressed;
    fm1_in.released|=bb145_irq_in.released;
    fm1_in.notes_pressed|=bb145_irq_in.notes_pressed;
    bb145_irq_in.pressed=0u;
    bb145_irq_in.released=0u;
    bb145_irq_in.notes_pressed=0u;
    for(e=0u;e<FM1_NENC;e++){
        int32_t v=(int32_t)fm1_in.enc_steps[e]+(int32_t)bb145_irq_in.enc_steps[e];
        if(v>32767)v=32767;
        if(v<(-32768))v=(-32768);
        fm1_in.enc_steps[e]=(int16_t)v;
        bb145_irq_in.enc_steps[e]=0;
    }
    __asm__ volatile("csync\\n\\tsti" ::: "memory");
}
'''
    source=source[:beginning]+replacement+source[ending:]
    source=once(source,
                "        bb430_set_leds();\n        bb903_ui_service(notes);",
                "        bb430_set_leds();\n        bb145_led_publish();\n        bb903_ui_service(notes);",
                "atomic LED frame publication in foreground")
    # Original boot recovery is sampled BEFORE TIMER5 is started.  The
    # polled HAL now writes bb145_irq_in, not foreground fm1_in; preserve
    # exact OCT-DOWN-only recovery gesture on the original 500ms window.
    boot_original='''        if ((fm1_in.buttons & (1u<<FM1_BTN_OCT_DOWN)) &&
            !(fm1_in.buttons & (1u<<FM1_BTN_OCT_UP))) seen++;'''
    boot_retarget='''        if ((bb145_irq_in.buttons & (1u<<FM1_BTN_OCT_DOWN)) &&
            !(bb145_irq_in.buttons & (1u<<FM1_BTN_OCT_UP))) seen++;'''
    source=once(source,boot_original,boot_retarget,
                "original boot recovery uses polled IRQ-owned key state")
    source=once(source,
                "    bb_audio_init();\n    normal_loop();",
                "    bb_audio_init();\n    bb145_timer5_begin();\n    normal_loop();",
                "start owned Timer5 after boot recovery check and audio")
    need(source.count("bb145_timer5_begin();")==1
         and source.count("bb145_led_publish();")==1
         and source.count("fm1_input_tick();")==1
         # The B147 fast-RAM *declaration* is expected once, but the
         # original foreground column-drive call must be absent.
         and source.count("static void fm1__sr_word(uint32_t) BB147_INLINE_FN;")==1
         and source.count("fm1__sr_word(")==1,
         "second GPIO column scanner or missing timer bridge")
    # All save/load/NOR/USB code is kept byte-for-byte; this is a compile
    # experiment, not permission to run IRQs during flash operations.
    return source


def variants(source,which):
    need(which in VARIANTS,"unknown variant")
    if which in ("ui","combined"):
        source=source_with_ui(source)
    if which in ("irq","combined"):
        source=source_with_irq(source)
    return source


def protected_functions(original,new,which):
    """Non-theme music rendering, waveform/editing, audio and USB unchanged."""
    excluded={"bb64_input_scan","normal_loop"} if which in ("irq","combined") else set()
    excluded|={"bb430_render_seq","bb65_render_seq","bb52_render"} if which in ("ui","combined") else set()
    check=0
    for name in audit.PROTECTED:
        if name in excluded:continue
        need(audit.function_source(original,name)==audit.function_source(new,name),
             "unexpected change to protected "+name)
        check+=1
    for value in ("b126_usb_service()","b124_drum_boot_mount()"):
        need(original.count(value)==new.count(value),
             "writer/boot callsite count changed "+value)
    if which in ("ui","combined"):
        for name in ("bb430_render_seq","bb65_render_seq","bb52_render"):
            old=audit.function_source(original,name)
            latest=audit.function_source(new,name)
            need(latest==old.replace("bb903_rect(px,sy,0,0,240,5,BB_GREEN);",
                                     "bb903_rect(px,sy,0,0,240,5,BB40_ORANGE);",1),
                 "musical sequencer renderer changed beyond header color")
    return check


def verified_parent():
    meta,base=parent.validated_baseline()
    generated=parent.variant_source(base,"combined")
    for file in ("Beta138_combined_Link_Review.json",
                 "B138_FM816_combined_REVIEW_ONLY_DO_NOT_FLASH.c",
                 "StageBK9_FM808_APP_LINK_ONLY.bin"):
        need((B138/file).is_file() and not (B138/file).is_symlink(),
             "missing owner-linked Beta138 combined review "+file)
    report=json.loads((B138/"Beta138_combined_Link_Review.json").read_text())
    need(report.get("format")=="BETA138 FM816 MPC UI REVIEW ONLY"
         and report.get("firmware_identity")=="FM-1_816"
         and report.get("flash_approved") is False
         and report.get("device_access") is False
         and report.get("native_app_bytes")==344784
         and report.get("static_ram_free")==11184
         and report.get("lcd_buffer_bytes")==15360
         and report.get("native_sha256")==EXPECTED_B138_NATIVE
         and report.get("baseline_native_sha256")==meta["native_sha256"]
         and parent.sha((B138/"StageBK9_FM808_APP_LINK_ONLY.bin").read_bytes())
               ==EXPECTED_B138_NATIVE
         and (B138/"B138_FM816_combined_REVIEW_ONLY_DO_NOT_FLASH.c").read_bytes()
               ==generated.encode()
         and report.get("source_sha256")==parent.sha(generated.encode()),
         "owner B138 source/bin/report provenance changed")
    return meta,report,generated


def _pin_hal():
    """No assumption that a newer SDK is drop-in compatible."""
    import subprocess
    dep=ROOT/"hardware/ac791n/.deps/sloop-fm1"
    paths=(dep/"firmware/hal/fm1_input.h",
           dep/"firmware/hal/fm1_timer.h",
           dep/"firmware/hal/fm1_irq.h")
    need(all(p.is_file() and not p.is_symlink() for p in paths),
         "pinned local Sloop input/timer/irq HAL missing")
    got=subprocess.run(["git","-C",str(dep),"rev-parse","HEAD"],
                       capture_output=True,text=True,check=False,timeout=8)
    need(got.returncode==0 and got.stdout.strip()
         =="d691ba7b2d922f1a1f41a3622cffe29ce41c5506",
         "Sloop HAL no longer pinned to original FM816 build")
    # The git HEAD pin alone does not detect edited tracked HAL files.
    # An altered scanner or timer header must fail before source generation.
    scanned=("fm1_input.h","fm1_timer.h","fm1_irq.h",
             "fm1_time.h","fm1_gpio.h","fm1_cc.h")
    dirty=subprocess.run(
        ["git","-C",str(dep),"status","--porcelain","--",
         *(str(Path("firmware/hal")/p) for p in scanned)],
        capture_output=True,text=True,check=False,timeout=8)
    need(dirty.returncode==0 and not dirty.stdout.strip(),
         "pinned Sloop scanner/time/irq HAL has local modifications")
    h,t,i=[p.read_text() for p in paths]
    for word in ("static void fm1_input_tick(void)",
                 "static void fm1__led_lines(uint32_t rowmask)",
                 "static void fm1__sr_bit(uint32_t w, uint32_t i)",
                 "static void fm1__sr_latch(void)",
                 "static void fm1__sr_word(uint32_t w)",
                 "static uint32_t fm1__rows(void)",
                 "static void fm1__key(uint32_t id, uint32_t closed)",
                 "static void fm1__keys(uint32_t p)",
                 "static void fm1__frame(void)",
                 "static const int8_t FM1_KEYMAP[6][FM1_NCOL]",
                 "static const uint8_t FM1_ENC[FM1_NENC][4]",
                 "static const int8_t FM1_LED_PORT[6]",
                 "static const uint8_t FM1_LED_BIT[6]",
                 "static volatile struct {","static uint8_t fm1_led[FM1_NCOL]",
                 "fm1__frame();"):
        need(word in h,"expected pinned input HAL scan source missing "+word)
    for word in ("#define FM1_T5_CON","fm1_timer5_start(",
                 "fm1_timer5_ack()","FM1_IRQ_TIMER5"):
        need(word in (t+i),"Sloop TIMER5 IRQ HAL lacks required anchor "+word)


def review_output_dir(which, candidate):
    """Content-address each generated C revision; never reuse stale B147 source.

    Old, unversioned Beta147 evidence remains untouched in DEST/which.
    A repeated run of identical source uses the same path and still goes
    through parent.safe_write, which refuses differing content.
    """
    need(which in VARIANTS, "invalid review variant")
    digest=parent.sha(candidate.encode("utf-8"))
    need(re.fullmatch(r"[0-9a-f]{64}",digest) is not None,
         "invalid review source digest")
    return DEST/which/("source-"+digest)


def build(which,link=False):
    import beta126_fm816_drum_writer as original
    import stagebk9_factory_free as linker
    import build_beta01 as tool
    from beta135_fm816_linked_symbols import parse_sections,parse_symbols

    base,b138,source=verified_parent()
    if which in ("irq","combined"): _pin_hal()
    candidate=variants(source,which)
    kept=protected_functions(source,candidate,which)
    out=review_output_dir(which,candidate)
    need(not any(p.is_symlink() for p in (DEST,DEST/which,out)),
         "unsafe output directory or revision parent")
    out.mkdir(parents=True,exist_ok=True)
    cfile=out/SOURCE_TEMPLATE.format(variant=which)
    parent.safe_write(cfile,candidate.encode())
    report={
        "identity":"FM-1_816","variant":which,
        "baseline_fm816_native_sha256":base["native_sha256"],
        "parent_beta138_native_sha256":b138["native_sha256"],
        "source_sha256":parent.sha(candidate.encode()),
        "protected_functions_byte_exact":kept,
        "sample_waveform_and_all_project_audio_code_preserved":True,
        "static_ram_baseline_beta138":b138["static_ram_free"],
        "app_baseline_beta138":b138["native_app_bytes"],
        "strip_double_rgb565_buffer_bytes":15360,
        "timer_irq_compile_only":which in ("irq","combined"),
        "hardware_permission":False,
        "flash_approved":False,"device_access":False,"physical_writes":False,
        "status":"B147 SOURCE ONLY; REVIEW ONLY; NOT FLASH APPROVED"
    }
    if link:
        digest=original.previous.stage_fm812_validator(ROOT,out,candidate)
        need(digest==base.get("DX7_Bass_validator_sha256"),
             "original FM816 DX7/Bass validator changed")
        build_info={}
        linker.actual_link(ROOT,out,cfile,build_info)
        need(build_info.get("result")=="JIELI LINK PASS — REVIEW ONLY — NO FLASH",
             "native linker failed original review gate")
        binary=(out/original.LINKED).read_bytes()
        need(parent.sha(binary)==build_info["linked_app_sha256"]
             and binary.count(b"FM-1_994")==2
             and binary.count(original.MARK)==1
             and binary.count(original.previous.BRIDGE_MARK)==1,
             "native binary identity or device sound services changed")
        elf=out/"StageBK9_FM808_REVIEW_ONLY.elf"
        sec=parse_sections(tool.tc("common/bin/objdump","-h",elf))
        syms=parse_symbols(tool.tc("common/bin/objdump","-t",elf))
        strip=[x for x in syms if x["symbol"]=="bb903_strip"]
        need(len(strip)==1 and strip[0]["bytes"]==15360,
             "double RGB565 buffer geometry changed")
        free=build_info.get("ram_remaining")
        gap=original.BASE-original.APP-len(binary)
        need(type(free) is int and free>=3072 and gap>=4096,
             "native code/static RAM safety reserve failed")
        if which in ("irq","combined"):
            t5=[x for x in syms if x["symbol"]=="bb145_timer5_irq"]
            need(len(t5)==1 and t5[0]["section"]==".ram_text",
                 "Timer5 interrupt was not linked into FAST RAM")
            # Shared helpers must be inlined into BOTH foreground polling
            # and RAM IRQ tick. No shared helper may survive as an out-of-line
            # symbol that could cause the B146 cross-section relocation.
            tick=[x for x in syms if x["symbol"]=="fm1_input_tick"]
            need(len(tick)==1,
                 "required TIMER5 scanner must be one emitted symbol; "
                 "found "+str([(x["section"],x["vma"],x["bytes"])
                               for x in tick]))
            need(tick[0]["section"]==".ram_text",
                 "TIMER5 scanner in wrong ELF section: "+
                 tick[0]["section"]+" at "+tick[0]["vma"])
            for symbol in ("fm1__frame","fm1__keys","fm1__key",
                           "fm1__sr_word","fm1__sr_bit","fm1__sr_latch",
                           "fm1__led_lines","fm1__rows"):
                hits=[x for x in syms if x["symbol"]==symbol]
                need(not hits,"shared input helper not fully inlined: "+symbol)
            # Complete transitive disassembly analysis remains a future gate.
            # Even a PASS here does NOT establish the ISR is XIP-safe.
            for symbol in ("FM1_KEYMAP","FM1_ENC","FM1_LED_PORT","FM1_LED_BIT"):
                hits=[x for x in syms if x["symbol"]==symbol]
                need(all(x["section"] in (".data",".bss",".ram_text")
                         for x in hits),
                     "ISR input table may access XIP flash: "+symbol)
            need(sec.get(".ram_text",{}).get("bytes",0)<=24576,
                 "Timer5 scanner exceeded FM816 fast RAM limit")
            # A linked section check cannot establish transitive callgraph
            # safety, IRQ stack use, source-IRQ ownership or NOR/OTA isolation.
            # This candidate remains strictly NOT FLASH APPROVED.
        report.update(
            status="B147 JIELI LINK PASS; NOT SAFE TO FLASH; XIP/IRQ AUDIT OPEN",
            linked_native_bytes=len(binary),
            delta_native_vs_beta138=len(binary)-b138["native_app_bytes"],
            free_static_ram=free,
            delta_free_ram_vs_beta138=free-b138["static_ram_free"],
            gap_to_BBD1=gap,
            sections={k:v["bytes"] for k,v in sec.items()},
            native_sha256=parent.sha(binary))
    target=out/("Beta147_"+which+("_Link" if link else "_Source")+"_Review.json")
    parent.safe_write(target,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode())
    return report,target


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    group=ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--source-only",action="store_true")
    group.add_argument("--link-review",action="store_true")
    ap.add_argument("--variant",choices=(*VARIANTS,"all"),default="all")
    a=ap.parse_args(argv)
    try:
        for which in VARIANTS if a.variant=="all" else (a.variant,):
            result,path=build(which,link=a.link_review)
            print("PASS B147",which,result["status"])
            if a.link_review:
                print("  Native bytes:",result["linked_native_bytes"],
                      "delta vs B138:",result["delta_native_vs_beta138"])
                print("  Free static RAM:",result["free_static_ram"],
                      "delta vs B138:",result["delta_free_ram_vs_beta138"])
                print("  App gap:",result["gap_to_BBD1"])
            print("  REVIEW:",path.relative_to(ROOT))
        print("NO USB / NO MIDI / NO NOR / NO FWSC / NO FLASH")
        return 0
    except (parent.Stop,RuntimeError,ValueError,KeyError,
            ImportError,OSError) as e:
        print("STOP:",e,file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
