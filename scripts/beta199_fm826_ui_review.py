#!/usr/bin/env python3
"""B199 UI pilot from exact audited B197/FM825. NO FWSC or device access."""
from pathlib import Path
import argparse,hashlib,io,json,re,sys,zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools"),str(ROOT/"companion")]
DEST=ROOT/"hardware/ac791n/build/beta199_fm826_ui_review"
PROJECT=ROOT/"hardware/ac791n/project"
SOURCE="B199_FM826_UI_REVIEW_ONLY_DO_NOT_FLASH.c"
AUDIO="beta199_boot_audio.inc"
UI="beta199_boot_ui.inc"
PARENT_SHA="6acfbc84df5d119db2fabc42d356a9bd085fe5eb7d1e08b82d83bb50a81aea1a"
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B199: "+msg)
def once(s,old,new):
    need(s.count(old)==1,"missing/ambiguous anchor: "+old[:100])
    return s.replace(old,new,1)
def transform(s):
    a="static __attribute__((noinline,used)) void bb_audio_service(void)\n{"
    s=once(s,a,'#include "'+AUDIO+'"\n'+a)
    a="    bb_fm_render(&bb_abuf[half * BB_HALF_WORDS]);"
    s=once(s,a,a+"\n    if(bb199_ding)bb199_chime(&bb_abuf[half * BB_HALF_WORDS]);")
    pat=r"static __attribute__\(\(noinline,used\)\) void bb40_boot_splash\(void\)\n\{.*?\n\}\n(?=\nstatic void bb40_edit_controls)"
    s,n=re.subn(pat,"",s,flags=re.S);need(n==1,"old startup splash anchor")
    home="static void bb430_render_home(uint16_t *px,uint32_t sy)\n{"
    need(s.count(home)==1,"Home renderer anchor")
    a=s.index(home);b=s.index("\nstatic void bb430_render_synth(",a)
    old=s[a:b];footer=old[old.index("    bb903_text(px,sy,8,228,"):]
    need("bb71_status" in footer and "bb64_batt_valid" in footer and "bb64_batt_bars" in footer,"status/battery footer missing")
    new=home+'''
    static const char *const names[5]={"SAMPLER","SYNTH","BASS","DRUMS","MIXER"};
    static const char *const info[5]={"A / B / C","6 VOICES","MONO FM","16 PADS","6 TRACKS"};
    char bpm[4];uint32_t i;
    bb40_num3(bpm,(uint32_t)bb430_bpm);
    bb903_rect(px,sy,0,0,240,240,BB199_INK);
    bb903_rect(px,sy,0,0,240,3,BB199_CORAL);
    bb903_text(px,sy,8,9,"B-BOY",BB199_MINT,2u);
    bb903_text(px,sy,135,10,bpm,BB199_PAPER,1u);
    bb903_text(px,sy,161,10,"BPM",BB199_PAPER,1u);
    bb903_text(px,sy,198,10,bb430_seq_running?"PLAY":"STOP",bb430_seq_running?BB_GREEN:BB199_PAPER,1u);
    for(i=0u;i<5u;i++){
        int32_t y=33+(int32_t)i*34;
        uint16_t fg=bb430_home_sel==i?BB199_INK:BB199_PAPER;
        bb903_rect(px,sy,6,y,228,29,bb430_home_sel==i?BB199_MINT:BB199_VIOLET);
        bb903_text(px,sy,13,y+7,names[i],fg,2u);
        bb903_text(px,sy,151,y+11,info[i],fg,1u);
    }
    bb903_text(px,sy,8,207,"SELECT / ENTER",BB199_PAPER,1u);
'''+footer
    s=s[:a]+'#include "'+UI+'"\n'+new+s[b:]
    s=once(s,"    if(bb691_open) bb691_render(px,sy);","    if(bb199_active) bb199_render(px,sy);\n    else if(bb691_open) bb691_render(px,sy);")
    s=once(s,"        bb64_battery_poll(now);","        bb199_tick(now);\n        bb64_battery_poll(now);")
    s=once(s,"    bb40_boot_splash();","    bb199_begin();")
    a="    if (usb.ota_req) {\n        uint8_t was_audio = bb_audio_started;"
    s=once(s,a,a+"\n        bb199_stop();")
    return s
def build(native,link):
    import beta198_fm825_packed_drum_package as parent
    import beta136_fm816_mpc_review as util
    parent.native(native)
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
                binary.count(b"B199 DROP TITLE UI")==1 and binary.count(b"FM-1_994")==2 and
                all(binary.count(m)==1 for m in (b"B195 PACKED BANK RESTORE REVIEW",b"B197 PACKED DRUM REVIEW",b"BB89 FULL FX PROJECT RECALL 782")))
        report.update(status="NATIVE LINK REVIEW — DO NOT FLASH" if guards else "NATIVE GUARD STOP — DO NOT FLASH",
            native_app_bytes=len(binary),native_app_sha256=sha(binary),native_elf_sha256=sha(elf.read_bytes()),
            free_static_ram_bytes=free,gap_to_BBD1_bytes=gap,fast_sram_bytes=sec[".ram_text"]["bytes"],
            guards_pass=guards,delta_app_bytes=len(binary)-167184,delta_free_ram=free-10464)
        files += [app,elf,out/fx.MODULE]
        for name,body in (("sections.txt",sections),("symbols.txt",symbols),("ram_disassembly.txt",disasm)):
            util.safe_write(out/name,body.encode());files.append(out/name)
    receipt=out/("B199_Native_Review.json" if link else "B199_Source_Review.json")
    util.safe_write(receipt,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode());files.append(receipt)
    target=out/("Beta199_FM826_UI_Native_REVIEW_ONLY_DO_NOT_FLASH.zip" if link else "Beta199_FM826_UI_Source_REVIEW_ONLY_DO_NOT_FLASH.zip")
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
