#!/usr/bin/env python3
"""B269: sparse resonant-filter timing on the exact FM851 checkpoint."""
import argparse,json,re,sys,tempfile,subprocess,zipfile
from pathlib import Path
from beta2572_isolated_diagnostic_review import ROOT,BUILD,APP,END,OVERLAY,locate,parent_image
from beta2541_exact_relocation_review import review,sha,need,PARENT,CANDIDATE,PARENT_SHA,CANDIDATE_SHA,NEW_ELF_SHA
from beta253_lifecycle_emulator import sym,call,build_tool,sections
import stageaz_fwsc as fw
PRIOR_SHA='e042b075d1b5829e87c3f2e7d448396da9143a3998c08fd1b40e0a34f7ff6e40'
FW_SHA='d946dac78d8c81e0cc0b4e6e864bf610be21ec7eea18ead74a5654c46da4553c'
PRIOR_APP='0a709e8a559e23fedbef1ba4392b529fe6a73d567259153e8e1abed1f9b99bea'
PRIOR_ELF='bc600633e32555800a6340b6b0fb9d5b44b60b8ccec13aebcbe86a898d66d9f2'
BASE=0x020317e4
# Fixed original symbols and exact B265 overlay addresses. Reserve 32 bytes
# from the reviewed free static RAM interval, explicitly initialized at startup.
STATS=0x01c1f05c
ALIASES={'b237_run':0x0201e008,'b251_begin_half':0x0201e4ea,'bb903_text':0x02008e80,'bb212_num':0x02009146}
PRIOR_ALIASES={'b265_prepare':0x02030e30,'b265_footer':0x020314aa}
HOOKS={
    0x0201cb64:('80ea64a1','b265_prepare','b269_prepare'),
    0x020034d8:('80ea07d8','b251_begin_half','b269_begin_half'),
    0x020016dc:('80ea94e4','b237_run','b269_filter'),
    0x0200b516:('81eac82f','b265_footer','b269_footer'),
}

def checkpoint(explicit):
    paths=[explicit] if explicit else list((Path.home()/'Downloads').glob('*851*.fwsc'))+list(BUILD.rglob('*851*.fwsc'))
    for f in paths:
        if f.is_file() and not f.is_symlink() and f.stat().st_size==699956 and sha(f.read_bytes())==FW_SHA:return f.read_bytes()
    raise ValueError('exact FM851 FWSC missing; use --fm851')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('parent','candidate','b265','fm851'):ap.add_argument('--'+n,type=Path)
    a=ap.parse_args();BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B269_FILTER_PROFILE_',dir=BUILD))
    report=dict(guards_pass=False,flash_approved=False,device_access=False,fwsc_generated=False,physical_profile_verified=False,physical_audio_equivalence_proven=False)
    try:
        parent=locate(a.parent,PARENT,'B252_FM846_LAYOUT_REVIEW_*',PARENT_SHA)
        candidate=locate(a.candidate,CANDIDATE,'B254_FM846_STORAGE_REVIEW_*',CANDIDATE_SHA)
        prior=locate(a.b265,'B265_FM850_AUTO_CORE_NATIVE_REVIEW_ONLY.zip','B265_AUTO_CORE_*',PRIOR_SHA)
        need(review(parent,candidate)['native_layout_review_pass'],'B254.1 acceptance')
        with zipfile.ZipFile(candidate) as z,zipfile.ZipFile(prior) as q:
            need(z.testzip() is None and q.testzip() is None,'archive CRC')
            raw=z.read('B254_FULL_LINK_REVIEW_ONLY.elf');sytext=z.read('symbols.txt').decode();image,geo,sy=parent_image(raw,sytext)
            need(all(sym(sytext,n)==v for n,v in ALIASES.items()),'exact state/function aliases')
            receipt=json.loads(q.read('receipt.json'));need(receipt['guards_pass'] and not receipt['flash_approved'],'prior native receipt')
            prev=q.read('B265_AUTO_CORE_REVIEW_ONLY.elf');need(sha(prev)==PRIOR_ELF,'exact prior ELF')
            old=bytearray(image)
            for h in receipt['hook_changes']:
                at=int(h['address'],16)-APP;need(old[at:at+4].hex()==h['before'],'prior hook');old[at:at+4]=bytes.fromhex(h['after'])
            old+=b'\xff'*(OVERLAY-END)+sections(prev)['.text'];need(len(old)==202436 and sha(old)==PRIOR_APP and APP+len(old)==BASE,'exact FM851 composite')
            need(sym(sytext,'_bss_end')==STATS and 0x01c20000-(STATS+32)>=3072,'explicit profiler RAM reserve')
            prior_symbols=q.read('overlay_symbols.txt').decode();need(all(sym(prior_symbols,n)==v for n,v in PRIOR_ALIASES.items()),'prior overlay aliases')
            dis=z.read('text_disassembly.txt').decode()+z.read('ram_text_disassembly.txt').decode()
            refs=[int(m.group(1),16) for m in re.finditer(r'^\s*([0-9a-f]+):[^\n]*\bcall[^\n]*<b237_run\s*:',dis,re.M)]
            need(refs==[0x020016dc],'sole original resonant filter call')
            for n in ('b237_filter.h','b237_coeff.h','b237_state.c'):(out/n).write_bytes(z.read(n))
        f=checkpoint(a.fm851);_,parts=fw.parse(f,'FM-1_851');plain=fw.decrypt_flash(parts[0]['raw']);need(plain[0x4120:0x4120+len(old)].replace(b'FM-1_851',b'FM-1_994')==old,'FM851 package checkpoint')
        all_aliases={**ALIASES,**PRIOR_ALIASES,'b269_stats':STATS}
        for addr,(expected,target,newtarget) in HOOKS.items():
            at=addr-APP;need(old[at:at+4]==call(addr,all_aliases[target])==bytes.fromhex(expected),'exact checkpoint hook '+hex(addr))
        for n in ('b269_profile.h','b269_profile.c','b269_profile_host.c'):
            (out/n).write_bytes((ROOT/'scripts'/n).read_bytes())
        def run(cmd,log):
            p=subprocess.run(cmd,capture_output=True,text=True,timeout=60);(out/log).write_text(p.stdout+p.stderr);need(p.returncode==0,log)
        host=out/'host_profile';run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-fsanitize=undefined','-fno-sanitize-recover=all','-DB269_HOST','-I',str(out),str(out/'b269_profile.c'),str(out/'b269_profile_host.c'),str(out/'b237_state.c'),'-o',str(host)],'host_compile.log');run([str(host)],'host_profile.log');host.unlink();report['host_tests_pass']=True
        ld=out/'overlay.ld';ld.write_text('\n'.join(f'{n} = 0x{v:08x};' for n,v in all_aliases.items())+f'\nENTRY(b269_prepare)\nSECTIONS {{\n .text 0x{BASE:08x} : {{ KEEP(*(.text.b269_prepare)) *(.text*) *(.rodata*) . = ALIGN(4); }}\n .forbidden : {{ *(.data*) *(.sdata*) *(.bss*) *(.sbss*) *(COMMON) }}\n /DISCARD/ : {{ *(.comment) *(.note*) }}\n}}\nASSERT(SIZEOF(.forbidden)==0,"no implicit overlay RAM allocation")\n')
        sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'));import build_beta01 as tc
        flags=['-std=c11','-Os','-ffunction-sections','-fdata-sections','-fno-builtin','-Wall','-Werror']
        obj=out/'overlay.o';linked=out/'B269_FILTER_PROFILE_REVIEW_ONLY.elf'
        build_tool(tc,out,'cc',*flags,'-c',out/'b269_profile.c','-o',obj)
        build_tool(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b269_prepare','-u','b269_begin_half','-u','b269_filter','-u','b269_footer','-T',ld,obj,'-o',linked)
        symbols=tc.tc('common/bin/objdump','-t',linked);(out/'overlay_symbols.txt').write_text(symbols)
        dis=tc.tc('common/bin/objdump','-d','-j','.text',linked);(out/'overlay_disassembly.txt').write_text(dis)
        (out/'overlay_sections.txt').write_text(tc.tc('common/bin/objdump','-h',linked))
        raw=linked.read_bytes();sec=sections(raw);code=sec['.text']
        need(sym(symbols,'b269_prepare')==BASE and 0<len(code)<=8192,'overlay placement')
        need(not any(sec.get(n,b'') for n in ('.data','.sdata','.bss','.sbss','.forbidden','.ram_text')),'overlay RAM')
        need(all(re.search(r'<'+n+r'\s*:',dis) for n in ('b237_run','b251_begin_half','b265_prepare','b265_footer')),'original function delegation')
        comp=bytearray(old);changes=[]
        for addr,(before,target,newtarget) in HOOKS.items():
            dest=sym(symbols,newtarget);need(BASE<=dest<BASE+len(code) and dest%2==0,'overlay target')
            at=addr-APP;replacement=call(addr,dest);comp[at:at+4]=replacement
            changes.append(dict(address=hex(addr),target=newtarget,destination=hex(dest),before=before,after=replacement.hex()))
        allowed={addr-APP+i for addr in HOOKS for i in range(4)};need(all(a==b or i in allowed for i,(a,b) in enumerate(zip(old,comp))),'unexpected FM851 change')
        comp+=code;gap=0x5a000-0x4120-len(comp);need(gap>=4096,'app reserve')
        report.update(guards_pass=True,status='B269 NATIVE REVIEW ONLY - DO NOT FLASH',fm851_checkpoint_verified=True,parent_elf_sha256=NEW_ELF_SHA,prior_elf_sha256=PRIOR_ELF,prior_composite_app_sha256=PRIOR_APP,overlay_elf_sha256=sha(raw),overlay_text_sha256=sha(code),overlay_bytes=len(code),overlay_address=hex(BASE),composite_app_sha256=sha(comp),composite_app_bytes=len(comp),app_gap_bytes=gap,original_static_ram_free=4004,profiler_reserved_bytes=32,profiler_ram_address=hex(STATS),remaining_static_ram_free=3972,original_ram_load_images_exact=True,hook_changes=changes,linked_instruction_review_pending=True)
    except (OSError,ValueError,AssertionError,KeyError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile,SystemExit) as e:report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B269_FM851_FILTER_PROFILE_NATIVE_REVIEW_ONLY.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.suffix in ('.c','.h','.o','.elf','.ld','.json','.txt','.log','.py'):z.write(f,f.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(not report['guards_pass'])
if __name__=='__main__':raise SystemExit(main())
