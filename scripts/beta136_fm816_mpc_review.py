#!/usr/bin/env python3
"""FM816 MPC-style display theme and LCD-buffer A/B native-link experiments.

OFFLINE / REVIEW ONLY. This tool does not package FWSC, access USB/MIDI, NOR,
M-UPGRADE, or alter the owner-tested FM816 firmware. It patches isolated copies
of a previously verified generated FM816 source, and (only with --link-review)
invokes the existing pinned Mac JieLi linker independently for each variant.

Variant "theme": simple high-contrast Home list, muted secondary palette.
Variant "strip": 16-row DOUBLE RGB565 buffers with 10->15 dirty-mask remap.
Variant "combined": both, to measure the real interaction of changes.

DO NOT FLASH any files produced under the beta136 experiment directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "hardware/ac791n/build/beta126_fm816_live_drum_review"
DEST = ROOT / "hardware/ac791n/build/beta138_fm816_mpc_ui_review"
VARIANTS = ("theme", "strip", "combined")
EXPECTED_VERSION = "FM-1_816"
SCREEN_W = 240
SCREEN_H = 240
LEGACY_STRIP_H = 24
PROTOTYPE_STRIP_H = 16
LEGACY_STRIPS = 10
PROTOTYPE_STRIPS = 15
OLD_MASK_FULL = 0x03ff
OLD_MASK_WAVE = 0x003c
OLD_MASK_STATUS = 0x0200
BASE_SOURCE = "BBOY_Beta126_FM816_Drum_Transport_Source.c"
BASE_NATIVE = "StageBK9_FM808_APP_LINK_ONLY.bin"
BASE_ELF = "StageBK9_FM808_REVIEW_ONLY.elf"
BASE_REPORT = "Beta126_FM816_Experimental_Drum_Writer_Review.json"

class Stop(RuntimeError):
    pass

def need(ok, reason):
    if not ok:
        raise Stop("STOP FM816 MPC UI review: " + reason)

def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

def replace_once(src: str, before: str, after: str, label: str) -> str:
    need(src.count(before) == 1, label + " source anchor missing or ambiguous")
    return src.replace(before, after, 1)

def dirty_mask_for_geometry(old_mask: int, old_height=24, new_height=16) -> int:
    """Conservative coverage mapping for original 24px strip invalidations."""
    need(type(old_mask) is int and 0 <= old_mask <= OLD_MASK_FULL,
         "legacy dirty mask out of range")
    need(SCREEN_H % old_height == SCREEN_H % new_height == 0,
         "invalid strip geometry")
    result = 0
    for old in range(SCREEN_H // old_height):
        if old_mask & (1 << old):
            top = old * old_height
            bottom = top + old_height - 1
            for new in range(top // new_height, bottom // new_height + 1):
                result |= 1 << new
    return result

def _home_function(src: str):
    start = "static void bb430_render_home(uint16_t *px,uint32_t sy)\n{"
    end = "\nstatic void bb430_render_synth("
    need(src.count(start) == 1 and src.count(end) == 1,
         "cannot identify exact FM816 Home renderer")
    a = src.index(start)
    b = src.index(end, a)
    body = src[a:b]
    need(body.count('bb903_text(px,sy,8,228,') == 1
         and body.count('bb430_box(') == 5
         and body.count("bb64_batt_valid") == 1,
         "Home renderer has unexpected live status/battery/card contract")
    return a,b,body

def theme_source(src: str) -> str:
    """Text Home and subdued secondary colours; all edit/seq pages remain."""
    a,b,home = _home_function(src)
    # Keep the ORIGINAL live RAM/flash LOAD and battery footer, verbatim.
    footer = home[home.index("    bb903_text(px,sy,8,228,"):]
    need(footer.rstrip().endswith("}")
         and "bb71_status" in footer
         and "bb64_batt_bars" in footer
         and 'bb903_rect(px,sy,196,212,30,1,BB_DIM)' in footer,
         "save/load/battery footer not preserved")
    lean = '''static void bb430_render_home(uint16_t *px,uint32_t sy)
{
    /* B136: low-ink MPC-style Home. Do not alter selection/transport logic. */
    static const char *const label[5]={"SAMPLES","SYNTH","BASS","DRUM KIT","MIXER"};
    static const char *const detail[5]={"A / B / C","128 FM","MONO FM","16 PADS","6 CHANNELS"};
    char bpm[4];
    uint32_t i,y;
    bb40_num3(bpm,(uint32_t)bb430_bpm);
    bb903_rect(px,sy,0,0,240,3,BB40_ORANGE);
    bb903_text(px,sy,8,10,"B-BOY // THE CRATE",BB_WHITE,1);
    bb903_text(px,sy,159,10,bpm,BB_WHITE,1);
    bb903_text(px,sy,188,10,bb430_seq_running?"PLAY":"STOP",
               bb430_seq_running?BB_GREEN:BB_DIM,1);
    bb903_rect(px,sy,6,27,228,1,BB_DIM);
    for(i=0u;i<5u;i++){
        uint16_t textcol=(bb430_home_sel==i)?BB_WHITE:BB_DIM;
        y=36u+i*34u;
        if(bb430_home_sel==i){
            bb903_rect(px,sy,5,(int32_t)y-5,230,29,BB430_DARK);
            bb903_rect(px,sy,5,(int32_t)y-5,3,29,BB40_ORANGE);
            bb903_text(px,sy,11,(int32_t)y,">",BB40_ORANGE,2u);
        }
        bb903_text(px,sy,28,(int32_t)y,label[i],textcol,2u);
        bb903_text(px,sy,145,(int32_t)y+5,detail[i],textcol,1u);
    }
    bb903_text(px,sy,8,207,"TURN SELECT / SEL ENTER",BB_DIM,1);
'''
    src = src[:a] + lean + footer + src[b:]
    # Preserve meaningful orange, red, yellow, green status/waveform accents.
    # Secondary hues become neutrals, including outside Home. RGB565 stays.
    for before,after in (
        ("#define BB40_PINK 0xF81Fu", "#define BB40_PINK 0xBDF7u"),
        ("#define BB430_BLUE 0x3D1Du", "#define BB430_BLUE 0x8410u"),
        ("#define BB430_GOLD 0xFD04u", "#define BB430_GOLD 0xBDF7u"),
        ("#define BB_CYAN   0x07FFu", "#define BB_CYAN   0xC618u"),
    ):
        src = replace_once(src,before,after,"subdued palette "+before)
    need(src.count("B136: low-ink MPC-style Home") == 1
         and 'bb430_home_controls(void)' in src
         and 'bb430_render_seq(uint16_t *px' in src
         and 'bb903_wave_cache_step(void)' in src,
         "essential navigation/seq/wave render source missing")
    return src

def strip_source(src: str) -> str:
    """Keep RGB565 DMA and double buffering; only reduce height to 16px.

    All old 10-strip invalidation callsites retain their old masks. The single
    bb903_mark() dispatcher remaps their pixel regions to the 15 new strips.
    Internal direct dirty-mask TESTS (not mark calls) use NEW physical masks.
    """
    for old,new in (
        ("#define BB903_STRIP_H 24u", "#define BB903_STRIP_H 16u"),
        ("#define BB903_STRIPS 10u", "#define BB903_STRIPS 15u"),
        ('"DOUBLE 240X24 RGB565"', '"DOUBLE 240X16 RGB565"'),
    ):
        src = replace_once(src,old,new,"LCD strip geometry "+old)
    insertion = (
        "#define BB903_WAVE_CHUNK 8u\n"
        "#define BB136_WAVE_PHYSICAL_MASK 0x01F8u /* old strips 2..5 => new 3..8 */\n"
        "#define BB136_STATUS_PHYSICAL_MASK 0x6000u /* old strip 9 => new 13..14 */"
    )
    src = replace_once(src,"#define BB903_WAVE_CHUNK 8u",insertion,
                       "post-remap physical masks")
    # The pinned generated FM816 C can retain the historical nested C
    # compound-block spelling {{ ... }}. Both forms are legal, and we only
    # accept the exact old assignment (not an arbitrary implementation).
    old_mark = re.compile(
        r"static void bb903_mark\(uint16_t mask\)\s*"
        r"(?:\{\s*bb903_dirty_mask\s*\|=\s*mask;\s*\}"
        r"|\{\{\s*bb903_dirty_mask\s*\|=\s*mask;\s*\}\})"
    )
    replacement = '''/* B136: old 24-row logical invalidations -> 16-row physical strips.
 * Retain exact old pixel coverage; no redraw information is discarded. */
static uint16_t bb136_map_dirty(uint16_t old_mask)
{
    uint32_t i,j,top,end;
    uint16_t mapped=0u;
    for(i=0u;i<10u;i++)if(old_mask&(1u<<i)){
        top=i*24u; end=(top+23u)/16u;
        for(j=top/16u;j<=end;j++)mapped|=(uint16_t)(1u<<j);
    }
    return mapped;
}
static void bb903_mark(uint16_t mask) { bb903_dirty_mask |= bb136_map_dirty(mask); }'''
    src,n=old_mark.subn(replacement,src,count=1)
    need(n == 1 and not old_mark.search(src),
         "exact current bb903_mark dirty-dispatch anchor missing")
    # These checks inspect the NEW physical bitmap and must not use old masks.
    for old,new in (
        ("bb903_dirty_mask&BB903_WAVE_MASK",
         "bb903_dirty_mask&BB136_WAVE_PHYSICAL_MASK"),
        ("bb903_dirty_mask&~BB903_WAVE_MASK",
         "bb903_dirty_mask&~BB136_WAVE_PHYSICAL_MASK"),
        ("bb903_dirty_mask&BB903_STATUS_MASK",
         "bb903_dirty_mask&BB136_STATUS_PHYSICAL_MASK"),
        ("bb903_prepared_strip==9u",
         "bb903_prepared_strip>=13u"),
    ):
        need(src.count(old) >= 1, "LCD internal physical-mask anchor missing "+old)
        src=src.replace(old,new)
    # B138: FM peak footer spans rows 220..226, i.e. BOTH physical
    # 16-row strips 13 and 14. The old 24-row renderer acknowledged on
    # strip 9 (the final one); move ACK to the FINAL physical strip.
    # Otherwise the next peak update can be accepted while DMA still
    # has part of the old footer pending.
    src=replace_once(
        src, "if(sy==9u*BB903_STRIP_H){",
        "if(sy==(BB903_STRIPS-1u)*BB903_STRIP_H){",
        "FM peak footer redraw ACK uses last physical strip")
    need("bb903_dirty_mask&BB903_" not in src
         and "bb903_prepared_strip==9u" not in src
         and "if(sy==9u*BB903_STRIP_H)" not in src
         and src.count("bb136_map_dirty") == 2
         and "lcd_blit(0u,bb903_prepared_strip*BB903_STRIP_H" in src,
         "untranslated display DMA/dirty mask dependency remains")
    need(dirty_mask_for_geometry(OLD_MASK_FULL) == 0x7fff
         and dirty_mask_for_geometry(OLD_MASK_WAVE) == 0x1f8
         and dirty_mask_for_geometry(OLD_MASK_STATUS) == 0x6000,
         "16-strip geometry did not preserve all original dirty pixel rows")
    return src

def variant_source(source: str, which: str) -> str:
    need(which in VARIANTS, "unknown variant")
    if which in ("theme","combined"):
        source=theme_source(source)
    if which in ("strip","combined"):
        source=strip_source(source)
    return source

def validated_baseline(base=BASE):
    from beta135_fm816_linked_symbols import verify_provenance
    base=Path(base)
    meta=verify_provenance(base/BASE_REPORT,base/BASE_NATIVE,base/BASE_ELF)
    need(meta.get("firmware_identity")==EXPECTED_VERSION,
         "not a known FM816 native link")
    sourcefile=base/BASE_SOURCE
    need(sourcefile.is_file() and not sourcefile.is_symlink(),
         "missing or unsafe pinned native FM816 C")
    source=sourcefile.read_bytes()
    need(sha(source)==meta.get("source_sha256"),
         "generated FM816 source SHA256 does not match native link report")
    need(b"b126_usb_service()" in source
         and b"bb903_render_strip" in source
         and b"b124_drum_boot_mount()" in source,
         "required live FM816 USB/drum/LCD source missing")
    return meta,source.decode("utf-8")

def safe_write(path: Path, body: bytes):
    need(not path.is_symlink() and path.parent.is_dir()
         and not path.parent.is_symlink(), "unsafe output location "+str(path))
    if path.exists():
        need(path.is_file() and path.read_bytes() == body,
             "refusing to overwrite differing previous review file "+str(path))
    else:
        with path.open("xb") as f:
            f.write(body)

def build_variant(root, source, which, baseline, link=False):
    import beta126_fm816_drum_writer as original
    target=DEST/which
    folder=root/target.relative_to(ROOT) if root != ROOT else target
    need(not folder.is_symlink(),"unsafe variant review directory")
    folder.mkdir(parents=True,exist_ok=True)
    srcfile=folder/("B138_FM816_"+which+"_REVIEW_ONLY_DO_NOT_FLASH.c")
    raw=variant_source(source,which).encode("utf-8")
    safe_write(srcfile,raw)
    result={
        "firmware_identity":EXPECTED_VERSION, "variant":which,
        "baseline_native_sha256":baseline["native_sha256"],
        "baseline_native_bytes":baseline["native_app_bytes"],
        "baseline_static_ram_free":baseline["ram_remaining"],
        "source_sha256":sha(raw),
        "status":"SOURCE-ONLY REVIEW; NOT FLASH APPROVED",
        "flash_approved":False,"device_access":False,"physical_writes":False,
        "format":"BETA138 FM816 MPC UI REVIEW ONLY",
        "expected_ui_audio_functionality":"original project, ABC, DX7/Bass, "
          "16 drum pads, waves/chops, sequencers, FX, USB and all storage unchanged",
    }
    if link:
        # The FM816 baseline stages a SHA-verified generated DX7/Bass
        # C include beside its source. Isolated variants must stage the
        # SAME authenticated file; do not substitute an arbitrary copy.
        validator_sha = original.previous.stage_fm812_validator(
            root, folder, raw.decode("utf-8"))
        need(validator_sha == baseline.get("DX7_Bass_validator_sha256"),
             "FM812 generated validator differs from native FM816 baseline")
        import stagebk9_factory_free as linker
        metadata={}
        linker.actual_link(root,folder,srcfile,metadata)
        need(metadata.get("result")=="JIELI LINK PASS — REVIEW ONLY — NO FLASH",
             "candidate JieLi linker did not return reviewed state")
        linked=(folder/original.LINKED).read_bytes()
        # StageBK9 uses same filename for independently built ELF/bin in each dir.
        need(sha(linked)==metadata.get("linked_app_sha256"),
             "candidate native app content/hash mismatch")
        need(linked.count(b"FM-1_994")==2 and linked.count(original.MARK)==1
             and linked.count(original.previous.BRIDGE_MARK)==1,
             "candidate firmware USB/identity/drum service markers missing")
        need(len(linked) <= original.MAX_LINKED
             and metadata.get("ram_remaining",0)>=3072,
             "candidate lost FM816 mandatory code/RAM safety reserves")
        import build_beta01 as tool
        from beta135_fm816_linked_symbols import parse_sections,parse_symbols
        elf=folder/"StageBK9_FM808_REVIEW_ONLY.elf"
        sections=parse_sections(tool.tc("common/bin/objdump","-h",elf))
        symbols=parse_symbols(tool.tc("common/bin/objdump","-t",elf))
        strip=[x for x in symbols if x["symbol"]=="bb903_strip"]
        need(len(strip)==1,"linked LCD buffer symbol missing/ambiguous")
        expected=23040 if which=="theme" else 15360
        need(strip[0]["bytes"]==expected,
             "compiled display buffer geometry does not match source")
        app_margin=original.BASE-original.APP-len(linked)
        need(app_margin >=4096, "candidate code-to-BBD1 gap below minimum")
        result.update(
            status="MAC JIELI UI EXPERIMENT LINKED; REVIEW ONLY; DO NOT FLASH",
            native_app_bytes=len(linked),
            static_ram_free=metadata["ram_remaining"],
            app_to_BBD1_gap=app_margin,
            delta_native_bytes=len(linked)-baseline["native_app_bytes"],
            delta_free_static_ram=metadata["ram_remaining"]-baseline["ram_remaining"],
            elf_sections={k:v["bytes"] for k,v in sections.items()},
            lcd_buffer_bytes=strip[0]["bytes"],
            native_sha256=sha(linked))
    report=folder/("Beta138_"+which+("_Link_Review.json" if link else "_Source_Review.json"))
    safe_write(report,(json.dumps(result,indent=2,sort_keys=True)+"\n").encode())
    return result,srcfile,report

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source-only",action="store_true")
    mode.add_argument("--link-review",action="store_true")
    parser.add_argument("--variant",choices=(*VARIANTS,"all"),default="all")
    args=parser.parse_args(argv)
    try:
        meta,source=validated_baseline()
        sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
        for which in VARIANTS if args.variant=="all" else (args.variant,):
            result,srcfile,report=build_variant(
                ROOT,source,which,meta,link=args.link_review)
            print("PASS B138",which,result["status"])
            if args.link_review:
                print("  Native:",result["native_app_bytes"],"delta:",
                      result["delta_native_bytes"],"bytes")
                print("  Free RAM:",result["static_ram_free"],"delta:",
                      result["delta_free_static_ram"],"bytes")
                print("  LCD buffers:",result["lcd_buffer_bytes"],"bytes")
            print("  REVIEW:",report.relative_to(ROOT))
        print("NO USB / NO MIDI / NO NOR / NO FWSC / NO FLASH")
        return 0
    except (Stop,ImportError,OSError,ValueError,KeyError,RuntimeError) as e:
        print("STOP:",e,file=sys.stderr)
        return 1

if __name__=="__main__":
    raise SystemExit(main())
