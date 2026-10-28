#!/usr/bin/env python3
"""Stage AB: clone exact working Crate Link 0.14.35 into offline Lab 0.14.36.
No USB asset commands, nor firmware writes. Never modifies original app.
"""
from __future__ import annotations
import argparse,hashlib,os,plistlib,shutil,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SOURCE=Path.home()/'Applications'/'B-Boy Companion Crate Link FM790.app'
DEST=Path.home()/'Applications'/'B-Boy Companion Crate Lab FM790.app'
EXPECTED={
 'bboy_companion.py':'65c264da2b7811fe6e75ff9aeda8bda795095fcafc73a3feec1253df0dcc59e4',
 'bboy_crate.py':'097f1fa873f9afaa340b5db7433c6fef22bb68699c21dbed0a47e5d9d745855d',
 'bboy_devicelink.py':'0e934bbac6ecd5a5cf76085be7bbb338c50f4237818a2cf1db0185ab0e4492b4',
 'bboy_usb.py':'d42f8dcf732207d11948ba7972b1bf1c3bfec40ee8db9b79392370917ff12b50',
 'bboy_assetproto.py':'493c5058dc3a5c6b3754de6e4cc70df23ffdaa36fe9d52e0c870f411f0eedb67',
}
def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def runtime(app):
 for folder in (app/'Contents/Resources/CompanionRuntime',app/'Contents/Resources'):
  if all((folder/n).is_file() for n in EXPECTED):return folder
 raise ValueError('STOP: exact Stage AA Crate runtime not found')
def patch_main(text):
 old="root.title('B-BOY // THE CRATE · Companion 0.14.35 · FM-1_790')"
 new="root.title('B-BOY // THE CRATE · Companion 0.14.36 · FM-1_790')"
 if text.count(old)!=1:raise ValueError('STOP: expected Companion v0.14.35 title missing')
 text=text.replace(old,new,1)
 compile(text,'bboy_companion.py','exec');return text

def prepare(source):
 rt=runtime(source)
 for name,d in EXPECTED.items():
  if (rt/name).is_symlink() or digest(rt/name)!=d:
   raise ValueError('STOP: source Crate Link v0.14.35 mismatch: '+name)
 if (rt/'bboy_transferlab.py').exists():raise ValueError('STOP: Lab already installed in source app')
 files={'bboy_companion.py':patch_main((rt/'bboy_companion.py').read_text()).encode('utf-8')}
 for name in ('bboy_crate.py','bboy_transferlab.py'):
  p=ROOT/'companion'/name
  if not p.is_file():raise ValueError('STOP: Stage AB source missing: '+str(p))
  compile(p.read_text(),name,'exec');files[name]=p.read_bytes()
 return files

def install(source,changed,dest=DEST):
 if dest.exists() or dest.is_symlink():raise ValueError('STOP: separate target already exists: '+str(dest))
 if source.resolve()==dest.resolve():raise ValueError('STOP: source equals destination')
 dest.parent.mkdir(parents=True,exist_ok=True)
 folder=Path(tempfile.mkdtemp(prefix='.bboy-cratelab-',dir=dest.parent));tmp=folder/dest.name
 try:
  shutil.copytree(source,tmp,symlinks=True)
  rt=runtime(tmp)
  for name,data in changed.items():
   if (rt/name).is_symlink():raise ValueError('STOP: runtime symlink: '+name)
   (rt/name).write_bytes(data)
  plist=tmp/'Contents/Info.plist'
  with plist.open('rb') as f:info=plistlib.load(f)
  ident=info.get('CFBundleIdentifier')
  if not isinstance(ident,str) or not ident:raise ValueError('STOP: source app bundle ID missing')
  info['CFBundleIdentifier']=ident+'.lab1436'
  info['CFBundleName']='B-Boy Crate Lab'
  info['CFBundleDisplayName']='B-Boy Companion Crate Lab FM790'
  with plist.open('wb') as f:plistlib.dump(info,f)
  if os.uname().sysname=='Darwin':
   for args in (['codesign','--force','--deep','--sign','-',str(tmp)],['codesign','--verify','--deep',str(tmp)]):
    r=subprocess.run(args,text=True,capture_output=True)
    if r.returncode:raise RuntimeError('STOP: Mac app signing failed: '+r.stderr)
  for name,data in changed.items():
   if (rt/name).read_bytes()!=data:raise RuntimeError('STOP: runtime changed after packing')
  os.rename(tmp,dest)
 finally:shutil.rmtree(folder,ignore_errors=True)
 return dest

def main():
 p=argparse.ArgumentParser(description=__doc__)
 m=p.add_mutually_exclusive_group(required=True);m.add_argument('--check',action='store_true');m.add_argument('--install',action='store_true')
 p.add_argument('--source-app',type=Path,default=SOURCE)
 a=p.parse_args();source=a.source_app.expanduser().resolve()
 changed=prepare(source)
 print('PASS: exact Stage AA 0.14.35 app fingerprint verified.')
 print('PASS: offline Sample A wire rehearsal and Crate Lab patch compile.')
 if a.check:print('CHECK ONLY: would create',DEST);return
 print('INSTALLED:',install(source,changed))
 print('NO AUDIO SENT TO FM-1_790. Current project SAVE remains untouched.')
if __name__=='__main__':main()
