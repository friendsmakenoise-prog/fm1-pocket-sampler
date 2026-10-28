#!/usr/bin/env python3
"""Copy pinned Companion 0.14.32 Lean50 app to separate 0.14.33 FM790 app.
Original Mac app untouched. No hardware/MIDI/flash communication.
"""
from __future__ import annotations
import argparse,hashlib,os,plistlib,shutil,subprocess,tempfile
from pathlib import Path
SOURCE=Path.home()/'Applications'/'B-Boy Companion Lean50 FM785.app'
DEST=Path.home()/'Applications'/'B-Boy Companion FM790.app'
EXPECTED={
 'bboy_fxproject_783.py':'4085cae266582bde813832ff48368ce3ce0512be3b184e9f8fbba011d446869b',
 'bboy_projectsync.py':'311d69bdccb01ffcd586c7e7c586004868613f0cd515655fcaca972e29c413f3',
 'bboy_projectui.py':'c18e5138b63faa509e661cd7b3812b1e3fb9188fbade71489569c5e22f851350',
 'bboy_projectfile.py':'a7033a972994f72def98e5aacf1c3561c7a60da63cc500411e1953e23369c48f',
 'bboy_companion.py':'02be4433759f5375f136700e00db72883a7bb821aca324bf0651115cbd404c69',
}

def exact(s,old,new,what):
 if s.count(old)!=1:raise ValueError(f'STOP: {what}: expected unique source anchor, found {s.count(old)}')
 return s.replace(old,new,1)

def patched(name,s):
 if name=='bboy_fxproject_783.py':
  s=exact(s,"FX_FIRMWARES = ('FM-1_783', 'FM-1_784', 'FM-1_785')  # FM785_LEAN50_EXACT_SOURCE_V1",
    "FX_FIRMWARES = ('FM-1_783', 'FM-1_784', 'FM-1_785', 'FM-1_790')  # FM790_EXPLICIT_FLASH_LOAD_V1",'firmware allowlist')
  s=exact(s,"FM-1_783, FM-1_784 or FM-1_785; do not downgrade", "FM-1_783/784/785/790; do not downgrade",'FX error')
  s=exact(s,"if firmware == 'FM-1_785':", "if firmware in ('FM-1_785', 'FM-1_790'):",'Lean50 patch restriction')
  s=exact(s,"before FM-1_785 upload", "before FM-1_785/790 upload",'Lean50 error')
 if name=='bboy_projectsync.py':
  s=exact(s,'FM-1_751..778 and audited FM-1_783/784/785 supported',
              'FM-1_751..778 and FM-1_783/784/785/790 supported','identity support text')
 if name=='bboy_projectui.py':
  s=exact(s,'FX projects load on FM-1_783/784/785. FM-1_785 accepts only its retained 50 factory preset IDs.',
            'FX projects load on FM-1_783/784/785/790. FM-1_785/790 accepts only their retained 50 factory preset IDs.',
             'project guidance')
 if name=='bboy_companion.py':
  s=exact(s,"root.title('B-Boy FM-1 · Companion 0.14.32 Lean50 FM785')",
    "root.title('B-Boy FM-1 · Companion 0.14.33 FM790')",'application title')
 compile(s,name,'exec')
 return s

def source_dir(app):
 for p in (app/'Contents/Resources/CompanionRuntime',app/'Contents/Resources'):
  if all((p/n).is_file() for n in EXPECTED):return p
 raise ValueError('STOP: recognised Companion runtime absent: '+str(app))

def prepare(src):
 root=source_dir(src);out={}
 for name,pin in EXPECTED.items():
  p=root/name
  if p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=pin:
   raise ValueError('STOP: installed Companion 0.14.32 source changed: '+name)
  newer=patched(name,p.read_text('utf-8')).encode('utf-8')
  out[name]=newer
 return out

def main():
 ap=argparse.ArgumentParser(description=__doc__)
 modes=ap.add_mutually_exclusive_group(required=True);modes.add_argument('--check',action='store_true');modes.add_argument('--install',action='store_true')
 ap.add_argument('--source-app',type=Path,default=SOURCE)
 a=ap.parse_args();source=a.source_app.expanduser().resolve()
 if not source.is_dir():raise SystemExit('STOP: Companion 0.14.32 not installed at '+str(source))
 newer=prepare(source)
 print('Verified pinned Companion 0.14.32 source:',source)
 print('FM-1_790 FX and 50-preset uploads enabled, old 785 still supported. No flash writes.')
 if a.check:
  print('CHECK PASS: would create separate app at',DEST);return
 if DEST.exists():raise SystemExit('STOP: target already exists; original unchanged: '+str(DEST))
 DEST.parent.mkdir(parents=True,exist_ok=True)
 stage=Path(tempfile.mkdtemp(prefix='.bboy-fm790-',dir=DEST.parent));target=stage/DEST.name
 try:
  shutil.copytree(source,target,symlinks=True)
  runtime=source_dir(target)
  for n,content in newer.items():
   if (runtime/n).is_symlink():raise RuntimeError('STOP: modified app has symlink: '+n)
   (runtime/n).write_bytes(content)
  infofile=target/'Contents/Info.plist'
  with infofile.open('rb') as fh:info=plistlib.load(fh)
  ident=info.get('CFBundleIdentifier')
  if not ident or not isinstance(ident,str):raise ValueError('STOP: invalid bundle ID')
  info['CFBundleIdentifier']=ident+'.fm790';info['CFBundleName']='B-Boy Companion FM790';info['CFBundleDisplayName']='B-Boy Companion FM790'
  with infofile.open('wb') as fh:plistlib.dump(info,fh)
  signed=subprocess.run(['codesign','--force','--deep','--sign','-',str(target)],capture_output=True,text=True)
  if signed.returncode:raise RuntimeError('STOP: codesign failed: '+signed.stderr)
  verified=subprocess.run(['codesign','--verify','--deep',str(target)],capture_output=True,text=True)
  if verified.returncode:raise RuntimeError('STOP: code signature invalid: '+verified.stderr)
  for n,data in newer.items():
   if (runtime/n).read_bytes()!=data:raise RuntimeError('STOP: changed signed app bytes: '+n)
  os.rename(target,DEST)
  print('INSTALLED:',DEST)
 finally:shutil.rmtree(stage,ignore_errors=True)
if __name__=='__main__':main()
