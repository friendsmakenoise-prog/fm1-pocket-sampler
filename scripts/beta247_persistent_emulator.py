#!/usr/bin/env python3
"""B247 native persistent-worker test for emulator only. Never generates FWSC."""
import argparse,json,re,subprocess,sys,tempfile,zipfile
from pathlib import Path
from beta245_emulator_review import sha,need,read_pin,emulator,clean_env
from beta246_cpu1_emulator_probe import NAME,ZIP_SHA,fixture
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
PROJECT=ROOT/'hardware/ac791n/project'
sys.path.insert(0,str(ROOT/'hardware/ac791n/tools'))

def parse(log,pcs,case):
    words={}
    for addr,body in re.findall(r'^\s*(0x[0-9a-fA-F]+): ((?:[0-9a-fA-F]{8} ?)+)$',log,re.M):
        for i,w in enumerate(body.split()):words[int(addr,16)+i*4]=int(w,16)
    names=('magic','reason','accepted','attempted','released','ready','retired_ack','last_ack','bad','worker_completed','hold_register_ack','c1_con','stack_canary')
    v={n:words.get(0x01c1e500+i*4) for i,n in enumerate(names)}
    hits=[(int(c),int(a,16)) for c,a in re.findall(r'^break c(\d+) pc=(0x[0-9a-fA-F]+)',log,re.M)]
    f=re.search(r'flaky core 1 .*?: (\d+) misreads in (\d+) RAM loads',log)
    v.update(worker_core1_seen=(1,pcs['worker']) in hits,misreads=int(f[1]) if f else None,ram_loads=int(f[2]) if f else None)
    common=(v['magic']==0xb247d00d and v['worker_core1_seen'] and v['retired_ack']==1 and v['hold_register_ack']==1 and v['stack_canary']==1)
    v['emulator_case_pass']=bool(common and ((case=='nominal' and v['accepted']==128 and v['attempted']==129 and v['reason']==3) or (case=='fault' and (v['misreads'] or 0)>0 and v['reason'] in (2,3,4,8) and v['accepted']<128)))
    return v

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--native',type=Path);a=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True);out=Path(tempfile.mkdtemp(prefix='B247_PERSISTENT_EMULATOR_',dir=BUILD))
    report={'device_access':False,'fwsc_generated':False,'physical_cpu1_proven':False,'physical_hold_proven':False,'cases':[]}
    try:
        candidates=[a.native] if a.native else [Path.home()/'Downloads'/NAME]+sorted((BUILD/'beta233_core1_raw_keys_review').glob('source-*/'+NAME))
        native=next((x for x in candidates if x.is_file() and not x.is_symlink() and sha(x.read_bytes())==ZIP_SHA),None)
        need(native is not None,'exact B233 native review ZIP required')
        fixture(native) # validates the pinned original native app as well as archive
        import build_beta01 as tc
        with tempfile.TemporaryDirectory(prefix='b247-link-',dir=BUILD) as tmp:
            d=Path(tmp)
            with zipfile.ZipFile(native) as z:
                for n in ('crt0_parent.S','b229_core1_entry.S','b229_core1_boot.c','b228_selftest_math.h'):(d/n).write_bytes(z.read(n))
            for n in ('b247_protocol.h','b247_emulator_worker.c','b247_emulator.ld'):(d/n).write_bytes((PROJECT/n).read_bytes())
            report['source_sha256']={n.name:sha(n.read_bytes()) for n in d.iterdir()}
            flags=['-std=c11','-Os','-ffunction-sections','-fno-builtin','-Wall','-Wno-unused-function']
            tc.tc('cc','-c',d/'crt0_parent.S','-o',d/'crt.o')
            tc.tc('cc','-c',d/'b229_core1_entry.S','-o',d/'entry.o')
            tc.tc('cc',*flags,'-Db228_worker=b247_unused_old_worker','-Db228_selftest=b247_unused_old_test','-c',d/'b229_core1_boot.c','-o',d/'hold.o')
            tc.tc('cc',*flags,'-c',d/'b247_emulator_worker.c','-o',d/'worker.o')
            elf=d/'emulator-only.elf'
            tc.tc('pi32v2/bin/ld','--gc-sections','-T',d/'b247_emulator.ld',d/'crt.o',d/'entry.o',d/'hold.o',d/'worker.o','-o',elf)
            symbols=tc.tc('common/bin/objdump','-t',elf);(out/'symbols.txt').write_text(symbols)
            (out/'sections.txt').write_text(tc.tc('common/bin/objdump','-h',elf))
            (out/'disassembly.txt').write_text(tc.tc('common/bin/objdump','-d','-j','.text',elf))
            for n,addr in {'_start':0x02000120,'b228_mb':0x01c1d800,'b228_stack':0x01c1d880,'b228_stack_top':0x01c1e480,'b247_report':0x01c1e500,'b247_payload':0x01c1e580}.items():need(tc.symval(symbols,n)==addr,'linked address drift '+n)
            pcs={k:tc.symval(symbols,n) for k,n in [('entry','b228_entry'),('worker','b228_worker'),('cstart','fm1_cstart'),('hold','b228_hold')]}
            report['pcs']=pcs
            tc.tc('common/bin/objcopy','-O','binary','-j','.text',elf,d/'text.bin')
            code=(d/'text.bin').read_bytes();need(0<len(code)<16384 and b'FM-1_994' not in code,'not isolated test code')
            raw=d/'emulator-only.xip';raw.write_bytes(b'\xff'*0x120+code)
            report.update(elf_sha256=sha(elf.read_bytes()),fixture_sha256=sha(raw.read_bytes()),fixture_bytes=raw.stat().st_size)
            binary,report['emulator']=emulator(d,BUILD/'b245_emulator_cache')
            for case in ('nominal','fault'):
                work=d/case;work.mkdir();(work/'work').mkdir()
                env=clean_env();env['FM1_BREAK_PCS']=','.join(hex(v) for v in pcs.values());env['FM1_DUAL_TRACE']='1'
                args=[str(binary),'--bin',str(raw),'--entry','0x02000120','--steps','12000000','--dump','0x01c1e500','32']
                if case=='fault':args+=['--flaky-core1','0.001','--seed','7']
                print('Running',case,flush=True)
                logpath=out/(case+'.log')
                with logpath.open('wb') as f:
                    try:rc=subprocess.run(args,cwd=work,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=180).returncode
                    except subprocess.TimeoutExpired:rc='timeout'
                v=parse(logpath.read_text(errors='replace'),pcs,case);v.update(case=case,returncode=rc,log_sha256=sha(logpath.read_bytes()))
                report['cases'].append(v)
        report['status']='CAPTURE ONLY - REVIEW REQUIRED'
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,subprocess.SubprocessError,SystemExit) as e:report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B247_Persistent_Emulator_Evidence.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.suffix in ('.json','.txt','.log'):z.write(f,f.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',bundle);print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(report['status'].startswith('STOP:') or any(c['returncode']!=0 or not c['emulator_case_pass'] for c in report['cases']))
if __name__=='__main__':raise SystemExit(main())
