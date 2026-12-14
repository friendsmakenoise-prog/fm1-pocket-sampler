#!/usr/bin/env python3
"""B257 single-core diagnostic native link. REVIEW ONLY: no package or device I/O."""
import argparse,json,re,struct,subprocess,sys,tempfile,zipfile
from pathlib import Path
from beta2541_exact_relocation_review import review,elf,sha,need,PARENT,CANDIDATE,PARENT_SHA,CANDIDATE_SHA,NEW_ELF_SHA
from beta254_storage_recovery_review import audit,MARKERS
from beta253_lifecycle_emulator import build_tool
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
PROJECT=ROOT/'hardware/ac791n/project'
EVIDENCE='B256_FM846_PHYSICAL_PREP_EVIDENCE.zip'
EVIDENCE_SHA='331c42eb523c203d0b93eef4e65e0f8b09d1768b6037f637234b2b2857a66938'
MAIN='B254_FM846_FLASH_INTERLOCK_REVIEW_ONLY.c'
MAIN_SHA='6c0b1264e54bd97c37b67d7b4b1ccf510b4022263be1a1b1ee9fc485fdb9297f'
MAIN_OBJECT_SHA='502d8ed59de2617fce122ccfc55f11650eca020ed31b0b247978b8b140f941bb'
LD_SHA='1d91e46a99fcc6a9ac82f68b625064efdc310a7851530d3237c075832ac093fb'
OBJ=('crt0.o','main.o','bboy_msfa_core.o','b237_state.o','entry.o','hold.o','transport.o','remote.o','guard.o')
def locate(explicit,name,prefix,digest):
    paths=[explicit] if explicit else sorted(BUILD.glob(prefix+'/'+name))+sorted((Path.home()/'Downloads').glob(name.removesuffix('.zip')+'*.zip'))
    for p in paths:
        if p.is_file() and not p.is_symlink() and sha(p.read_bytes())==digest:return p
    raise ValueError('exact archive required: '+name)
def transform(src):
    need(sha(src.encode())==MAIN_SHA,'exact B254 main')
    head='void fm1_cstart(void)\n{'
    hook='    show_normal();\n    fm1_adc_init();'
    need(src.count(head)==src.count(hook)==1,'exact startup anchors')
    result=src.replace(head,'#include "b257_diagnostic.inc"\n\n'+head,1)
    result=result.replace(hook,'#ifdef B250_REVIEW_PARALLEL\n    b257_diagnostic();\n#endif\n'+hook,1)
    need('b251_start_review' not in result,'no CPU1 start in main')
    return result
def relocation(old,new,os,ns):
    # Same exact RAM instruction and same symbol, only address operand may move.
    a=0x295e
    expected=bytearray(old['.ram_text'])
    need(expected[a:a+2]==b'\xc0\xff' and struct.unpack_from('<I',expected,a+2)[0]==os['b251_compute'][0],'old compute operand')
    need(ns['b251_compute'][1:]==os['b251_compute'][1:],'compute extent')
    struct.pack_into('<I',expected,a+2,ns['b251_compute'][0])
    ram_ok=bytes(expected)==new['.ram_text']
    data=bytearray(old['.data']);changed=[]
    for off,n in [(0x100,'bbu_device_read'),(0x104,'bbu_device_write')]+[(i,'bb177_silent_sample') for i in range(0x160,0x1a0,4)]:
        before,after=os[n][0],ns[n][0]
        need(struct.unpack_from('<I',data,off)[0]==before,'old data pointer '+n)
        struct.pack_into('<I',data,off,after)
        if before!=after:changed.append([off,n,before,after])
    return ram_ok,bytes(data)==new['.data'],changed
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--parent',type=Path);ap.add_argument('--candidate',type=Path);ap.add_argument('--evidence',type=Path);ap.add_argument('--source-only',action='store_true');a=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True);out=Path(tempfile.mkdtemp(prefix='B257_PHYSICAL_DIAGNOSTIC_',dir=BUILD))
    report=dict(guards_pass=False,flash_approved=False,fwsc_generated=False,device_access=False,physical_start_reachable=False,physical_power_proven=False,physical_irq_safety_proven=False,physical_watchdog_proven=False)
    try:
        parent=locate(a.parent,PARENT,'B252_FM846_LAYOUT_REVIEW_*',PARENT_SHA)
        candidate=locate(a.candidate,CANDIDATE,'B254_FM846_STORAGE_REVIEW_*',CANDIDATE_SHA)
        ev=locate(a.evidence,EVIDENCE,'B256_PHYSICAL_PREP_*',EVIDENCE_SHA)
        accepted=review(parent,candidate);need(accepted['native_layout_review_pass'],'B254.1 acceptance')
        with zipfile.ZipFile(ev) as z:
            need(z.testzip() is None,'B256 integrity')
            prev=json.loads(z.read('receipt.json'));need(prev['guards_pass'] and len(prev['cases'])==4,'B256 pass')
            for c in prev['cases']:need(c['case_pass'] and sha(z.read(c['case']+'.log'))==c['log_sha256'],'B256 log '+c['case'])
        report.update(b254_native_accepted=True,b256_case_count=4,b256_evidence_sha256=EVIDENCE_SHA)
        with zipfile.ZipFile(candidate) as z:
            oldelf=z.read('B254_FULL_LINK_REVIEW_ONLY.elf');need(sha(oldelf)==NEW_ELF_SHA,'exact B254 ELF')
            for n in z.namelist():
                need(Path(n).name==n and '\\' not in n,'unexpected archive path')
                if Path(n).suffix in ('.c','.h','.inc','.ld','.S','.o'):(out/n).write_bytes(z.read(n))
            objects={n:sha(z.read(n)) for n in OBJ}
        need(sha((out/'B252_review.ld').read_bytes())==LD_SHA,'linker pin')
        need(objects['main.o']==MAIN_OBJECT_SHA,'B254 main object pin')
        diag=PROJECT/'b257_diagnostic.inc'
        need(diag.read_bytes()==subprocess.check_output(['git','show','HEAD:hardware/ac791n/project/b257_diagnostic.inc'],cwd=ROOT),'diagnostic source working tree drift')
        (out/diag.name).write_bytes(diag.read_bytes())
        src=out/'B257_FM846_DIAGNOSTIC_REVIEW_ONLY.c';src.write_text(transform((out/MAIN).read_text()))
        report.update(source_sha256=sha(src.read_bytes()),diagnostic_sha256=sha(diag.read_bytes()),status='SOURCE REVIEW ONLY - DO NOT FLASH')
        if not a.source_only:
            # Prove all unarchived includes/toolchain still produce the exact
            # B254 object from its original source path before changing it.
            originals=[d/MAIN for d in sorted(BUILD.glob('B254_FM846_STORAGE_REVIEW_*')) if (d/MAIN).is_file() and sha((d/MAIN).read_bytes())==MAIN_SHA and (d/'main.o').is_file() and sha((d/'main.o').read_bytes())==MAIN_OBJECT_SHA]
            need(bool(originals),'original B254 local native source directory required')
            local=BUILD/'beta242_fm846_filter_characters_review'/'source-d3d2bc975f7cae8e127094019ee71abbe6695579aa670e7d4c0b7d15321d295c'
            need(local.is_dir(),'original B242 local include directory required')
            hal=ROOT/'hardware/ac791n/.deps/sloop-fm1/firmware/hal';sd=hal.parent/'src';gen=BUILD/'beta43_src'
            flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function']
            inc=['-I'+str(d.relative_to(ROOT)) for d in (hal,sd,gen,PROJECT,local)]
            sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'));import build_beta01 as tc
            build_tool(tc,out,'cc',*flags,*inc,'-DB250_REVIEW_PARALLEL','-c',originals[0],'-o',out/'b257_baseline_check.o')
            need(sha((out/'b257_baseline_check.o').read_bytes())==MAIN_OBJECT_SHA,'B254 baseline object reproduction differs')
            report['baseline_main_object_exact']=True
            (out/'main.o').rename(out/'b254_parent_main.o')
            build_tool(tc,out,'cc',*flags,*inc,'-DB250_REVIEW_PARALLEL','-c',src,'-o',out/'main.o')
            linked=out/'B257_DIAGNOSTIC_REVIEW_ONLY.elf'
            build_tool(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b251_start_review','-T',out/'B252_review.ld',*[out/n for n in OBJ],'-o',linked)
            symtext=tc.tc('common/bin/objdump','-t',linked);(out/'symbols.txt').write_text(symtext)
            (out/'sections.txt').write_text(tc.tc('common/bin/objdump','-h',linked))
            dis=tc.tc('common/bin/objdump','-d','-j','.text',linked);ramdis=tc.tc('common/bin/objdump','-d','-j','.ram_text',linked)
            (out/'text_disassembly.txt').write_text(dis);(out/'ram_text_disassembly.txt').write_text(ramdis)
            raw=linked.read_bytes();old,og,os,om=elf(oldelf);new,ng,ns,nm=elf(raw)
            ram_ok,data_ok,datachanges=relocation(old,new,os,ns)
            free=98304-(tc.symval(symtext,'_bss_end')-0x01c08000)
            gap=0x5a000-0x4120-(tc.symval(symtext,'_data_load')+ng['.data'][1]-0x02000120)
            flash=audit(dis,ramdis,ns)
            calls=re.findall(r'^\s*([0-9a-fA-F]+):.*\bcall\b.*<b257_diagnostic\s*:',dis,re.M)
            cstart=ns['fm1_cstart'];d=ns['b257_diagnostic']
            startup_calls=[(int(m[1],16),m[2]) for m in re.finditer(r'^\s*([0-9a-fA-F]+):.*\bcall\b.*<([a-zA-Z0-9_]+)\s*:',dis,re.M) if cstart[0]<=int(m[1],16)<cstart[0]+cstart[1]]
            diag_calls=[name for pc,name in [(int(m[1],16),m[2]) for m in re.finditer(r'^\s*([0-9a-fA-F]+):.*\bcall\b.*<([a-zA-Z0-9_]+)\s*:',dis,re.M)] if d[0]<=pc<d[0]+d[1]]
            audio=[pc for pc,n in startup_calls if n=='bb_audio_init'];timers=[pc for pc,n in startup_calls if n=='bb145_timer5_begin']
            order=len(calls)==1 and len(audio)==1 and cstart[0]<=int(calls[0],16)<audio[0]<cstart[0]+cstart[1] and (not timers or audio[0]<timers[0])
            checks=dict(original_ram_symbols=om==nm,original_ram_geometry=all(og[n]==ng[n] for n in ('.ram_text','.data','.bss')),
                exact_ram_except_compute_operand=ram_ok,exact_data_except_known_pointers=data_ok,
                unchanged_objects=all(sha((out/n).read_bytes())==objects[n] for n in OBJ if n!='main.o'),
                original_worker_geometry=all(ns[n]==os[n] for n in ('b228_mb','b228_stack','b228_stack_top','b251_batch','b251_idle')),
                static_ram=free>=4004,fast_sram=ng['.ram_text'][1]==10788,app_gap=gap>=4096,
                diagnostic_call_before_audio=bool(order),diagnostic_guard='b254_flash_guard' in diag_calls,
                markers=all(new['.text'].count(m)==1 for m in MARKERS) and new['.text'].count(b'FM-1_994')==2 and new['.text'].count(b'B-BOY B257')==1,
                guarded_flash_dispatch=not flash['failures'],no_explicit_release_reference=not re.search(r'<b251_start_review\s*:',dis+'\n'+ramdis))
            report.update(checks=checks,flash_audit=flash,diagnostic_direct_calls=diag_calls,startup_direct_calls=startup_calls,
                          data_pointer_changes=datachanges,memory_geometry=[og,ng],free_static_ram_bytes=free,app_gap_bytes=gap,elf_sha256=sha(raw))
            report['guards_pass']=all(checks.values())
            report['status']='NATIVE DIAGNOSTIC REVIEW - DO NOT FLASH' if report['guards_pass'] else 'NATIVE GUARD STOP - DO NOT FLASH'
    except (OSError,ValueError,KeyError,RuntimeError,struct.error,zipfile.BadZipFile,subprocess.SubprocessError,SystemExit) as e:
        report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B257_FM846_PHYSICAL_DIAGNOSTIC_REVIEW_ONLY.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.suffix in ('.c','.h','.inc','.S','.o','.elf','.ld','.json','.txt','.log'):z.write(f,f.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(report['status'].startswith('STOP:') or (not a.source_only and not report['guards_pass']))
if __name__=='__main__':raise SystemExit(main())
