#!/usr/bin/env python3
"""B256 actual read dispatch / IRQ window / read-only rail capture in emulator."""
import argparse,json,re,struct,subprocess,sys,tempfile,zipfile
from pathlib import Path
from beta255_storage_emulator import ROOT,BUILD,BASE,APP,OVERLAY,HOOK,REPORT,IMAGE_SHA,WRITERS,fixture,locate
from beta2541_exact_relocation_review import PARENT,CANDIDATE,PARENT_SHA,CANDIDATE_SHA,sha,need
from beta253_lifecycle_emulator import sym,call,sections,build_tool
B255_NAME='B255_FM846_STORAGE_EMULATOR_EVIDENCE.zip'
B255_SHA='570301113b0db2f67d220166380382bd2d76eb6932e128d196da6b2fd7b153e7'
FIELDS=('magic','phase','mode','boot_audio','started','published','read_rc','read_hash','jedec','attempted','col_before','col_after','sfc_before','sfc_after','iomap_before','iomap_after','held','retired','disabled','scan_after','timer5_running','scan_before','rail_valid_mask','rail_raw_bytes','rail_repeat_match','clock_control','held_control','prepark','canary','final_audio','seq','ack')
def parse(log,pcs,mode):
    words={}
    for a,body in re.findall(r'^\s*(0x[0-9a-fA-F]+): ((?:[0-9a-fA-F]{8} ?)+)$',log,re.M):
        for i,w in enumerate(body.split()):words[int(a,16)+4*i]=int(w,16)
    q={n:words.get(REPORT+4*i) for i,n in enumerate(FIELDS)}
    trace=[(int(c),int(a,16)) for c,a in re.findall(r'^break c(\d+) pc=(0x[0-9a-fA-F]+)',log,re.M)]
    hits={n:[i for i,(c,a) in enumerate(trace) if a==v and c==(1 if n in ('b228_entry','b251_idle') else 0)] for n,v in pcs.items()}
    def seen(n):return bool(hits[n])
    after=lambda n:[i for i in hits[n] if i>hits['b256_run'][0]] if seen('b256_run') else []
    reads=after('fl_read_ram');ids=after('fl_jedec_ram')
    interrupts=re.search(r'interrupts by source:.*?c0 irq 63 x(\d+)',log)
    boot=q['magic']==0xb256d00d and q['mode']==mode and q['boot_audio']==1 and q['timer5_running']==1 and q['scan_before']==1 and all(seen(n) for n in ('fm1_cstart','early_hold_complete','b256_run','b256_read_pair'))
    no_writes=not any(seen(n) for n in WRITERS)
    remote=seen('b228_entry') and seen('b251_idle')
    complete=(boot and no_writes and q['phase']==5 and q['read_rc']==0 and q['col_before']==q['col_after']
              and q['sfc_before']==q['sfc_after'] and q['held']==q['disabled']==q['scan_after']==q['canary']==1
              and q['final_audio']==0 and len(reads)==len(ids)==1 and seen('b256_done') and not seen('b250_audio_fault'))
    if mode==0:ok=complete and not remote and q['started']==0 and reads[0]<ids[0]
    elif mode in (1,2):ok=complete and remote and q['started']==q['published']==q['retired']==1 and q['seq']==1 and hits['b251_idle'][0]<min(reads[0],ids[0]) and ((reads[0]<ids[0])==(mode==1))
    else:ok=boot and no_writes and remote and q['started']==q['prepark']==1 and q['phase']==3 and q['attempted']==1 and not reads and not ids and seen('b250_audio_fault') and not seen('b256_done')
    return dict(case_pass=bool(ok and interrupts and int(interrupts[1])>0),words=q,trace_indices=hits,
                irq63_count=int(interrupts[1]) if interrupts else None,post_hook_reads=len(reads),post_hook_jedec=len(ids))
def audit_link(z):
    # Exact B254 disassembly, not general control-flow verification.
    dis=z.read('text_disassembly.txt').decode();ram=z.read('ram_text_disassembly.txt').decode()
    irq=ram.split('\nbb145_timer5_irq:\n',1)[1].split('\n\n',1)[0]
    tick=ram.split('fm1_input_tick:\n',1)[1].split('\n\n',1)[0]
    need(len(re.findall(r'\bcall\b',irq))==1 and '<fm1_input_tick : 1c00000 >' in irq and not re.search(r'\bcall\b',tick),'Timer5 linked call shape')
    lines=dis.splitlines();sites=[];fn=''
    for i,line in enumerate(lines):
        if re.fullmatch(r'[\w.$]+:',line):fn=line[:-1]
        if re.search(r'\bcall\b.*<b254_wrap_fl_read_ram\s*:',line):
            sites.append(dict(caller=fn,call=line.strip(),local_cli=any(re.search(r'\bcli\s*$',x) for x in lines[max(i-9,0):i]),nearby=lines[max(i-9,0):i+4]))
    need(len(sites)==9 and sum(x['local_cli'] for x in sites)==6 and sum(x['caller']=='bb_recovery_ota_session' for x in sites)==3,'exact raw-read inventory')
    return dict(timer5_irq=irq,scanner_direct_calls=0,raw_read_sites=sites,ota_irq_isolation_proven=False)
def stock_check(path):
    # No extraction to disk; just exact stock package integrity/geometry.
    import build_beta01 as tc
    raw=path.read_bytes();need(sha(raw)==tc.STOCK_SHA256,'official V15 SHA mismatch')
    logical,_=tc.fwsc_unskew(raw);_,_,chip,_,entries=tc.outer_entries(logical)
    need(chip=='AC791N' and len(entries)==8,'V15 outer geometry')
    flash=next(e['data'] for e in entries if e['name']=='flash.bin')
    region,area,app,*_=tc.inspect_stock_region(flash)
    return dict(stock_sha256=sha(raw),app_sha256=sha(region[app['offset']:app['offset']+app['size']]),
                protected_outer_payloads={e['name']:e['sha256'] for e in entries if e['name']!='flash.bin'},
                physical_runtime_rail_values_proven=False)
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--parent',type=Path);ap.add_argument('--candidate',type=Path);ap.add_argument('--b255',type=Path);ap.add_argument('--stock',type=Path);ap.add_argument('--prepare-only',action='store_true');a=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True);out=Path(tempfile.mkdtemp(prefix='B256_PHYSICAL_PREP_',dir=BUILD))
    report=dict(guards_pass=False,device_access=False,fwsc_generated=False,flash_approved=False,physical_activation_proven=False,physical_power_proven=False,physical_irq_safety_proven=False,physical_watchdog_proven=False,cases=[])
    try:
        parent=locate(a.parent,PARENT,'B252_FM846_LAYOUT_REVIEW_*',PARENT_SHA)
        candidate=locate(a.candidate,CANDIDATE,'B254_FM846_STORAGE_REVIEW_*',CANDIDATE_SHA)
        b255=locate(a.b255,B255_NAME,'B255_STORAGE_EMULATOR_*',B255_SHA)
        need(parent is not None and candidate is not None and b255 is not None,'exact B252/B254/B255 evidence required')
        with zipfile.ZipFile(b255) as z:
            prev=json.loads(z.read('receipt.json'))
            need(z.testzip() is None and prev['guards_pass'] and len(prev['cases'])==4,'B255 receipt')
            for c in prev['cases']:need(c['case_pass'] and sha(z.read(c['case']+'.log'))==c['log_sha256'],'B255 case '+c['case'])
        image,headers,aliases,pcs,patches,accepted=fixture(parent,candidate)
        with zipfile.ZipFile(candidate) as z:
            s=z.read('symbols.txt').decode();report['linked_irq_audit']=audit_link(z)
        aliases.update({n:sym(s,n) for n in ('b254_wrap_fl_read_ram','b254_wrap_fl_jedec_ram','fm1__tick_col','bb145_t5_running')})
        aliases['b256_report']=REPORT
        del aliases['b255_report'];del aliases['b255_restart']
        pcs.update({n:sym(s,n) for n in ('fl_read_ram','fl_jedec_ram')})
        report.update(b255_sha256=B255_SHA,original_image_sha256=IMAGE_SHA,writer_stubs=patches,stubbed_image_sha256=sha(image))
        source=(ROOT/'scripts/b256_read_overlay.c').read_bytes()
        need(source==subprocess.check_output(['git','show','HEAD:scripts/b256_read_overlay.c'],cwd=ROOT),'overlay working-tree drift')
        runtime=(ROOT/'scripts/b253_overlay_runtime.c').read_bytes();need(sha(runtime)=='b62eb0723bc10de518c2ff55fc5a5a7f992efd9b623bcef5f8184412a486a3f5','runtime pin')
        report.update(overlay_source_sha256=sha(source),runtime_source_sha256=sha(runtime),stock_check='not requested; optional --stock exact V15')
        sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))
        if a.stock:report['stock_check']=stock_check(a.stock)
        if not a.prepare_only:
            from beta245_emulator_review import emulator,clean_env
            import build_beta01 as tc
            with tempfile.TemporaryDirectory(prefix='b256-emu-',dir=BUILD) as tmp:
                d=Path(tmp)
                for n,v in headers.items():(d/n).write_bytes(v)
                c=d/'overlay.c';c.write_bytes(source);rt=d/'runtime.c';rt.write_bytes(runtime)
                check=subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-fsyntax-only',str(c)],capture_output=True,text=True,timeout=60)
                (out/'host_syntax.log').write_text(check.stdout+check.stderr);need(check.returncode==0,'host overlay syntax')
                ld=d/'overlay.ld';ld.write_text('\n'.join(f'{n} = 0x{v:08x};' for n,v in aliases.items())+'\n'+'''ENTRY(b256_run)
SECTIONS {
 .text 0x02040000 : { KEEP(*(.text.b256_run)) *(.text*) *(.rodata*) . = ALIGN(4); }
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
                build_tool(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b256_run','-T',ld,obj,rtobj,'-o',elf)
                sy=tc.tc('common/bin/objdump','-t',elf);(out/'overlay_symbols.txt').write_text(sy)
                (out/'overlay_disassembly.txt').write_text(tc.tc('common/bin/objdump','-d','-j','.text',elf))
                for n in ('b256_run','b256_done','b256_read_pair'):pcs[n]=sym(sy,n)
                need(pcs['b256_run']==OVERLAY,'overlay entry')
                raw=sections(elf.read_bytes())['.text'];need(0<len(raw)<=16384,'overlay extent')
                at=sym(sy,'b256_case')-OVERLAY;need(0<=at<=len(raw)-4 and at%4==0 and raw[at:at+4]==b'\0'*4,'case word')
                image[HOOK-BASE:HOOK-BASE+4]=call(HOOK,OVERLAY);report['pcs']=pcs
                binary,report['emulator']=emulator(d,BUILD/'b245_emulator_cache')
                for mode,label in enumerate(('serial_read_reference','active_raw_read','active_jedec_read','missing_retirement_denial')):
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
                    if mode in (1,2):
                        ref=report['cases'][0]['words'];need(all(result['words'][n]==ref[n] for n in ('read_hash','jedec')),'read result mismatch vs serial')
            report['guards_pass']=len(report['cases'])==4
            report['status']='EMULATOR READ/IRQ REVIEW PASS - PHYSICAL GATES REMAIN'
        else:report['status']='EXACT FIXTURE PREPARATION PASS - EMULATOR NOT RUN'
    except (OSError,ValueError,KeyError,IndexError,struct.error,zipfile.BadZipFile,subprocess.SubprocessError,SystemExit) as e:report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B256_FM846_PHYSICAL_PREP_EVIDENCE.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.suffix in ('.json','.txt','.log','.ld'):z.write(f,f.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(report['status'].startswith('STOP:') or (not a.prepare_only and not report['guards_pass']))
if __name__=='__main__':raise SystemExit(main())
