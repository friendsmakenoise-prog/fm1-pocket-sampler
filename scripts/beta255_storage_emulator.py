#!/usr/bin/env python3
"""B255 exact B254 non-writing storage dispatch and software startup re-entry."""
import argparse,json,re,struct,subprocess,sys,tempfile,zipfile
from pathlib import Path
from beta2541_exact_relocation_review import review,sha,need,PARENT,CANDIDATE,PARENT_SHA,CANDIDATE_SHA,NEW_ELF_SHA
from beta253_lifecycle_emulator import sym,call,sections,build_tool
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
BASE=0x02000000;APP=BASE+0x120;OVERLAY=0x02040000;HOOK=0x0201cc9a;REPORT=0x01c1f080
IMAGE_SHA='a1ea6d00eccafb50ceac7850d445db70b3ff6f3d9ed3f00663bd6e3f625afacd'
WRITERS=('fl_erase4k_ram','fl_prog_ram','stagebi_erase_ram','stagebi_prog_ram','b126_erase_ram','b126_program_ram','bk11k_erase_ram','bk11k_program_ram','stagebe_erase4k_ram','stagebe_prog_ram')
STUB=bytes.fromhex('40328000') # r0=18; rts; exact instruction encodings in B254
FIELDS=('magic','phase','mode','boot_audio','started','held_while_active','published','prepark','return_mask','held_mask','retired','disabled','canary','seq','ack','reentry','post_nonce','post_boot_audio','post_held','post_disabled','attempted_dispatch','initial_hold','pre_restart_nonce','final_audio')
def locate(explicit,name,prefix,digest):
    paths=[explicit] if explicit else sorted(BUILD.glob(prefix+'/'+name))+[Path.home()/'Downloads'/name]
    return next((p for p in paths if p.is_file() and not p.is_symlink() and sha(p.read_bytes())==digest),None)
def fixture(parent,candidate):
    accepted=review(parent,candidate);need(accepted['native_layout_review_pass'],'B254.1 acceptance')
    with zipfile.ZipFile(candidate) as z:
        raw=z.read('B254_FULL_LINK_REVIEW_ONLY.elf');need(sha(raw)==NEW_ELF_SHA,'exact ELF')
        s=z.read('symbols.txt').decode();sec=sections(raw)
        headers={n:z.read(n) for n in ('b250_render.h','b247_protocol.h','bboy_msfa_core.h')}
    image=bytearray(b'\xff'*(OVERLAY-BASE));last=APP
    for n,k in (('.text','_start'),('.ram_text','_rt_load'),('.data','_data_load')):
        a=sym(s,k);d=sec[n];need(last<=a and a+len(d)<=OVERLAY,'load section geometry')
        image[a-BASE:a-BASE+len(d)]=d;last=a+len(d)
    need(sha(image)==IMAGE_SHA,'exact original image')
    need(image[HOOK-BASE:HOOK-BASE+4]==call(HOOK,sym(s,'normal_loop'))==bytes.fromhex('bfea37d3'),'normal loop hook pin')
    need(image[0x1c264:0x1c266]==STUB[:2] and image[0x122:0x124]==STUB[2:],'stub instruction encoding')
    need(sym(s,'_bss_end')<=REPORT and REPORT+128<=0x01c20000-3072,'report outside BSS and reserve')
    aliases={n:sym(s,n) for n in ('bb_audio_stop','b251_begin_half','b251_start_review','b250_get_link','b228_mb','b228_stack','bb_audio_started')+tuple('b254_wrap_'+n for n in WRITERS)}
    aliases.update(b255_report=REPORT,b255_restart=APP)
    pcs={n:sym(s,n) for n in ('fm1_cstart','b228_entry','b251_idle','b250_audio_fault')+WRITERS}
    pcs.update(early_hold_complete=0x0201c2a8,normal_loop_hook=HOOK)
    patches=[]
    for n in WRITERS:
        addr=pcs[n];off=sym(s,'_rt_load')-BASE+addr-sym(s,'_rt_start')
        need(image[off:off+4]==bytes.fromhex('7f04e298'),'write entry prologue '+n)
        patches.append(dict(symbol=n,address=addr,load_offset=off,original=image[off:off+4].hex(),replacement=STUB.hex()))
        image[off:off+4]=STUB
    return image,headers,aliases,pcs,patches,accepted
def parse(log,pcs,mode):
    words={}
    for a,body in re.findall(r'^\s*(0x[0-9a-fA-F]+): ((?:[0-9a-fA-F]{8} ?)+)$',log,re.M):
        for i,w in enumerate(body.split()):words[int(a,16)+4*i]=int(w,16)
    q={n:words.get(REPORT+4*i) for i,n in enumerate(FIELDS)}
    trace=[(int(c),int(a,16)) for c,a in re.findall(r'^break c(\d+) pc=(0x[0-9a-fA-F]+)',log,re.M)]
    hits={n:[i for i,(c,a) in enumerate(trace) if a==v and c==(1 if n in ('b228_entry','b251_idle') else 0)] for n,v in pcs.items()}
    def seen(n):return bool(hits[n])
    boot=q['magic']==0xb255d00d and q['mode']==mode and q['boot_audio']==1 and q['initial_hold']==1 and all(seen(n) for n in ('fm1_cstart','early_hold_complete','normal_loop_hook','b255_run'))
    remote=seen('b228_entry') and seen('b251_idle')
    all_writes=all(len(hits[n])==1 for n in WRITERS) and [hits[n][0] for n in WRITERS]==sorted(hits[n][0] for n in WRITERS)
    no_writes=not any(seen(n) for n in WRITERS)
    completed=boot and q['phase']==5 and q['return_mask']==q['held_mask']==1023 and q['attempted_dispatch']==10 and q['disabled']==q['canary']==1 and q['final_audio']==0 and all_writes and hits[WRITERS[0]][0]>hits['b255_run'][0] and seen('b255_done') and not seen('b250_audio_fault')
    if mode==0:ok=completed and q['started']==0 and not remote
    elif mode==1:ok=completed and remote and q['started']==q['published']==q['retired']==1 and q['held_while_active']==0 and q['seq']==1 and hits[WRITERS[0]][0]>hits['b251_idle'][0]
    elif mode==2:ok=boot and remote and q['started']==q['prepark']==1 and q['phase']==3 and q['attempted_dispatch']==1 and q['return_mask']==0 and no_writes and seen('b250_audio_fault') and not seen('b255_done')
    else:
        order=(len(hits['fm1_cstart'])==len(hits['early_hold_complete'])==len(hits['normal_loop_hook'])==len(hits['b255_run'])==2 and remote and hits['b251_idle'][0]<hits['fm1_cstart'][1]<hits['early_hold_complete'][1]<hits['normal_loop_hook'][1]<hits['b255_run'][1])
        ok=boot and order and q['phase']==8 and q['started']==1 and q['held_while_active']==0 and q['pre_restart_nonce']==0xb251a101 and q['reentry']==q['post_boot_audio']==q['post_held']==q['post_disabled']==1 and q['post_nonce']==0 and no_writes and seen('b255_done') and not seen('b250_audio_fault')
    return dict(case_pass=bool(ok),words=q,trace_indices=hits,writer_entries=sum(len(hits[n]) for n in WRITERS))
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--parent',type=Path);ap.add_argument('--candidate',type=Path);ap.add_argument('--prepare-only',action='store_true');a=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True);out=Path(tempfile.mkdtemp(prefix='B255_STORAGE_EMULATOR_',dir=BUILD))
    report=dict(guards_pass=False,device_access=False,fwsc_generated=False,flash_approved=False,storage_transactions_tested=False,physical_watchdog_proven=False,physical_irq_safety_proven=False,physical_reset_proven=False,cases=[])
    try:
        parent=locate(a.parent,PARENT,'B252_FM846_LAYOUT_REVIEW_*',PARENT_SHA)
        candidate=locate(a.candidate,CANDIDATE,'B254_FM846_STORAGE_REVIEW_*',CANDIDATE_SHA)
        need(parent is not None and candidate is not None,'exact B252/B254 archives required')
        image,headers,aliases,pcs,patches,accepted=fixture(parent,candidate)
        report.update(parent_review=accepted,original_image_sha256=IMAGE_SHA,writer_stubs=patches,stubbed_image_sha256=sha(image))
        source=(ROOT/'scripts/b255_storage_overlay.c').read_bytes();need(sha(source)=='39906c761c414b672e2dd9e69b69f86ca6e145ec9661df8a87dd935159441297','overlay source pin')
        runtime=(ROOT/'scripts/b253_overlay_runtime.c').read_bytes();need(sha(runtime)=='b62eb0723bc10de518c2ff55fc5a5a7f992efd9b623bcef5f8184412a486a3f5','runtime pin')
        report.update(overlay_source_sha256=sha(source),runtime_source_sha256=sha(runtime))
        if not a.prepare_only:
            from beta245_emulator_review import emulator,clean_env
            sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'));import build_beta01 as tc
            with tempfile.TemporaryDirectory(prefix='b255-emu-',dir=BUILD) as tmp:
                d=Path(tmp)
                for n,v in headers.items():(d/n).write_bytes(v)
                c=d/'overlay.c';c.write_bytes(source);rt=d/'runtime.c';rt.write_bytes(runtime)
                ld=d/'overlay.ld';ld.write_text('\n'.join(f'{n} = 0x{v:08x};' for n,v in aliases.items())+'\n'+'''ENTRY(b255_run)
SECTIONS {
 .text 0x02040000 : { KEEP(*(.text.b255_run)) *(.text*) *(.rodata*) . = ALIGN(4); }
 .forbidden : { *(.data*) *(.sdata*) *(.bss*) *(.sbss*) *(COMMON) }
 /DISCARD/ : { *(.comment) *(.note*) }
}
ASSERT(SIZEOF(.forbidden) == 0, "overlay must not allocate data/bss")
''')
                (out/'overlay.ld').write_bytes(ld.read_bytes())
                obj=d/'overlay.o';rtobj=d/'runtime.o';elf=d/'overlay.elf'
                flags=['-std=c11','-Os','-ffunction-sections','-fdata-sections','-fno-builtin','-Wall']
                build_tool(tc,out,'cc',*flags,'-c',c,'-o',obj)
                build_tool(tc,out,'cc',*flags,'-ffreestanding','-c',rt,'-o',rtobj)
                build_tool(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b255_run','-T',ld,obj,rtobj,'-o',elf)
                sy=tc.tc('common/bin/objdump','-t',elf);(out/'overlay_symbols.txt').write_text(sy)
                (out/'overlay_disassembly.txt').write_text(tc.tc('common/bin/objdump','-d','-j','.text',elf))
                for n in ('b255_run','b255_done'):pcs[n]=sym(sy,n)
                need(pcs['b255_run']==OVERLAY,'overlay entry')
                raw=sections(elf.read_bytes())['.text'];need(0<len(raw)<=16384,'overlay extent')
                at=sym(sy,'b255_case')-OVERLAY;need(0<=at<=len(raw)-4 and at%4==0 and raw[at:at+4]==b'\0'*4,'case word')
                image[HOOK-BASE:HOOK-BASE+4]=call(HOOK,OVERLAY);report['pcs']=pcs
                binary,report['emulator']=emulator(d,BUILD/'b245_emulator_cache')
                for mode,label in enumerate(('dormant_dispatch','pending_job_dispatch','missing_retirement_denial','software_startup_reentry')):
                    work=d/label;work.mkdir();(work/'work').mkdir()
                    code=bytearray(raw);struct.pack_into('<I',code,at,mode)
                    fixture_bytes=bytes(image)+code;rawpath=work/'emulator-only.xip';rawpath.write_bytes(fixture_bytes)
                    env=clean_env();env['FM1_BREAK_PCS']=','.join(hex(v) for v in pcs.values());env['FM1_DUAL_TRACE']='1'
                    args=[str(binary),'--bin',str(rawpath),'--entry',hex(APP),'--steps','1200000000','--dump',hex(REPORT),'32']
                    log=out/(label+'.log');print('Running',label,flush=True)
                    with log.open('wb') as f:
                        try:rc=subprocess.run(args,cwd=work,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=1800).returncode
                        except subprocess.TimeoutExpired:rc='timeout'
                    result=parse(log.read_text(errors='replace'),pcs,mode);result.update(case=label,returncode=rc,fixture_sha256=sha(fixture_bytes),log_sha256=sha(log.read_bytes()))
                    report['cases'].append(result);rawpath.unlink()
                    need(rc==0 and result['case_pass'],'case '+label+' STOP; inspect trace')
            report['guards_pass']=len(report['cases'])==4
            report['status']='EMULATOR DISPATCH AND SOFTWARE REENTRY PASS - REVIEW ONLY'
        else:report['status']='EXACT FIXTURE PREPARATION PASS - EMULATOR NOT RUN'
    except (OSError,ValueError,KeyError,struct.error,zipfile.BadZipFile,subprocess.SubprocessError,SystemExit) as e:report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B255_FM846_STORAGE_EMULATOR_EVIDENCE.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.suffix in ('.json','.txt','.log','.ld'):z.write(f,f.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(report['status'].startswith('STOP:') or (not a.prepare_only and not report['guards_pass']))
if __name__=='__main__':raise SystemExit(main())
