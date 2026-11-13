#!/usr/bin/env python3
"""Beta141: first FM816 narrow LCD transport REVIEW-ONLY native-link prototype.

Scope: single auditable Home PLAY/STOP caption. Every other page/redraw
retains Beta138's FULL-WIDTH 16-row double-buffer SPI1 DMA transfer.
NEVER FLASH: no FWSC, USB/MIDI/NOR/OTA/M-UPGRADE, no device connection.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta136_fm816_mpc_review as parent
import beta138_fm816_led_lcd_audit as audit

B138=ROOT/"hardware/ac791n/build/beta138_fm816_mpc_ui_review/combined"
OUT=ROOT/"hardware/ac791n/build/beta141_fm816_narrow_home_review"
PINNED_B138_NATIVE="220c3ce6dba6512e12baaca9151b623ff9d8ceec1ccd805119b1bca84576ac14"
SRC="B141_FM816_Narrow_Home_REVIEW_ONLY_DO_NOT_FLASH.c"

def need(ok, why):
    if not ok: raise parent.Stop("STOP B141 LCD narrow review: "+why)

def replace_once(s,old,new,label):
    need(s.count(old)==1,label+" anchor missing or ambiguous")
    return s.replace(old,new,1)

def patch_narrow(source: str) -> str:
    """Patch a known-good *generated Beta138 combined* C; reject source drift."""
    need(source.count('"B-BOY // THE CRATE"')==1 and
         source.count('bb903_text(px,sy,188,10,bb430_seq_running?"PLAY":"STOP"')==1,
         "Home PLAY/STOP draw geometry not the reviewed Beta138 text")
    need(source.count('#define BB903_STRIP_H 16u')==1 and
         source.count('#define BB903_STRIPS 15u')==1 and
         source.count('bb903_strip[2][240u * BB903_STRIP_H]')==1,
         "not double buffered 16-row FM816 LCD geometry")
    original='static void bb903_mark(uint16_t mask) { bb903_dirty_mask |= bb136_map_dirty(mask); }'
    replacement='''/* B141: physical 16-row horizontal damage, full-width by default.
 * All original BB903 invalidations remain FULL-WIDTH; ONLY the explicitly
 * audited Home PLAY/STOP glyph may use x=184..239, y=0..31. */
static uint8_t bb141_left[BB903_STRIPS],bb141_right[BB903_STRIPS];
static uint8_t bb141_prepared_x,bb141_prepared_w;
static void bb141_full_physical(uint16_t bits)
{
    uint32_t i;
    for(i=0u;i<BB903_STRIPS;i++)if(bits&(1u<<i)){
        bb141_left[i]=0u; bb141_right[i]=240u;
    }
    bb903_dirty_mask|=bits;
}
static void bb903_mark(uint16_t mask)
{
    bb141_full_physical(bb136_map_dirty(mask));
}
static void bb141_home_transport_dirty(void)
{
    /* Current Home caption text is x188..211, y10..16. Both physical
     * bands 0 and 1 are needed; never narrow if another reason requested
     * full-width. No sequencer, waveform or page-change path calls this. */
    uint32_t i;
    for(i=0u;i<2u;i++){
        uint16_t bit=(uint16_t)(1u<<i);
        if(!(bb903_dirty_mask&bit)){
            bb141_left[i]=184u; bb141_right[i]=240u;
        } else {
            if(bb141_left[i]>184u)bb141_left[i]=184u;
            bb141_right[i]=240u;
        }
        bb903_dirty_mask|=bit;
    }
}
static void bb141_pack_strip(uint32_t buf,uint32_t left,uint32_t width)
{
    uint32_t y,x; uint16_t *px=bb903_strip[buf&1u];
    /* Destination never precedes a needed source: forward copy is safe.
     * Only prepared buffer is modified; an active DMA owns the other. */
    if(left==0u && width==240u)return;
    for(y=0u;y<BB903_STRIP_H;y++)
        for(x=0u;x<width;x++)
            px[y*width+x]=px[y*240u+left+x];
}'''
    source=replace_once(source,original,replacement,"existing physical dirty dispatcher")
    # These are the only two Home transport events in current FM816.
    old='else if (bb430_page==BB430_PAGE_HOME) { bb903_mark(BB431_SEQ_HEADER_MASK); bb903_not_before='
    need(source.count(old)==2,"start/stop Home transport branch changed")
    source=source.replace(old,
             'else if (bb430_page==BB430_PAGE_HOME) { bb141_home_transport_dirty(); bb903_not_before=')
    # Rendering an already-prepared strip may be cancelled if it becomes
    # dirty again. Requeue FULL WIDTH so a newer narrow update cannot erase
    # the earlier pending full-width redraw.
    old='''            bb903_prepared=0u;
        } else {
            if (!bb903_lcd_ready()) return;
            lcd_blit(0u,bb903_prepared_strip*BB903_STRIP_H,240u,BB903_STRIP_H,bb903_strip[bb903_prepared_buf]);'''
    new='''            bb141_full_physical((uint16_t)bit); /* cancellation must not lose wider pixels */
            bb903_prepared=0u;
        } else {
            if (!bb903_lcd_ready()) return;
            lcd_blit(bb141_prepared_x,bb903_prepared_strip*BB903_STRIP_H,
                     bb141_prepared_w,BB903_STRIP_H,bb903_strip[bb903_prepared_buf]);'''
    source=replace_once(source,old,new,"prepared-strip cancel and safe DMA submit")
    old='''    bb903_dirty_mask=(uint16_t)(bb903_dirty_mask&~bit);
    bb903_render_strip(strip,buf);
    bb903_prepared_strip=(uint8_t)strip; bb903_prepared_buf=(uint8_t)buf; bb903_prepared=1u;'''
    new='''    bb903_dirty_mask=(uint16_t)(bb903_dirty_mask&~bit);
    /* A legacy direct bitmap assignment without x metadata is full-width. */
    bb141_prepared_x=bb141_left[strip];
    bb141_prepared_w=(uint8_t)(bb141_right[strip]-bb141_left[strip]);
    if(bb141_prepared_x>=240u || !bb141_prepared_w ||
       (uint32_t)bb141_prepared_x+bb141_prepared_w>240u){
        bb141_prepared_x=0u; bb141_prepared_w=240u;
    }
    bb141_left[strip]=240u;bb141_right[strip]=0u;
    bb903_render_strip(strip,buf);
    bb141_pack_strip(buf,bb141_prepared_x,bb141_prepared_w);
    bb903_prepared_strip=(uint8_t)strip; bb903_prepared_buf=(uint8_t)buf; bb903_prepared=1u;'''
    source=replace_once(source,old,new,"one-band tight packing after full renderer")
    old='''    bb903_dma_buf=0u; bb903_next_buf=0u; bb903_wave_col=0u;
    bb903_wave_target_a=0xFFFFFFFFu;'''
    new='''    bb903_dma_buf=0u; bb903_next_buf=0u; bb903_wave_col=0u;
    bb141_prepared_x=0u;bb141_prepared_w=240u;
    for(uint32_t k=0u;k<BB903_STRIPS;k++){
        bb141_left[k]=240u;bb141_right[k]=0u;
    }
    bb903_wave_target_a=0xFFFFFFFFu;'''
    source=replace_once(source,old,new,"initialise 15-band dirty rectangles")
    need(source.count("bb141_pack_strip(buf,bb141_prepared_x,bb141_prepared_w);")==1
         and source.count("bb141_home_transport_dirty();")==2
         and source.count("bb141_full_physical((uint16_t)bit)")==1
         and "lcd_blit(0u,bb903_prepared_strip*BB903_STRIP_H,240u" not in source,
         "narrow path missing a required full-width or DMA ownership gate")
    return source

def verified_parent():
    """Authenticate real FM816 native baseline AND owner-linked Beta138 parent."""
    meta,base=parent.validated_baseline()
    combined=parent.variant_source(base,"combined")
    report=B138/"Beta138_combined_Link_Review.json"
    bfile=B138/"StageBK9_FM808_APP_LINK_ONLY.bin"
    cfile=B138/"B138_FM816_combined_REVIEW_ONLY_DO_NOT_FLASH.c"
    for p in (report,bfile,cfile):
        need(p.is_file() and not p.is_symlink(), "missing pinned B138 Mac native link: "+str(p))
    review=json.loads(report.read_text())
    need(review.get("firmware_identity")=="FM-1_816"
         and review.get("format")=="BETA138 FM816 MPC UI REVIEW ONLY"
         and review.get("status")=="MAC JIELI UI EXPERIMENT LINKED; REVIEW ONLY; DO NOT FLASH"
         and review.get("flash_approved") is False and review.get("device_access") is False
         and review.get("physical_writes") is False
         and review.get("native_app_bytes")==344784
         and review.get("static_ram_free")==11184
         and review.get("lcd_buffer_bytes")==15360
         and review.get("native_sha256")==PINNED_B138_NATIVE
         and review.get("baseline_native_sha256")==meta["native_sha256"]
         and parent.sha(bfile.read_bytes())==PINNED_B138_NATIVE
         and cfile.read_bytes()==combined.encode()
         and parent.sha(cfile.read_bytes())==review.get("source_sha256"),
         "B138 reviewed parent source/native hash or guard changed")
    return meta,review,combined

def run(link=False):
    base,b138,source=verified_parent()
    candidate=patch_narrow(source)
    protected=audit.verify_protected(source,candidate,"strip")
    need(protected==len(audit.PROTECTED),"musical/LED/DMA code protection failed")
    need(not OUT.is_symlink(),"unsafe build directory")
    OUT.mkdir(parents=True,exist_ok=True)
    cfile=OUT/SRC
    parent.safe_write(cfile,candidate.encode())
    result={
        "firmware_identity":"FM-1_816","stage":"BETA141-NARROW-HOME",
        "status":"SOURCE-ONLY REVIEW; NOT FLASH APPROVED",
        "parent_beta138_native_sha256":b138["native_sha256"],
        "baseline_fm816_native_sha256":base["native_sha256"],
        "source_sha256":parent.sha(candidate.encode()),
        "protected_functions_byte_exact":protected,
        "full_width_fallback":"every ordinary redraw including waveforms and sequencers",
        "narrow_event":"HOME START/STOP ONLY: x184..239, y0..31",
        "double_buffered":True,"lcd_band_rows":16,
        "flash_approved":False,"device_access":False,"physical_writes":False,
    }
    if link:
        import beta126_fm816_drum_writer as original
        import stagebk9_factory_free as linker
        import build_beta01 as tool
        from beta135_fm816_linked_symbols import parse_sections,parse_symbols
        validator=original.previous.stage_fm812_validator(ROOT,OUT,candidate)
        need(validator==base.get("DX7_Bass_validator_sha256"),
             "DX7/Bass validator hash differs from owner-verified FM816")
        info={}
        linker.actual_link(ROOT,OUT,cfile,info)
        need(info.get("result")=="JIELI LINK PASS — REVIEW ONLY — NO FLASH",
             "native JieLi link failed approved review gate")
        linked=(OUT/original.LINKED).read_bytes()
        need(parent.sha(linked)==info.get("linked_app_sha256")
             and linked.count(b"FM-1_994")==2
             and linked.count(original.MARK)==1
             and linked.count(original.previous.BRIDGE_MARK)==1,
             "native firmware identity or service markers changed")
        sections=parse_sections(tool.tc("common/bin/objdump","-h",OUT/"StageBK9_FM808_REVIEW_ONLY.elf"))
        symbols=parse_symbols(tool.tc("common/bin/objdump","-t",OUT/"StageBK9_FM808_REVIEW_ONLY.elf"))
        lcd=[x for x in symbols if x["symbol"]=="bb903_strip"]
        need(len(lcd)==1 and lcd[0]["bytes"]==15360,
             "LCD double buffer allocation changed")
        gap=original.BASE-original.APP-len(linked)
        need(gap>=4096 and type(info.get("ram_remaining")) is int
             and info["ram_remaining"]>=3072,
             "native safety reserve lost")
        result.update(
            status="MAC JIELI LINK PASS; NARROW HOME REVIEW ONLY; NOT FLASH APPROVED",
            native_app_bytes=len(linked),
            delta_app_vs_beta138=len(linked)-b138["native_app_bytes"],
            linked_static_ram_free=info["ram_remaining"],
            delta_free_ram_vs_beta138=info["ram_remaining"]-b138["static_ram_free"],
            app_to_BBD1_gap_bytes=gap,
            elf_sections={k:v["bytes"] for k,v in sections.items()},
            lcd_double_buffer_bytes=lcd[0]["bytes"],
            native_sha256=parent.sha(linked))
    report=OUT/("Beta141_Narrow_Home_"+("Link" if link else "Source")+"_Review.json")
    parent.safe_write(report,(json.dumps(result,indent=2,sort_keys=True)+"\n").encode())
    return result,report

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--source-only",action="store_true")
    mode.add_argument("--link-review",action="store_true")
    args=ap.parse_args(argv)
    try:
        result,report=run(link=args.link_review)
        print("PASS B141:",result["status"])
        if args.link_review:
            print("Native app:",result["native_app_bytes"],
                  "bytes (vs B138:",result["delta_app_vs_beta138"],")")
            print("Static RAM free:",result["linked_static_ram_free"],
                  "bytes (vs B138:",result["delta_free_ram_vs_beta138"],")")
            print("App gap to BBD1:",result["app_to_BBD1_gap_bytes"],"bytes")
        print("PROTECTED LED/AUDIO/SEQ/WAVE:",result["protected_functions_byte_exact"])
        print("REVIEW:",report.relative_to(ROOT))
        print("NO FWSC / NO MIDI / NO USB / NO NOR / NO FLASH / NO M-UPGRADE")
        return 0
    except (parent.Stop,OSError,ValueError,ImportError,KeyError,RuntimeError) as exc:
        print("STOP:",exc,file=sys.stderr);return 1

if __name__=="__main__":
    raise SystemExit(main())
