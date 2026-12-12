#!/usr/bin/env python3
"""B233 FM835 boot-only core1 fixed self-test.
Reuses the B207 source lineage and native build guards; no hardware access.
No gate-duration changes, no new project format, no FWSC.
"""
from pathlib import Path
import argparse,sys,zipfile,json,io,struct
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools"),str(ROOT/"companion")]
import beta207_fm830_sampler_modes_review as p
import beta217_fm835_audio_priority_review as previous
import beta228_core1_boot_transform as cpu
from collections import Counter
DEST=ROOT/"hardware/ac791n/build/beta233_core1_raw_keys_review"
PROJECT=p.PROJECT
SOURCE="B233_FM842_CORE1_RAW_KEYS_REVIEW_ONLY_DO_NOT_FLASH.c"
AUDIO,UI,ROLL,MODE,CODEC=p.AUDIO,p.UI,p.ROLL,p.MODE,p.CODEC
PARENT_SHA=p.PARENT_SHA
B207_MODE_SHA=p.B207_MODE_SHA
B207_CODEC_SHA=p.B207_CODEC_SHA
B217_ZIP_SHA="41e647859d6526d6f89e74a56f3f6985c4f192b4b7262fd8820b9fe8f915e5d4"
sha,need,codec=p.sha,p.need,p.codec

def parent_zip():
    name="Beta217_FM835_AUDIO_PRIORITY_Native_REVIEW_ONLY_DO_NOT_FLASH.zip"
    for path in sorted(previous.DEST.glob("source-*/"+name))+[Path.home()/"Downloads"/name]:
        if path.is_file() and not path.is_symlink() and sha(path.read_bytes())==B217_ZIP_SHA:
            return path
    raise RuntimeError("STOP B233: exact B217 native review ZIP missing")

def verified_parent():
    import beta191_fm822_project_fx_repair as fx
    with zipfile.ZipFile(parent_zip()) as z:
        raw=z.read(previous.SOURCE)
        need(sha(raw)==cpu.PARENT_SHA,"B217 main SHA")
        for n in (AUDIO,UI,ROLL,MODE,fx.MODULE):
            need((PROJECT/n).read_bytes()==z.read(n),"B217 include drift "+n)
        need(codec(fx.module()).encode()==z.read(CODEC),"B217 codec mismatch")
        return raw.decode()

def transform(s):
    parent=previous.transform(s)
    need(parent==verified_parent(),"exact FM835 parent mismatch")
    result=parent # exact original FM835 translation unit
    need("bb210_headroom" not in result and "beta209_sampler_gate.inc" not in result,"B233 isolation failed")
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
    raise RuntimeError("STOP B233 missing .ram_text")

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
    for n in ('b229_core1_boot.c','b229_core1_entry.S','b233_preboot.c','b228_selftest_math.h','b231_gate.h'):
        additions[n]=(PROJECT/n).read_bytes()
    for name,digest in {
        'b229_core1_boot.c':'ab5d3ee55f86986fb63339bf20bbb1f7aa578097fcec8c56b9ee5f166c54a17a',
        'b229_core1_entry.S':'a019f9bacec3a12ce8aefbc0769920f3bf32fda15d5ce065440225c0d88ff86b',
        'b228_selftest_math.h':'eaa23764456eb4a8b5a523a2c5893198abd0bcff002377a34f9cfebcaaa30d99',
        'b231_gate.h':'33dccdafa2c3e8367f9d55337360d6d5a6da9b24ccd09f5d8ab61a0763ab3864'
    }.items():need(sha(additions[name])==digest,'diagnostic input drift '+name)
    startup=ROOT/'hardware/ac791n/.deps/sloop-fm1/firmware/crt0.S'
    old_start=startup.read_bytes()
    need(sha(old_start)=='2212471c4a70e94022ba24ef65a4b208fadd5f7e33f80745c5f5e8b9f4aa840c' and old_start.count(b'call fm1_cstart')==1,'exact crt0 call anchor')
    additions['crt0_parent.S']=old_start
    additions['crt0_b229.S']=old_start.replace(b'call fm1_cstart',b'call b229_preboot\n\tcall fm1_cstart',1)
    need(sha(additions[MODE])==B207_MODE_SHA and sha(additions[CODEC])==B207_CODEC_SHA,"B207 exact mode/codec hash")
    out=DEST/("source-"+sha(source+b"".join(additions.values())))
    need(not DEST.is_symlink() and not out.is_symlink(),"unsafe output")
    out.mkdir(parents=True,exist_ok=True)
    src=out/SOURCE;util.safe_write(src,source)
    for n,v in additions.items():util.safe_write(out/n,v)
    report={"parent_source_sha256":PARENT_SHA,"exact_FM835_source_sha256":cpu.PARENT_SHA,"exact_FM835_native_zip_sha256":B217_ZIP_SHA,"source_sha256":sha(source),
            "experiment":"raw octave matrix sampling; exact FM835 main source; no audio work","gate_duration_extension":False,"performance_measured":False,"new_static_state":True,"core1_stack_bytes":3072,"core1_mailbox_bytes":128,"worst_case_stack_proven":False,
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
        # Separate objects appended to preserve baseline source/object order.
        hal=ROOT/'hardware/ac791n/.deps/sloop-fm1/firmware/hal'
        srcdir=ROOT/'hardware/ac791n/.deps/sloop-fm1/firmware/src'
        flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function','-I'+str(hal.relative_to(ROOT)),'-I'+str(srcdir.relative_to(ROOT))]
        for n in ('b229_core1_boot','b233_preboot'):
            compiler.tc('cc',*flags,'-c',out/(n+'.c'),'-o',out/(n+'.o'))
        compiler.tc('cc','-c',out/'b229_core1_entry.S','-o',out/'b229_core1_entry.o')
        linked={};linker.actual_link(ROOT,out,src,linked,extra_objects=(out/'b229_core1_entry.o',out/'b229_core1_boot.o',out/'b233_preboot.o'),startup_source=out/'crt0_b229.S')
        app=out/"StageBK9_FM808_APP_LINK_ONLY.bin";elf=out/"StageBK9_FM808_REVIEW_ONLY.elf"
        sections=compiler.tc("common/bin/objdump","-h",elf)
        symbols=compiler.tc("common/bin/objdump","-t",elf)
        disasm=compiler.tc("common/bin/objdump","-d","-j",".ram_text",elf)
        textdis=compiler.tc("common/bin/objdump","-d","-j",".text",elf)
        sym={x["symbol"]:x for x in parse_symbols(symbols)}
        sec=parse_sections(sections);binary=app.read_bytes()
        free=linked["ram_remaining"];gap=0x5a000-0x4120-len(binary)
        ram_identical=ram_text(elf.read_bytes())==exact_parent_ram()
        guards=(ram_identical and free>=3072 and 3232<=10272-free<=4608 and gap>=4096 and sec[".ram_text"]["bytes"]==10588 and
                all(sym.get(n,{}).get("section")==".ram_text" for n in ("bb145_timer5_irq","fm1_input_tick")) and
                all(sym.get(n,{}).get("section")==".text" for n in ("bb_fm_render","b197_usb_service","b195_usb_service","b126_usb_service","b187_checksum_usb_review","bb72_sync_service")) and
                all(sym.get(n,{}).get("bytes")==v for n,v in (("bb903_strip",15360),("sx_out_q",256),("bb71d_mix",78),("bb71d_sample",1050),("bb164_velocity_full_q15",64))) and
                binary.count(b"B199 DROP TITLE UI")==1 and binary.count(b"B201 BELL AND COLOUR UI")==1 and binary.count(b"B203 REVERSE GATE BLACK UI")==1 and binary.count(b"B205 EDITABLE PIANO ROLL")==1 and binary.count(b"B207 SAVED SLICE MODES")==1 and binary.count(b"B212 PHASE DIAGNOSTICS")==1 and binary.count(b"B215 LOCAL DRY BUS")==0 and binary.count(b"FM-1_994")==2 and binary.count(b"B233 RAW OCTAVE BOOT GATE")==1 and
                all(binary.count(m)==1 for m in (b"B195 PACKED BANK RESTORE REVIEW",b"B197 PACKED DRUM REVIEW",b"BB89 FULL FX PROJECT RECALL 782")))
        # Compare actual ELF symbols, not a dict that loses duplicate local
        # symbol names from independent compilation units.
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
                if name and name!="_bss_end":result[(name,v,z,sn[k])]+=1
            geo={n:(rows[sn.index(n)][3],rows[sn.index(n)][5]) for n in (".data",".bss")}
            return result,geo
        with zipfile.ZipFile(parent_zip()) as z:
            old,oldgeo=memory_symbols(z.read("StageBK9_FM808_REVIEW_ONLY.elf"))
        new,newgeo=memory_symbols(elf.read_bytes())
        moved=list((old-new).elements())
        stack_start=compiler.symval(symbols,"b228_stack")
        stack_top=compiler.symval(symbols,"b228_stack_top")
        mb_start=compiler.symval(symbols,"b228_mb")
        diag=compiler.symval(symbols,"b229_diag_begin")
        new_end=compiler.symval(symbols,"_bss_end")
        original_end=sum(oldgeo[".bss"])
        guards=guards and sha(source)==cpu.PARENT_SHA and not moved and oldgeo[".data"]==newgeo[".data"] and oldgeo[".bss"][0]==newgeo[".bss"][0] and diag==original_end==0x01c1d7e0 and mb_start==diag+32 and mb_start%64==0 and stack_start==mb_start+128 and stack_top-stack_start==3072 and stack_top<=new_end
        report["core1_mailbox_range"]=[mb_start,mb_start+128]
        report["core1_stack_range"]=[stack_start,stack_top]
        report["missing_or_moved_original_data_symbols"]=moved
        report["original_and_new_memory_geometry"]=[oldgeo,newgeo]
        report["diagnostic_base"]=diag
        report.update(status="NATIVE LINK REVIEW — DO NOT FLASH" if guards else "NATIVE GUARD STOP — DO NOT FLASH",
            native_app_bytes=len(binary),native_app_sha256=sha(binary),native_elf_sha256=sha(elf.read_bytes()),
            free_static_ram_bytes=free,gap_to_BBD1_bytes=gap,fast_sram_bytes=sec[".ram_text"]["bytes"],
            ram_text_identical_to_FM835=ram_identical,guards_pass=guards,delta_app_bytes=len(binary)-173916,delta_free_ram=free-10272)
        files += [app,elf,out/fx.MODULE,out/"b229_core1_boot.o",out/"b229_core1_entry.o",out/"b233_preboot.o",out/"crt0.o",out/"bboy_beta43.o",out/"bboy_msfa_core.o"]
        for name,body in (("sections.txt",sections),("symbols.txt",symbols),("ram_disassembly.txt",disasm),("text_disassembly.txt",textdis)):
            util.safe_write(out/name,body.encode());files.append(out/name)
    receipt=out/("B233_Native_Review.json" if link else "B233_Source_Review.json")
    util.safe_write(receipt,(json.dumps(report,indent=2,sort_keys=True)+"\n").encode());files.append(receipt)
    target=out/("Beta233_FM842_CORE1_RAW_KEYS_Native_REVIEW_ONLY_DO_NOT_FLASH.zip" if link else "Beta233_FM842_CORE1_RAW_KEYS_Source_REVIEW_ONLY_DO_NOT_FLASH.zip")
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
