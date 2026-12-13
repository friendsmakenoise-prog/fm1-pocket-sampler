#!/usr/bin/env python3
"""B249 matched FM846 DX7 transfer timing test for emulator only. Never generates FWSC."""
import argparse,json,re,subprocess,sys,tempfile,zipfile
from pathlib import Path
from beta245_emulator_review import sha,need,read_pin,emulator,clean_env
from beta246_cpu1_emulator_probe import NAME,ZIP_SHA,fixture
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
PROJECT=ROOT/'hardware/ac791n/project'
sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))

FM846_NAME='Beta242_FM846_FILTER_CHARACTERS_Native_REVIEW_ONLY_DO_NOT_FLASH.zip'
FM846_SHA='e2dab923078785737ac5b9309fa2a7b4477991e232314d310cf2ad467323ec52'
PINS={'bboy_msfa_first_carrier.c':'a8c542b43bbeb751ba6afacb6e741fa5eed264404a4b9034f6f137899fc00fb3','bboy_msfa_core.h':'a2c493b523d71fc35afa32af114677cc32a983f5b427a2df9e6de1dd999f0a97','bboy_msfa_tables.h':'e19700923aac24b02b354a3efea14f357df017b97474da31a499e27566bcd954','bboy_msfa_pitch_tables.h':'1b4fff39f90a3fcb30d6ecd2c4318b98d91c22317f286f21062b0a8f957f060f'}
NAMES=('bb_msfa_voice_init','bb_msfa_voice_keyup','bb_msfa_voice_active','bb_msfa_voice_compute','bb_msfa_algorithm_is_carrier','bb_msfa_gain_step','bb_msfa_osc_logfreq')

def replace(s,a,b):
    need(s.count(a)==1,'MSFA source anchor '+a[:80])
    return s.replace(a,b,1)

def sources(path,d):
    read_pin(path,FM846_SHA,8_000_000)
    with zipfile.ZipFile(path) as z:
        need(z.testzip() is None,'FM846 native ZIP CRC')
        files={n:z.read(n) for n in PINS}
    for n,v in files.items():
        need(sha(v)==PINS[n],'MSFA source SHA '+n)
        (d/n).write_bytes(v)
    c=files['bboy_msfa_first_carrier.c'].decode()
    h=replace(files['bboy_msfa_core.h'].decode(),'void bb_msfa_voice_compute(bb_msfa_voice_t *v, int32_t out[BB_MSFA_N]);','typedef struct { int32_t bus1[BB_MSFA_N], bus2[BB_MSFA_N]; } bb_msfa_scratch_t;\nvoid bb_msfa_voice_compute_private(bb_msfa_voice_t *v, int32_t out[BB_MSFA_N], bb_msfa_scratch_t *scratch);\nvoid bb_msfa_voice_compute(bb_msfa_voice_t *v, int32_t out[BB_MSFA_N]);')
    n=replace(c,'static int32_t bb_bus1[BB_MSFA_N];\nstatic int32_t bb_bus2[BB_MSFA_N];','static bb_msfa_scratch_t bb_serial_scratch;')
    n=replace(n,'int32_t fb_buf[2], int feedback_shift)\n{','int32_t fb_buf[2], int feedback_shift, bb_msfa_scratch_t *scratch)\n{').replace('bb_bus1','scratch->bus1').replace('bb_bus2','scratch->bus2')
    n=replace(n,'void bb_msfa_voice_compute(bb_msfa_voice_t *v, int32_t out[BB_MSFA_N])','void bb_msfa_voice_compute_private(bb_msfa_voice_t *v, int32_t out[BB_MSFA_N], bb_msfa_scratch_t *scratch)')
    n=replace(n,'bb_core_render(out, v->op, v->algorithm, v->fb_buf, fb_shift);','bb_core_render(out, v->op, v->algorithm, v->fb_buf, fb_shift, scratch);')
    n+='\nvoid bb_msfa_voice_compute(bb_msfa_voice_t *v, int32_t out[BB_MSFA_N]) { bb_msfa_voice_compute_private(v,out,&bb_serial_scratch); }\n'
    (d/'bboy_msfa_core.h').write_text(h)
    (d/'private.c').write_text(n)

def parse(log,pcs,case):
    words={}
    for addr,body in re.findall(r'^\s*(0x[0-9a-fA-F]+): ((?:[0-9a-fA-F]{8} ?)+)$',log,re.M):
        for i,w in enumerate(body.split()):words[int(addr,16)+i*4]=int(w,16)
    names=('magic','reason','accepted','attempted','released','ready','retired_ack','last_ack','bad','worker_completed','hold_register_ack','c1_con','stack_canary','samples_compared','fallback_equal','local_mismatch','remote_mismatch','local_before_ack','nonzero_samples')
    v={n:words.get(0x01c1e500+i*4) for i,n in enumerate(names)}
    hits=[(int(c),int(a,16)) for c,a in re.findall(r'^break c(\d+) pc=(0x[0-9a-fA-F]+)',log,re.M)]
    f=re.search(r'flaky core 1 .*?: (\d+) misreads in (\d+) RAM loads',log)
    v.update(worker_core1_seen=(1,pcs['worker']) in hits,misreads=int(f[1]) if f else None,ram_loads=int(f[2]) if f else None)
    common=(v['magic']==0xb247d00d and v['worker_core1_seen'] and v['retired_ack']==1 and v['hold_register_ack']==1 and v['stack_canary']==1)
    v['actual_dsp_on_both_cores']=(0,pcs['local']) in hits and (1,pcs['remote']) in hits
    v['emulator_case_pass']=bool(common and v['actual_dsp_on_both_cores'] and v['accepted']==256
        and v['attempted']==257 and v['reason']==3 and v['samples_compared']==114688
        and v['fallback_equal']==1 and v['local_mismatch']==0 and v['remote_mismatch']==1
        and (v['local_before_ack'] or 0)>0 and (v['nonzero_samples'] or 0)>0)
    fields=('blocks','serial_ticks_total','dual_ticks_total','serial_ticks_peak','dual_ticks_peak','dual_faster_blocks','prepare_ticks_total','local_ticks_total','wait_ticks_total','verify_ticks_total','commit_ticks_total','max_dual_penalty_ticks')
    v['timing']={}
    for mode,slot in [('byte',20),('word',32)]:
        stats={n:words.get(0x01c1e500+4*(slot+i)) for i,n in enumerate(fields)}
        valid=stats['blocks']==128 and all(x is not None for x in stats.values())
        if valid:
            parts=sum(stats[k] for k in ('prepare_ticks_total','local_ticks_total','wait_ticks_total','verify_ticks_total','commit_ticks_total'))
            valid=(parts==stats['dual_ticks_total'] and stats['dual_ticks_total']>0 and stats['serial_ticks_total']>0 and stats['dual_faster_blocks']<=128)
        stats['valid']=valid
        v['timing'][mode]=stats
    v['emulator_case_pass']=v['emulator_case_pass'] and all(x['valid'] for x in v['timing'].values())
    return v

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--native',type=Path);ap.add_argument('--fm846-native',type=Path);a=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True);out=Path(tempfile.mkdtemp(prefix='B249_TIMING_EMULATOR_',dir=BUILD))
    report={'device_access':False,'fwsc_generated':False,'physical_cpu1_proven':False,'physical_hold_proven':False,'cases':[]}
    try:
        candidates=[a.native] if a.native else [Path.home()/'Downloads'/NAME]+sorted((BUILD/'beta233_core1_raw_keys_review').glob('source-*/'+NAME))
        native=next((x for x in candidates if x.is_file() and not x.is_symlink() and sha(x.read_bytes())==ZIP_SHA),None)
        need(native is not None,'exact B233 native review ZIP required')
        fixture(native) # validates the pinned original native app as well as archive
        fpaths=[a.fm846_native] if a.fm846_native else [Path.home()/'Downloads'/FM846_NAME]+sorted((BUILD/'beta242_filter_characters_review').glob('source-*/'+FM846_NAME))+sorted(BUILD.glob('beta242*/source-*/'+FM846_NAME))
        fm846=next((x for x in fpaths if x.is_file() and not x.is_symlink() and sha(x.read_bytes())==FM846_SHA),None)
        need(fm846 is not None,'exact B242 FM846 native review ZIP required; use --fm846-native if needed')
        import build_beta01 as tc
        with tempfile.TemporaryDirectory(prefix='b249-link-',dir=BUILD) as tmp:
            d=Path(tmp)
            with zipfile.ZipFile(native) as z:
                for n in ('crt0_parent.S','b229_core1_entry.S','b229_core1_boot.c','b228_selftest_math.h'):(d/n).write_bytes(z.read(n))
            for n in ('b247_protocol.h','b249_transfer.h','b249_emulator_timing.c','b248_emulator.ld'):(d/n).write_bytes((PROJECT/n).read_bytes())
            sources(fm846,d)
            report['fm846_native_sha256']=FM846_SHA
            report['source_sha256']={n.name:sha(n.read_bytes()) for n in d.iterdir()}
            flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function']
            tc.tc('cc','-c',d/'crt0_parent.S','-o',d/'crt.o')
            tc.tc('cc','-c',d/'b229_core1_entry.S','-o',d/'entry.o')
            tc.tc('cc',*flags,'-Db228_worker=b247_unused_old_worker','-Db228_selftest=b247_unused_old_test','-c',d/'b229_core1_boot.c','-o',d/'hold.o')
            tc.tc('cc',*flags,'-c',d/'b249_emulator_timing.c','-o',d/'worker.o')
            tc.tc('cc',*flags,*['-D'+n+'=ref_'+n for n in NAMES],'-c',d/'bboy_msfa_first_carrier.c','-o',d/'ref.o')
            tc.tc('cc',*flags,'-c',d/'private.c','-o',d/'private.o')
            elf=d/'emulator-only.elf'
            tc.tc('pi32v2/bin/ld','--gc-sections','-T',d/'b248_emulator.ld',d/'crt.o',d/'entry.o',d/'hold.o',d/'worker.o',d/'ref.o',d/'private.o','-o',elf)
            symbols=tc.tc('common/bin/objdump','-t',elf);(out/'symbols.txt').write_text(symbols)
            (out/'sections.txt').write_text(tc.tc('common/bin/objdump','-h',elf))
            (out/'disassembly.txt').write_text(tc.tc('common/bin/objdump','-d','-j','.text',elf))
            for n,addr in {'_start':0x02000120,'b228_mb':0x01c1d800,'b228_stack':0x01c1d880,'b228_stack_top':0x01c1e480,'b247_report':0x01c1e500}.items():need(tc.symval(symbols,n)==addr,'linked address drift '+n)
            pcs={k:tc.symval(symbols,n) for k,n in [('entry','b228_entry'),('worker','b228_worker'),('cstart','fm1_cstart'),('hold','b228_hold'),('local','b248_local'),('remote','b248_remote')]}
            need(0x01c20000<tc.symval(symbols,'_state_end')<=0x01c30000,'isolated state bounds')
            report['pcs']=pcs
            tc.tc('common/bin/objcopy','-O','binary','-j','.text',elf,d/'text.bin')
            code=(d/'text.bin').read_bytes();need(0<len(code)<131072 and b'FM-1_994' not in code,'not isolated test code')
            raw=d/'emulator-only.xip';raw.write_bytes(b'\xff'*0x120+code)
            report.update(elf_sha256=sha(elf.read_bytes()),fixture_sha256=sha(raw.read_bytes()),fixture_bytes=raw.stat().st_size)
            binary,report['emulator']=emulator(d,BUILD/'b245_emulator_cache')
            for case in ('nominal',):
                work=d/case;work.mkdir();(work/'work').mkdir()
                env=clean_env();env['FM1_BREAK_PCS']=','.join(hex(v) for v in pcs.values());env['FM1_DUAL_TRACE']='1'
                args=[str(binary),'--bin',str(raw),'--entry','0x02000120','--steps','240000000','--dump','0x01c1e500','64']
                print('Running',case,flush=True)
                logpath=out/(case+'.log')
                with logpath.open('wb') as f:
                    try:rc=subprocess.run(args,cwd=work,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=900).returncode
                    except subprocess.TimeoutExpired:rc='timeout'
                v=parse(logpath.read_text(errors='replace'),pcs,case);v.update(case=case,returncode=rc,log_sha256=sha(logpath.read_bytes()))
                report['cases'].append(v)
        report['status']='CAPTURE ONLY - REVIEW REQUIRED'
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError,SystemExit) as e:report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B249_Timing_Emulator_Evidence.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.suffix in ('.json','.txt','.log'):z.write(f,f.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(report['status'].startswith('STOP:') or any(c['returncode']!=0 or not c['emulator_case_pass'] for c in report['cases']))
if __name__=='__main__':raise SystemExit(main())
