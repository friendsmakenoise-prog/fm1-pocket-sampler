#!/usr/bin/env python3
"""Host-only B227 job commit/fallback test using pinned owner archives."""
import argparse,hashlib,os,subprocess,tempfile,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/'hardware/ac791n/build'
def read_pinned(path,digest,names):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise RuntimeError('STOP exact archive SHA mismatch: '+str(path))
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:raise RuntimeError('STOP archive CRC')
        return {n:z.read(n) for n in names}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--objects',type=Path,default=BUILD/'B226_Private_MSFA_Object_REVIEW_ONLY.zip')
    p.add_argument('--source',type=Path,default=BUILD/'B226_Generated_MSFA_Source_REVIEW_ONLY.zip')
    a=p.parse_args()
    files=read_pinned(a.objects,'e839ef185ae32c390307ce9635e7d7987f0a4658f3a3942040732f0998ce47de',('bboy_msfa_core.c','bboy_msfa_core.h','bboy_msfa_pitch_tables.h'))
    files.update(read_pinned(a.source,'d4ba142dda6df3b933995bc9d3f00d1234e243440853ad96f79c7890f9384501',('bboy_msfa_tables.h',)))
    files['b227_voice_job.h']=(ROOT/'hardware/ac791n/project/b227_voice_job.h').read_bytes()
    files['test.c']=(ROOT/'tests/beta124/b227_voice_job_host.c').read_bytes()
    with tempfile.TemporaryDirectory(prefix='b227-host-') as tmp:
        d=Path(tmp)
        for n,v in files.items():(d/n).write_bytes(v)
        subprocess.run([os.environ.get('CC','cc'),'-std=c11','-O2','-fwrapv',str(d/'bboy_msfa_core.c'),str(d/'test.c'),'-o',str(d/'test')],check=True)
        subprocess.run([str(d/'test')],check=True)
    print('HOST ONLY / NO DEVICE / NO FIRMWARE')
if __name__=='__main__':main()
