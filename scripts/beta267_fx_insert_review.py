#!/usr/bin/env python3
"""B267: isolate bit-exact FX insert arithmetic on the exact FM851 checkpoint."""
import argparse,json,re,sys,tempfile,subprocess,zipfile
from pathlib import Path
from beta2572_isolated_diagnostic_review import ROOT,BUILD,APP,END,OVERLAY,locate,parent_image
from beta2541_exact_relocation_review import review,sha,need,PARENT,CANDIDATE,PARENT_SHA,CANDIDATE_SHA,NEW_ELF_SHA
from beta253_lifecycle_emulator import sym,call,build_tool,sections
from b267_fx_generate import generate
import stageaz_fwsc as fw
PRIOR_SHA='e042b075d1b5829e87c3f2e7d448396da9143a3998c08fd1b40e0a34f7ff6e40'
FW_SHA='d946dac78d8c81e0cc0b4e6e864bf610be21ec7eea18ead74a5654c46da4553c'
PRIOR_APP='0a709e8a559e23fedbef1ba4392b529fe6a73d567259153e8e1abed1f9b99bea'
PRIOR_ELF='bc600633e32555800a6340b6b0fb9d5b44b60b8ccec13aebcbe86a898d66d9f2'
BASE=0x020317e4
ALIASES={'bb237_res':0x01c1d8dc,'bb237_filter_bank':0x01c1d7ec,'bb75_enabled':0x01c18f58,'bb75_mode':0x01c18f5e,'bb76_rem':0x01c18f70,'bb761_bits':0x01c0808b,'bb76_hold_frames':0x01c0808c,'bb74_delay':0x01c18f6a,'bb75_alpha':0x01c19014,'bb75_wet':0x01c19030,'bb751_bass_alpha_live':0x01c18cc6,'bb76_wet':0x01c19020,'bb75_pole':0x01c191e0,'bb76_held':0x01c191c8,'bb162_crush_target':0x01c19198,'bb77_frame_send':0x01c18ddc,'bb761_peak':0x01c191b0,'bb77_active':0x01c18de0,'bb77_tail':0x01c18de4,'b237_run':0x0201e008}
HOOKS={0x02001caa:'bfeaf3fc',0x02002c1c:'bfea3af5',0x02002d08:'bfeac4f4',0x02002ece:'bfeae1f3'}

def checkpoint(explicit):
    paths=[explicit] if explicit else list((Path.home()/'Downloads').glob('*851*.fwsc'))+list(BUILD.rglob('*851*.fwsc'))
    for f in paths:
        if f.is_file() and not f.is_symlink() and f.stat().st_size==699956 and sha(f.read_bytes())==FW_SHA:return f.read_bytes()
    raise ValueError('exact FM851 FWSC missing; use --fm851')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('parent','candidate','b265','fm851'):ap.add_argument('--'+n,type=Path)
    a=ap.parse_args();BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B267_FX_INSERT_',dir=BUILD))
    report=dict(guards_pass=False,flash_approved=False,device_access=False,fwsc_generated=False,physical_speed_proven=False,physical_audio_equivalence_proven=False)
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
            need(sym(sytext,'bb76_insert_bus')==0x02001694,'original insert entry')
            dis=z.read('text_disassembly.txt').decode()+z.read('ram_text_disassembly.txt').decode()
            refs=[int(m.group(1),16) for m in re.finditer(r'^\s*([0-9a-f]+):[^\n]*\bcall[^\n]*<bb76_insert_bus\s*:',dis,re.M)]
            need(sorted(refs)==sorted(HOOKS),'original four insert call sites')
            for n in ('b237_filter.h','b237_coeff.h','b237_state.c'):(out/n).write_bytes(z.read(n))
            source=z.read('B254_FM846_FLASH_INTERLOCK_REVIEW_ONLY.c').decode()
            opt,ref=generate(source);(out/'b267_insert.c').write_text(opt);(out/'b267_reference.c').write_text(ref)
        f=checkpoint(a.fm851);_,parts=fw.parse(f,'FM-1_851');plain=fw.decrypt_flash(parts[0]['raw']);need(plain[0x4120:0x4120+len(old)].replace(b'FM-1_851',b'FM-1_994')==old,'FM851 package checkpoint')
        for addr,expected in HOOKS.items():
            at=addr-APP;need(old[at:at+4]==call(addr,0x02001694)==bytes.fromhex(expected),'original insert hook '+hex(addr))
        for n in ('b267_fx_generate.py','b267_fx_host.c'):
            (out/n).write_bytes((ROOT/'scripts'/n).read_bytes())
        def run(cmd,log):
            p=subprocess.run(cmd,capture_output=True,text=True,timeout=60);(out/log).write_text(p.stdout+p.stderr);need(p.returncode==0,log)
        host=out/'host_fx';run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror','-I',str(out),str(out/'b267_fx_host.c'),str(out/'b267_reference.c'),str(out/'b237_state.c'),'-o',str(host)],'host_compile.log');run([str(host)],'host_fx.log');host.unlink();report['host_tests_pass']=True
        ld=out/'overlay.ld';ld.write_text('\n'.join(f'{n} = 0x{v:08x};' for n,v in ALIASES.items())+f'\nENTRY(b267_insert)\nSECTIONS {{\n .text 0x{BASE:08x} : {{ KEEP(*(.text.b267_insert)) *(.text*) *(.rodata*) . = ALIGN(4); }}\n .forbidden : {{ *(.data*) *(.sdata*) *(.bss*) *(.sbss*) *(COMMON) }}\n /DISCARD/ : {{ *(.comment) *(.note*) }}\n}}\nASSERT(SIZEOF(.forbidden)==0,"no overlay RAM allocation")\n')
        sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'));import build_beta01 as tc
        flags=['-std=c11','-Os','-ffunction-sections','-fdata-sections','-fno-builtin','-Wall','-Werror']
        obj=out/'overlay.o';linked=out/'B267_FX_INSERT_REVIEW_ONLY.elf'
        build_tool(tc,out,'cc',*flags,'-c',out/'b267_insert.c','-o',obj)
        build_tool(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b267_insert','-T',ld,obj,'-o',linked)
        symbols=tc.tc('common/bin/objdump','-t',linked);(out/'overlay_symbols.txt').write_text(symbols)
        dis=tc.tc('common/bin/objdump','-d','-j','.text',linked);(out/'overlay_disassembly.txt').write_text(dis)
        (out/'overlay_sections.txt').write_text(tc.tc('common/bin/objdump','-h',linked))
        raw=linked.read_bytes();sec=sections(raw);code=sec['.text']
        need(sym(symbols,'b267_insert')==BASE and 0<len(code)<=8192,'overlay placement')
        need(not any(sec.get(n,b'') for n in ('.data','.sdata','.bss','.sbss','.forbidden','.ram_text')),'overlay RAM')
        need(re.search(r'<b237_run\s*:',dis),'original resonant filter call retained')
        comp=bytearray(old);changes=[]
        for addr,before in HOOKS.items():
            at=addr-APP;replacement=call(addr,BASE);comp[at:at+4]=replacement
            changes.append(dict(address=hex(addr),target='b267_insert',destination=hex(BASE),before=before,after=replacement.hex()))
        allowed={addr-APP+i for addr in HOOKS for i in range(4)};need(all(a==b or i in allowed for i,(a,b) in enumerate(zip(old,comp))),'unexpected FM851 change')
        comp+=code;gap=0x5a000-0x4120-len(comp);need(gap>=4096,'app reserve')
        report.update(guards_pass=True,status='B267 NATIVE REVIEW ONLY - DO NOT FLASH',fm851_checkpoint_verified=True,parent_elf_sha256=NEW_ELF_SHA,prior_elf_sha256=PRIOR_ELF,prior_composite_app_sha256=PRIOR_APP,overlay_elf_sha256=sha(raw),overlay_text_sha256=sha(code),overlay_bytes=len(code),overlay_address=hex(BASE),composite_app_sha256=sha(comp),composite_app_bytes=len(comp),app_gap_bytes=gap,original_static_ram_free=4004,original_ram_load_images_exact=True,hook_changes=changes,linked_instruction_review_pending=True)
    except (OSError,ValueError,AssertionError,KeyError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile,SystemExit) as e:report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B267_FM851_FX_INSERT_NATIVE_REVIEW_ONLY.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.suffix in ('.c','.h','.o','.elf','.ld','.json','.txt','.log','.py'):z.write(f,f.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(not report['guards_pass'])
if __name__=='__main__':raise SystemExit(main())
