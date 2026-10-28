#!/usr/bin/env python3
"""Stage AD v0.14.37: clone exact installed Crate Lab 0.14.36 for FM-1_791 RAM receipt.
No firmware installation, sample NOR writes, or automatic asset transmission.
"""
from __future__ import annotations
import argparse,hashlib,os,plistlib,shutil,subprocess,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SOURCE=Path.home()/'Applications'/'B-Boy Companion Crate Lab FM790.app'
DEST=Path.home()/'Applications'/'B-Boy Companion Crate Receipt FM791.app'
EXPECTED={
 'bboy_companion.py':'72e12a29a7b75572281a9376bd15781a8397727e055ba5b2f6ffeffb143017e2',
 'bboy_crate.py':'450bf30290233505b0c2b2d7964bbf3054f516306021065d084b503b25de2108',
 'bboy_devicelink.py':'0e934bbac6ecd5a5cf76085be7bbb338c50f4237818a2cf1db0185ab0e4492b4',
 'bboy_usb.py':'d42f8dcf732207d11948ba7972b1bf1c3bfec40ee8db9b79392370917ff12b50',
 'bboy_assetproto.py':'493c5058dc3a5c6b3754de6e4cc70df23ffdaa36fe9d52e0c870f411f0eedb67',
 'bboy_transferlab.py':'f2cefa4b922bc8016fa293f745e2236d3605d5cd065b52958a324d5c69660c78',
}

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def runtime(app):
 for folder in (app/'Contents/Resources/CompanionRuntime',app/'Contents/Resources'):
  if all((folder/n).is_file() for n in EXPECTED):return folder
 raise ValueError('STOP: exact Stage AB v0.14.36 runtime not found')
def patch_main(s):
 old="root.title('B-BOY // THE CRATE · Companion 0.14.36 · FM-1_790')"
 new="root.title('B-BOY // THE CRATE · Companion 0.14.37 · FM-1_791')"
 if s.count(old)!=1:raise ValueError('STOP: exact Stage AB title anchor missing')
 s=s.replace(old,new,1);compile(s,'bboy_companion.py','exec');return s

def prepare(source):
 rt=runtime(source)
 for name,expected in EXPECTED.items():
  if (rt/name).is_symlink() or digest(rt/name)!=expected:
   raise ValueError('STOP: installed Crate Lab 0.14.36 source mismatch: '+name)
 if (rt/'bboy_live_rehearsal.py').exists():raise ValueError('STOP: live receipt already present in source')
 files={'bboy_companion.py':patch_main((rt/'bboy_companion.py').read_text()).encode('utf-8')}
 for name in ('bboy_crate.py','bboy_devicelink.py','bboy_live_rehearsal.py'):
  p=ROOT/'companion'/name
  if not p.is_file():raise ValueError('STOP: Stage AD file absent: '+name)
  data=p.read_bytes();compile(data,name,'exec');files[name]=data
 return files

def install(src,changed,dest):
 if dest.exists() or dest.is_symlink():raise ValueError('STOP: separate app already exists: '+str(dest))
 if src.resolve()==dest.resolve():raise ValueError('STOP: source app and destination are identical')
 dest.parent.mkdir(parents=True,exist_ok=True)
 folder=Path(tempfile.mkdtemp(prefix='.bboy-receipt-',dir=dest.parent));tmp=folder/dest.name
 try:
  shutil.copytree(src,tmp,symlinks=True)
  rt=runtime(tmp)
  for name,data in changed.items():
   if (rt/name).is_symlink():raise ValueError('STOP: runtime symlink: '+name)
   (rt/name).write_bytes(data)
  plist=tmp/'Contents/Info.plist'
  with plist.open('rb') as f:info=plistlib.load(f)
  ident=info.get('CFBundleIdentifier')
  if not isinstance(ident,str) or not ident:raise ValueError('STOP: original bundle ID missing')
  info['CFBundleIdentifier']=ident+'.receipt1437'
  info['CFBundleName']='B-Boy Crate Receipt'
  info['CFBundleDisplayName']='B-Boy Companion Crate Receipt FM791'
  with plist.open('wb') as f:plistlib.dump(info,f)
  if os.uname().sysname=='Darwin':
   for args in (['codesign','--force','--deep','--sign','-',str(tmp)],
                ['codesign','--verify','--deep',str(tmp)]):
    r=subprocess.run(args,text=True,capture_output=True)
    if r.returncode:raise RuntimeError('STOP: Mac app signing failed: '+r.stderr)
  for name,data in changed.items():
   if (rt/name).read_bytes()!=data:raise RuntimeError('STOP: changed file corrupt after packaging')
  os.rename(tmp,dest)
 finally:shutil.rmtree(folder,ignore_errors=True)
 return dest

def main():
 p=argparse.ArgumentParser(description=__doc__)
 mode=p.add_mutually_exclusive_group(required=True)
 mode.add_argument('--check',action='store_true');mode.add_argument('--install',action='store_true')
 p.add_argument('--source-app',type=Path,default=SOURCE)
 p.add_argument('--destination-app',type=Path,default=DEST)
 args=p.parse_args()
 source=args.source_app.expanduser().resolve();dest=args.destination_app.expanduser()
 changed=prepare(source)
 print('PASS: exact v0.14.36 predecessor verified; 0.14.37 source compile PASS')
 if args.check:print('CHECK ONLY, would create:',dest);return
 print('INSTALLED:',install(source,changed,dest))
 print('No USB packets sent automatically; LIVE RECEIPT is explicit and FM-1_791-gated.')

if __name__=='__main__':main()
