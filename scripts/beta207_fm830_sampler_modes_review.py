#!/usr/bin/env python3
"""B207 persistent slice modes and loop from exact B205/FM829. NO FWSC or device access."""
from pathlib import Path
import argparse,hashlib,io,json,re,sys,zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools"),str(ROOT/"companion")]
DEST=ROOT/"hardware/ac791n/build/beta207_fm830_sampler_modes_review"
PROJECT=ROOT/"hardware/ac791n/project"
SOURCE="B207_FM830_SAMPLER_MODES_REVIEW_ONLY_DO_NOT_FLASH.c"
AUDIO="beta203_boot_audio.inc"
UI="beta205_boot_ui.inc"
PARENT_SHA="6acfbc84df5d119db2fabc42d356a9bd085fe5eb7d1e08b82d83bb50a81aea1a"
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B207: "+msg)
def once(s,old,new):
    need(s.count(old)==1,"missing/ambiguous anchor: "+old[:100])
    return s.replace(old,new,1)
ROLL="beta205_piano_roll.inc"
MODE="beta207_sampler_modes.inc"
CODEC="beta207_bb71_stage_d_modes.c"
B205_SHA="1c5c30dfda00a6ac39eb62ae40fcde477510977cdd553829b3e5bdc08bfc3433"
B205_ZIP_SHA="3d92e5572b3401a86b90ea2d8ef3e6b1e125a7ffe909977a3b685e6acb68def3"
B207_SHA="f6cf70b7a442b5c2457006c0976464c5cbe3ae05a24316066bf80027e26d55dd"
B207_CODEC_SHA="88c3f08ab67bbf2de759d1b38e2ab90c71241419b23efbafaa6ff95032438a6a"
B207_MODE_SHA="e93869df849fc9cb8dab1d635937bc18da960a2cfcfd7e8a974ac291c6d56b5e"

def refine(s):
    s=once(s,'#define BB203_GATE 2u','#define BB203_GATE 2u\n#define BB207_LOOP 4u')
    a=s.index('static int32_t bb_chop_render_voice(')
    b=s.index('static __attribute__((noinline,used)) uint32_t bb410_chop_active_count',a)
    body=once(s[a:b],'    if (idx + 1u >= end_frame || idx + 1u >= BB_CHOP_BREAK_FRAMES) {', '''    /* Loop only within the original slice; preserve fractional phase on wrap.
     * Edge fade and the existing attack ramp de-click every restart. */
    if((v->mode&BB207_LOOP) && idx+1u>=end_frame){
        if(end_frame<=v->start_frame+1u || end_frame>BB_CHOP_BREAK_FRAMES || idx<v->start_frame){
            v->active=0u;return 0;
        }
        idx=v->start_frame+(idx-v->start_frame)%(end_frame-v->start_frame-1u);
        v->phase_q16=((uint64_t)idx<<16)|frac;
        v->age=0u;
    }
    if (idx + 1u >= end_frame || idx + 1u >= BB_CHOP_BREAK_FRAMES) {''')
    s=s[:a]+body+s[b:]
    s=once(s,'mode&BB203_GATE?"GATE":"1SHOT"','mode&BB207_LOOP?"LOOP":(mode&BB203_GATE?"GATE":"1SHOT")')
    s=once(s,'*mode^=BB203_GATE;bb693_dirty(0u);','*mode=bb207_mode_next(*mode);bb693_dirty(0u);')
    s=once(s,'#include "beta191_bb71_stage_d_fx.c"','#include "beta207_sampler_modes.inc"\n#include "beta207_bb71_stage_d_modes.c"')
    return s

def codec(s):
    s=once(s,'static uint8_t bb71d_sample[BB71D_SAMPLE_LEN],bb71d_drum[BB71D_DRUM_LEN];','''_Static_assert(BB71D_SAMPLE_LEN==1010u && BB207_MODE_BYTES==40u,"sampler wire geometry changed");
static uint8_t bb71d_sample[BB71D_SAMPLE_LEN+BB207_MODE_BYTES],bb71d_drum[BB71D_DRUM_LEN];''')
    s=once(s,'int dr,arp;uint16_t bpm;','int dr,arp,extra;uint16_t bpm,sample_n;')
    s=once(s,' dr=bb71d_pack_drum();',''' extra=bb207_modes_pack(bb71d_sample+BB71D_SAMPLE_LEN);
 if(extra<0){bb71_status=5u;bb430_mark_page();return;}
 sample_n=(uint16_t)(BB71D_SAMPLE_LEN+(uint32_t)extra);
 dr=bb71d_pack_drum();''')
    s=once(s,'(bb71_section){BB71_SEC_SAMPLER,bb71d_sample,(uint16_t)sizeof(bb71d_sample)}','(bb71_section){BB71_SEC_SAMPLER,bb71d_sample,sample_n}')
    s=once(s,'+(size_t)dr+sizeof(bb71d_sample)+','+(size_t)dr+sample_n+')
    s=once(s,'sections[2].length!=sizeof(bb71d_sample) ||','''(sections[2].length!=BB71D_SAMPLE_LEN && sections[2].length!=BB71D_SAMPLE_LEN+BB207_MODE_BYTES) ||
  !bb207_modes_valid(sections[2].bytes+BB71D_SAMPLE_LEN,sections[2].length-BB71D_SAMPLE_LEN) ||''')
    s=once(s,' bb71d_unpack_sample(sp);bb71d_unpack_synth(sy);',''' bb71d_unpack_sample(sp);
 (void)bb207_modes_load(sp+BB71D_SAMPLE_LEN,sections[2].length-BB71D_SAMPLE_LEN);
 bb71d_unpack_synth(sy);''')
    return s

def verified_b205():
    import beta205_fm829_roll_review as p
    name="Beta205_FM829_ROLL_Native_REVIEW_ONLY_DO_NOT_FLASH.zip"
    paths=sorted(p.DEST.glob("source-*/"+name))+[Path.home()/"Downloads"/name]
    for path in paths:
        if path.is_file() and not path.is_symlink() and sha(path.read_bytes())==B205_ZIP_SHA:
            with zipfile.ZipFile(path) as z:
                raw=z.read(p.SOURCE)
                need(sha(raw)==B205_SHA,"B205 source hash")
                for n in (p.AUDIO,p.UI,p.ROLL,"beta191_bb71_stage_d_fx.c"):
                    need((PROJECT/n).read_bytes()==z.read(n),"B205 include mismatch: "+n)
                return raw.decode()
    raise RuntimeError("STOP B207: exact B205 native review ZIP missing")

def transform(s):
    import beta205_fm829_roll_review as p
    parent=p.transform(s)
    need(sha(parent.encode())==B205_SHA and parent==verified_b205(),"not exact B205 generated source")
    changed=refine(parent)
    need(sha(changed.encode())==B207_SHA,"B207 exact source changed")
    return changed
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
    import beta191_fm822_project_fx_repair as fx
    additions={n:(PROJECT/n).read_bytes() for n in (AUDIO,UI,ROLL,MODE)}
    additions[CODEC]=codec(fx.module()).encode()
    need(sha(additions[MODE])==B207_MODE_SHA and sha(additions[CODEC])==B207_CODEC_SHA,"B207 exact mode/codec hash")
    out=DEST/("source-"+sha(source+b"".join(additions.values())))
    need(not DEST.is_symlink() and not out.is_symlink(),"unsafe output")
    out.mkdir(parents=True,exist_ok=True)
    src=out/SOURCE;util.safe_write(src,source)
    for n,v in additions.items():util.safe_write(out/n,v)
    report={"parent_source_sha256":PARENT_SHA,"source_sha256":sha(source),
            "includes":{n:sha(v) for n,v in additions.items()},
            "status":"SOURCE ONLY — DO NOT FLASH","flash_approved":False,"device_access":False,
            "splash_target_ms":3000,"lcd_buffer_bytes":15360,"fwsc_generated":False}
    files=[src,out/AUDIO,out/UI,out/ROLL,out/MODE,out/CODEC]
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
                all(sym.get(n,{}).get("bytes")==v for n,v in (("bb903_strip",15360),("sx_out_q",256),("bb71d_mix",78),("bb71d_sample",1050),("bb164_velocity_full_q15",64))) and
                binary.count(b"B199 DROP TITLE UI")==1 and binary.count(b"B201 BELL AND COLOUR UI")==1 and binary.count(b"B203 REVERSE GATE BLACK UI")==1 and binary.count(b"B205 EDITABLE PIANO ROLL")==1 and binary.count(b"B207 SAVED SLICE MODES")==1 and binary.count(b"FM-1_994")==2 and
                all(binary.count(m)==1 for m in (b"B195 PACKED BANK RESTORE REVIEW",b"B197 PACKED DRUM REVIEW",b"BB89 FULL FX PROJECT RECALL 782")))
        report.update(status="NATIVE LINK REVIEW — DO NOT FLASH" if guards else "NATIVE GUARD STOP — DO NOT FLASH",
            native_app_bytes=len(binary),native_app_sha256=sha(binary),native_elf_sha256=sha(elf.read_bytes()),
            free_static_ram_bytes=free,gap_to_BBD1_bytes=gap,fast_sram_bytes=sec[".ram_text"]["bytes"],
            guards_pass=guards,delta_app_bytes=len(binary)-172436,delta_free_ram=free-10336)
        files += [app,elf,out/fx.MODULE]
        for name,body in (("sections.txt",sections),("symbols.txt",symbols),("ram_disassembly.txt",disasm)):
            util.safe_write(out/name,body.encode());files.append(out/name)
    receipt=out/("B207_Native_Review.json" if link else "B207_Source_Review.json")
    util.safe_write(receipt,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode());files.append(receipt)
    target=out/("Beta207_FM830_SAMPLER_MODES_Native_REVIEW_ONLY_DO_NOT_FLASH.zip" if link else "Beta207_FM830_SAMPLER_MODES_Source_REVIEW_ONLY_DO_NOT_FLASH.zip")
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
