#!/usr/bin/env python3
"""B254 exact-parent native flash interlock review. No FWSC, no device I/O."""
import argparse,json,re,subprocess,tempfile,zipfile
from pathlib import Path
from beta251_full_native_review import ROOT,BUILD,PROJECT,sha,need,edit,elf
from beta253_lifecycle_emulator import NAME,ZIP_SHA,ELF_SHA,build_tool

MAIN='B251_FM846_FULL_LINK_REVIEW_ONLY_DO_NOT_FLASH.c'
MAIN_SHA='0e3db84c2d37fd04ef718daafec9bd38959840d06d68bb4b9e705d266dfb1d9a'
OBJECTS=('crt0.o','main.o','bboy_msfa_core.o','b237_state.o','entry.o','hold.o','transport.o','remote.o')
# Actual ABI, from original pinned HAL and reviewed source includes.
SIG={
 'fl_jedec_ram':('uint32_t','void',''),
 'fl_status_ram':('uint32_t','void',''),
 'fl_read_ram':('int','uint32_t a,uint8_t *d,uint32_t n','a,d,n'),
}
for n in ('fl_erase4k_ram','stagebi_erase_ram','b126_erase_ram','bk11k_erase_ram','stagebe_erase4k_ram'):
    SIG[n]=('int','uint32_t a,uint32_t *t','a,t')
for n in ('fl_prog_ram','stagebi_prog_ram','b126_program_ram','bk11k_program_ram','stagebe_prog_ram'):
    SIG[n]=('int','uint32_t a,const uint8_t *s,uint32_t n,uint32_t *t','a,s,n,t')
ORIGINAL_TARGETS=set(SIG)-{'fl_status_ram'}
MARKERS=(b'B199 DROP TITLE UI',b'B201 BELL AND COLOUR UI',b'B203 REVERSE GATE BLACK UI',b'B205 EDITABLE PIANO ROLL',b'B207 SAVED SLICE MODES',b'B212 PHASE DIAGNOSTICS',b'B195 PACKED BANK RESTORE REVIEW',b'B197 PACKED DRUM REVIEW',b'BB89 FULL FX PROJECT RECALL 782')

def transform(src):
    need(sha(src.encode())==MAIN_SHA,'exact B251 integrated main source')
    prefix='\n#ifdef B250_REVIEW_PARALLEL\nextern void b254_flash_guard(void);\n'
    for n,(ret,args,_) in SIG.items():
        prefix+=f'static __attribute__((noinline)) {ret} b254_wrap_{n}({args});\n'
    prefix+='#undef FL_FAR\n#define FL_FAR(fn) b254_wrap_##fn\n#endif\n'
    src=edit(src,'#include "fm1_flash.h"\n','#include "fm1_flash.h"\n'+prefix)
    # Definitions follow all raw driver definitions, retaining their original bodies.
    src+='\n#ifdef B250_REVIEW_PARALLEL\n'
    for n,(ret,args,params) in SIG.items():
        src+=f'static __attribute__((noinline,used)) {ret} b254_wrap_{n}({args})\n{{\n    b254_flash_guard();\n    return ((__typeof__(&{n}))fl_far((void *)&{n}))({params});\n}}\n'
    src+='#endif\n'
    need('b251_start_review' not in src,'no activation caller')
    return src

def raw_refs(dis):
    result=[]
    for line in dis.splitlines():
        m=re.match(r'\s*([0-9a-fA-F]+):\s',line)
        if m:
            for name in SIG:
                if re.search(r'<'+re.escape(name)+r'\s*:',line):
                    result.append((int(m[1],16),name,line.strip()))
    return result

def fn_lines(dis,symbols,name):
    a,n,sec=symbols[name];need(n>0,'empty function '+name)
    out=[]
    for line in dis.splitlines():
        m=re.match(r'\s*([0-9a-fA-F]+):\s',line)
        if m and a<=int(m[1],16)<a+n:out.append(line.strip())
    return out

def audit(dis,ramdis,sy):
    refs=raw_refs(dis+'\n'+ramdis)
    failures=[];wrappers={}
    for pc,target,line in refs:
        name='b254_wrap_'+target
        if name not in sy or not sy[name][0]<=pc<sy[name][0]+sy[name][1]:
            failures.append('unguarded raw reference: '+line)
        else:wrappers.setdefault(target,[]).append(line)
    for target in sorted(ORIGINAL_TARGETS-set(wrappers)):failures.append('missing raw target '+target)
    for target,lines in sorted(wrappers.items()):
        n='b254_wrap_'+target;body=fn_lines(dis,sy,n)
        guard=[i for i,l in enumerate(body) if re.search(r'\bcall\b.*<b254_flash_guard\s*:',l)]
        raw=[i for i,l in enumerate(body) if re.search(r'<'+re.escape(target)+r'\s*:',l)]
        dispatch=[i for i,l in enumerate(body) if re.search(r'\b(?:call|goto)\s+r\d+\b',l)]
        if sy[n][2]!='.text' or len(lines)!=1 or len(guard)!=1 or len(raw)!=1 or len(dispatch)!=1 or not guard[0]<dispatch[0] or not raw[0]<dispatch[0]:
            failures.append('wrapper instruction shape needs independent review: '+n)
    body=fn_lines(dis,sy,'b254_flash_guard')
    for name in ('b251_quiet','b228_hold','b250_audio_fault'):
        if not any(re.search(r'<'+name+r'\s*:',l) for l in body):failures.append('guard missing linked dependency '+name)
    if re.search(r'<b251_start_review\s*:',dis+'\n'+ramdis):failures.append('unexpected absolute start reference')
    return {'raw_references':refs,'wrapped_targets':sorted(wrappers),'guard_disassembly':body,'failures':failures}

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--native',type=Path);a=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True);out=Path(tempfile.mkdtemp(prefix='B254_FM846_STORAGE_REVIEW_',dir=BUILD))
    report=dict(flash_approved=False,device_access=False,fwsc_generated=False,physical_start_reachable=False,guards_pass=False,physical_watchdog_proven=False,storage_transactions_tested=False,physical_irq_safety_proven=False)
    try:
        paths=[a.native] if a.native else sorted(BUILD.glob('B252_FM846_LAYOUT_REVIEW_*/'+NAME))+[Path.home()/'Downloads'/NAME]
        native=next((p for p in paths if p.is_file() and not p.is_symlink() and sha(p.read_bytes())==ZIP_SHA),None);need(native is not None,'exact B252 archive required')
        with zipfile.ZipFile(native) as z:
            need(z.testzip() is None and len(set(z.namelist()))==len(z.namelist()),'B252 ZIP integrity')
            prev=json.loads(z.read('receipt.json'));need(prev['guards_pass'] and all(prev['checks'].values()),'B252 guards')
            oldelf=z.read('B252_FULL_LINK_REVIEW_ONLY.elf');need(sha(oldelf)==ELF_SHA,'B252 ELF pin')
            olddis=z.read('text_disassembly.txt').decode();refs=raw_refs(olddis)
            need(len(refs)==18 and {x[1] for x in refs}==ORIGINAL_TARGETS,'B252 flash reference inventory')
            report['original_raw_references']=refs
            for n,h in prev['object_sha256'].items():need(sha(z.read(n))==h,'parent object '+n)
            parent_receipt=json.loads(z.read('B251_parent_receipt.json'))
            for n,h in parent_receipt['source_files'].items():need(sha(z.read(n))==h,'source pin '+n)
            for n in z.namelist():
                need(Path(n).name==n and '\\' not in n,'archive paths')
                if Path(n).suffix in ('.c','.h','.inc','.S','.o','.ld'):(out/n).write_bytes(z.read(n))
            need(sha((out/'B252_review.ld').read_bytes())==prev['linker_sha256'],'linker pin')
        (out/'B252_PARENT_REVIEW_ONLY.elf').write_bytes(oldelf)
        # Reproduce the B251 object using original local source location, so the
        # unarchived dependencies and compiler are checked before changing main.
        local=BUILD/'beta242_fm846_filter_characters_review'/'source-d3d2bc975f7cae8e127094019ee71abbe6695579aa670e7d4c0b7d15321d295c'
        original=BUILD/'B251_FM846_NATIVE_REVIEW__azxozi9'/MAIN
        need(original.is_file() and sha(original.read_bytes())==MAIN_SHA and local.is_dir(),'exact original B251/B242 source directories required; do not overwrite')
        hal=ROOT/'hardware/ac791n/.deps/sloop-fm1/firmware/hal';sd=hal.parent/'src';gen=BUILD/'beta43_src'
        need('#define FL_FAR(fn) ((__typeof__(&fn))fl_far((void *)&fn))' in (hal/'fm1_flash.h').read_text(),'HAL far-call macro changed')
        flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function']
        inc=['-I'+str(d.relative_to(ROOT)) for d in (hal,sd,gen,PROJECT,local)]
        import build_beta01 as tc
        build_tool(tc,out,'cc',*flags,*inc,'-DB250_REVIEW_PARALLEL','-c',original,'-o',out/'b254_baseline_check.o')
        need(sha((out/'b254_baseline_check.o').read_bytes())==prev['object_sha256']['main.o'],'B251 main reproduction differs')
        report['baseline_main_object_exact']=True
        guard=PROJECT/'b254_flash_guard.c';test=ROOT/'tests/b254_flash_guard_test.c'
        need(sha(guard.read_bytes())=='65ac41f9047299a30800732cf0fe95158870ca8f87e1b6cf41cce23872cece7f','guard source pin')
        need(sha(test.read_bytes())=='97262f94a30803b8a04e5d219823718bb81471c6296b7a538bfbd7181b2a4139','guard test pin')
        (out/guard.name).write_bytes(guard.read_bytes());(out/test.name).write_bytes(test.read_bytes())
        with tempfile.TemporaryDirectory(prefix='b254-host-') as tmp:
            exe=Path(tmp)/'guard-test'
            c=subprocess.run(['cc','-std=c11','-Os','-Wall','-Wextra','-Werror',str(guard),str(test),'-o',str(exe)],capture_output=True,text=True,timeout=60)
            (out/'host_guard.log').write_text(c.stdout+c.stderr);need(c.returncode==0,'host guard compile')
            q=subprocess.run([str(exe)],capture_output=True,text=True,timeout=10)
            with (out/'host_guard.log').open('a') as f:f.write(q.stdout+q.stderr)
            need(q.returncode==0 and '4/4 guard truth-table cases PASS' in q.stdout,'host guard cases')
        report['host_guard_cases_pass']=4
        src=out/'B254_FM846_FLASH_INTERLOCK_REVIEW_ONLY.c';src.write_text(transform((out/MAIN).read_text()))
        report['candidate_source_sha256']=sha(src.read_bytes())
        (out/'main.o').rename(out/'b252_parent_main.o')
        build_tool(tc,out,'cc',*flags,*inc,'-DB250_REVIEW_PARALLEL','-c',src,'-o',out/'main.o')
        build_tool(tc,out,'cc',*flags,'-c',out/guard.name,'-o',out/'guard.o')
        linked=out/'B254_FULL_LINK_REVIEW_ONLY.elf'
        build_tool(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b251_start_review','-T',out/'B252_review.ld',*[out/n for n in OBJECTS],out/'guard.o','-o',linked)
        sytext=tc.tc('common/bin/objdump','-t',linked);(out/'symbols.txt').write_text(sytext)
        (out/'sections.txt').write_text(tc.tc('common/bin/objdump','-h',linked))
        dis=tc.tc('common/bin/objdump','-d','-j','.text',linked);ramdis=tc.tc('common/bin/objdump','-d','-j','.ram_text',linked)
        (out/'text_disassembly.txt').write_text(dis);(out/'ram_text_disassembly.txt').write_text(ramdis)
        old,og,os,oc=elf(oldelf);new,ng,ns,nc=elf(linked.read_bytes())
        moved=list((old-new).elements());bss_end=tc.symval(sytext,'_bss_end')
        free=98304-(bss_end-0x01c08000);gap=0x5a000-0x4120-(tc.symval(sytext,'_data_load')+ng['.data'][1]-0x02000120)
        memchecks=dict(original_ram_symbols=not moved,original_data_geometry=og['.data']==ng['.data'],
            original_bss_geometry=og['.bss']==ng['.bss'],original_ram_text_exact=oc('.ram_text')==nc('.ram_text') and og['.ram_text']==ng['.ram_text'],
            free_static_ram=free>=3072,app_gap=gap>=4096,fast_sram=ng['.ram_text'][1]<=24576,
            original_worker_geometry=all(ns[n]==os[n] for n in ('b228_mb','b228_stack','b228_stack_top','b251_batch','b251_idle')),
            other_objects_exact=all(sha((out/n).read_bytes())==prev['object_sha256'][n] for n in OBJECTS if n!='main.o'),
            functional_symbols=all(ns.get(n,(0,0,''))[2]=='.text' for n in ('b251_start_review','bb_fm_render','b197_usb_service','b195_usb_service','b126_usb_service','b187_checksum_usb_review','bb72_sync_service')),
            markers=all(nc('.text').count(m)==1 for m in MARKERS) and nc('.text').count(b'FM-1_994')==2)
        flash=audit(dis,ramdis,ns)
        report.update(checks=memchecks,flash_audit=flash,moved_original_symbols=moved,memory_geometry=[og,ng],free_static_ram_bytes=free,app_gap_bytes=gap,elf_sha256=sha(linked.read_bytes()))
        report['guards_pass']=all(memchecks.values()) and not flash['failures']
        report['status']='NATIVE INTERLOCK REVIEW - DO NOT FLASH' if report['guards_pass'] else 'NATIVE GUARD STOP - DO NOT FLASH'
    except (OSError,ValueError,RuntimeError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError,SystemExit) as e:report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B254_FM846_STORAGE_RECOVERY_REVIEW_ONLY.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.suffix in ('.c','.h','.inc','.S','.o','.elf','.ld','.json','.txt','.log'):z.write(f,f.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(not report['guards_pass'])
if __name__=='__main__':raise SystemExit(main())
