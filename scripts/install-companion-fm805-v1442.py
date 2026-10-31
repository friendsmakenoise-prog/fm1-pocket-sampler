#!/usr/bin/env python3
"""Clone exact 0.14.41 app into separate FM805-compatible 0.14.42 provisioner app.

Only explicit identity allowlists and UI title changed. Uses the exact working
0.14.41 files as the baseline; does NOT enable existing destructive GUI buttons.
Project backup still references original factory firmware audio, NOT an on-NOR
sample backup: always use Stage BI sample readback for the new NOR sound.
"""
from __future__ import annotations
import argparse,hashlib,os,plistlib,shutil,subprocess,tempfile,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]
SOURCE=Path.home()/'Applications/B-Boy Companion FM803-804 Project Lab.app'
DEST=Path.home()/'Applications/B-Boy Companion FM805 Provisioner Lab.app'
PIN={
 'bboy_crate.py':None,
 'bboy_live_803.py':None,
 'bboy_ram_backup_803.py':None,
}
# These hashes are filled from the published exact 0.14.41 source files; do not
# bypass on unrecognised local installations.
PIN.update({
 'bboy_crate.py':'a40011aa7f00a3fcf28b2b021f00fcd49c92dc2cd72d134e137b6442840cb33a',
 'bboy_live_803.py':'505983321899567bdcaeb69dc71864883a1efc41feddb9c1679d6230193ac76c',
 'bboy_ram_backup_803.py':'f28caa1007aa9ac1c998102d0485a76f1447afa019b087c0258c823886e83a59',
})

def sha(b):return hashlib.sha256(b).hexdigest()
def runtime(app):
 for p in (app/'Contents/Resources/CompanionRuntime',app/'Contents/Resources'):
  if all((p/n).is_file() for n in ('bboy_companion.py','bboy_crate.py','bboy_ram_backup_803.py')):return p
 raise ValueError('STOP: expected 0.14.41 app runtime absent')
def once(src,a,b,description):
 if src.count(a)!=1:raise ValueError('STOP: unexpected '+description+' source anchor count '+str(src.count(a)))
 return src.replace(a,b,1)
def prepare(app):
 p=runtime(app)
 for name,expected in PIN.items():
  f=p/name
  if f.is_symlink() or sha(f.read_bytes())!=expected:
   raise ValueError('STOP: exact 0.14.41 module changed: '+name)
 update={}
 for name in PIN:
  s=(p/name).read_text()
  if name=='bboy_ram_backup_803.py':
   s=once(s,"SUPPORTED_IDENTITIES=('FM-1_803','FM-1_804')",
          "SUPPORTED_IDENTITIES=('FM-1_803','FM-1_804','FM-1_805')",'backup identity')
  elif name=='bboy_live_803.py':
   s=once(s,"SUPPORTED_IDENTITIES = ('FM-1_803', 'FM-1_804')",
          "SUPPORTED_IDENTITIES = ('FM-1_803', 'FM-1_804', 'FM-1_805')",'receipt identity')
  elif name=='bboy_crate.py':
   s=once(s,"if identity in ('FM-1_803','FM-1_804'):",
          "if identity in ('FM-1_803','FM-1_804','FM-1_805'):",'crate link probe')
  compile(s,name,'exec');update[name]=s.encode()
 main=(p/'bboy_companion.py')
 t=main.read_text()
 t=once(t,"root.title('B-BOY // THE CRATE · Companion 0.14.41 · FM-1_803/804 Project Lab')",
        "root.title('B-BOY // THE CRATE · Companion 0.14.42 · FM-1_805 Provisioner Lab')",'app title')
 compile(t,'bboy_companion.py','exec');update['bboy_companion.py']=t.encode()
 return update

def install(src,changed,dst):
 if dst.exists() or dst.is_symlink():raise ValueError('STOP: destination app exists; no overwrite')
 dst.parent.mkdir(parents=True,exist_ok=True)
 staging=Path(tempfile.mkdtemp(prefix='.fm805-v1442-',dir=dst.parent))
 new=staging/dst.name
 try:
  shutil.copytree(src,new,symlinks=True)
  rt=runtime(new)
  for name,blob in changed.items():
   if (rt/name).is_symlink():raise ValueError('STOP: symlink: '+name)
   (rt/name).write_bytes(blob)
  plist=new/'Contents/Info.plist'
  with plist.open('rb') as f:info=plistlib.load(f)
  ident=info.get('CFBundleIdentifier')
  if not isinstance(ident,str) or not ident:raise ValueError('STOP: missing app ID')
  info['CFBundleIdentifier']=ident+'.provisioner1442'
  info['CFBundleName']='B-Boy FM805 Provisioner Lab'
  info['CFBundleDisplayName']='B-Boy Companion FM805 Provisioner Lab'
  with plist.open('wb') as f:plistlib.dump(info,f)
  if os.uname().sysname=='Darwin':
   for cmd in (['codesign','--force','--deep','--sign','-',str(new)],
               ['codesign','--verify','--deep',str(new)]):
    res=subprocess.run(cmd,capture_output=True,text=True)
    if res.returncode:raise RuntimeError('STOP: codesign: '+res.stderr)
  for name,blob in changed.items():
   if (rt/name).read_bytes()!=blob:raise RuntimeError('STOP: install byte verification failed')
  os.rename(new,dst)
 finally:shutil.rmtree(staging,ignore_errors=True)

def main():
 p=argparse.ArgumentParser(description=__doc__)
 m=p.add_mutually_exclusive_group(required=True);m.add_argument('--check',action='store_true');m.add_argument('--install',action='store_true')
 p.add_argument('--source-app',type=Path,default=SOURCE)
 p.add_argument('--destination-app',type=Path,default=DEST)
 a=p.parse_args();src=a.source_app.expanduser().resolve();dst=a.destination_app.expanduser()
 if not src.is_dir():raise SystemExit('STOP: expected Companion 0.14.41 at '+str(src))
 changed=prepare(src)
 print('PASS: verified 0.14.41, 0.14.42 identity updates only, no existing GUI write button enabled')
 print('NOTICE: project archive does not include custom NOR sounds; use Stage BI byte-exact sound readback')
 if a.check:print('CHECK ONLY:',dst)
 else:install(src,changed,dst);print('INSTALLED:',dst)
if __name__=='__main__':main()
