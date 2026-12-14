#!/usr/bin/env python3
"""B259 opt-in core activation / stock-power native REVIEW ONLY."""
import argparse,json,re,sys,tempfile,subprocess,zipfile
from pathlib import Path
from beta2572_isolated_diagnostic_review import ROOT,BUILD,APP,HOOK,END,OVERLAY,PARENT_APP_SHA,ALIASES,locate,parent_image
from beta2541_exact_relocation_review import review,sha,need,PARENT,CANDIDATE,PARENT_SHA,CANDIDATE_SHA,NEW_ELF_SHA
from beta253_lifecycle_emulator import sym,call,build_tool,sections
B258='B258_FM847_DIAGNOSTIC_PACKAGE_REVIEW_ONLY.zip'
B258_SHA='de955948deafa8def01b591fe9521c7efc036ec0b84170c43a8778b127556bde'
EXTRA={'bb145_irq_in':0x01c1a180,'fm1_input_scan':0x02014c76,'b251_start_review':0x0201e516,'b251_quiet':0x0201e3e0,'b251_begin_half':0x0201e4ea,'b251_batch':0x01c1e580,'b228_mb':0x01c1d900,'b228_stack':0x01c1d980}
def stock_evidence(path,tc,out):
    raw=path.read_bytes();need(sha(raw)==tc.STOCK_SHA256,'exact official V15 only')
    logical,_=tc.fwsc_unskew(raw);_,_,chip,_,entries=tc.outer_entries(logical)
    need(chip=='AC791N' and len(entries)==8,'stock outer layout')
    flash=next(x['data'] for x in entries if x['name']=='flash.bin')
    region,area,app,*_=tc.inspect_stock_region(flash)
    code=region[app['offset']:app['offset']+app['size']]
    # Evidence only; independent instruction decoding and comparison required.
    start,end=0x02004f90,0x0200509e
    data=code[start-APP:end-APP]
    need(len(data)==end-start,'stock power span')
    (out/'stock_power_span.hex').write_text('\n'.join(f'{start+i:08x}: '+data[i:i+16].hex(' ') for i in range(0,len(data),16))+'\n')
    return dict(stock_sha256=sha(raw),stock_app_sha256=sha(code),power_span_sha256=sha(data),stock_instruction_review_pending=True)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('parent','candidate','b258','stock'):ap.add_argument('--'+n,type=Path)
    a=ap.parse_args();BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B259_CORE_ACTIVATION_',dir=BUILD))
    report=dict(guards_pass=False,flash_approved=False,device_access=False,fwsc_generated=False,physical_activation_proven=False,physical_power_proven=False,physical_watchdog_proven=False,physical_irq_safety_proven=False)
    try:
        parent=locate(a.parent,PARENT,'B252_FM846_LAYOUT_REVIEW_*',PARENT_SHA)
        candidate=locate(a.candidate,CANDIDATE,'B254_FM846_STORAGE_REVIEW_*',CANDIDATE_SHA)
        package=locate(a.b258,B258,'B258_PACKAGE_REVIEW_*',B258_SHA)
        need(review(parent,candidate)['native_layout_review_pass'],'B254.1 acceptance')
        with zipfile.ZipFile(package) as z:
            need(z.testzip() is None,'B258 CRC')
            rec=json.loads(z.read('receipt.json'))
            need(rec['guards_pass'] and sha(z.read('FM847_Beta258_POWER_DIAGNOSTIC_REVIEW_ONLY_DO_NOT_FLASH.fwsc'))==rec['candidate_sha256']=='e34b80a81dddbb0f3be287f62d1104381ada899690f894828433039b84cf2a6e','exact FM847 checkpoint')
        with zipfile.ZipFile(candidate) as z:
            raw=z.read('B254_FULL_LINK_REVIEW_ONLY.elf');sytext=z.read('symbols.txt').decode()
            image,geo,sy=parent_image(raw,sytext)
            for n in ('b250_render.h','b247_protocol.h','bboy_msfa_core.h'):(out/n).write_bytes(z.read(n))
        need(all(sym(sytext,n)==v for n,v in EXTRA.items()),'exact worker/input symbols')
        aliases={n:x[0] for n,x in ALIASES.items()};aliases.update(EXTRA)
        for n in ('b259_activation.c','b259_power.h','b259_power_host.c'):
            data=(ROOT/'scripts'/n).read_bytes()
            need(data==subprocess.check_output(['git','show','HEAD:scripts/'+n],cwd=ROOT),'working tree drift '+n)
            (out/n).write_bytes(data)
        host=out/'host_power_test'
        flags=['-std=c11','-Wall','-Wextra','-Werror']
        def host_run(cmd,log):
            run=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
            (out/log).write_text(run.stdout+run.stderr);need(run.returncode==0,log)
        host_run(['cc',*flags,str(out/'b259_power_host.c'),'-o',str(host)],'host_compile.log')
        host_run([str(host)],'host_power.log');host.unlink()
        host_run(['cc',*flags,'-DB259_HOST_SYNTAX_ONLY','-fsyntax-only',str(out/'b259_activation.c')],'host_overlay.log')
        report['host_power_pass']=True
        sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'));import build_beta01 as tc
        if a.stock:stock=a.stock
        else:
            paths=list((Path.home()/'Downloads').glob('*.fwsc'))+list((Path.home()/'Documents').glob('*.fwsc'))+list(BUILD.rglob('FM-1.fwsc'))+list((ROOT/'hardware/ac791n').glob('*.fwsc'))
            stock=next((f for f in paths if f.is_file() and not f.is_symlink() and f.stat().st_size<2000000 and sha(f.read_bytes())==tc.STOCK_SHA256),None)
        if stock:report.update(stock_evidence(stock,tc,out))
        else:report['stock_instruction_review_pending']=True;report['stock_evidence']='exact V15 not located; supply --stock for review'
        ld=out/'overlay.ld'
        ld.write_text('\n'.join(f'{n} = 0x{v:08x};' for n,v in aliases.items())+'\n'+'''ENTRY(b259_entry)
SECTIONS {
 .text 0x02030e30 : { KEEP(*(.text.b259_entry)) *(.text*) *(.rodata*) . = ALIGN(4); }
 .forbidden : { *(.data*) *(.sdata*) *(.bss*) *(.sbss*) *(COMMON) }
 /DISCARD/ : { *(.comment) *(.note*) }
}
ASSERT(SIZEOF(.forbidden)==0,"no overlay RAM allocation")
''')
        rt=ROOT/'scripts/b253_overlay_runtime.c'
        need(sha(rt.read_bytes())=='b62eb0723bc10de518c2ff55fc5a5a7f992efd9b623bcef5f8184412a486a3f5','runtime pin')
        (out/'runtime.c').write_bytes(rt.read_bytes())
        flags=['-std=c11','-Os','-ffunction-sections','-fdata-sections','-fno-builtin','-Wall','-Werror']
        obj=out/'overlay.o';rtobj=out/'runtime.o';linked=out/'B259_ACTIVATION_REVIEW_ONLY.elf'
        build_tool(tc,out,'cc',*flags,'-c',out/'b259_activation.c','-o',obj)
        build_tool(tc,out,'cc',*flags,'-ffreestanding','-c',out/'runtime.c','-o',rtobj)
        build_tool(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b259_entry','-T',ld,obj,rtobj,'-o',linked)
        symbols=tc.tc('common/bin/objdump','-t',linked);(out/'overlay_symbols.txt').write_text(symbols)
        dis=tc.tc('common/bin/objdump','-d','-j','.text',linked);(out/'overlay_disassembly.txt').write_text(dis)
        (out/'overlay_sections.txt').write_text(tc.tc('common/bin/objdump','-h',linked))
        code=sections(linked.read_bytes())['.text']
        need(sym(symbols,'b259_entry')==OVERLAY and 0<len(code)<=16384,'overlay placement')
        for n in ('b251_start_review','b251_quiet','b251_begin_half','b250_get_link','fm1_input_scan','show_normal','b250_audio_fault'):
            need(re.search(r'<'+n+r'\s*:',dis),'missing linked reference '+n)
        need(not re.search(r'<(?:b228_entry|b251_compute|fm1_p33_read)\s*:',dis),'unexpected external call')
        at=HOOK-APP
        composite=image[:at]+call(HOOK,OVERLAY)+image[at+4:]+b'\xff'*(OVERLAY-END)+code
        need(composite[:at]==image[:at] and composite[at+4:len(image)]==image[at+4:],'original code modified')
        gap=0x5a000-0x4120-len(composite);need(gap>=4096,'app reserve')
        report.update(guards_pass=True,status='NATIVE OPT-IN ACTIVATION REVIEW ONLY - DO NOT FLASH',
                      source_sha256=sha((out/'b259_activation.c').read_bytes()),parent_elf_sha256=NEW_ELF_SHA,original_app_sha256=PARENT_APP_SHA,
                      overlay_elf_sha256=sha(linked.read_bytes()),overlay_text_sha256=sha(code),composite_app_sha256=sha(composite),
                      composite_app_bytes=len(composite),app_gap_bytes=gap,static_ram_free=4004,
                      activation_code_reachable_if_opted_in=True,linked_instruction_review_pending=True)
    except (OSError,ValueError,KeyError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile,SystemExit) as e:report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B259_FM847_CORE_ACTIVATION_REVIEW_ONLY.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.suffix in ('.c','.h','.o','.elf','.ld','.json','.txt','.log','.hex'):z.write(f,f.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(not report['guards_pass'])
if __name__=='__main__':raise SystemExit(main())
