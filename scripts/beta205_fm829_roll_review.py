#!/usr/bin/env python3
"""B205 editable piano roll from exact audited B203/FM828. NO FWSC or device access."""
from pathlib import Path
import argparse,hashlib,io,json,re,sys,zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools"),str(ROOT/"companion")]
DEST=ROOT/"hardware/ac791n/build/beta205_fm829_roll_review"
PROJECT=ROOT/"hardware/ac791n/project"
SOURCE="B205_FM829_ROLL_REVIEW_ONLY_DO_NOT_FLASH.c"
AUDIO="beta203_boot_audio.inc"
UI="beta205_boot_ui.inc"
PARENT_SHA="6acfbc84df5d119db2fabc42d356a9bd085fe5eb7d1e08b82d83bb50a81aea1a"
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B205: "+msg)
def once(s,old,new):
    need(s.count(old)==1,"missing/ambiguous anchor: "+old[:100])
    return s.replace(old,new,1)
B203_SHA="a7b656180313cccae8b8c3d2ec2346a8232bf4514adad6579cebdf056162c647"
B203_ZIP_SHA="0b6f9b77f3dac818a561c08542a386cd46e0a3787989289d553968313da0d1c0"
ROLL="beta205_piano_roll.inc"
PALETTE={"0x67F6u":"0x07E0u","0xFC1Fu":"0xF81Fu","0x6DFFu":"0x07FFu",
         "0xFE48u":"0xFFE0u","0x8BFFu":"0xFC00u","0xF9CAu":"0xF800u",
         "0xFBC6u":"0xFC00u","0xF77Bu":"0xFFFFu","0x3990u":"0x18C3u"}
def refine(s):
    # Specific renderer bodies only; keep all audio/USB/storage constants intact.
    pattern=r"(?m)^static (?:__attribute__\(\([^\n]+?\)\) )?void (bb\w*(?:render\w*|step_cell))\([^;()]*\)\s*\{"
    matches=[m for m in re.finditer(pattern,s) if m[1]!='bb_fm_render'];need(len(matches)>=15,"renderer inventory")
    for m in reversed(matches):
        end=s.find("\nstatic ",m.end())
        need(end>m.start(),"renderer end "+m[1])
        body=s[m.start():end]
        body=re.sub(r"\b(?:"+"|".join(PALETTE)+r")\b",lambda a:PALETTE[a[0]],body)
        s=s[:m.start()]+body+s[end:]
    # Status fields in the Home accent row are renderer-local.
    s=once(s,'#include "beta203_boot_ui.inc"','#include "'+UI+'"')
    a="static uint8_t bb440_fm_note_edit;"
    s=once(s,a,a+"""
static uint8_t bb205_bass_roll;
static uint32_t bb205_active(void)
{
    return (bb430_page==BB430_PAGE_SEQ && bb430_seq_track==BB430_TRACK_FM &&
            bb440_fm_note_edit && !bb440_tools_open) ||
           (bb430_page==BB65_PAGE_BASS_SEQ && bb205_bass_roll && !bb66_tools_open);
}
static void bb205_toggle(void);
static void bb205_controls(void);
""")
    a="static void bb65_render_seq(uint16_t *px,uint32_t sy)\n{"
    s=once(s,a,'#include "'+ROLL+'"\n'+a)
    s=once(s,"bb440_fm_note_edit^=1u; bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK)); return;",
           "bb440_fm_note_edit^=1u; bb430_mark_page(); return;")
    s=once(s,"if(bb430_page==BB65_PAGE_BASS){bb430_page=BB65_PAGE_BASS_SEQ;",
           "if(bb430_page==BB65_PAGE_BASS){bb205_bass_roll=0u;bb430_page=BB65_PAGE_BASS_SEQ;")
    s=once(s,"if(bb430_page==BB65_PAGE_BASS_SEQ){bb66_buttons(p,r,now);return;}",
        """if(bb430_page==BB65_PAGE_BASS_SEQ){
            if(p&(1u<<BB430_BTN_EDIT)){bb205_bass_roll^=1u;bb430_mark_page();return;}
            bb66_buttons(p,r,now);return;
        }""")
    s=once(s,"else bb431_seq_clear_current();",
           "else if(bb205_active())bb205_toggle();\n                else bb431_seq_clear_current();")
    s=once(s,"if(bb66_tools_open)bb66_tool_execute();\n            else if(!bb66_recording",
           "if(bb66_tools_open)bb66_tool_execute();\n            else if(bb205_active())bb205_toggle();\n            else if(!bb66_recording")
    s=once(s,"else if (bb430_page==BB65_PAGE_BASS_SEQ) bb65_render_seq(px,sy);",
           "else if(bb205_active()) bb205_render(px,sy);\n    else if (bb430_page==BB65_PAGE_BASS_SEQ) bb65_render_seq(px,sy);")
    s=once(s,"else if(bb430_page==BB65_PAGE_BASS || bb430_page==BB65_PAGE_BASS_SEQ) bb65_controls();",
           "else if(bb205_active()) bb205_controls();\n        else if(bb430_page==BB65_PAGE_BASS || bb430_page==BB65_PAGE_BASS_SEQ) bb65_controls();")
    # Legacy step dirty masks cannot describe pitch rows. Note changes refresh
    # the roll, ordinary playhead movement only refreshes top 48 pixels.
    s=once(s,"if (bb430_page!=BB430_PAGE_SEQ) return;\n    bb431_seq_dirty_mask=",
           "if (bb430_page!=BB430_PAGE_SEQ) return;\n    if(bb205_active())mask=BB903_FULL_MASK;\n    bb431_seq_dirty_mask=")
    s=once(s,"bb431_seq_mark((uint16_t)(bb431_seq_step_mask(old_step)|bb431_seq_step_mask(new_step)));",
           "if(bb205_active()){bb903_mark(BB431_SEQ_HEADER_MASK);return;}\n    bb431_seq_mark((uint16_t)(bb431_seq_step_mask(old_step)|bb431_seq_step_mask(new_step)));")
    s=once(s,"if(step==(uint32_t)bb67_last_step)return;\n    mask=",
           "if(step==(uint32_t)bb67_last_step)return;\n    if(bb205_active()){bb903_mark(BB431_SEQ_HEADER_MASK);bb67_last_step=(uint8_t)step;return;}\n    mask=")
    # GLO tools transition must invalidate the whole layout when leaving roll.
    s=once(s,"bb440_tools_open^=1u;bb63_clear_confirm=0u; bb431_seq_mark(BB440_INFO_MASK);",
           "bb440_tools_open^=1u;bb63_clear_confirm=0u; bb430_mark_page();")
    s=once(s,"(bb430_page==BB430_PAGE_SEQ && bb430_seq_track==BB430_TRACK_FM && bb440_fm_note_edit));",
           "(bb430_page==BB430_PAGE_SEQ && bb430_seq_track==BB430_TRACK_FM && bb440_fm_note_edit) ||\n        (bb430_page==BB65_PAGE_BASS_SEQ && bb205_bass_roll));")
    # The historical fixture only lights SEQ/REC; the exact FM828 parent
    # includes the expanded LED list. Target the Bass case, preserve its mask.
    pat=r"(?m)^            case BB65_PAGE_BASS_SEQ:\n(?:(?:[ \t]*/\*.*?\*/)\n)?[ \t]*avail\|=\(1u<<BB430_BTN_SEQ\)\|\(1u<<BB430_BTN_REC\)"
    matches=list(re.finditer(pat,s,flags=re.S))
    need(len(matches)==1,"Bass sequencer LED case")
    m=matches[0];s=s[:m.end()]+"|(1u<<BB430_BTN_EDIT)"+s[m.end():]
    return s
def verified_b203():
    import beta203_fm828_creative_review as p
    name="Beta203_FM828_CREATIVE_Native_REVIEW_ONLY_DO_NOT_FLASH.zip"
    paths=sorted(p.DEST.glob("source-*/"+name))+[Path.home()/"Downloads"/name]
    for path in paths:
        if path.is_file() and not path.is_symlink() and sha(path.read_bytes())==B203_ZIP_SHA:
            with zipfile.ZipFile(path) as z:
                raw=z.read(p.SOURCE)
                need(sha(raw)==B203_SHA,"B203 main source mismatch")
                for n in (p.AUDIO,p.UI):
                    need((PROJECT/n).read_bytes()==z.read(n),"B203 asset mismatch: "+n)
                return raw.decode()
    raise RuntimeError("STOP B205: exact B203 native review ZIP missing")
def transform(s):
    import beta203_fm828_creative_review as p
    parent=p.transform(s)
    need(sha(parent.encode())==B203_SHA and parent==verified_b203(),"not exact B203 generated source")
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
    additions={n:(PROJECT/n).read_bytes() for n in (AUDIO,UI,ROLL)}
    out=DEST/("source-"+sha(source+b"".join(additions.values())))
    need(not DEST.is_symlink() and not out.is_symlink(),"unsafe output")
    out.mkdir(parents=True,exist_ok=True)
    src=out/SOURCE;util.safe_write(src,source)
    for n,v in additions.items():util.safe_write(out/n,v)
    report={"parent_source_sha256":PARENT_SHA,"source_sha256":sha(source),
            "includes":{n:sha(v) for n,v in additions.items()},
            "status":"SOURCE ONLY — DO NOT FLASH","flash_approved":False,"device_access":False,
            "splash_target_ms":3000,"lcd_buffer_bytes":15360,"fwsc_generated":False}
    files=[src,out/AUDIO,out/UI,out/ROLL]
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
                binary.count(b"B199 DROP TITLE UI")==1 and binary.count(b"B201 BELL AND COLOUR UI")==1 and binary.count(b"B203 REVERSE GATE BLACK UI")==1 and binary.count(b"B205 EDITABLE PIANO ROLL")==1 and binary.count(b"FM-1_994")==2 and
                all(binary.count(m)==1 for m in (b"B195 PACKED BANK RESTORE REVIEW",b"B197 PACKED DRUM REVIEW",b"BB89 FULL FX PROJECT RECALL 782")))
        report.update(status="NATIVE LINK REVIEW — DO NOT FLASH" if guards else "NATIVE GUARD STOP — DO NOT FLASH",
            native_app_bytes=len(binary),native_app_sha256=sha(binary),native_elf_sha256=sha(elf.read_bytes()),
            free_static_ram_bytes=free,gap_to_BBD1_bytes=gap,fast_sram_bytes=sec[".ram_text"]["bytes"],
            guards_pass=guards,delta_app_bytes=len(binary)-170136,delta_free_ram=free-10336)
        files += [app,elf,out/fx.MODULE]
        for name,body in (("sections.txt",sections),("symbols.txt",symbols),("ram_disassembly.txt",disasm)):
            util.safe_write(out/name,body.encode());files.append(out/name)
    receipt=out/("B205_Native_Review.json" if link else "B205_Source_Review.json")
    util.safe_write(receipt,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode());files.append(receipt)
    target=out/("Beta205_FM829_ROLL_Native_REVIEW_ONLY_DO_NOT_FLASH.zip" if link else "Beta205_FM829_ROLL_Source_REVIEW_ONLY_DO_NOT_FLASH.zip")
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
