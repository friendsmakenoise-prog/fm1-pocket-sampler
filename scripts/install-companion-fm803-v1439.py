#!/usr/bin/env python3
"""FM-1_803 Companion 0.14.39: clone validated 0.14.38 and add RAM backup.

Never writes to a connected instrument. The installed 0.14.38 app is preserved.
"""
from __future__ import annotations
import argparse,hashlib,os,plistlib,shutil,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SRC=Path.home()/'Applications'/'B-Boy Companion FM803 USB Lab.app'
DEST=Path.home()/'Applications'/'B-Boy Companion FM803 Project Backup.app'
OLD_TITLE="root.title('B-BOY // THE CRATE · Companion 0.14.38 · FM-1_803 USB Lab')"
NEW_TITLE="root.title('B-BOY // THE CRATE · Companion 0.14.39 · FM-1_803 Project Backup')"
NAMES=('bboy_crate.py','bboy_live_803.py','bboy_swap_staging.py','bboy_swap_manager.py')

def sha(b):return hashlib.sha256(b).hexdigest()
def runtime(app):
 for p in (app/'Contents/Resources/CompanionRuntime',app/'Contents/Resources'):
  if all((p/n).is_file() for n in ('bboy_crate.py','bboy_companion.py','bboy_live_803.py')):return p
 raise ValueError('STOP: Companion 0.14.38 runtime absent')

def prepare(src):
 rt=runtime(src)
 import zipfile
 source=ROOT/'tests/stageBB/stageba_expected_sources.json'
 import json
 expected=json.loads(source.read_text())
 for n in NAMES:
  f=rt/n
  if f.is_symlink() or sha(f.read_bytes())!=expected[n]:
   raise ValueError('STOP: installed 0.14.38 source differs: '+n)
 main=rt/'bboy_companion.py'
 if main.is_symlink():raise ValueError('STOP: symlinked main runtime')
 s=main.read_text()
 if s.count(OLD_TITLE)!=1:raise ValueError('STOP: original 0.14.38 app title not found once')
 changes={'bboy_companion.py':s.replace(OLD_TITLE,NEW_TITLE,1).encode()}
 for n in ('bboy_crate.py','bboy_ram_backup_803.py','stagebb_readonly_fwsc.py'):
  f=ROOT/'companion'/n
  if f.is_symlink() or not f.is_file():raise ValueError('STOP: missing Stage BB source: '+n)
  data=f.read_bytes();compile(data,n,'exec');changes[n]=data
 ref=ROOT/'hardware/ac791n/reference/FM803_authenticated_playable.fwsc'
 from importlib.util import spec_from_file_location, module_from_spec
 # No reference firmware is modified or opened through hardware.
 if sha(ref.read_bytes())!='cf224c899a60fd878f75840dc501f8750844787c4b53cd9ed59ea4214fd8137e':
  raise ValueError('STOP: authenticated FM803 reference firmware mismatch')
 changes[ref.name]=ref.read_bytes()
 return changes

def install(source,changes,dest):
 if dest.exists() or dest.is_symlink():raise ValueError('STOP: destination exists; cannot overwrite')
 if source.resolve()==dest.resolve():raise ValueError('STOP: refusing source overwrite')
 dest.parent.mkdir(parents=True,exist_ok=True)
 stage=Path(tempfile.mkdtemp(prefix='.bboy-projectbackup-',dir=dest.parent))
 target=stage/dest.name
 try:
  shutil.copytree(source,target,symlinks=True)
  rt=runtime(target)
  for n,blob in changes.items():
   path=rt/n
   if path.is_symlink() or (path.exists() and n in ('bboy_ram_backup_803.py','stagebb_readonly_fwsc.py','FM803_authenticated_playable.fwsc')):
    raise ValueError('STOP: target source collision: '+n)
   path.write_bytes(blob)
  plist=target/'Contents/Info.plist'
  with plist.open('rb') as f:info=plistlib.load(f)
  bundle=info.get('CFBundleIdentifier')
  if not isinstance(bundle,str) or not bundle:raise ValueError('STOP: missing original bundle ID')
  info['CFBundleIdentifier']=bundle+'.backup1439'
  info['CFBundleName']='B-Boy Project Backup'
  info['CFBundleDisplayName']='B-Boy Companion FM803 Project Backup'
  with plist.open('wb') as f:plistlib.dump(info,f)
  if os.uname().sysname=='Darwin':
   for args in (['codesign','--force','--deep','--sign','-',str(target)],
                ['codesign','--verify','--deep',str(target)]):
    p=subprocess.run(args,capture_output=True,text=True)
    if p.returncode:raise RuntimeError('STOP: Mac code signing failed: '+p.stderr)
  for n,blob in changes.items():
   if (rt/n).read_bytes()!=blob:raise ValueError('STOP: source modified after signing '+n)
  os.rename(target,dest)
 finally:shutil.rmtree(stage,ignore_errors=True)
 return dest

def main():
 ap=argparse.ArgumentParser(description=__doc__)
 modes=ap.add_mutually_exclusive_group(required=True)
 modes.add_argument('--check',action='store_true');modes.add_argument('--install',action='store_true')
 ap.add_argument('--source-app',type=Path,default=SRC)
 ap.add_argument('--destination-app',type=Path,default=DEST)
 a=ap.parse_args();source=a.source_app.expanduser().resolve();dest=a.destination_app.expanduser()
 if not source.is_dir():raise SystemExit('STOP: expected Companion 0.14.38 at '+str(source))
 changes=prepare(source)
 print('PASS: Companion 0.14.38 exact source, 0.14.39 backup modules and FM803 image authenticated')
 print('No device accessed; no USB MIDI commands or firmware update performed')
 if a.check:print('CHECK ONLY — would create',dest)
 else:print('INSTALLED',install(source,changes,dest))
if __name__=='__main__':main()
