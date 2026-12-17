#!/usr/bin/env python3
"""B261 opt-in live CPU1 overlay, exact-parent native review only."""
import argparse,json,re,sys,tempfile,subprocess,zipfile
from pathlib import Path
from beta2572_isolated_diagnostic_review import ROOT,BUILD,APP,HOOK,END,OVERLAY,PARENT_APP_SHA,ALIASES,locate,parent_image
from beta2541_exact_relocation_review import review,sha,need,PARENT,CANDIDATE,PARENT_SHA,CANDIDATE_SHA,NEW_ELF_SHA
from beta253_lifecycle_emulator import sym,call,build_tool,sections
import stageaz_fwsc as fw
B259='B259_FM847_CORE_ACTIVATION_REVIEW_ONLY.zip'
B259_SHA='a523d84876ae527dc1c9953101d5a7cb41da303d11fcfcc437aa863d51bc886a'
B260_SHA='b3d4cb6056beae615a292f1e9add198cb52bb9a11f57b2178878d955abfef22c'
FM848_SHA='bd01e40cfad6e15bf3fea5e5255f1c48db0a728c51603b77fc3d6c3c43e81ed6'
B259_ELF_SHA='e1da55ca4bc664d5dffebabb323915ec5b78f2c37a8d12de04904f8b2cba2ad0'
B259_APP_SHA='046f1b6074c342a0db079a38b251aa59a8996b9955d7be87fc46d169035f9b46'
EXTRA={'bb145_irq_in':0x01c1a180,'fm1_input_scan':0x02014c76,'b251_start_review':0x0201e516,'b251_quiet':0x0201e3e0,'b251_batch':0x01c1e580,'b228_mb':0x01c1d900,'bb_audio_init':0x02000872,'flash_ok':0x01c18c3e,'attempted':0x01c1f024,'enabled':0x01c1f014,'failed':0x01c1f010}
HOOKS=((HOOK,'show_normal','b261_prepare','bfea8bc2'),(0x0201cc26,'bb_audio_init','b261_launch','bfea241e'),(0x0200b444,'bb903_text','b261_perf','bfea1ced'))
PIN={'b261_live.c':'eaeb7172ce5174e13cb6429c0d50bf7ba0c00d436aeef832869d63a94bdac0cb','b261_gate.h':'2faefcbcf9baf3acdc8061d1d0541d5aa8682d38cc9350febfa82d75e28f5a0a','b261_gate_host.c':'9ab04b4ea815a670ac94df6e4cec6364dd2912e9fdebf92bde12d50b438a0e8b'}
def checkpoint(explicit):
    paths=[explicit] if explicit else list((Path.home()/'Downloads').glob('*848*.fwsc'))+list((Path.home()/'Downloads').glob('*260*.zip'))+list(BUILD.rglob('*848*.fwsc'))+list(BUILD.rglob('*260*.zip'))
    for p in paths:
        if not p.is_file() or p.is_symlink() or p.stat().st_size>20_000_000:continue
        raw=p.read_bytes()
        if sha(raw)==FM848_SHA:return raw
        if sha(raw)==B260_SHA:
            with zipfile.ZipFile(p) as z:
                need(z.testzip() is None,'B260 CRC')
                raw=z.read('FM848_Beta260_CORE_ACTIVATION_REVIEW_ONLY_DO_NOT_FLASH.fwsc')
                need(sha(raw)==FM848_SHA,'B260 candidate hash');return raw
    raise ValueError('exact FM848 FWSC or B260 ZIP missing; use --checkpoint')
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('parent','candidate','b259','checkpoint'):ap.add_argument('--'+n,type=Path)
    a=ap.parse_args();BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B261_LIVE_CORE_',dir=BUILD))
    report=dict(guards_pass=False,flash_approved=False,fwsc_generated=False,device_access=False,physical_live_dsp_proven=False,physical_speedup_proven=False,physical_storage_safety_proven=False)
    try:
        parent=locate(a.parent,PARENT,'B252_FM846_LAYOUT_REVIEW_*',PARENT_SHA)
        candidate=locate(a.candidate,CANDIDATE,'B254_FM846_STORAGE_REVIEW_*',CANDIDATE_SHA)
        previous=locate(a.b259,B259,'B259_CORE_ACTIVATION_*',B259_SHA)
        need(review(parent,candidate)['native_layout_review_pass'],'B254.1 acceptance')
        with zipfile.ZipFile(candidate) as z,zipfile.ZipFile(previous) as q:
            need(z.testzip() is None and q.testzip() is None,'archive CRC')
            raw=z.read('B254_FULL_LINK_REVIEW_ONLY.elf');sytext=z.read('symbols.txt').decode()
            image,geo,sy=parent_image(raw,sytext)
            need(all(sym(sytext,n)==v for n,v in EXTRA.items()),'exact worker/UI aliases')
            before=q.read('B259_ACTIVATION_REVIEW_ONLY.elf');need(sha(before)==B259_ELF_SHA,'B259 ELF pin')
            oldcode=sections(before)['.text'];at=HOOK-APP
            old=image[:at]+call(HOOK,OVERLAY)+image[at+4:]+b'\xff'*(OVERLAY-END)+oldcode
            need(len(old)==202308 and sha(old)==B259_APP_SHA,'exact FM848 native composite')
            for n in ('b250_render.h','b247_protocol.h','bboy_msfa_core.h'):
                need(q.read(n)==z.read(n),'original ABI header '+n)
            for n in ('b250_render.h','b247_protocol.h','bboy_msfa_core.h','b259_power.h','b259_power_host.c','runtime.c'):(out/n).write_bytes(q.read(n))
        need(sha((out/'b259_power.h').read_bytes())=='53c541fde6890a3e2d2703bb561fce46b2b698ebd1b7f962fc59606ecbe9d7a0','unchanged B259 power sequence')
        fwsc=checkpoint(a.checkpoint);_,parts=fw.parse(fwsc,'FM-1_848');plain=fw.decrypt_flash(parts[0]['raw'])
        need(plain[0x4120:0x4120+len(old)].replace(b'FM-1_848',b'FM-1_994')==old,'installed checkpoint application')
        for n,h in PIN.items():
            data=(ROOT/'scripts'/n).read_bytes();need(sha(data)==h,'patch source changed '+n);(out/n).write_bytes(data)
        aliases={n:x[0] for n,x in ALIASES.items()};aliases.update(EXTRA)
        for addr,original,new,expected in HOOKS:
            at=addr-APP;need(image[at:at+4]==call(addr,aliases[original])==bytes.fromhex(expected),'original hook bytes '+new)
        need(image[0x02022122-APP:0x02022122-APP+25]==b'HOLD 2-6 KEYS + SEL USER\x00','performance hint string')
        flags=['-std=c11','-Wall','-Wextra','-Werror']
        def host_run(cmd,log):
            p=subprocess.run(cmd,capture_output=True,text=True,timeout=60);(out/log).write_text(p.stdout+p.stderr);need(p.returncode==0,log)
        for source,tag in [('b261_gate_host.c','gate'),('b259_power_host.c','power')]:
            host=out/('host_'+tag);host_run(['cc',*flags,str(out/source),'-o',str(host)],tag+'_compile.log');host_run([str(host)],tag+'_test.log');host.unlink()
        host_run(['cc',*flags,'-DB259_HOST_SYNTAX_ONLY','-fsyntax-only',str(out/'b261_live.c')],'host_overlay.log')
        report['host_tests_pass']=True
        ld=out/'overlay.ld';ld.write_text('\n'.join(f'{n} = 0x{v:08x};' for n,v in aliases.items())+'\n'+'''ENTRY(b261_prepare)
SECTIONS {
 .text 0x02030e30 : { KEEP(*(.text.b261_prepare)) KEEP(*(.text.b261_launch)) KEEP(*(.text.b261_perf)) *(.text*) *(.rodata*) . = ALIGN(4); }
 .forbidden : { *(.data*) *(.sdata*) *(.bss*) *(.sbss*) *(COMMON) }
 /DISCARD/ : { *(.comment) *(.note*) }
}
ASSERT(SIZEOF(.forbidden)==0,"no overlay RAM allocation")
''')
        sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'));import build_beta01 as tc
        flags=['-std=c11','-Os','-ffunction-sections','-fdata-sections','-fno-builtin','-Wall','-Werror']
        obj=out/'overlay.o';rt=out/'runtime.o';linked=out/'B261_LIVE_CORE_REVIEW_ONLY.elf'
        build_tool(tc,out,'cc',*flags,'-c',out/'b261_live.c','-o',obj)
        build_tool(tc,out,'cc',*flags,'-ffreestanding','-c',out/'runtime.c','-o',rt)
        build_tool(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b261_prepare','-u','b261_launch','-u','b261_perf','-T',ld,obj,rt,'-o',linked)
        symbols=tc.tc('common/bin/objdump','-t',linked);(out/'overlay_symbols.txt').write_text(symbols)
        dis=tc.tc('common/bin/objdump','-d','-j','.text',linked);(out/'overlay_disassembly.txt').write_text(dis)
        (out/'overlay_sections.txt').write_text(tc.tc('common/bin/objdump','-h',linked))
        raw=linked.read_bytes();sec=sections(raw);code=sec['.text']
        need(sym(symbols,'b261_prepare')==OVERLAY and 0<len(code)<=16384,'overlay size/entry')
        need(not any(sec.get(n,b'') for n in ('.data','.sdata','.bss','.sbss','.forbidden','.ram_text')),'overlay allocates RAM')
        for n in ('b251_start_review','bb_audio_init','b254_flash_guard','show_normal','bb903_text','b250_get_link'):
            need(re.search(r'<'+n+r'\s*:',dis),'missing external reference '+n)
        need(not re.search(r'<(?:b228_entry|b251_compute|fm1_p33_read)\s*:',dis),'unexpected direct call')
        composite=bytearray(image);changes=[]
        for addr,original,new,expected in HOOKS:
            dst=sym(symbols,new);need(OVERLAY<=dst<OVERLAY+len(code),'entry outside overlay '+new)
            at=addr-APP;replacement=call(addr,dst);composite[at:at+4]=replacement
            changes.append(dict(address=hex(addr),target=new,destination=hex(dst),before=expected,after=replacement.hex()))
        allowed={addr-APP+i for addr,*_ in HOOKS for i in range(4)}
        need(all(a==b or i in allowed for i,(a,b) in enumerate(zip(image,composite))),'unexpected original application change')
        composite+=b'\xff'*(OVERLAY-END)+code
        gap=0x5a000-0x4120-len(composite);need(gap>=4096,'app reserve')
        report.update(guards_pass=True,status='NATIVE LIVE CORE REVIEW ONLY - DO NOT FLASH',parent_elf_sha256=NEW_ELF_SHA,checkpoint_fm848_sha256=FM848_SHA,overlay_elf_sha256=sha(raw),overlay_text_sha256=sha(code),overlay_bytes=len(code),composite_app_sha256=sha(composite),composite_app_bytes=len(composite),app_gap_bytes=gap,original_static_ram_free=4004,original_ram_load_images_exact=True,original_render_transport_and_storage_guards_exact=True,hook_changes=changes,linked_instruction_review_pending=True)
    except (OSError,ValueError,KeyError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile,SystemExit) as e:report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B261_FM848_LIVE_CORE_NATIVE_REVIEW_ONLY.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.suffix in ('.c','.h','.o','.elf','.ld','.json','.txt','.log'):z.write(f,f.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(not report['guards_pass'])
if __name__=='__main__':raise SystemExit(main())
