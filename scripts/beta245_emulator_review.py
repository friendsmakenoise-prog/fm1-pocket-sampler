#!/usr/bin/env python3
"""B245: exact B-Boy packages in a pinned offline emulator. No physical I/O.
Default prepares a receipt; --run downloads the pinned emulator if needed and
executes only its batch runner, never fm1-live USB, installers or flash tools.
"""
import argparse, hashlib, json, os, platform, re, subprocess, tarfile, tempfile
import wave, zipfile
from pathlib import Path

TAG='0.6.0'
RELEASES={('Darwin','arm64'):('macos-universal','dad8d7420fd81ae1989e4d7ea6f02c4df23ed7cd07d0f6848e7774f40a60c2c3'),('Darwin','x86_64'):('macos-universal','dad8d7420fd81ae1989e4d7ea6f02c4df23ed7cd07d0f6848e7774f40a60c2c3'),('Linux','x86_64'):('linux-x86_64','68ab90db2ed4aac39de8f97c48c934350a5c489c5ab50669d56b2aef26a2d5d0'),('Linux','aarch64'):('linux-arm64','0364a44c12c3e3e5f826b89a6ed8077cdf955ddb7cf12a469b33bf73f32cbf33')}
PACKS={
 'FM846':('FM846_Beta243_FILTER_CHARACTERS_REVIEW_ONLY.zip','00bfec3a170734110ef423012f163de68d1eceadc991185c773a6c23b505ac48','FM846_Beta243_FILTER_CHARACTERS_REVIEW_ONLY_DO_NOT_FLASH.fwsc','339d69a4aec6f7289fc2e6b972992126dee4a85f3f63aa9f010e932a48922136'),
 'FM842':('FM842_Beta234_CORE1_RAW_KEYS_REVIEW_ONLY.zip','2fa4e27f086c2096ffca14b122968df0e8a8b275d7531abd1cc125973c77f30a','FM842_Beta234_CORE1_RAW_KEYS_REVIEW_ONLY_DO_NOT_FLASH.fwsc','00795cfa713d477be359a1f519d5dd2838364002e7699fc10461c4c1f0837248')}
FM843=('FM843_Beta236_Exact_Rollback.fwsc','7dfe48d5d4f287b4dc75bbd14535ea5b4f73d515cece6305e9d855ed3126b356')
# Addresses from the exact B235/B242/B233 native ELF symbol tables, not guesses.
PCS={'FM843':{'cstart':0x0201bda2,'normal_loop':0x02016eb8,'render':0x02001f08},'FM846':{'cstart':0x0201bf84,'normal_loop':0x02017054,'render':0x02001f4c,'handover':0x0201dea4},'FM842':{'preboot':0x0201e0a8,'selftest':0x0201dbe6,'entry':0x0201dadc,'worker':0x0201db7e,'cstart':0x0201bda6,'normal_loop':0x02016ebc}}

def sha(b):return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:raise ValueError(msg)
def read_pin(path,digest,limit):
    need(path.is_file() and not path.is_symlink() and 0<path.stat().st_size<=limit,'missing or invalid file: '+str(path))
    b=path.read_bytes();need(sha(b)==digest,'SHA mismatch: '+str(path));return b

def prepare(folder,out):
    result={}
    for id,(zipname,ziphash,member,memberhash) in PACKS.items():
        p=folder/zipname
        if id=='FM842' and not p.exists():continue
        read_pin(p,ziphash,16_000_000)
        with zipfile.ZipFile(p) as z:
            need(z.testzip() is None and len(set(z.namelist()))==len(z.namelist()),'bad ZIP: '+str(p))
            wanted=[(id,member,memberhash)]
            if id=='FM846':wanted.append(('FM843',*FM843))
            for name,m,h in wanted:
                need(z.getinfo(m).file_size==699956,'unexpected firmware size: '+m)
                data=z.read(m);need(sha(data)==h,'member SHA: '+m)
                (out/(name+'.fwsc')).write_bytes(data)
                result[name]={'archive':zipname,'archive_sha256':ziphash,'member':m,'sha256':h,'breakpoints':PCS[name]}
    return result

def emulator(out,cache):
    plat=(platform.system(),platform.machine());need(plat in RELEASES,'unsupported emulator platform: '+str(plat))
    suffix,digest=RELEASES[plat];name='fm1-emu-'+TAG+'-'+suffix+'.tar.gz'
    cache.mkdir(parents=True,exist_ok=True);p=cache/name
    if not p.exists():
        url='https://github.com/joakimeriksson/fm1-emu/releases/download/v'+TAG+'/'+name
        print('Downloading pinned emulator release:',url,flush=True)
        # macOS Python may not have its CA bundle configured. Use the system
        # curl trust store, with TLS verification still required. Ignore curlrc.
        # Keep failed/partial downloads out of the verified cache.
        with tempfile.TemporaryDirectory(prefix='download-',dir=cache) as tmp:
            part=Path(tmp)/name
            cmd=['/usr/bin/curl','-q','--fail','--silent','--show-error',
                 '--location','--proto','=https','--proto-redir','=https',
                 '--connect-timeout','30','--max-time','120','--max-filesize','20000000',
                 '--output',str(part),url]
            run=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                               text=True,timeout=135)
            need(run.returncode==0,'curl download failed: '+run.stderr.strip())
            data=read_pin(part,digest,20_000_000)
            with p.open('xb') as f:f.write(data)
    read_pin(p,digest,20_000_000)
    # Read only the single ordinary executable member. Never extract archive paths.
    with tarfile.open(p,'r:gz') as t:
        members=[m for m in t.getmembers() if Path(m.name).name=='fm1-emu' and m.isfile()]
        need(len(members)==1 and 0<members[0].size<=50_000_000,'emulator executable member missing/ambiguous')
        data=t.extractfile(members[0]).read()
    binary=out/'fm1-emu';binary.write_bytes(data);binary.chmod(0o700)
    version=subprocess.check_output([str(binary),'--version'],text=True,timeout=20).strip()
    need(re.search(r'\b0\.6\.0\b',version) is not None,'unexpected emulator version '+version)
    return binary,{'release':name,'release_sha256':digest,'executable_sha256':sha(data),'version':version}

def clean_env():
    env={k:v for k,v in os.environ.items() if not k.startswith('FM1_')}
    env.update(FM1_BREAK_MAX='64',FM1_LCD_TIMED='1')
    return env

def summarize(log,pcs):
    hits=[(int(c),int(a,16)) for c,a in re.findall(r'^break c(\d+) pc=(0x[0-9a-fA-F]+)',log,re.M)]
    return {k:[c for c,a in hits if a==addr] for k,addr in pcs.items()}

def run_case(binary,out,id,label,ms,keys='',fault=False):
    d=out/label;d.mkdir();(d/'work').mkdir()
    env=clean_env();env['FM1_BREAK_PCS']=','.join(hex(v) for v in PCS[id].values())
    args=[str(binary),'--fwsc',str(out/(id+'.fwsc')),'--ms',str(ms),'--snap','500,2000,'+str(ms-100),'--wav','audio.wav']
    if keys:args+=['--keys',keys]
    if fault:args+=['--flaky-core1','1e-5','--seed','7']
    if id=='FM842':args+=['--dump','0x01c1d800','32']
    print('Running',label,flush=True)
    with (d/'run.log').open('wb') as f:
        try:rc=subprocess.run(args,cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=600).returncode
        except subprocess.TimeoutExpired:rc='timeout'
    log=(d/'run.log').read_text(errors='replace');audio={}
    if (d/'audio.wav').is_file():
        with wave.open(str(d/'audio.wav'),'rb') as w:
            audio={'frames':w.getnframes(),'rate':w.getframerate(),'sha256':sha((d/'audio.wav').read_bytes())}
    return {'firmware':id,'case':label,'returncode':rc,'args':args[1:],'emulated_ms_requested':ms,'breakpoint_hits':summarize(log,PCS[id]),'audio':audio,'screens':sorted(p.name for p in (d/'work').glob('*.bmp')),'log_sha256':sha((d/'run.log').read_bytes()),'status':'CAPTURE ONLY - inspect log/screens; exit 0 is not hardware acceptance'}

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--packages',type=Path,default=Path.home()/'Downloads');ap.add_argument('--output',type=Path,default=Path('hardware/ac791n/build'));ap.add_argument('--run',action='store_true');a=ap.parse_args()
    a.output.mkdir(parents=True,exist_ok=True);out=Path(tempfile.mkdtemp(prefix='B245_EMULATOR_',dir=a.output)).resolve()
    report={'device_access':False,'flash_approved':False,'actual_cpu1_start_proven':False,'emulator_executed':False,'cases':[]}
    try:
        report['packages']=prepare(a.packages,out)
        if a.run:
            binary,report['emulator']=emulator(out,a.output/'b245_emulator_cache')
            report['emulator_executed']=True
            for id in ('FM843','FM846'):
                report['cases'].append(run_case(binary,out,id,id+'_boot',4500))
            if 'FM842' in report['packages']:
                report['cases'].append(run_case(binary,out,'FM842','FM842_plain',8500))
                report['cases'].append(run_case(binary,out,'FM842','FM842_oct_plus',8500,'0-800:OCTUP'))
                report['cases'].append(run_case(binary,out,'FM842','FM842_oct_plus_fault',8500,'0-800:OCTUP',True))
            else:report['diagnostic_skipped']='exact FM842 package not in packages directory'
        report['status']='CAPTURES COLLECTED - REVIEW REQUIRED' if a.run else 'PACKAGE PREPARATION PASS - EMULATOR NOT RUN'
    except (OSError,ValueError,zipfile.BadZipFile,tarfile.TarError,subprocess.SubprocessError) as e:
        report['status']='STOP: '+str(e)
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    bundle=out/'B245_Emulator_Evidence.zip'
    with zipfile.ZipFile(bundle,'x',zipfile.ZIP_DEFLATED) as z:
        z.write(out/'receipt.json','receipt.json')
        for d in out.iterdir():
            if d.is_dir():
                for p in d.rglob('*'):
                    if p.is_file() and p.suffix in ('.log','.bmp','.wav'):z.write(p,str(p.relative_to(out)))
    print(report['status']);print('EVIDENCE:',bundle);print('NO HARDWARE ACCESS / NO FLASH')
    return int(report['status'].startswith('STOP:') or any(c['returncode']!=0 for c in report['cases']))
if __name__=='__main__':raise SystemExit(main())
