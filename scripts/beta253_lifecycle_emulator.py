#!/usr/bin/env python3
"""B253: exact B252 full application boot + real render/transport, emulator only."""
import argparse,contextlib,hashlib,io,json,re,struct,subprocess,sys,tempfile,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
NAME='B252_FM846_NATIVE_LAYOUT_REVIEW_ONLY.zip'
ZIP_SHA='71814a159a2873b61b28616ad5046e8fc3e0d3840cacb3a6e9f7b8dc924cae31'
ELF_SHA='2bb050600a01dcd00e4216cac8cf6c726be27152f9a84c379fa5ade36d6e3d2e'
BASE=0x02000000;APP=BASE+0x120;OVERLAY=0x02040000;HOOK=0x0201cc44;REPORT=0x01c1f080
IMAGE_SHA='b0ea9585dbaf734ca2559b7abde714b411bf6ad52edf65beb9d0da24bed513a6'
ALIASES=('bb_fm_render','bb_audio_stop','b251_start_review','b250_get_link','b251_begin_half','bb_msfa_voice_init','bb_msfa_voice_active','bb690_note_on','bb_voice','bb47_extra_voice','bb55_voice3','bb55_voice4','bb58_voice5','bb58_voice6','bb65_voice','bb55_key','bb_master_q12','bb_abuf','bb_audio_started','b228_mb','b228_stack','b250_audio_fault')
TRACE=('fm1_cstart','b228_hold','bb_audio_stop','b251_start_review','b228_entry','b251_idle','b251_compute','bb_fm_render','b251_quiet','b250_audio_fault')
# B252 ELF-pinned, one-time boot checkpoints. Do not trace the hot timer loop:
# repeated hits would consume the emulator's breakpoint budget.
BOOT_PCS={'lcd_setup_complete':0x0201c4b6,'recovery_window_start':0x0201c4ba,
          'recovery_window_elapsed':0x0201c4fc,'normal_boot_selected':0x0201c508,
          'audio_init_call':0x0201cbd0,'audio_init_returned':0x0201cbd4,
          'normal_loop_hook':HOOK}
STEP_BUDGET=1200000000
CASE_TIMEOUT_SECONDS=1800
FIELDS=('magic','phase','mode','started','active','audio_hash','voice_hash','prepark','seq','ack','joins','join_status','nonzero','retired','held','canary','boot_audio','stop_audio','link_disabled')
def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def sym(s,n):
    m=re.findall(r'^([0-9a-fA-F]+) .*\s'+re.escape(n)+r'$',s,re.M)
    need(len(m)==1,'missing/ambiguous symbol '+n);return int(m[0],16)
def call(pc,target):
    d=target-pc-4;need(d%2==0 and -0x400000<=d<0x400000,'call range');v=(d//2)&0x3fffff
    return bytes((0x80|(v>>16),0xea,v&255,(v>>8)&255))
def sections(b):
    need(b[:6]==b'\x7fELF\x01\x01','ELF32 LE')
    o=struct.unpack_from('<I',b,32)[0];s,c,i=struct.unpack_from('<HHH',b,46)
    need(s==40 and 0<i<c and o+s*c<=len(b),'section geometry')
    rows=[struct.unpack_from('<10I',b,o+j*s) for j in range(c)]
    t=rows[i];ss=b[t[4]:t[4]+t[5]]
    return {ss[x[0]:].split(b'\0',1)[0].decode():b[x[4]:x[4]+x[5]] for x in rows if x[1]!=8}
def fixture(path):
    need(path.is_file() and not path.is_symlink() and sha(path.read_bytes())==ZIP_SHA,'exact B252 archive required')
    with zipfile.ZipFile(path) as z:
        need(z.testzip() is None and len(set(z.namelist()))==len(z.namelist()),'B252 ZIP integrity')
        receipt=json.loads(z.read('receipt.json'))
        need(receipt['guards_pass'] and len(receipt['checks'])==16 and all(receipt['checks'].values()) and not receipt['physical_start_reachable'],'B252 guard receipt')
        for n,h in receipt['object_sha256'].items():need(sha(z.read(n))==h,'object pin '+n)
        raw=z.read('B252_FULL_LINK_REVIEW_ONLY.elf');need(sha(raw)==ELF_SHA==receipt['elf_sha256'],'B252 ELF pin')
        s=z.read('symbols.txt').decode();sec=sections(raw)
        headers={n:z.read(n) for n in ('b250_render.h','b247_protocol.h','bboy_msfa_core.h')}
    image=bytearray(b'\xff'*(OVERLAY-BASE));last=APP
    for name,label in (('.text','_start'),('.ram_text','_rt_load'),('.data','_data_load')):
        a=sym(s,label);d=sec[name];need(last<=a and a+len(d)<=OVERLAY,'overlapping load section')
        image[a-BASE:a-BASE+len(d)]=d;last=a+len(d)
    need(sha(image)==IMAGE_SHA,'reconstructed exact B252 load image pin')
    need(image[HOOK-BASE:HOOK-BASE+4]==call(HOOK,sym(s,'normal_loop'))==bytes.fromhex('bfea33d3'),'original normal_loop call')
    need(sym(s,'_bss_end')<=REPORT and REPORT+128<=0x01c20000-3072,'report allocation reserve')
    aliases={n:sym(s,n) for n in ALIASES};aliases['b253_report']=REPORT
    pcs={n:sym(s,n) for n in TRACE}
    pcs.update(BOOT_PCS)
    return image,headers,aliases,pcs

def parse(log,pcs,mode):
    words={}
    for a,body in re.findall(r'^\s*(0x[0-9a-fA-F]+): ((?:[0-9a-fA-F]{8} ?)+)$',log,re.M):
        for i,w in enumerate(body.split()):words[int(a,16)+4*i]=int(w,16)
    q={n:words.get(REPORT+4*i) for i,n in enumerate(FIELDS)}
    hits=[(int(c),int(a,16)) for c,a in re.findall(r'^break c(\d+) pc=(0x[0-9a-fA-F]+)',log,re.M)]
    seen={n:[c for c,a in hits if a==v] for n,v in pcs.items()}
    def hit(n,c):return c in seen.get(n,[])
    boot=q['magic']==0xb253d00d and q['mode']==mode and q['boot_audio']==1 and q['active']==7 and hit('fm1_cstart',0) and hit('b228_hold',0) and hit('b253_run',0)
    remote=hit('b228_entry',1) and hit('b251_idle',1)
    complete=boot and q['phase']==5 and (q['nonzero'] or 0)>0 and q['held']==1 and q['canary']==1 and q['stop_audio']==0 and q['link_disabled']==1 and hit('bb_fm_render',0) and hit('b253_done',0) and not hit('b250_audio_fault',0)
    if mode==0:ok=complete and q['started']==0 and not remote and not hit('b251_compute',1)
    elif mode==1:ok=complete and remote and hit('b251_compute',1) and q['started']==1 and q['joins']==4 and q['seq']==q['ack']==4 and q['join_status']==1 and q['retired']==1
    elif mode==2:ok=complete and remote and hit('b251_compute',1) and q['started']==1 and q['joins']==1 and q['join_status']==1 and q['retired']==1
    elif mode==3:ok=complete and remote and q['started']==1 and q['prepark']==1 and q['joins']==1 and q['join_status']==0 and q['retired']==1 and not hit('b251_compute',1)
    else:ok=boot and remote and q['started']==1 and q['phase']==3 and q['prepark']==1 and q['joins']==1 and q['join_status']==0xffffffff and hit('b250_audio_fault',0) and not hit('b253_done',0) and not hit('b251_compute',1)
    elapsed=re.search(r'^time (\d+) ms, (\d+) interrupts, (\d+) audio halves',log,re.M)
    stopped=re.search(r'^stopped after (\d+) instructions \(([^,\n]+)',log,re.M)
    tail=re.search(r'^last executed pcs:\s*\n([^\n]+)',log,re.M)
    return {'mode':mode,'words':q,'breakpoint_hits':seen,'case_pass':bool(ok),
            'boot_checkpoints_reached':[n for n in BOOT_PCS if hit(n,0)],
            'emulated_ms':int(elapsed[1]) if elapsed else None,
            'interrupts':int(elapsed[2]) if elapsed else None,
            'audio_halves':int(elapsed[3]) if elapsed else None,
            'instructions_executed':int(stopped[1]) if stopped else None,
            'stop_reason':stopped[2] if stopped else None,
            'last_executed_pcs':tail[1] if tail else None}

def build_tool(tc,out,tool,*args):
    """Keep native compiler/linker diagnostics even on SystemExit."""
    captured=io.StringIO()
    try:
        with contextlib.redirect_stderr(captured),contextlib.redirect_stdout(captured):
            result=tc.tc(tool,*args)
        return result
    finally:
        log=captured.getvalue()
        with (out/'native_build.log').open('a') as f:
            f.write(tool+' '+ ' '.join(map(str,args))+'\n'+log+'\n')
        if log:print(log,end='',flush=True)

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--native',type=Path);ap.add_argument('--prepare-only',action='store_true');a=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True);out=Path(tempfile.mkdtemp(prefix='B253_LIFECYCLE_',dir=BUILD))
    report={'device_access':False,'fwsc_generated':False,'flash_approved':False,'physical_start_proven':False,'physical_hold_proven':False,'physical_watchdog_proven':False,'storage_paths_verified':False,'cases':[],'guards_pass':False,'step_budget_per_case':STEP_BUDGET,'case_timeout_seconds':CASE_TIMEOUT_SECONDS}
    try:
        paths=[a.native] if a.native else sorted(BUILD.glob('B252_FM846_LAYOUT_REVIEW_*/'+NAME))+[Path.home()/'Downloads'/NAME]
        native=next((p for p in paths if p.is_file() and not p.is_symlink() and sha(p.read_bytes())==ZIP_SHA),None);need(native is not None,'exact B252 native ZIP required (use --native)')
        image,headers,aliases,pcs=fixture(native);report.update(native_sha256=ZIP_SHA,elf_sha256=ELF_SHA,original_load_image_sha256=IMAGE_SHA,report_address=REPORT)
        source=(ROOT/'hardware/ac791n/project/b253_lifecycle.c').read_bytes();need(sha(source)=='5df0e6c6481a620fbb96dcb817bfcd3a09b57e720ee6d061e6f22388ad93d840','overlay source pin')
        report['overlay_source_sha256']=sha(source)
        if not a.prepare_only:
            from beta245_emulator_review import emulator,clean_env
            sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'));import build_beta01 as tc
            with tempfile.TemporaryDirectory(prefix='b253-emulator-',dir=BUILD) as tmp:
                d=Path(tmp)
                for n,b in headers.items():(d/n).write_bytes(b)
                c=d/'b253_lifecycle.c';c.write_bytes(source)
                ld=d/'overlay.ld';ld.write_text('\n'.join(f'{n} = 0x{v:08x};' for n,v in aliases.items())+'\n'+'''ENTRY(b253_run)
SECTIONS {
 .text 0x02040000 : { KEEP(*(.text.b253_run)) *(.text*) *(.rodata*) . = ALIGN(4); }
 .forbidden : { *(.data*) *(.sdata*) *(.bss*) *(.sbss*) *(COMMON) }
 /DISCARD/ : { *(.comment) *(.note*) }
}
ASSERT(SIZEOF(.forbidden) == 0, "overlay must not allocate data/bss")
''')
                (out/'overlay.ld').write_bytes(ld.read_bytes())
                runtime=(ROOT/'scripts/b253_overlay_runtime.c').read_bytes()
                need(sha(runtime)=='b62eb0723bc10de518c2ff55fc5a5a7f992efd9b623bcef5f8184412a486a3f5','overlay runtime source pin')
                report['overlay_runtime_sha256']=sha(runtime)
                runtime_c=d/'overlay_runtime.c';runtime_c.write_bytes(runtime)
                obj=d/'overlay.o';rtobj=d/'overlay_runtime.o';elf=d/'overlay.elf'
                flags=['-std=c11','-Os','-ffunction-sections','-fdata-sections','-fno-builtin','-Wall']
                build_tool(tc,out,'cc',*flags,'-c',c,'-o',obj)
                build_tool(tc,out,'cc',*flags,'-ffreestanding','-c',runtime_c,'-o',rtobj)
                (out/'overlay_object_symbols.txt').write_text(tc.tc('common/bin/objdump','-t',obj))
                (out/'runtime_object_symbols.txt').write_text(tc.tc('common/bin/objdump','-t',rtobj))
                build_tool(tc,out,'pi32v2/bin/ld','--gc-sections','-u','b253_run','-T',ld,obj,rtobj,'-o',elf)
                sy=tc.tc('common/bin/objdump','-t',elf);(out/'overlay_symbols.txt').write_text(sy)
                (out/'overlay_disassembly.txt').write_text(tc.tc('common/bin/objdump','-d','-j','.text',elf));(out/'overlay.ld').write_bytes(ld.read_bytes())
                for n in ('b253_run','b253_done'):pcs[n]=sym(sy,n)
                need(pcs['b253_run']==OVERLAY,'overlay entry placement')
                need(OVERLAY<=sym(sy,'memcpy')<OVERLAY+16384,'overlay-local memcpy location')
                raw=sections(elf.read_bytes())['.text'];need(0<len(raw)<=16384,'overlay size')
                case_at=sym(sy,'b253_case')-OVERLAY;need(0<=case_at<=len(raw)-4 and case_at%4==0 and raw[case_at:case_at+4]==b'\0'*4,'case word location')
                image[HOOK-BASE:HOOK-BASE+4]=call(HOOK,pcs['b253_run']);report['pcs']=pcs;report['overlay_elf_sha256']=sha(elf.read_bytes())
                binary,report['emulator']=emulator(d,BUILD/'b245_emulator_cache')
                for mode,label in enumerate(('serial','parallel','corrupt_digest','missing_ack','missing_retirement')):
                    work=d/label;work.mkdir();(work/'work').mkdir()
                    code=bytearray(raw);struct.pack_into('<I',code,case_at,mode);fixture_bytes=bytes(image)+code
                    fixture_path=work/'emulator-only.xip';fixture_path.write_bytes(fixture_bytes)
                    env=clean_env();env['FM1_BREAK_PCS']=','.join(hex(v) for v in pcs.values());env['FM1_DUAL_TRACE']='1'
                    args=[str(binary),'--bin',str(fixture_path),'--entry',hex(APP),'--steps',str(STEP_BUDGET),'--dump',hex(REPORT),'32']
                    print('Running',label,flush=True);log=out/(label+'.log')
                    with log.open('wb') as f:
                        try:rc=subprocess.run(args,cwd=work,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=CASE_TIMEOUT_SECONDS).returncode
                        except subprocess.TimeoutExpired:rc='timeout'
                    result=parse(log.read_text(errors='replace'),pcs,mode);result.update(case=label,returncode=rc,fixture_sha256=sha(fixture_bytes),log_sha256=sha(log.read_bytes()))
                    report['cases'].append(result);fixture_path.unlink()
                    need(rc==0 and result['case_pass'],'emulator case '+label+' failed; inspect trace before continuing')
                    if mode in (1,2,3):
                        ref=report['cases'][0]['words'];q=result['words'];need(all(q[n]==ref[n] for n in ('audio_hash','voice_hash','nonzero')),'serial output/state comparison '+label)
                report['guards_pass']=len(report['cases'])==5
            report['status']='INTEGRATED EMULATOR CASES PASS - REVIEW ONLY'
        else:report['status']='EXACT FIXTURE PREPARATION PASS - EMULATOR NOT RUN'
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError,SystemExit) as e:report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B253_FM846_LIFECYCLE_EMULATOR_EVIDENCE.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for p in sorted(out.iterdir()):
            if p.suffix in ('.json','.txt','.log','.ld'):z.write(p,p.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(report['status'].startswith('STOP:') or (not a.prepare_only and not report['guards_pass']))
if __name__=='__main__':raise SystemExit(main())
