#!/usr/bin/env python3
"""B201 UI refinement from exact audited B199/FM826. NO FWSC or device access."""
from pathlib import Path
import argparse,hashlib,io,json,re,sys,zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools"),str(ROOT/"companion")]
DEST=ROOT/"hardware/ac791n/build/beta201_fm827_ui_review"
PROJECT=ROOT/"hardware/ac791n/project"
SOURCE="B201_FM827_UI_REVIEW_ONLY_DO_NOT_FLASH.c"
AUDIO="beta201_boot_audio.inc"
UI="beta201_boot_ui.inc"
PARENT_SHA="6acfbc84df5d119db2fabc42d356a9bd085fe5eb7d1e08b82d83bb50a81aea1a"
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B201: "+msg)
def once(s,old,new):
    need(s.count(old)==1,"missing/ambiguous anchor: "+old[:100])
    return s.replace(old,new,1)
def refine(s):
    s=once(s,'#include "beta199_boot_audio.inc"','#include "'+AUDIO+'"')
    s=once(s,'#include "beta199_boot_ui.inc"','#include "'+UI+'"')
    # Start the visual timer after bank mounting, audio init and Timer5 start.
    # First static frame is still drawn before audio; begin() resets timing only.
    s=once(s,"    bb145_timer5_begin();\n    normal_loop();",
           "    bb145_timer5_begin();\n    bb199_begin();\n    normal_loop();")
    # Keep geometry/dirty-mask coverage of existing sequencer and effect pages.
    # Renderer-only semantic colour substitution, no global DSP constants.
    palette={"BB_WHITE":"0xF77Bu","BB_DIM":"0x94B5u","BB_GREEN":"0x67F6u",
             "BB_CYAN":"0x6DFFu","BB40_ORANGE":"0xFBC6u","BB40_PINK":"0xFC1Fu",
             "BB430_GOLD":"0xFE48u","BB430_BLUE":"0x8BFFu","BB430_DARK":"0x294Bu",
             "BB_YELLOW":"0xFFE0u","BB_BLACK":"0x10C5u"}
    names=("bb903_render_wave","bb903_render_performance","bb903_render_edit",
           "bb52_render","bb49_render_perf","bb684_render_perf","bb686_render",
           "bb690_render","bb691_render","bb65_render","bb65_render_seq",
           "bb430_render_home","bb430_render_synth","bb430_render_mixer","bb430_render_seq")
    for name in names:
        pattern=r"(?m)^static void "+name+r"\([^\n]*\)\s*\{"
        matches=list(re.finditer(pattern,s))
        need(len(matches)==1,"renderer anchor "+name)
        start=matches[0].start()
        end=s.find("\nstatic ",matches[0].end())
        need(end>start,"renderer end "+name)
        body=s[start:end]
        # Match identifier tokens, not sub-strings.
        body=re.sub(r"\b(?:"+"|".join(palette)+r")\b",lambda m:palette[m[0]],body)
        s=s[:start]+body+s[end:]
    s=once(s,"    for (i=0u;i<240u*BB903_STRIP_H;i++) px[i]=0u;",
             "    for (i=0u;i<240u*BB903_STRIP_H;i++) px[i]=bb903_swap16(0x10C5u);")
    # Physical pad order stays unchanged. Generic labels avoid stale factory names.
    start=s.index("static void bb430_render_drum(uint16_t *px,uint32_t sy)\n{")
    end=s.index("\n\n/* Beta 7.4 Phase 1",start)
    s=s[:start]+'''static void bb430_render_drum(uint16_t *px,uint32_t sy)
{
    uint32_t i,p;int32_t x,y;char number[3];
    bb903_rect(px,sy,0,0,240,5,0xFE48u);
    bb903_text(px,sy,8,10,"DRUMS",0xFE48u,3);
    bb903_text(px,sy,172,19,"16 PADS",0xF77Bu,1);
    for(i=0u;i<16u;i++){
        x=8+(int32_t)(i%4u)*57;y=44+(int32_t)(i/4u)*38;
        if(y+33<=(int32_t)sy || y>=(int32_t)(sy+BB903_STRIP_H))continue;
        p=(uint32_t)BB432_DRUM_KEY_TO_PAD[i];
        uint16_t bg=bb52_mute[p]?0x7800u:(p==bb52_selected_pad?0xFE48u:0x3990u);
        uint16_t fg=(!bb52_mute[p]&&p==bb52_selected_pad)?0x10C5u:0xF77Bu;
        bb903_rect(px,sy,x,y,52,33,bg);
        if(p==bb52_selected_pad)bb903_rect(px,sy,x,y,52,3,0xF9CAu);
        bb682_number2(number,i+1u);bb903_text(px,sy,x+5,y+5,number,fg,2);
        bb903_text(px,sy,x+5,y+22,bb52_mute[p]?"MUTE":(p==bb52_selected_pad?"SELECT":"PAD"),fg,1);
    }
    bb903_text(px,sy,8,203,"KEYS 01-16  PLAY / SELECT",0x67F6u,1);
    bb903_text(px,sy,8,222,"SEQ  INDIVIDUAL DRUM LANES",0x94B5u,1);
}
'''+s[end:]
    # Slightly more distinctive Home: individual row accent without changing layout.
    s=once(s,'    static const char *const info[5]={"A / B / C","6 VOICES","MONO FM","16 PADS","6 TRACKS"};',
        '    static const char *const info[5]={"A / B / C","6 VOICES","MONO FM","16 PADS","6 TRACKS"};\n    static const uint16_t accent[5]={0x67F6u,0xFC1Fu,0x6DFFu,0xFE48u,0x8BFFu};')
    s=once(s,"bb430_home_sel==i?BB199_MINT:BB199_VIOLET);","bb430_home_sel==i?accent[i]:BB199_VIOLET);\n        bb903_rect(px,sy,6,y,4,29,accent[i]);")
    # Home geometry and existing navigation/refresh behaviour are retained.
    return s

def transform(s):
    import beta199_fm826_ui_review as b199
    parent=b199.transform(s)
    need(sha(parent.encode())=="bba6fde4be3a2015eb07345175d24fc2e7efbd600e934b99ee16b72bd74f7b2e","not exact B199 generated source")
    return refine(parent)
def build(native,link):
    import beta198_fm825_packed_drum_package as parent
    import beta136_fm816_mpc_review as util
    parent.native(native)
    import beta200_fm826_ui_package as b200
    b200.native(b200.find_native(),native)
    with zipfile.ZipFile(native) as z:
        raw=z.read("B197_PACKED_DRUM_REVIEW_ONLY_DO_NOT_FLASH.c")
        need(sha(raw)==PARENT_SHA,"parent C hash")
        for name in parent.PIN:
            if name.endswith((".inc",".h")):
                need(sha((PROJECT/name).read_bytes())==parent.PIN[name],"linked include differs: "+name)
    source=transform(raw.decode("utf-8")).encode()
    additions={n:(PROJECT/n).read_bytes() for n in (AUDIO,UI)}
    out=DEST/("source-"+sha(source+b"".join(additions.values())))
    need(not DEST.is_symlink() and not out.is_symlink(),"unsafe output")
    out.mkdir(parents=True,exist_ok=True)
    src=out/SOURCE;util.safe_write(src,source)
    for n,v in additions.items():util.safe_write(out/n,v)
    report={"parent_source_sha256":PARENT_SHA,"source_sha256":sha(source),
            "includes":{n:sha(v) for n,v in additions.items()},
            "status":"SOURCE ONLY — DO NOT FLASH","flash_approved":False,"device_access":False,
            "splash_target_ms":3000,"lcd_buffer_bytes":15360,"fwsc_generated":False}
    files=[src,out/AUDIO,out/UI]
    if link:
        import beta126_fm816_drum_writer as origin
        import beta197_packed_drum_native_review as b197
        import beta191_fm822_project_fx_repair as fx
        import stagebk9_factory_free as linker
        import build_beta01 as compiler
        from beta135_fm816_linked_symbols import parse_sections,parse_symbols
        b197.configure();b170=b197.b170
        reconstructed=b170.candidate_source(b170.parent_source())
        b170.included_core_guards()
        need(sha(reconstructed.encode())==PARENT_SHA,"reconstructed parent differs")
        pinned,_=b170.b164.b162.parent.b147.verified_parent()[:2]
        need(origin.previous.stage_fm812_validator(ROOT,out,source.decode())==pinned["DX7_Bass_validator_sha256"],"vendor validator mismatch")
        util.safe_write(out/fx.MODULE,fx.module().encode())
        linked={};linker.actual_link(ROOT,out,src,linked)
        app=out/"StageBK9_FM808_APP_LINK_ONLY.bin";elf=out/"StageBK9_FM808_REVIEW_ONLY.elf"
        sections=compiler.tc("common/bin/objdump","-h",elf)
        symbols=compiler.tc("common/bin/objdump","-t",elf)
        disasm=compiler.tc("common/bin/objdump","-d","-j",".ram_text",elf)
        sym={x["symbol"]:x for x in parse_symbols(symbols)}
        sec=parse_sections(sections);binary=app.read_bytes()
        free=linked["ram_remaining"];gap=0x5a000-0x4120-len(binary)
        guards=(free>=3072 and gap>=4096 and sec[".ram_text"]["bytes"]==10588 and
                all(sym.get(n,{}).get("section")==".ram_text" for n in ("bb145_timer5_irq","fm1_input_tick")) and
                all(sym.get(n,{}).get("section")==".text" for n in ("bb_fm_render","b197_usb_service","b195_usb_service","b126_usb_service","b187_checksum_usb_review","bb72_sync_service")) and
                all(sym.get(n,{}).get("bytes")==v for n,v in (("bb903_strip",15360),("sx_out_q",256),("bb71d_mix",78),("bb164_velocity_full_q15",64))) and
                binary.count(b"B199 DROP TITLE UI")==1 and binary.count(b"B201 BELL AND COLOUR UI")==1 and binary.count(b"FM-1_994")==2 and
                all(binary.count(m)==1 for m in (b"B195 PACKED BANK RESTORE REVIEW",b"B197 PACKED DRUM REVIEW",b"BB89 FULL FX PROJECT RECALL 782")))
        report.update(status="NATIVE LINK REVIEW — DO NOT FLASH" if guards else "NATIVE GUARD STOP — DO NOT FLASH",
            native_app_bytes=len(binary),native_app_sha256=sha(binary),native_elf_sha256=sha(elf.read_bytes()),
            free_static_ram_bytes=free,gap_to_BBD1_bytes=gap,fast_sram_bytes=sec[".ram_text"]["bytes"],
            guards_pass=guards,delta_app_bytes=len(binary)-167840,delta_free_ram=free-10448)
        files += [app,elf,out/fx.MODULE]
        for name,body in (("sections.txt",sections),("symbols.txt",symbols),("ram_disassembly.txt",disasm)):
            util.safe_write(out/name,body.encode());files.append(out/name)
    receipt=out/("B201_Native_Review.json" if link else "B201_Source_Review.json")
    util.safe_write(receipt,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode());files.append(receipt)
    target=out/("Beta201_FM827_UI_Native_REVIEW_ONLY_DO_NOT_FLASH.zip" if link else "Beta201_FM827_UI_Source_REVIEW_ONLY_DO_NOT_FLASH.zip")
    if not target.exists():
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
            for p in files:z.writestr(p.name,p.read_bytes())
        util.safe_write(target,buf.getvalue())
    with zipfile.ZipFile(target) as z:need(set(z.namelist())=={p.name for p in files} and all(z.read(p.name)==p.read_bytes() for p in files),"review ZIP mismatch")
    print(json.dumps(report,indent=2));print("UPLOAD:",target);print("NO FWSC / NO DEVICE ACCESS / DO NOT FLASH")
    return 0 if not link or report["guards_pass"] else 1
def main():
    import beta198_fm825_packed_drum_package as parent
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--source-only",action="store_true");g.add_argument("--link-review",action="store_true")
    p.add_argument("--native",type=Path,default=parent.NATIVE);a=p.parse_args()
    try:return build(a.native,a.link_review)
    except Exception as e:print("STOP:",e,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
