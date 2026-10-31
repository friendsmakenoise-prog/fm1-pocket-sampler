#!/usr/bin/env python3
"""Create separate Companion 0.14.38 from exact v0.14.37 FM791 app.

No access to FM-1, no firmware flashing, sample activation, project writes or
USB transmissions during check/install. Original app is never modified.
"""
from __future__ import annotations
import argparse,hashlib,os,plistlib,shutil,subprocess,tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SOURCE=Path.home()/'Applications'/'B-Boy Companion Crate Receipt FM791.app'
DEST=Path.home()/'Applications'/'B-Boy Companion FM803 USB Lab.app'
TITLE_OLD="root.title('B-BOY // THE CRATE · Companion 0.14.37 · FM-1_791')"
TITLE_NEW="root.title('B-BOY // THE CRATE · Companion 0.14.38 · FM-1_803 USB Lab')"
# SHA-256 of authentic Stage AD v0.14.37 source ZIP. No other CrateHome
# implementation may be overwritten automatically.
PINNED={
 'bboy_crate.py':None,  # filled from the published Stage AD source, checked below
 'bboy_assetproto.py':None,
 'bboy_live_rehearsal.py':None,
}
PINNED['bboy_crate.py']='a442cebd2fdbe78b1d3bf5c7d1663617d4650d8726d319c63b652b177847b4c7'
PINNED['bboy_assetproto.py']='493c5058dc3a5c6b3754de6e4cc70df23ffdaa36fe9d52e0c870f411f0eedb67'
PINNED['bboy_live_rehearsal.py']='398e2b4827160134c8e4e3a0c8cb511cb4baf1b3c9da80a2414ec807eed835e0'


def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def runtime(app:Path)->Path:
 for p in (app/'Contents/Resources/CompanionRuntime',app/'Contents/Resources'):
  if (p/'bboy_companion.py').is_file() and (p/'bboy_crate.py').is_file():return p
 raise ValueError('STOP: v0.14.37 Companion runtime not found')

def prepare(src:Path)->dict[str,bytes]:
 p=runtime(src)
 for name, digest in PINNED.items():
  f=p/name
  if not f.is_file() or f.is_symlink() or sha(f.read_bytes())!=digest:
   raise ValueError('STOP: existing '+name+' is not exact published Companion 0.14.37; original untouched')
 main=(p/'bboy_companion.py')
 if main.is_symlink():raise ValueError('STOP: main runtime is symlink')
 s=main.read_text(encoding='utf-8')
 if s.count(TITLE_OLD)!=1 or s.count('from bboy_crate import CrateHome')!=1:
  raise ValueError('STOP: installed main is not the expected 0.14.37 app')
 changed={'bboy_companion.py':s.replace(TITLE_OLD,TITLE_NEW).encode('utf-8')}
 for name in ('bboy_crate.py','bboy_live_803.py','bboy_swap_policy_803.py','bboy_swap_staging.py','bboy_swap_manager.py'):
  f=ROOT/'companion'/name
  if not f.is_file() or f.is_symlink():raise ValueError('STOP: missing source '+name)
  changed[name]=f.read_bytes()
 # Device sends are exposed ONLY by user clicking an explicitly labelled test.
 for name, data in changed.items():compile(data,name,'exec')
 if b'FM-1_803' not in changed['bboy_crate.py']:
  raise ValueError('STOP: 803 UI integration missing')
 return changed


def install(src:Path,updates:dict[str,bytes],dest:Path)->Path:
 if dest.exists() or dest.is_symlink():
  raise ValueError('STOP: destination already exists; refusing overwrite: '+str(dest))
 if src.resolve()==dest.resolve():raise ValueError('STOP: source/destination collision')
 dest.parent.mkdir(parents=True,exist_ok=True)
 stage=Path(tempfile.mkdtemp(prefix='.bboy-fm803-',dir=dest.parent))
 target=stage/dest.name
 try:
  shutil.copytree(src,target,symlinks=True)
  rt=runtime(target)
  for name,data in updates.items():
   out=rt/name
   if out.is_symlink() or (out.exists() and name in ('bboy_live_803.py','bboy_swap_policy_803.py','bboy_swap_staging.py','bboy_swap_manager.py')):
    raise ValueError('STOP: target module already exists or is symlink: '+name)
   out.write_bytes(data)
  plist=target/'Contents/Info.plist'
  with plist.open('rb') as f:info=plistlib.load(f)
  ident=info.get('CFBundleIdentifier')
  if not isinstance(ident,str) or not ident:raise ValueError('STOP: invalid Mac bundle identifier')
  info['CFBundleIdentifier']=ident+'.fm803lab1438'
  info['CFBundleName']='B-Boy FM803 USB Lab'
  info['CFBundleDisplayName']='B-Boy Companion FM803 USB Lab'
  with plist.open('wb') as f:plistlib.dump(info,f)
  if os.uname().sysname=='Darwin':
   for argv in (['codesign','--force','--deep','--sign','-',str(target)],
                ['codesign','--verify','--deep',str(target)]):
    res=subprocess.run(argv,capture_output=True,text=True)
    if res.returncode:raise RuntimeError('STOP: Mac app signing: '+res.stderr.strip())
  for name,data in updates.items():
   if (rt/name).read_bytes()!=data:raise ValueError('STOP: installed source changed unexpectedly')
  os.rename(target,dest)
 finally:shutil.rmtree(stage,ignore_errors=True)
 return dest


def main():
 ap=argparse.ArgumentParser(description=__doc__)
 mode=ap.add_mutually_exclusive_group(required=True)
 mode.add_argument('--check',action='store_true')
 mode.add_argument('--install',action='store_true')
 ap.add_argument('--source-app',type=Path,default=SOURCE)
 ap.add_argument('--destination-app',type=Path,default=DEST)
 a=ap.parse_args();source=a.source_app.expanduser().resolve();dest=a.destination_app.expanduser()
 if not source.is_dir():raise SystemExit('STOP: expected original 0.14.37 app at '+str(source))
 updates=prepare(source)
 print('PASS: verified Companion 0.14.37 source; FM-1_803 ABC receipt lab prepared')
 print('Project Sync still version-gated: SAVE failure is NOT a verified backup')
 if a.check:
  print('CHECK ONLY — would create separate app:',dest)
 else:
  print('INSTALLED:',install(source,updates,dest))
  print('No sample transfer started; click explicitly in Crate to rehearse A/B/C')

if __name__=='__main__':main()
