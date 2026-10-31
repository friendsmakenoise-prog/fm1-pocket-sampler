#!/usr/bin/env python3
"""Stage BI Library-Safe FIX1 for an *installed* microphone-safe Companion.

Clone mic-safe 0.14.42 app, make the Bank Library refresh non-fatal when
macOS denies Documents access, and add a user-controlled folder chooser.
Do not touch existing app, saved banks, audio files, firmware, TCC, or USB.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile

SRC_NAME = 'B-Boy Companion FM805 Mic-Safe Lab.app'
DST_NAME = 'B-Boy Companion FM805 Library-Safe Lab.app'
SOURCE = Path.home() / 'Applications' / SRC_NAME
TARGET = Path.home() / 'Applications' / DST_NAME
PINNED = {
    'bboy_crate.py': '4648a0b991b6cc88a010e26315634c44026f66fa282ab26dd0d78ea1c46a260a',
    'bboy_live_803.py': 'c09204ca9f3294494045514c67d3464c23b8313e4bcb33ec9a6c9be1d0a2afb8',
    'bboy_ram_backup_803.py': '1f70e0835a79835a0c7c2bd707b1296398a22334eb7be450c27107a6e021137e',
}
TITLE_OLD = "root.title('B-BOY // THE CRATE · Companion 0.14.42 · FM-1_805 Provisioner Lab')"
TITLE_NEW = "root.title('B-BOY // THE CRATE · Companion 0.14.42 · FM-1_805 Library-Safe Lab')"
REFRESH_CALL = '        self.library_entries=banklibrary.entries(self.library_root)\n'
REFRESH_SAFE = '''        try:
            self.library_entries=banklibrary.entries(self.library_root)
        except PermissionError:
            # Documents may be protected by macOS Files & Folders / TCC.
            # Do not make MIDI, sampling, and Projects unavailable because of it.
            self.library_entries=[]
            self.status.set('Bank Library blocked by macOS. Saved banks are untouched. '
                            'Select Choose Bank Library... to request access, '
                            'or grant Documents Folder access in macOS settings.')
'''
RECORDINGS_CALL = "        self.recording_entries=sorted(self.recording_root.glob('B-Boy_*.wav'),reverse=True)[:100] if self.recording_root.is_dir() else []\n"
RECORDINGS_SAFE = '''        try:
            self.recording_entries=sorted(self.recording_root.glob('B-Boy_*.wav'),reverse=True)[:100] if self.recording_root.is_dir() else []
        except PermissionError:
            # Recording discovery is optional; macOS Documents denial should not kill the UI.
            self.recording_entries=[]
            self.status.set('Recordings folder blocked by macOS. Existing recordings are untouched; '
                            'allow Documents Folder access before recording or loading old files.')
'''
BUTTON_OLD = "        ttk.Button(library_bottom,text='Refresh',command=self._refresh_library).pack(side='left')\n"
BUTTON_NEW = BUTTON_OLD + "        ttk.Button(library_bottom,text='Choose Bank Library...',command=self.choose_bank_library).pack(side='left',padx=(8,0))\n"
METHOD = '''    def choose_bank_library(self):
        # Tk's native folder chooser requests access through the normal user UI.
        # No library is moved, copied, erased, or silently redirected.
        chosen=filedialog.askdirectory(title='Choose B-Boy Bank Library folder',
                                       initialdir=str(self.library_root.parent))
        if not chosen:return
        folder=Path(chosen).expanduser()
        try:
            # Validate access BEFORE pointing Save/Restore at this folder.
            banklibrary.entries(folder)
        except (PermissionError, OSError) as exc:
            messagebox.showerror('Bank Library access denied',
                                 'macOS is still blocking access to this folder. '
                                 'Use System Settings > Privacy & Security > Files and Folders '
                                 'to allow Documents access, then try again.\\n\\n'+str(exc))
            return
        self.library_root=folder
        self._refresh_library()
        self.status.set('Bank Library selected: '+str(folder)+
                        '. Existing banks remain in place.')

'''

def sha(path: Path)->str: return hashlib.sha256(path.read_bytes()).hexdigest()

def runtime(app: Path)->Path:
    for rt in (app/'Contents/Resources/CompanionRuntime',app/'Contents/Resources'):
        if (rt/'bboy_companion.py').is_file() and all((rt/x).is_file() for x in PINNED):
            return rt
    raise ValueError('STOP: FM805 mic-safe Python runtime missing')

def exactly(s: str, before: str, after: str, kind: str)->str:
    n=s.count(before)
    if n!=1:raise ValueError(f'STOP: unrecognised 0.14.42 {kind}, expected one anchor, found {n}')
    return s.replace(before,after,1)

def patch_main(source: str)->bytes:
    """Fail closed on unfamiliar UI structure; preserve all other functionality."""
    tree=ast.parse(source,filename='bboy_companion.py')
    classes=[n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Companion']
    if len(classes)!=1:raise ValueError('STOP: Companion class contract missing')
    methods={n.name:n for n in classes[0].body if isinstance(n,ast.FunctionDef)}
    if not {'__init__','_build_ui','_refresh_library','_refresh_recordings','save_library','restore_library'}.issubset(methods):
        raise ValueError('STOP: expected Bank Library UI methods missing')
    if 'choose_bank_library' in methods:raise ValueError('STOP: folder picker already modified; not stacking patches')
    refresh=methods['_refresh_library']
    if not any(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and
               n.func.attr=='entries' and isinstance(n.func.value,ast.Name) and
               n.func.value.id=='banklibrary' for n in ast.walk(refresh)):
        raise ValueError('STOP: original Bank Library list handler not found')
    if 'from tkinter import ttk, filedialog, messagebox' not in source and 'filedialog' not in source:
        raise ValueError('STOP: native folder chooser not imported')
    source=exactly(source,REFRESH_CALL,REFRESH_SAFE,'library refresh')
    source=exactly(source,RECORDINGS_CALL,RECORDINGS_SAFE,'recordings refresh')
    source=exactly(source,BUTTON_OLD,BUTTON_NEW,'library refresh button')
    source=exactly(source,'    def _refresh_library(self):\n',METHOD+'    def _refresh_library(self):\n','method insertion')
    source=exactly(source,TITLE_OLD,TITLE_NEW,'window title')
    tree2=ast.parse(source,filename='bboy_companion.py')
    c2=next(n for n in tree2.body if isinstance(n,ast.ClassDef) and n.name=='Companion')
    methods2={n.name:n for n in c2.body if isinstance(n,ast.FunctionDef)}
    if 'choose_bank_library' not in methods2 or not any(isinstance(n,ast.Try) for n in ast.walk(methods2['_refresh_library'])) or not any(isinstance(n,ast.Try) for n in ast.walk(methods2['_refresh_recordings'])):
        raise ValueError('STOP: post-patch library guard absent')
    compile(source,'bboy_companion.py','exec')
    return source.encode('utf-8')

def inspect(src:Path)->tuple[Path,dict,bytes]:
    if src.is_symlink() or not src.is_dir() or src.name!=SRC_NAME:
        raise ValueError('STOP: expected installed B-Boy Companion FM805 Mic-Safe Lab.app')
    info_path=src/'Contents/Info.plist'
    if info_path.is_symlink() or not info_path.is_file():raise ValueError('STOP: invalid Info.plist')
    with info_path.open('rb') as fh: info=plistlib.load(fh)
    bundleid=info.get('CFBundleIdentifier')
    if not isinstance(bundleid,str) or not bundleid.endswith('.provisioner1442.micsafe1442'):
        raise ValueError('STOP: not the corrected FM805 microphone-safe 0.14.42 application')
    exe=info.get('CFBundleExecutable')
    if not isinstance(exe,str) or Path(exe).name!=exe or not (src/'Contents/MacOS'/exe).is_file():
        raise ValueError('STOP: native launcher unavailable')
    rt=runtime(src)
    for name,expected in PINNED.items():
        if (rt/name).is_symlink() or sha(rt/name)!=expected:
            raise ValueError('STOP: original FM805 '+name+' fingerprint changed')
    main=rt/'bboy_companion.py'
    if main.is_symlink():raise ValueError('STOP: symlinked main module')
    proposed=patch_main(main.read_text(encoding='utf-8'))
    return rt,info,proposed

def install(src:Path,dst:Path,proposed:bytes):
    if dst.exists() or dst.is_symlink():
        raise ValueError('STOP: separate destination already exists; no overwrite: '+str(dst))
    dst.parent.mkdir(parents=True,exist_ok=True)
    staging=Path(tempfile.mkdtemp(prefix='.bboy-librarysafe-',dir=dst.parent));clone=staging/dst.name
    try:
        shutil.copytree(src,clone,symlinks=True)
        rt=runtime(clone)
        (rt/'bboy_companion.py').write_bytes(proposed)
        plist=clone/'Contents/Info.plist'
        with plist.open('rb') as fh:info=plistlib.load(fh)
        info['CFBundleIdentifier']+='.librarysafe1442'
        info['CFBundleName']='B-Boy FM805 Library-Safe Lab'
        info['CFBundleDisplayName']='B-Boy Companion FM805 Library-Safe Lab'
        with plist.open('wb') as fh:plistlib.dump(info,fh)
        if sys.platform=='darwin':
            sign=['/usr/bin/codesign','--force','--deep','--sign','-']
            ent=clone/'Contents/Resources/AudioInput.entitlements'
            if ent.is_file() and not ent.is_symlink():sign+=['--entitlements',str(ent)]
            sign.append(str(clone))
            for cmd in (sign,['/usr/bin/codesign','--verify','--deep','--strict',str(clone)]):
                result=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
                if result.returncode:raise RuntimeError('STOP: app signing: '+(result.stderr or result.stdout).strip())
        if (rt/'bboy_companion.py').read_bytes()!=proposed:
            raise RuntimeError('STOP: signed main module differs')
        for name,expected in PINNED.items():
            if sha(rt/name)!=expected:raise RuntimeError('STOP: feature module changed: '+name)
        os.rename(clone,dst)
    finally:shutil.rmtree(staging,ignore_errors=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--check',action='store_true');g.add_argument('--install',action='store_true')
    p.add_argument('--source-app',type=Path,default=SOURCE)
    p.add_argument('--destination-app',type=Path,default=TARGET)
    args=p.parse_args()
    try:
        src=args.source_app.expanduser();dst=args.destination_app.expanduser()
        rt,info,patched=inspect(src)
        print('PASS: original mic-safe launcher and pinned FM805 feature modules accepted')
        print('PASS: Bank Library and Recordings scans guarded; explicit choose-folder control added')
        print('PASS: all 0.14.42 MIDI, sample, backup, and restore modules preserved')
        print('No user bank files, firmware, MIDI or microphone permissions accessed')
        if args.check:print('CHECK ONLY:',dst)
        else:
            install(src,dst,patched)
            print('INSTALLED:',dst)
            print('Open the Library-Safe app; if needed choose Bank Library from its A/B/C tab.')
        return 0
    except Exception as exc:
        print('STOP:',exc,file=sys.stderr)
        return 2
if __name__=='__main__':raise SystemExit(main())
