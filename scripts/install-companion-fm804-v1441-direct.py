#!/usr/bin/env python3
"""FM803/804 Companion 0.14.41 installer: direct, hash-checked from 0.14.39 OR 0.14.40.

- Does not require 0.14.40 to exist if the known-good 0.14.39 backup app exists.
- Creates an independent app, never changes an installed 0.14.39/0.14.40.
- Never contacts USB hardware, sends MIDI, uploads firmware or writes flash.
"""
from __future__ import annotations
import argparse,ast,hashlib,os,plistlib,shutil,subprocess,tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
HOMEAPPS=Path.home()/'Applications'
SOURCE39=HOMEAPPS/'B-Boy Companion FM803 Project Backup.app'
SOURCE40=HOMEAPPS/'B-Boy Companion FM803 Verified Restore.app'
DEST=HOMEAPPS/'B-Boy Companion FM803-804 Project Lab.app'
TITLE39="root.title('B-BOY // THE CRATE · Companion 0.14.39 · FM-1_803 Project Backup')"
TITLE40="root.title('B-BOY // THE CRATE · Companion 0.14.40 · FM-1_803 Verified Restore')"
TITLE41="root.title('B-BOY // THE CRATE · Companion 0.14.41 · FM-1_803/804 Project Lab')"
PINNED39={
 'bboy_crate.py':'b76bc4e913187b4c52599bd8aab58c42a0381370b074440964d59d59b7754c55',
 'bboy_ram_backup_803.py':'2a0e2af872b5e46ac1fe96af91fd11459ff75d5aed20dfc5075617af535560f6',
 'bboy_live_803.py':'cc2fc55158c1eecb4b231c118089dc271066e52a21fd30e887fdfc2951d3b76d',
 'stagebb_readonly_fwsc.py':'fe6582592114954984854d377a74d1e9e4af7e5f488d6e3d90c4fb09f97b8c3e',
 'FM803_authenticated_playable.fwsc':'cf224c899a60fd878f75840dc501f8750844787c4b53cd9ed59ea4214fd8137e'
}
PINNED40={
 'bboy_crate.py':'ac353a34e9f3af08c7474c2e6c9706cf166033a40f04946d43368613b98301b0',
 'bboy_ram_backup_803.py':'2a0e2af872b5e46ac1fe96af91fd11459ff75d5aed20dfc5075617af535560f6',
 'bboy_restore_803.py':'1af043c02ae8e64bb4ba8dae3544e9668d7a537d98057bc628ef0e00c8291e14',
 'bboy_restore_ui_803.py':'13f96911b684f3570d87439b62a729c16bebb3c84cd098a7357456d26668572e',
 'bboy_live_803.py':'cc2fc55158c1eecb4b231c118089dc271066e52a21fd30e887fdfc2951d3b76d',
 'stagebb_readonly_fwsc.py':'fe6582592114954984854d377a74d1e9e4af7e5f488d6e3d90c4fb09f97b8c3e',
 'FM803_authenticated_playable.fwsc':'cf224c899a60fd878f75840dc501f8750844787c4b53cd9ed59ea4214fd8137e'
}
MODULES=('bboy_crate.py','bboy_ram_backup_803.py','bboy_restore_803.py','bboy_restore_ui_803.py','bboy_live_803.py')

def sha(blob):return hashlib.sha256(blob).hexdigest()
def runtime(app):
 for p in (app/'Contents/Resources/CompanionRuntime',app/'Contents/Resources'):
  if all((p/n).is_file() for n in ('bboy_companion.py','bboy_projectui.py')):
   return p
 raise ValueError('STOP: expected Companion Python runtime not found: '+str(app))

def patch_projectui(s):
 """Attach the new panel at the end of the actual ProjectSyncTab constructor.

 Historic Companion project tabs were patched for FX and other firmware. Those
 tabs need not contain the two exact timer lines used in our original fixture.
 AST checks bind the patch to the expected class, fields, and MIDI port API
 without replacing or editing the pre-existing buttons or handlers.
 """
 marker='FM803_RESTORE_UI_01440'
 if marker in s or 'attach_restore_ui' in s:
  raise ValueError('STOP: Projects / Sync already has a restore panel; original untouched')
 try: tree=ast.parse(s,filename='bboy_projectui.py')
 except SyntaxError as exc:
  raise ValueError('STOP: existing Projects / Sync is not valid Python; original untouched') from exc
 classes=[n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='ProjectSyncTab']
 if len(classes)!=1:raise ValueError('STOP: expected exactly one ProjectSyncTab class; original untouched')
 tab=classes[0]
 methods={n.name:n for n in tab.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
 if not {'__init__','_ports','refresh','_poll'}.issubset(methods):
  missing=sorted({'__init__','_ports','refresh','_poll'}-set(methods))
  raise ValueError('STOP: missing Projects / Sync APIs '+repr(missing)+'; original untouched')
 init=methods['__init__']
 if not isinstance(init,ast.FunctionDef) or not init.args.args or init.args.args[0].arg!='self' or not init.body:
  raise ValueError('STOP: unexpected Projects / Sync constructor; original untouched')
 fields=set()
 for node in ast.walk(init):
  if isinstance(node,ast.Attribute) and isinstance(node.ctx,ast.Store) and isinstance(node.value,ast.Name) and node.value.id=='self':
   fields.add(node.attr)
 required={'root','frame','buttons','working','in_var','out_var'}
 if missing:=sorted(required-fields):
  raise ValueError('STOP: missing Projects / Sync panel fields '+repr(missing)+'; original untouched')
 # Avoid a silent skip if the constructor itself returns early. Nested
 # widget callbacks are independent functions and may return normally.
 def direct_return(node):
  for child in ast.iter_child_nodes(node):
   if isinstance(child,(ast.FunctionDef,ast.AsyncFunctionDef,ast.Lambda,ast.ClassDef)):
    continue
   if isinstance(child,(ast.Return,ast.Yield,ast.YieldFrom,ast.Await)) or direct_return(child):
    return True
  return False
 if direct_return(init):
  raise ValueError('STOP: unexpected constructor control flow; original untouched')
 if not isinstance(methods['_ports'],ast.FunctionDef):
  raise ValueError('STOP: unexpected MIDI port handler; original untouched')
 end=init.body[-1].end_lineno
 start=init.body[0].lineno
 lines=s.splitlines(keepends=True)
 if not end or not 0<start<=end<=len(lines):
  raise ValueError('STOP: unlocatable Projects / Sync constructor; original untouched')
 indent=lines[start-1][:len(lines[start-1])-len(lines[start-1].lstrip())]
 if not indent or '\t' in indent or len(indent)<=len(lines[init.lineno-1])-len(lines[init.lineno-1].lstrip()):
  raise ValueError('STOP: unexpected Projects / Sync indentation; original untouched')
 inserted=(indent+'# '+marker+': verified 803/804 RAM restore; existing controls unchanged.\n'+
           indent+'from bboy_restore_ui_803 import attach_restore_ui\n'+
           indent+'attach_restore_ui(self)\n')
 patched=''.join(lines[:end])+inserted+''.join(lines[end:])
 ast.parse(patched,filename='bboy_projectui.py')
 if patched.count(marker)!=1 or patched.count('attach_restore_ui(self)')!=1:
  raise ValueError('STOP: restore panel injection validation failed; original untouched')
 return patched

def prepare(src):
 rt=runtime(src)
 main_file=rt/'bboy_companion.py'
 ui_file=rt/'bboy_projectui.py'
 if main_file.is_symlink() or ui_file.is_symlink():raise ValueError('STOP: symlinked Companion main/UI')
 main=main_file.read_text(encoding='utf-8');ui=ui_file.read_text(encoding='utf-8')
 if main.count(TITLE40)==1 and ui.count('FM803_RESTORE_UI_01440')==1:
  ver='0.14.40'; pinned=PINNED40; projectui=ui
 elif main.count(TITLE39)==1 and 'FM803_RESTORE_UI_01440' not in ui:
  ver='0.14.39'; pinned=PINNED39; projectui=None
 else:raise ValueError('STOP: expected exact original 0.14.39 or 0.14.40 Companion; app unchanged')
 for name,digest in pinned.items():
  file=rt/name
  if not file.is_file() or file.is_symlink() or sha(file.read_bytes())!=digest:
   raise ValueError('STOP: expected authentic '+ver+' module, got differing '+name+'; app unchanged')
 if projectui is None: projectui=patch_projectui(ui)
 out={
  'bboy_companion.py':main.replace(TITLE40 if ver=='0.14.40' else TITLE39,TITLE41,1).encode('utf-8'),
  'bboy_projectui.py':projectui.encode('utf-8')}
 for name in MODULES:
  file=ROOT/'companion'/name
  if not file.is_file() or file.is_symlink():raise ValueError('STOP: missing update module '+name)
  out[name]=file.read_bytes()
 for name,data in out.items():compile(data,name,'exec')
 if b'FM-1_804' not in out['bboy_ram_backup_803.py'] or b'FM-1_804' not in out['bboy_live_803.py']:
  raise ValueError('STOP: compatibility update missing 804 support')
 if 'FM803_RESTORE_UI_01440' not in projectui:
  raise ValueError('STOP: restore UI not installed')
 return ver,out

def install(src,updates,dest):
 if dest.exists() or dest.is_symlink():raise ValueError('STOP: destination app already exists; will not overwrite')
 if src.resolve()==dest.resolve():raise ValueError('STOP: source/destination collision')
 dest.parent.mkdir(parents=True,exist_ok=True)
 temp=Path(tempfile.mkdtemp(prefix='.bboy-fm804-direct-',dir=dest.parent))
 target=temp/dest.name
 try:
  shutil.copytree(src,target,symlinks=True)
  rt=runtime(target)
  for name,data in updates.items():
   file=rt/name
   if file.is_symlink():raise ValueError('STOP: symlink in clone: '+name)
   if file.exists() and not file.is_file():raise ValueError('STOP: non-file existing module '+name)
   file.write_bytes(data)
  plist=target/'Contents/Info.plist'
  with plist.open('rb') as f:info=plistlib.load(f)
  ident=info.get('CFBundleIdentifier')
  if not isinstance(ident,str) or not ident:raise ValueError('STOP: missing bundle identifier')
  info['CFBundleIdentifier']=ident+'.project804compat1441'
  info['CFBundleName']='B-Boy FM803-804 Project Lab'
  info['CFBundleDisplayName']='B-Boy Companion FM803/804 Project Lab'
  with plist.open('wb') as f:plistlib.dump(info,f)
  if os.uname().sysname=='Darwin':
   for argv in (['codesign','--force','--deep','--sign','-',str(target)],
                ['codesign','--verify','--deep',str(target)]):
    r=subprocess.run(argv,capture_output=True,text=True)
    if r.returncode:raise RuntimeError('STOP: Mac app signing failed: '+r.stderr)
  for name,data in updates.items():
   if (rt/name).read_bytes()!=data:raise ValueError('STOP: file changed during installation '+name)
  os.rename(target,dest)
 finally:shutil.rmtree(temp,ignore_errors=True)
 return dest

def main():
 ap=argparse.ArgumentParser(description=__doc__)
 modes=ap.add_mutually_exclusive_group(required=True)
 modes.add_argument('--check',action='store_true');modes.add_argument('--install',action='store_true')
 ap.add_argument('--source-app',type=Path,default=None)
 ap.add_argument('--destination-app',type=Path,default=DEST)
 args=ap.parse_args()
 candidates=[args.source_app.expanduser()] if args.source_app else [SOURCE40,SOURCE39]
 src=next((p for p in candidates if p.is_dir()),None)
 if src is None:
  raise SystemExit('STOP: neither original 0.14.39 nor 0.14.40 app found in ~/Applications. Available apps:\n'+
    '\n'.join('  '+p.name for p in sorted(HOMEAPPS.glob('B-Boy*.app'))))
 src=src.resolve();ver,updates=prepare(src)
 print('PASS: verified authentic '+ver+' Companion — installing 0.14.41 directly')
 print('Project RAM restore and A/B/C receipts support 803 and 804. No device contacted.')
 if args.check:print('CHECK ONLY — would create',args.destination_app.expanduser())
 else:print('INSTALLED:',install(src,updates,args.destination_app.expanduser()))
if __name__=='__main__':main()
