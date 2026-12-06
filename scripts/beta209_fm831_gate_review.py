#!/usr/bin/env python3
"""B209 recorded slice gates from exact B207/FM830. NO FWSC or device access."""
from pathlib import Path
import argparse,hashlib,io,json,re,sys,zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools"),str(ROOT/"companion")]
DEST=ROOT/"hardware/ac791n/build/beta209_fm831_gate_review"
PROJECT=ROOT/"hardware/ac791n/project"
SOURCE="B209_FM831_GATE_REVIEW_ONLY_DO_NOT_FLASH.c"
AUDIO="beta203_boot_audio.inc"
UI="beta205_boot_ui.inc"
PARENT_SHA="6acfbc84df5d119db2fabc42d356a9bd085fe5eb7d1e08b82d83bb50a81aea1a"
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise RuntimeError("STOP B209: "+msg)
def once(s,old,new):
    need(s.count(old)==1,"missing/ambiguous anchor: "+old[:100])
    return s.replace(old,new,1)
ROLL="beta205_piano_roll.inc"
MODE="beta207_sampler_modes.inc"
GATE="beta209_sampler_gate.inc"
CODEC="beta209_bb71_stage_d_gates.c"
B207_SHA="f6cf70b7a442b5c2457006c0976464c5cbe3ae05a24316066bf80027e26d55dd"
B207_ZIP_SHA="d862530cca7bc0e4e281eb01b8b1bba7e02947c8d6e5819958cc358dca298184"
B209_SHA="cc80515d0febccd8b3bc16fdf6df3f676bad5ed4bfe4dc69e246577aeb3ce08a"
B209_GATE_SHA="429d79dcaa656b650e379d61aa6e81fbba1592f9074a804f35fefe7a09115db9"
B209_CODEC_SHA="4e06fbc8643ab15c25afc257fd7fc74f0e52e6298108f6bede1ab4b4b92f2b2f"

def refine(s):
    s=once(s,'static void bb440_clear_track(uint32_t track)\n{','#include "beta209_sampler_gate.inc"\nstatic void bb440_clear_track(uint32_t track)\n{')
    s=once(s,'        bb440_seq_velocity[track][s]=bb440_entry_velocity;','        if(track<BB410_TRACKS)bb209_gate[track][s]=0u;\n        bb440_seq_velocity[track][s]=bb440_entry_velocity;')
    s=once(s,'        bb440_undo_fm_gate[s]=track==BB430_TRACK_FM?bb440_fm_gate[s]:75u;','        if(track<BB410_TRACKS)bb209_undo_gate[s]=bb209_gate[track][s];\n        bb440_undo_fm_gate[s]=track==BB430_TRACK_FM?bb440_fm_gate[s]:75u;')
    s=once(s,'        bb440_seq_raw_tick[t][s]=bb440_undo_raw[s];','        bb440_seq_raw_tick[t][s]=bb440_undo_raw[s];\n        if(t<BB410_TRACKS)bb209_gate[t][s]=bb209_undo_gate[s];')
    s=once(s,'0u,abs_tick+bb440_grid_ticks(bb440_seq_grid[track]));','0u,abs_tick+bb209_duration(track,step));')
    s=once(s,'    bb66_key_released(bb66_rec_key);\n    bb430_seq_running=0u;','    bb66_key_released(bb66_rec_key);\n    bb209_finish(bb440_transport_tick);\n    bb430_seq_running=0u;')
    s=once(s,'    if (track>=BB430_SEQ_TRACKS || step>=BB430_SEQ_STEPS) return;\n    if(track==BB430_TRACK_DR){','    if (track>=BB430_SEQ_TRACKS || step>=BB430_SEQ_STEPS) return;\n    if(track<BB410_TRACKS)bb209_store(track,step,event);\n    if(track==BB430_TRACK_DR){')
    s=once(s,'    bb440_seq_free[track][step]=0u; bb440_seq_raw_tick[track][step]=0u;','    if(track<BB410_TRACKS)bb209_gate[track][step]=0u;\n    bb440_seq_free[track][step]=0u; bb440_seq_raw_tick[track][step]=0u;')
    s=once(s,'vel[s]=bb440_entry_velocity; fr[s]=0u; raw[s]=0u; gate[s]=75u;','vel[s]=bb440_entry_velocity; fr[s]=0u; raw[s]=0u; gate[s]=t<BB410_TRACKS?0u:75u;')
    s=once(s,'gate[target]=t==BB430_TRACK_FM?bb440_fm_gate[s]:75u;','gate[target]=t==BB430_TRACK_FM?bb440_fm_gate[s]:(t<BB410_TRACKS?bb209_gate[t][s]:75u);')
    s=once(s,'bb440_seq_free[t][s]=fr[s]; bb440_seq_raw_tick[t][s]=raw[s];','bb440_seq_free[t][s]=fr[s]; bb440_seq_raw_tick[t][s]=raw[s];\n        if(t<BB410_TRACKS)bb209_gate[t][s]=gate[s];')
    s=once(s,'            bb440_seq_free[t][s]=0u; bb440_seq_raw_tick[t][s]=0u;','            bb440_seq_free[t][s]=0u; bb440_seq_raw_tick[t][s]=0u;\n            if(t<BB410_TRACKS)bb209_gate[t][s]=0u;')
    s=once(s,'            bb440_seq_free[t][len+s]=bb440_seq_free[t][s];','            bb440_seq_free[t][len+s]=bb440_seq_free[t][s];\n            if(t<BB410_TRACKS)bb209_gate[t][len+s]=bb209_gate[t][s];')
    s=once(s,'        if (bb440_recording_active) {\n            bb440_recording_active=0u;','        if (bb440_recording_active) {\n            bb209_finish(bb440_transport_tick);\n            bb440_recording_active=0u;')
    s=once(s,'        bb410_track_keys(notes); bb430_seq_track=bb410_active_track;','        bb410_track_keys(notes); bb430_seq_track=bb410_active_track;\n        bb209_poll(notes);')
    s=once(s,'    bb203_release_live(live_sampler?bb410_active_track:BB410_TRACKS,notes);','    bb209_poll(notes);\n    bb203_release_live(live_sampler?bb410_active_track:BB410_TRACKS,notes);')
    s=once(s,'#include "beta207_bb71_stage_d_modes.c"','#include "beta209_bb71_stage_d_gates.c"')
    s=once(s,'        bb903_text(px,sy,151,174,bb440_seq_mute[t]?"MUTE":"LIVE",bb440_seq_mute[t]?BB_RED:0x07E0u,1);','''        bb903_text(px,sy,151,174,bb440_seq_mute[t]?"MUTE":"LIVE",bb440_seq_mute[t]?BB_RED:0x07E0u,1);
        if(t<BB410_TRACKS && edit<BB430_SEQ_STEPS && bb430_seq_event[t][edit]<BB_CHOP_COUNT){
            char ticks[5];bb67_number4(ticks,bb209_duration(t,edit));
            bb903_text(px,sy,181,174,"G",0x94B5u,1);bb903_text(px,sy,194,174,ticks,0xFFFFu,1);
        }''')
    return s

def codec(s):
    s=once(s,'BB71D_SAMPLE_LEN+BB207_MODE_BYTES],','BB71D_SAMPLE_LEN+BB207_MODE_BYTES+BB209_GATE_BYTES],')
    s=once(s,'int dr,arp,extra;','int dr,arp,extra,gates;')
    s=once(s,' sample_n=(uint16_t)(BB71D_SAMPLE_LEN+(uint32_t)extra);',''' gates=bb209_gate_pack(bb71d_sample+BB71D_SAMPLE_LEN+BB207_MODE_BYTES);
 if(gates<0){bb71_status=5u;bb430_mark_page();return;}
 if(gates && !extra){
  uint8_t *p=bb71d_sample+BB71D_SAMPLE_LEN;size_t i;
  p[0]='S';p[1]='M';p[2]='0';p[3]='1';for(i=4u;i<BB207_MODE_BYTES;i++)p[i]=0u;
  extra=BB207_MODE_BYTES;
 }
 sample_n=(uint16_t)(BB71D_SAMPLE_LEN+(uint32_t)extra+(uint32_t)gates);''')
    s=once(s,'(sections[2].length!=BB71D_SAMPLE_LEN && sections[2].length!=BB71D_SAMPLE_LEN+BB207_MODE_BYTES) ||\n  !bb207_modes_valid(sections[2].bytes+BB71D_SAMPLE_LEN,sections[2].length-BB71D_SAMPLE_LEN) ||','''(sections[2].length!=BB71D_SAMPLE_LEN && sections[2].length!=BB71D_SAMPLE_LEN+BB207_MODE_BYTES && sections[2].length!=BB71D_SAMPLE_LEN+BB207_MODE_BYTES+BB209_GATE_BYTES) ||
  !bb207_modes_valid(sections[2].bytes+BB71D_SAMPLE_LEN,sections[2].length==BB71D_SAMPLE_LEN?0u:BB207_MODE_BYTES) ||
  (sections[2].length>BB71D_SAMPLE_LEN+BB207_MODE_BYTES &&
   !bb209_gate_valid(sections[2].bytes+BB71D_SAMPLE_LEN+BB207_MODE_BYTES,BB209_GATE_BYTES)) ||''')
    s=once(s,' (void)bb207_modes_load(sp+BB71D_SAMPLE_LEN,sections[2].length-BB71D_SAMPLE_LEN);',''' (void)bb207_modes_load(sp+BB71D_SAMPLE_LEN,sections[2].length==BB71D_SAMPLE_LEN?0u:BB207_MODE_BYTES);
 if(sections[2].length>BB71D_SAMPLE_LEN+BB207_MODE_BYTES)
  bb209_gate_load(sp+BB71D_SAMPLE_LEN+BB207_MODE_BYTES,BB209_GATE_BYTES);
 else bb209_gate_load(0,0u);''')
    return s

def verified_b207():
    import beta207_fm830_sampler_modes_review as p
    import beta191_fm822_project_fx_repair as fx
    name="Beta207_FM830_SAMPLER_MODES_Native_REVIEW_ONLY_DO_NOT_FLASH.zip"
    paths=sorted(p.DEST.glob("source-*/"+name))+[Path.home()/"Downloads"/name]
    for path in paths:
        if path.is_file() and not path.is_symlink() and sha(path.read_bytes())==B207_ZIP_SHA:
            with zipfile.ZipFile(path) as z:
                raw=z.read(p.SOURCE)
                need(sha(raw)==B207_SHA,"B207 source hash")
                for n in (p.AUDIO,p.UI,p.ROLL,p.MODE,fx.MODULE):
                    need((PROJECT/n).read_bytes()==z.read(n),"B207 include mismatch: "+n)
                need(p.codec(fx.module()).encode()==z.read(p.CODEC),"B207 generated codec drift")
                return raw.decode()
    raise RuntimeError("STOP B209: exact B207 native review ZIP missing")

def transform(s):
    import beta207_fm830_sampler_modes_review as p
    parent=p.transform(s)
    need(sha(parent.encode())==B207_SHA and parent==verified_b207(),"not exact B207 generated source")
    changed=refine(parent)
    need(sha(changed.encode())==B209_SHA,"B209 exact source changed")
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
    import beta207_fm830_sampler_modes_review as p
    additions={n:(PROJECT/n).read_bytes() for n in (AUDIO,UI,ROLL,MODE,GATE)}
    additions[CODEC]=codec(p.codec(fx.module())).encode()
    need(sha(additions[GATE])==B209_GATE_SHA and sha(additions[CODEC])==B209_CODEC_SHA,"B209 gate/codec hash")
    out=DEST/("source-"+sha(source+b"".join(additions.values())))
    need(not DEST.is_symlink() and not out.is_symlink(),"unsafe output")
    out.mkdir(parents=True,exist_ok=True)
    src=out/SOURCE;util.safe_write(src,source)
    for n,v in additions.items():util.safe_write(out/n,v)
    report={"parent_source_sha256":PARENT_SHA,"source_sha256":sha(source),
            "includes":{n:sha(v) for n,v in additions.items()},
            "status":"SOURCE ONLY — DO NOT FLASH","flash_approved":False,"device_access":False,
            "splash_target_ms":3000,"lcd_buffer_bytes":15360,"fwsc_generated":False}
    files=[src,out/AUDIO,out/UI,out/ROLL,out/MODE,out/GATE,out/CODEC]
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
                all(sym.get(n,{}).get("bytes")==v for n,v in (("bb903_strip",15360),("sx_out_q",256),("bb71d_mix",78),("bb71d_sample",1438),("bb209_gate",384),("bb209_undo_gate",128),("bb164_velocity_full_q15",64))) and
                binary.count(b"B199 DROP TITLE UI")==1 and binary.count(b"B201 BELL AND COLOUR UI")==1 and binary.count(b"B203 REVERSE GATE BLACK UI")==1 and binary.count(b"B205 EDITABLE PIANO ROLL")==1 and binary.count(b"B207 SAVED SLICE MODES")==1 and binary.count(b"B209 RECORDED SLICE GATES")==1 and binary.count(b"FM-1_994")==2 and
                all(binary.count(m)==1 for m in (b"B195 PACKED BANK RESTORE REVIEW",b"B197 PACKED DRUM REVIEW",b"BB89 FULL FX PROJECT RECALL 782")))
        report.update(status="NATIVE LINK REVIEW — DO NOT FLASH" if guards else "NATIVE GUARD STOP — DO NOT FLASH",
            native_app_bytes=len(binary),native_app_sha256=sha(binary),native_elf_sha256=sha(elf.read_bytes()),
            free_static_ram_bytes=free,gap_to_BBD1_bytes=gap,fast_sram_bytes=sec[".ram_text"]["bytes"],
            guards_pass=guards,delta_app_bytes=len(binary)-172968,delta_free_ram=free-10304)
        files += [app,elf,out/fx.MODULE]
        for name,body in (("sections.txt",sections),("symbols.txt",symbols),("ram_disassembly.txt",disasm)):
            util.safe_write(out/name,body.encode());files.append(out/name)
    receipt=out/("B209_Native_Review.json" if link else "B209_Source_Review.json")
    util.safe_write(receipt,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode());files.append(receipt)
    target=out/("Beta209_FM831_GATE_Native_REVIEW_ONLY_DO_NOT_FLASH.zip" if link else "Beta209_FM831_GATE_Source_REVIEW_ONLY_DO_NOT_FLASH.zip")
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
