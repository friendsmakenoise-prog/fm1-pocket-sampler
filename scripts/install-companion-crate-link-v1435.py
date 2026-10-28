#!/usr/bin/env python3
"""Clone verified Crate v0.14.34 into separate read-only Device Link v0.14.35 app.

Never patches the running/installed source app in place and never sends USB
commands during install. Requires exact pinned Stage Z file fingerprints.
"""
from __future__ import annotations
import argparse,hashlib,os,plistlib,shutil,subprocess,tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SOURCE=Path.home()/'Applications'/'B-Boy Companion Crate FM790.app'
DEST=Path.home()/'Applications'/'B-Boy Companion Crate Link FM790.app'
EXPECTED={
    'bboy_companion.py':'59ffe0f61cb14bcf4c2fca334a8d2b548084391c64918bd37374d1d1cf48e8fc',
    'bboy_crate.py':'4d227581a206050ccd4eaf44822b94ffcf06326113292c0a2751e782c6eb09f5',
    'bboy_assetproto.py':'493c5058dc3a5c6b3754de6e4cc70df23ffdaa36fe9d52e0c870f411f0eedb67',
    'bboy_usb.py':'d42f8dcf732207d11948ba7972b1bf1c3bfec40ee8db9b79392370917ff12b50',
}
NEW_FILES=('bboy_crate.py','bboy_devicelink.py')

def digest(p:Path):return hashlib.sha256(p.read_bytes()).hexdigest()

def unique(s,old,new,label):
    n=s.count(old)
    if n!=1:raise ValueError(f'STOP: {label} anchor count {n}, expected 1')
    return s.replace(old,new,1)

def patch_main(s:str)->str:
    s=unique(s,"root.title('B-BOY // THE CRATE · Companion 0.14.34 · FM-1_790')",
             "root.title('B-BOY // THE CRATE · Companion 0.14.35 · FM-1_790')",'title')
    old='        self.tabs.insert(0,self.crate.frame,text=\'  ◉ THE CRATE  \')'
    s=unique(s,old,old+'\n        self.crate.attach_ports(self.projects.in_var,self.projects.out_var)',
             'Project Sync MIDI port re-use')
    compile(s,'bboy_companion.py','exec')
    return s

def runtime(app:Path):
    for folder in (app/'Contents/Resources/CompanionRuntime',app/'Contents/Resources'):
        if all((folder/n).is_file() for n in EXPECTED):return folder
    raise ValueError('STOP: Crate v0.14.34 runtime not found: '+str(app))

def prepare(source:Path):
    rt=runtime(source)
    for filename,sha in EXPECTED.items():
        path=rt/filename
        if not sha:raise RuntimeError('STOP: installer expected source hash unset: '+filename)
        if path.is_symlink() or digest(path)!=sha:
            raise ValueError('STOP: Crate v0.14.34 source mismatch: '+filename)
    if (rt/'bboy_devicelink.py').exists():
        raise ValueError('STOP: capability module already present in source app')
    payload={'bboy_companion.py':patch_main((rt/'bboy_companion.py').read_text('utf8')).encode('utf8')}
    for filename in NEW_FILES:
        path=ROOT/'companion'/filename
        if not path.is_file():raise ValueError('STOP: missing amended source '+str(path))
        compile(path.read_text('utf8'),filename,'exec')
        payload[filename]=path.read_bytes()
    return payload

def install(source:Path,changed):
    if DEST.exists() or DEST.is_symlink():
        raise ValueError('STOP: target already exists: '+str(DEST)+' (existing apps untouched)')
    if source.resolve()==DEST.resolve():raise ValueError('STOP: refuse in-place modification')
    DEST.parent.mkdir(parents=True,exist_ok=True)
    tmp=Path(tempfile.mkdtemp(prefix='.bboy-crate-link-',dir=DEST.parent))
    target=tmp/DEST.name
    try:
        shutil.copytree(source,target,symlinks=True)
        rt=runtime(target)
        for filename,content in changed.items():
            path=rt/filename
            if path.is_symlink():raise ValueError('STOP: signed resource is symlink')
            path.write_bytes(content)
        plist=target/'Contents/Info.plist'
        with plist.open('rb') as f: info=plistlib.load(f)
        identifier=info.get('CFBundleIdentifier')
        if not isinstance(identifier,str) or not identifier:
            raise ValueError('STOP: missing bundle ID')
        info['CFBundleIdentifier']=identifier+'.link1435'
        info['CFBundleName']='B-Boy Companion Crate Link'
        info['CFBundleDisplayName']='B-Boy Companion Crate Link FM790'
        with plist.open('wb') as f:plistlib.dump(info,f)
        if os.uname().sysname=='Darwin':
            for args in (['codesign','--force','--deep','--sign','-',str(target)],
                         ['codesign','--verify','--deep',str(target)]):
                r=subprocess.run(args,capture_output=True,text=True)
                if r.returncode:raise RuntimeError('STOP: code signing failed: '+r.stderr)
        for filename,content in changed.items():
            if (rt/filename).read_bytes()!=content:
                raise ValueError('STOP: unexpected mutation of bundled source')
        os.rename(target,DEST)
    finally:
        shutil.rmtree(tmp,ignore_errors=True)
    return DEST

def main():
    p=argparse.ArgumentParser(description=__doc__)
    modes=p.add_mutually_exclusive_group(required=True)
    modes.add_argument('--check',action='store_true')
    modes.add_argument('--install',action='store_true')
    p.add_argument('--source-app',type=Path,default=SOURCE)
    a=p.parse_args();source=a.source_app.expanduser().resolve()
    if not source.is_dir():raise SystemExit('STOP: installed Crate v0.14.34 app missing: '+str(source))
    changed=prepare(source)
    print('PASS: exact Crate v0.14.34 source verified; FM-1_790 project sync unchanged.')
    print('PASS: 0.14.35 read-only live capability panel and MIDI port reuse syntax-checked.')
    if a.check:print('CHECK ONLY: would create '+str(DEST));return
    print('INSTALLED:',install(source,changed))
    print('NO USB writes, NOR writes, firmware changes or asset commands performed.')

if __name__=='__main__':main()
