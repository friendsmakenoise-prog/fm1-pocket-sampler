#!/usr/bin/env python3
"""B241 FM835 DJ filter character controls.
Reuses the B207 source lineage and native build guards; no hardware access.
No gate-duration changes, no new project format, no FWSC.
"""
from pathlib import Path
from collections import Counter
import argparse,sys,zipfile,json,io,struct,re
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools"),str(ROOT/"companion")]
import beta207_fm830_sampler_modes_review as p
import beta217_fm835_audio_priority_review as previous
import beta235_msfa_first_carrier as cpu
import beta241_filter_controls as newfx
import beta235_fm843_first_carrier_review as prior
DEST=ROOT/"hardware/ac791n/build/beta241_fm846_filter_characters_review"
PROJECT=p.PROJECT
SOURCE="B241_FM846_FILTER_CHARACTERS_REVIEW_ONLY_DO_NOT_FLASH.c"
AUDIO,UI,ROLL,MODE,CODEC=p.AUDIO,p.UI,p.ROLL,p.MODE,p.CODEC
PARENT_SHA=p.PARENT_SHA
B207_MODE_SHA=p.B207_MODE_SHA
B207_CODEC_SHA=p.B207_CODEC_SHA
B217_ZIP_SHA="41e647859d6526d6f89e74a56f3f6985c4f192b4b7262fd8820b9fe8f915e5d4"
sha,need,codec=p.sha,p.need,p.codec

def parent_zip():
    name="Beta235_FM843_FIRST_CARRIER_Native_REVIEW_ONLY_DO_NOT_FLASH.zip"
    for path in sorted(prior.DEST.glob("source-*/"+name))+[Path.home()/"Downloads"/name]:
        if path.is_file() and not path.is_symlink() and sha(path.read_bytes())=="3616ba4ff0b360fecae295f7f1d1cfb104d5ea698992ae1a252f063054fc3d50":
            return path
    raise RuntimeError("STOP B241: exact B235 native review ZIP missing")

def verified_parent():
    import beta191_fm822_project_fx_repair as fx
    with zipfile.ZipFile(parent_zip()) as z:
        raw=z.read(prior.SOURCE)
        need(sha(raw)==cpu.PARENT_SHA,"B235 main SHA")
        for n in (AUDIO,UI,ROLL,MODE,fx.MODULE):
            need((PROJECT/n).read_bytes()==z.read(n),"B235 include drift "+n)
        need(codec(fx.module()).encode()==z.read(CODEC),"B235 codec mismatch")
        return raw.decode()

def transform(s):
    parent=previous.transform(s)
    need(parent==verified_parent(),"exact FM843 parent mismatch")
    result=newfx.refine(parent)
    need("bb210_headroom" not in result and "beta209_sampler_gate.inc" not in result,"B241 isolation failed")
    return result

def ram_text(elf):
    # Compare actual linked bytes, not merely section size.
    need(elf[:6]==b"\x7fELF\x01\x01","expected little-endian ELF32")
    off=struct.unpack_from("<I",elf,32)[0]
    size,count,index=struct.unpack_from("<HHH",elf,46)
    need(size==40 and 0<index<count and off+size*count<=len(elf),"ELF section geometry")
    hdr=[struct.unpack_from("<10I",elf,off+i*size) for i in range(count)]
    h=hdr[index];names=elf[h[4]:h[4]+h[5]]
    for h in hdr:
        if names[h[0]:].split(b"\0",1)[0]==b".ram_text":
            need(h[4]+h[5]<=len(elf),"ELF section range")
            return elf[h[4]:h[4]+h[5]]
    raise RuntimeError("STOP B241 missing .ram_text")

def exact_parent_ram():
    with zipfile.ZipFile(parent_zip()) as z:
        return ram_text(z.read("StageBK9_FM808_REVIEW_ONLY.elf"))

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
    gen=ROOT/'hardware/ac791n/build/beta43_src'
    core=cpu.inputs(gen)
    candidate=cpu.refine(core["bboy_msfa_core.c"].decode()).encode()
    with zipfile.ZipFile(parent_zip()) as z:
        need(candidate==z.read('bboy_msfa_first_carrier.c'),'FM843 core candidate drift')
    preview=newfx.inputs(ROOT)
    newfx.host(ROOT,preview)
    newfx.host_controls(ROOT,preview,source)
    additions.update(preview)
    additions.update(core)
    additions["bboy_msfa_first_carrier.c"]=candidate
    need(sha(additions[MODE])==B207_MODE_SHA and sha(additions[CODEC])==B207_CODEC_SHA,"B207 exact mode/codec hash")
    additions[CODEC]=newfx.preview_codec(additions[CODEC])
    out=DEST/("source-"+sha(source+b"".join(additions.values())))
    need(not DEST.is_symlink() and not out.is_symlink(),"unsafe output")
    out.mkdir(parents=True,exist_ok=True)
    src=out/SOURCE;util.safe_write(src,source)
    for n,v in additions.items():util.safe_write(out/n,v)
    report={"parent_source_sha256":PARENT_SHA,"exact_FM843_source_sha256":cpu.PARENT_SHA,"exact_FM843_native_zip_sha256":sha(parent_zip().read_bytes()),"source_sha256":sha(source),
            "experiment":"FM845 named character controls with live block-boundary handover; preserve FM843 core and legacy recall","gate_duration_extension":False,"performance_measured":False,"new_static_state":True,"worst_case_stack_proven":False,
            "includes":{n:sha(v) for n,v in additions.items()},
            "status":"SOURCE ONLY — DO NOT FLASH","flash_approved":False,"device_access":False,
            "splash_target_ms":3000,"lcd_buffer_bytes":15360,"fwsc_generated":False}
    files=[src]+[out/n for n in additions]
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
        need(cpu.inputs(gen)==core,'generated inputs changed during preparation')
        compiler.tc('cc','-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-c',out/'b237_state.c','-o',out/'b237_state.o')
        linked={};linker.actual_link(ROOT,out,src,linked,msfa_source=out/'bboy_msfa_first_carrier.c',extra_objects=(out/'b237_state.o',))
        app=out/"StageBK9_FM808_APP_LINK_ONLY.bin";elf=out/"StageBK9_FM808_REVIEW_ONLY.elf"
        sections=compiler.tc("common/bin/objdump","-h",elf)
        symbols=compiler.tc("common/bin/objdump","-t",elf)
        disasm=compiler.tc("common/bin/objdump","-d","-j",".ram_text",elf)
        textdis=compiler.tc("common/bin/objdump","-d","-j",".text",elf)
        sym={x["symbol"]:x for x in parse_symbols(symbols)}
        sec=parse_sections(sections);binary=app.read_bytes()
        free=linked["ram_remaining"];gap=0x5a000-0x4120-len(binary)
        ram_identical=ram_text(elf.read_bytes())==exact_parent_ram()
        guards=(ram_identical and free>=3072 and 244<=10272-free<=320 and gap>=4096 and sec[".ram_text"]["bytes"]==10588 and
                all(sym.get(n,{}).get("section")==".ram_text" for n in ("bb145_timer5_irq","fm1_input_tick")) and
                all(sym.get(n,{}).get("section")==".text" for n in ("bb_fm_render","b197_usb_service","b195_usb_service","b126_usb_service","b187_checksum_usb_review","bb72_sync_service")) and
                all(sym.get(n,{}).get("bytes")==v for n,v in (("bb903_strip",15360),("sx_out_q",256),("bb71d_mix",78),("bb71d_sample",1050),("bb164_velocity_full_q15",64))) and
                binary.count(b"B199 DROP TITLE UI")==1 and binary.count(b"B201 BELL AND COLOUR UI")==1 and binary.count(b"B203 REVERSE GATE BLACK UI")==1 and binary.count(b"B205 EDITABLE PIANO ROLL")==1 and binary.count(b"B207 SAVED SLICE MODES")==1 and binary.count(b"B212 PHASE DIAGNOSTICS")==1 and binary.count(b"B215 LOCAL DRY BUS")==0 and binary.count(b"FM-1_994")==2 and
                all(binary.count(m)==1 for m in (b"B195 PACKED BANK RESTORE REVIEW",b"B197 PACKED DRUM REVIEW",b"BB89 FULL FX PROJECT RECALL 782")))
        def memory_symbols(raw):
            off=struct.unpack_from("<I",raw,32)[0]
            size,count,idx=struct.unpack_from("<HHH",raw,46)
            need(size==40 and 0<idx<count and off+size*count<=len(raw),"ELF section geometry")
            rows=[struct.unpack_from("<10I",raw,off+i*size) for i in range(count)]
            sh=rows[idx];names=raw[sh[4]:sh[4]+sh[5]]
            sn=[names[h[0]:].split(b"\0",1)[0].decode() for h in rows]
            sy=rows[sn.index(".symtab")];st=rows[sy[6]];strings=raw[st[4]:st[4]+st[5]]
            result=Counter()
            for n,v,z,info,other,k in struct.iter_unpack("<IIIBBH",raw[sy[4]:sy[4]+sy[5]]):
                if k>=len(rows) or sn[k] not in (".data",".bss") or (info&15)==3:continue
                name=strings[n:].split(b"\0",1)[0].decode()
                if name and name!="_bss_end":
                    # Only compiler-generated local group names may vary. The
                    # exact address, extent, section and multiplicity remain required.
                    if (info>>4)==0 and re.fullmatch(r"\.L_MergedGlobals\.\d+",name):
                        name=".L_MergedGlobals.<local>"
                    result[(name,v,z,sn[k])]+=1
            geo={n:(rows[sn.index(n)][3],rows[sn.index(n)][5]) for n in (".data",".bss")}
            return result,geo
        with zipfile.ZipFile(parent_zip()) as z:
            old,oldgeo=memory_symbols(z.read("StageBK9_FM808_REVIEW_ONLY.elf"))
        new,newgeo=memory_symbols(elf.read_bytes())
        moved=list((old-new).elements())
        guards=guards and not moved and oldgeo['.data']==newgeo['.data'] and oldgeo['.bss'][0]==newgeo['.bss'][0] and 244<=newgeo['.bss'][1]-oldgeo['.bss'][1]<=320
        guards=guards and sym.get('bb237_filter_bank',{}).get('bytes')==240 and sym.get('bb237_res',{}).get('bytes')==1 and all(sym.get(n,{}).get('bytes')==1 for n in ('bb241_target','bb241_changed'))
        report["missing_or_moved_original_data_symbols"]=moved
        report["original_and_new_memory_geometry"]=[oldgeo,newgeo]
        report["candidate_core_sha256"]=cpu.CANDIDATE_SHA
        report["host_test_pass"]=True
        report["control_host_test_pass"]=True
        report["exact_FM845_source_sha256"]=newfx.PARENT
        report.update(status="NATIVE LINK REVIEW — DO NOT FLASH" if guards else "NATIVE GUARD STOP — DO NOT FLASH",
            native_app_bytes=len(binary),native_app_sha256=sha(binary),native_elf_sha256=sha(elf.read_bytes()),
            free_static_ram_bytes=free,gap_to_BBD1_bytes=gap,fast_sram_bytes=sec[".ram_text"]["bytes"],
            ram_text_identical_to_FM843=ram_identical,guards_pass=guards,delta_app_bytes=len(binary)-173896,delta_free_ram=free-10272)
        files += [app,elf,out/fx.MODULE,out/"bboy_msfa_core.o",out/"bboy_beta43.o",out/"crt0.o",out/"b237_state.o"]
        for name,body in (("sections.txt",sections),("symbols.txt",symbols),("ram_disassembly.txt",disasm),("text_disassembly.txt",textdis)):
            util.safe_write(out/name,body.encode());files.append(out/name)
    receipt=out/("B241_Native_Review.json" if link else "B241_Source_Review.json")
    util.safe_write(receipt,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode());files.append(receipt)
    target=out/("Beta241_FM846_FILTER_CHARACTERS_Native_REVIEW_ONLY_DO_NOT_FLASH.zip" if link else "Beta241_FM846_FILTER_CHARACTERS_Source_REVIEW_ONLY_DO_NOT_FLASH.zip")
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
