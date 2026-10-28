#!/usr/bin/env python3
"""Create a separate Companion 0.14.34 'THE CRATE' app from pinned FM790.

Does not contact FM-1. Does not modify existing Companion, firmware, or sample
bank. BBX1 audio transfer stays disabled on FM-1_790.
"""
from __future__ import annotations
import argparse, hashlib, os, plistlib, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SOURCE=Path.home()/'Applications'/'B-Boy Companion FM790.app'
DEST=Path.home()/'Applications'/'B-Boy Companion Crate FM790.app'
EXPECTED={
 'bboy_fxproject_783.py':'58d46d310a2e3448b738a927a3b787653a6c59b50ca0da417f72458b8490fbc6',
 'bboy_projectsync.py':'10996169cbbdcb502c5de8e36c238ca13b52b1665e7baf257930d7e49da0de07',
 'bboy_projectui.py':'f12cec8ac3f102af029294da5ec9f25ba9406e742d72ab886c175c9acd65b19e',
 'bboy_projectfile.py':'a7033a972994f72def98e5aacf1c3561c7a60da63cc500411e1953e23369c48f',
 'bboy_companion.py':'9658b6b65d43801840f895872fd28f7d7a7136769f3c4601dec7c0872dc6f607'
}
ADD=('bboy_crate.py','bboy_assetproto.py')

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def exact(s,old,new,label):
    count=s.count(old)
    if count!=1:raise ValueError(f'STOP: {label}: expected exactly one anchor, found {count}')
    return s.replace(old,new,1)

def patch_main(s):
    s=exact(s,"root.title('B-Boy FM-1 · Companion 0.14.33 FM790')",
            "root.title('B-BOY // THE CRATE · Companion 0.14.34 · FM-1_790')",'title')
    s=exact(s,'from bboy_projectui import ProjectSyncTab',
            'from bboy_projectui import ProjectSyncTab\nfrom bboy_crate import CrateHome','crate import')
    s=exact(s,"BG='#17212b'", "BG='#10191D'",'background')
    s=exact(s,"PANEL='#24313d'", "PANEL='#223036'",'panels')
    s=exact(s,"FG='#e7e8ec'", "FG='#F4EBD9'",'foreground')
    s=exact(s,"ORANGE='#ff9c43'", "ORANGE='#F39C54'",'accent')
    s=exact(s,"MINT='#72cebd'", "MINT='#72C6BA'",'mint')
    s=exact(s,"DIM='#9cadb9'", "DIM='#ACC0BE'",'muted')
    s=exact(s,"WAVECOL='#71c5bd'", "WAVECOL='#72C6BA'",'wave color')
    s=exact(s,"root.minsize(890,780)", "root.minsize(890,720)",'minimum window')
    old="        self.tabs.add(self.firmware_tab.frame,text='  Build & Install  ')"
    new=old+"""
        # Crate-first navigation; preserve every proven editor and the 790
        # MIDI project-sync implementation unchanged. No auto-USB transfers.
        self.crate=CrateHome(self.tabs,root,{
            'sample':self.sample_frame,'drums':self.drums.frame,
            'projects':self.projects.frame,'record':self.recorder.frame,
            'device':self.usb.frame},self.destination,self.slot,self.status)
        self.tabs.insert(0,self.crate.frame,text='  ◉ THE CRATE  ')
        self.tabs.select(self.crate.frame)"""
    s=exact(s,old,new,'crate tab insert')
    s=exact(s,"ttk.Label(frame,text='B-BOY  /  SAMPLE COMPANION',style='Title.TLabel')",
            "ttk.Label(frame,text='01 / SAMPLE DECK — A · B · C',style='Title.TLabel')",'sampler title')
    s=exact(s,"self.transfer_button=ttk.Button(buttons,text='Build & Install…'",
            "self.transfer_button=ttk.Button(buttons,text='Firmware tools…'",'sample legacy action label')
    compile(s,'bboy_companion.py','exec')
    return s

def runtime(app):
    for folder in (app/'Contents/Resources/CompanionRuntime',app/'Contents/Resources'):
        if all((folder/n).is_file() for n in EXPECTED):return folder
    raise ValueError(f'STOP: expected FM790 Companion runtime not found: {app}')

def prepare(app):
    parent=runtime(app)
    for name,pin in EXPECTED.items():
        p=parent/name
        if p.is_symlink() or digest(p)!=pin:
            raise ValueError('STOP: exact installed FM790 Companion mismatch: '+name)
    for name in ADD:
        p=ROOT/'companion'/name
        if not p.is_file():raise ValueError('STOP: new Crate module missing: '+str(p))
        compile(p.read_text(encoding='utf-8'),name,'exec')
        if (parent/name).exists():raise ValueError('STOP: module unexpectedly exists in base app: '+name)
    patched=patch_main((parent/'bboy_companion.py').read_text(encoding='utf-8')).encode('utf-8')
    return patched

def install(src,patched):
    if DEST.exists() or DEST.is_symlink():
        raise ValueError('STOP: new Crate app already exists. Original apps kept. '+str(DEST))
    DEST.parent.mkdir(parents=True,exist_ok=True)
    staging=Path(tempfile.mkdtemp(prefix='.bboy-crate-',dir=DEST.parent))
    copied=staging/DEST.name
    try:
        shutil.copytree(src,copied,symlinks=True)
        rt=runtime(copied)
        (rt/'bboy_companion.py').write_bytes(patched)
        for name in ADD:shutil.copyfile(ROOT/'companion'/name,rt/name)
        plist=copied/'Contents/Info.plist'
        with plist.open('rb') as f:info=plistlib.load(f)
        ident=info.get('CFBundleIdentifier')
        if not isinstance(ident,str) or not ident:raise ValueError('STOP: missing bundle ID')
        info['CFBundleIdentifier']=ident+'.crate1434'
        info['CFBundleName']='B-Boy Companion Crate'
        info['CFBundleDisplayName']='B-Boy Companion Crate FM790'
        with plist.open('wb') as f:plistlib.dump(info,f)
        if sys.platform=='darwin':
            for args in (['codesign','--force','--deep','--sign','-',str(copied)],
                         ['codesign','--verify','--deep',str(copied)]):
                proc=subprocess.run(args,capture_output=True,text=True)
                if proc.returncode:raise ValueError('STOP: code signing/verification failed: '+proc.stderr)
        if (rt/'bboy_companion.py').read_bytes()!=patched:
            raise ValueError('STOP: changed signed resource bytes')
        os.rename(copied,DEST)
    finally:shutil.rmtree(staging,ignore_errors=True)
    return DEST

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    group=ap.add_mutually_exclusive_group(required=True)
    group.add_argument('--check',action='store_true')
    group.add_argument('--install',action='store_true')
    ap.add_argument('--source-app',type=Path,default=SOURCE)
    a=ap.parse_args()
    src=a.source_app.expanduser().resolve()
    if not src.is_dir():raise SystemExit('STOP: source app not found: '+str(src))
    content=prepare(src)
    print('PASS: exact pinned Companion 0.14.33 / FM-1_790 verified.')
    print('PASS: new Crate UI and offline BBX1 modules syntax-checked.')
    print('IMPORTANT: Sample transfers NOT enabled on FM-1_790. Original app untouched.')
    if a.check:
        print('CHECK ONLY: would create '+str(DEST))
        return 0
    print('INSTALLED:',install(src,content))
    return 0

if __name__=='__main__':raise SystemExit(main())
