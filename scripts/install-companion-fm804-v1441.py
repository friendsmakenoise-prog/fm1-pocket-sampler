#!/usr/bin/env python3
"""Stage BE: clone exact Companion 0.14.40 to 0.14.41 with 803+804 compatibility.

Does not connect to device or change 0.14.40. Only five protocol/UI modules
are modified. Original FM803 archive authentication remains strict.
"""
from __future__ import annotations
import argparse, hashlib, os, plistlib, shutil, subprocess, tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SOURCE=Path.home()/'Applications'/'B-Boy Companion FM803 Verified Restore.app'
DEST=Path.home()/'Applications'/'B-Boy Companion FM803-804 Project Lab.app'
OLD_TITLE="root.title('B-BOY // THE CRATE · Companion 0.14.40 · FM-1_803 Verified Restore')"
NEW_TITLE="root.title('B-BOY // THE CRATE · Companion 0.14.41 · FM-1_803/804 Project Lab')"
PINNED={
 'bboy_crate.py':'ac353a34e9f3af08c7474c2e6c9706cf166033a40f04946d43368613b98301b0',
 'bboy_ram_backup_803.py':'2a0e2af872b5e46ac1fe96af91fd11459ff75d5aed20dfc5075617af535560f6',
 'bboy_restore_803.py':'1af043c02ae8e64bb4ba8dae3544e9668d7a537d98057bc628ef0e00c8291e14',
 'bboy_restore_ui_803.py':'13f96911b684f3570d87439b62a729c16bebb3c84cd098a7357456d26668572e',
 'bboy_live_803.py':'cc2fc55158c1eecb4b231c118089dc271066e52a21fd30e887fdfc2951d3b76d',
}
MODULES=tuple(PINNED)

def sha(b):return hashlib.sha256(b).hexdigest()
def runtime(app):
 for p in (app/'Contents/Resources/CompanionRuntime',app/'Contents/Resources'):
  if all((p/n).is_file() for n in (*MODULES,'bboy_companion.py','bboy_projectui.py')):
   return p
 raise ValueError('STOP: 0.14.40 Companion runtime layout differs')

def prepare(source):
 rt=runtime(source)
 for name,digest in PINNED.items():
  f=rt/name
  if f.is_symlink() or sha(f.read_bytes())!=digest:
   raise ValueError('STOP: installed 0.14.40 module modified: '+name)
 if (rt/'bboy_companion.py').is_symlink() or (rt/'bboy_projectui.py').is_symlink():
  raise ValueError('STOP: symlinked main or Project Sync')
 main=(rt/'bboy_companion.py').read_text(encoding='utf-8')
 ui=(rt/'bboy_projectui.py').read_text(encoding='utf-8')
 if main.count(OLD_TITLE)!=1 or ui.count('FM803_RESTORE_UI_01440')!=1:
  raise ValueError('STOP: 0.14.40 identity or restored Projects panel missing')
 out={'bboy_companion.py':main.replace(OLD_TITLE,NEW_TITLE,1).encode()}
 for name in MODULES:
  f=ROOT/'companion'/name
  if f.is_symlink() or not f.is_file():raise ValueError('STOP: missing source '+str(f))
  out[name]=f.read_bytes()
  compile(out[name],name,'exec')
 if b'0.14.41' not in out['bboy_crate.py'] or b'FM-1_804' not in out['bboy_ram_backup_803.py']:
  raise ValueError('STOP: compatibility layer missing')
 return out

def install(src,updates,dest):
 if dest.exists() or dest.is_symlink():raise ValueError('STOP: 0.14.41 already exists; original untouched')
 if src.resolve()==dest.resolve():raise ValueError('STOP: source/destination collision')
 dest.parent.mkdir(parents=True,exist_ok=True)
 temp=Path(tempfile.mkdtemp(prefix='.bboy-compat-1441-',dir=dest.parent))
 target=temp/dest.name
 try:
  shutil.copytree(src,target,symlinks=True)
  rt=runtime(target)
  for name,data in updates.items():
   dst=rt/name
   if dst.is_symlink():raise ValueError('STOP: symlink in cloned runtime: '+name)
   dst.write_bytes(data)
  plist=target/'Contents/Info.plist'
  with plist.open('rb') as f:info=plistlib.load(f)
  bundle=info.get('CFBundleIdentifier')
  if not isinstance(bundle,str) or not bundle:raise ValueError('STOP: missing bundle identifier')
  info['CFBundleIdentifier']=bundle+'.project804compat1441'
  info['CFBundleName']='B-Boy FM803-804 Project Lab'
  info['CFBundleDisplayName']='B-Boy Companion FM803/804 Project Lab'
  with plist.open('wb') as f:plistlib.dump(info,f)
  if os.uname().sysname=='Darwin':
   for cmd in (['codesign','--force','--deep','--sign','-',str(target)],
               ['codesign','--verify','--deep',str(target)]):
    res=subprocess.run(cmd,capture_output=True,text=True)
    if res.returncode:raise RuntimeError('STOP: macOS signing failed: '+res.stderr)
  for name,data in updates.items():
   if (rt/name).read_bytes()!=data:raise RuntimeError('STOP: installed module changed during copy')
  os.rename(target,dest)
 finally:shutil.rmtree(temp,ignore_errors=True)
 return dest

def main():
 p=argparse.ArgumentParser(description=__doc__)
 mode=p.add_mutually_exclusive_group(required=True)
 mode.add_argument('--check',action='store_true')
 mode.add_argument('--install',action='store_true')
 p.add_argument('--source-app',type=Path,default=SOURCE)
 p.add_argument('--destination-app',type=Path,default=DEST)
 a=p.parse_args();src=a.source_app.expanduser().resolve();dest=a.destination_app.expanduser()
 if not src.is_dir():raise SystemExit('STOP: 0.14.40 Companion not installed: '+str(src))
 updates=prepare(src)
 print('PASS: exact 0.14.40 verified; supports FM803 and FM804 project/ABC receipt protocol')
 print('Existing 0.14.40 left untouched. No device was contacted.')
 if a.check:print('CHECK ONLY — would install:',dest)
 else:print('INSTALLED:',install(src,updates,dest))
if __name__=='__main__':main()
