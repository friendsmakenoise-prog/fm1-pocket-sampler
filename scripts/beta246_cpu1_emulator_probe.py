#!/usr/bin/env python3
"""B246: isolated emulator-only CPU1 execution of exact B233 worker bytes.

Never creates a FWSC, flash image, or complete application. No device access.
Only a sparse XIP test fixture in a temporary directory, no normal firmware,
USB, storage, audio or power-control startup code. The physical gate remains
unchanged in every original package. Use with the pinned B245 batch emulator.
"""
import argparse,json,re,subprocess,tempfile,zipfile
from pathlib import Path
from beta245_emulator_review import sha,need,read_pin,emulator,clean_env

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
NAME='Beta233_FM842_CORE1_RAW_KEYS_Native_REVIEW_ONLY_DO_NOT_FLASH.zip'
ZIP_SHA='b843b71666d61309bef5647861545ab63e325b41365165fb01c29e226ca226ad'
APP_SHA='94b0826b191b7b1027736b8c7fc34d1312aa26ff9add9193ad46ce63da74446d'
FIXTURE_SHA='1fd56390045ee2fe83d7f3b956af51d3ddf6d6e620c47b9cf1ad64b7c2c25a9f'
BASE=0x02000000
APP=BASE+0x120
PCS={'preboot':0x0201e0a8,'selftest':0x0201dbe6,'entry':0x0201dadc,
     'worker':0x0201db7e,'hold':0x0201dafe,'returned':0x0201e0fe}

def call(pc,target):
    d=target-pc-4
    need(d%2==0 and -0x400000<=d<0x400000,'call range')
    v=(d//2)&0x3fffff
    return bytes((0x80|(v>>16),0xea,v&255,(v>>8)&255))

def fixture(path):
    read_pin(path,ZIP_SHA,8_000_000)
    with zipfile.ZipFile(path) as z:
        need(z.testzip() is None,'native ZIP CRC')
        app=z.read('StageBK9_FM808_APP_LINK_ONLY.bin')
    need(len(app)==176824 and sha(app)==APP_SHA,'native app pin')
    def get(a,b):return app[a-APP:b-APP]
    # Verify relocation formula against three actual original instructions.
    for pc,target in [(0x02000152,0x0201e0a8),(0x0201e0b2,0x0201dafe),(0x0201e5c6,0x0201dbe6)]:
        need(get(pc,pc+4)==call(pc,target),'call encoding proof')
    image=bytearray(b'\xff'*(0x0201e2e0-BASE))
    def put(a,b):image[a-BASE:a-BASE+len(b)]=b
    # CRT stack init, complete entry/hold/worker/selftest, and diagnostic
    # prefix through TIMER4 initialization only. No P33 or original main.
    for a,b in [(APP,0x02000156),(0x0201dadc,0x0201ddb2),
                (0x0201e0a8,0x0201e0fa),(0x0201e2de,0x0201e2e0)]:
        put(a,get(a,b))
    loop=get(0x0201e2de,0x0201e2e0)
    need(loop==b'\xf7\x9f','loop encoding')
    put(0x02000156,loop)
    put(0x0201e0fa,call(0x0201e0fa,PCS['selftest'])+loop)
    need(sha(image)==FIXTURE_SHA and b'FM-1_994' not in image and
         b'B233 RAW OCTAVE BOOT GATE' not in image,'sparse fixture pin')
    return bytes(image)

def parse(log):
    hits={k:[] for k in PCS}
    for c,a in re.findall(r'^break c(\d+) pc=(0x[0-9a-fA-F]+)',log,re.M):
        for k,addr in PCS.items():
            if int(a,16)==addr:hits[k].append(int(c))
    r=re.search(r'^break c0 pc=0x0201e0fe .*?r0-11=\[([0-9a-fA-F]+)',log,re.M)
    result=int(r.group(1),16) if r else None
    words={}
    for a,body in re.findall(r'^\s*(0x[0-9a-fA-F]+): ((?:[0-9a-fA-F]{8} ?)+)$',log,re.M):
        for i,w in enumerate(body.split()):words[int(a,16)+i*4]=int(w,16)
    seed=words.get(0x01c1d800)
    got=words.get(0x01c1d840);inv=words.get(0x01c1d844);done=words.get(0x01c1d848)
    expected=seed
    if seed is not None:
        for _ in range(64):expected=(expected*1664525+1013904223)&0xffffffff
    valid=expected is not None and got==expected and inv==(expected^0xffffffff) and done==0x4331444f
    return {'hits':hits,'selftest_return':result,'seed':seed,'result':got,
            'inverse':inv,'done':done,'independent_lcg_match':valid,
            'emulated_worker_pass':result==1 and 1 in hits['entry'] and
            1 in hits['worker'] and valid and hits['hold'].count(0)>=3}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--native',type=Path)
    ap.add_argument('--prepare-only',action='store_true')
    a=ap.parse_args()
    BUILD.mkdir(parents=True,exist_ok=True)
    out=Path(tempfile.mkdtemp(prefix='B246_CPU1_EMULATOR_',dir=BUILD))
    report={'device_access':False,'physical_cpu1_proven':False,'fwsc_generated':False,'cases':[]}
    try:
        candidates=[a.native] if a.native else [Path.home()/'Downloads'/NAME]+sorted(
            (BUILD/'beta233_core1_raw_keys_review').glob('source-*/'+NAME))
        path=next((x for x in candidates if x.is_file() and not x.is_symlink() and
                   sha(x.read_bytes())==ZIP_SHA),None)
        need(path is not None,'exact B233 native ZIP required (Downloads or previous build)')
        data=fixture(path)
        report.update(fixture_sha256=sha(data),fixture_bytes=len(data),native_sha256=ZIP_SHA)
        if not a.prepare_only:
            # The raw fixture and copied executable are temporary, never evidence.
            with tempfile.TemporaryDirectory(prefix='b246-emu-') as tmp:
                d=Path(tmp);binary,report['emulator']=emulator(d,BUILD/'b245_emulator_cache')
                raw=d/'emulator-only.xip';raw.write_bytes(data)
                for label,fault in [('nominal',False),('fault_injected',True)]:
                    work=d/label;work.mkdir();(work/'work').mkdir()
                    env=clean_env();env['FM1_BREAK_PCS']=','.join(hex(v) for v in PCS.values())
                    env['FM1_DUAL_TRACE']='1'
                    args=[str(binary),'--bin',str(raw),'--entry','0x02000120',
                          '--steps','12000000','--dump','0x01c1d800','32']
                    if fault:args+=['--flaky-core1','0.01','--seed','7']
                    print('Running',label,flush=True)
                    logpath=out/(label+'.log')
                    with logpath.open('wb') as f:
                        try:rc=subprocess.run(args,cwd=work,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=180).returncode
                        except subprocess.TimeoutExpired:rc='timeout'
                    log=logpath.read_text(errors='replace')
                    result=parse(log);result.update(case=label,returncode=rc,log_sha256=sha(logpath.read_bytes()))
                    report['cases'].append(result)
        report['status']='CAPTURE ONLY - REVIEW REQUIRED' if not a.prepare_only else 'FIXTURE VERIFIED - NOT RUN'
    except (OSError,ValueError,zipfile.BadZipFile,subprocess.SubprocessError) as e:
        report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    evidence=out/'B246_CPU1_Emulator_Evidence.zip'
    with zipfile.ZipFile(evidence,'x',zipfile.ZIP_DEFLATED) as z:
        for file in [out/'receipt.json',*sorted(out.glob('*.log'))]:z.write(file,file.name)
    print(json.dumps(report,indent=2));print('UPLOAD:',evidence)
    print('NO FWSC / NO DEVICE ACCESS / DO NOT FLASH')
    return int(report['status'].startswith('STOP:') or any(c['returncode']!=0 for c in report['cases']))
if __name__=='__main__':raise SystemExit(main())
