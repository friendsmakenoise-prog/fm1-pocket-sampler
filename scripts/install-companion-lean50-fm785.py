#!/usr/bin/env python3
"""Copy & ad-hoc sign a pinned B-Boy Companion v0.14.31 for installed FM-1_785.

No MIDI, NOR, firmware or hardware operations. Original .app never modified.
"""
from __future__ import annotations
import argparse
import hashlib
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile

PINNED={
 'bboy_fxproject_783.py':'cdb24c8bbd1b1a1160a04f9b8105ffe4c6c1c410ce63761a85f853e9d2635fd6',
 'bboy_projectsync.py':'9849d111bca898c1d4fd536b73d8e6b05eb299989bcc9c9079eeabf61d4f90ac',
 'bboy_projectui.py':'9c54e8e145c4ca6a7c7658e478663f7551dfad01d9279cae2154311a3b73e471',
 'bboy_projectfile.py':'a7033a972994f72def98e5aacf1c3561c7a60da63cc500411e1953e23369c48f',
 'bboy_companion.py':'ae73a7434586ee3505607f7267778945e86a96a872fbad1018008c43bdc1a2a7',
}
KEEP=(0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,32,33,34,35,36,37,38,39,
      40,41,42,43,44,45,46,47,64,65,66,67,68,69,70,71,98,100,105,106,
      109,110,113,114,115,117)
assert len(KEEP)==50 and len(set(KEEP))==50
DEST=Path.home()/'Applications'/'B-Boy Companion Lean50 FM785.app'
NAMES=('bboy_fxproject_783.py','bboy_projectsync.py','bboy_projectui.py')

def sha(blob:bytes)->str:return hashlib.sha256(blob).hexdigest()
def exact(s:str,old:str,new:str,label:str)->str:
    if s.count(old)!=1:
        raise ValueError(f'STOP: {label}: expected one source anchor, found {s.count(old)}')
    return s.replace(old,new,1)

def patch_fx(s:str)->str:
    s=exact(s,"FX_FIRMWARES = ('FM-1_783', 'FM-1_784')  # FM784_STAGE_M_ALLOWLIST_V1",
            "FX_FIRMWARES = ('FM-1_783', 'FM-1_784', 'FM-1_785')  # FM785_LEAN50_EXACT_SOURCE_V1",
            'firmware allowlist')
    s=exact(s, "raise ValueError('STOP: FX-complete projects require FM-1_783 or FM-1_784; do not downgrade them')",
            "raise ValueError('STOP: FX-complete projects require FM-1_783, FM-1_784 or FM-1_785; do not downgrade them')",
            'FX compatibility explanation')
    s=exact(s,"    # Legacy 36-byte projects are accepted by FM-1_783 and have neutral FX reset.",
            """    # FM-1_785 keeps the complete BB89 FX layout but only 50 of 128 factory
    # preset IDs. Refuse incompatible uploads BEFORE USB BEGIN replaces RAM.
    if firmware == 'FM-1_785':
        slot = parsed.get('factory_preset_id')
        keep = %s
        if slot not in keep:
            raise ValueError('STOP: song selects removed factory preset %%r; remap a COPY offline before FM-1_785 upload' %% slot)
    # Legacy 36-byte projects are accepted by FM-1_783 and have neutral FX reset.""" % (KEEP,),
            'Lean50 preset compatibility')
    compile(s,'bboy_fxproject_783.py','exec')
    return s

def patch_sync(s:str)->str:
    s=exact(s,"Supports legacy FM-1_751..778 and audited FM-1_783/784 FX snapshots.",
           "Supports legacy FM-1_751..778 and FM-1_783/784/785 BB89 FX snapshots.",
           'sync documentation')
    s=exact(s, "1:'No saved RAM snapshot; on FM-1_783/784 stop playback, go HOME and tap SAVE'",
           "1:'No saved RAM snapshot; on FM-1_783/784/785 stop playback, go HOME and tap SAVE'",
           'RAM snapshot hint')
    s=exact(s,"    tags=[];i=56\n", "    tags=[];i=56;factory_preset_id=None\n",'strict parser local variable')
    s=exact(s,"        tags.append(tag);i+=n\n",
            """        # FM-1_785 Stage D SYNTH section: 26-byte FM edit, 10x26 bass
        # edits, 4-byte FM ADSR, 10x4 bass ADSR; selected original patch ID
        # at offset 26+260+4+40=330. This is read-only metadata.
        if tag==4 and n==342:
            factory_preset_id=data[i+330]
        tags.append(tag);i+=n
""",'read-only synth selected preset')
    s=exact(s,"            'sections':tags,'sha256':hashlib.sha256(data).hexdigest(),**fx}",
            "            'sections':tags,'factory_preset_id':factory_preset_id,'sha256':hashlib.sha256(data).hexdigest(),**fx}",
            'parser metadata return')
    s=exact(s,"FM-1_751..778 and audited FM-1_783/784 supported",
            "FM-1_751..778 and audited FM-1_783/784/785 supported",
            'USB identity guard explanation')
    compile(s,'bboy_projectsync.py','exec')
    return s

def patch_main_ui(s:str)->str:
    s=exact(s,"root.title('B-Boy FM-1 · Companion 0.14.31 FM784 Stage M')",
            "root.title('B-Boy FM-1 · Companion 0.14.32 Lean50 FM785')",
            'Companion window title')
    compile(s,'bboy_companion.py','exec')
    return s

def patch_ui(s:str)->str:
    s=exact(s,'Project Sync Stage M: FM-1_751..778 support retained; FM-1_783/784 FX recall (exact bank required).',
            'Project Sync Lean50: FM-1_751..778 and FM-1_783/784/785. Factory IDs restricted on 785.',
            'Project Sync UI status')
    s=exact(s,'On FM-1_783/784: STOP transport',
            'On FM-1_783/784/785: STOP transport','HOME SAVE instructions')
    s=exact(s,'FX-complete projects load only on FM-1_783 or FM-1_784.',
            'FX projects load on FM-1_783/784/785. FM-1_785 accepts only its retained 50 factory preset IDs.',
            'project FX instruction')
    s=exact(s,'use FM-1_783/784 for FX projects',
            'use FM-1_783/784/785 for FX projects',
            'ports refresh status')
    compile(s,'bboy_projectui.py','exec')
    return s

PATCHERS={'bboy_fxproject_783.py':patch_fx,'bboy_projectsync.py':patch_sync,'bboy_projectui.py':patch_ui,'bboy_companion.py':patch_main_ui}

def runtime(app:Path)->Path|None:
    dirs=(app/'Contents'/'Resources'/'CompanionRuntime',app/'Contents'/'Resources')
    return next((p for p in dirs if all((p/x).is_file() for x in PINNED)),None)

def locate(source:Path|None=None)->Path:
    if source:
        p=source.expanduser().resolve()
        if not p.is_dir() or not runtime(p):
            raise ValueError('STOP: source .app lacks recognised v0.14.31 CompanionRuntime: '+str(p))
        return p
    matches=[]
    for directory in (Path.home()/'Applications',Path('/Applications')):
        if directory.is_dir():
            for p in directory.glob('*.app'):
                if p.name!=DEST.name and runtime(p) and p not in matches:
                    matches.append(p)
    # Prefer the v0.14.31 Stage M app when several old copies are installed.
    stage=[p for p in matches if '784' in p.name or 'Stage M' in p.name]
    matches=stage if len(stage)==1 else matches
    if len(matches)!=1:
        paths='\n'.join(str(p) for p in matches) or '(none found)'
        raise ValueError('STOP: expected one recognisable installed Companion app; found:\n'+paths+
                         '\nPass --source-app "/path/to/B-Boy Companion.app" to select one.')
    return matches[0]

def prepare(app:Path)->dict[str,bytes]:
    src=runtime(app)
    if src is None:raise ValueError('STOP: recognised CompanionRuntime not found')
    result={}
    for name,expected in PINNED.items():
        p=src/name
        if p.is_symlink() or not p.is_file() or sha(p.read_bytes())!=expected:
            raise ValueError('STOP: installed '+name+' differs from pinned Companion v0.14.31; original unchanged')
        if name in PATCHERS:
            result[name]=PATCHERS[name](p.read_text('utf-8')).encode('utf-8')
    assert len(result)==4
    return result

def install(app:Path,changed:dict[str,bytes],dst:Path=DEST)->Path:
    if dst.exists() or dst.is_symlink():
        raise ValueError('STOP: destination already exists; preserving both apps: '+str(dst))
    if app.resolve()==dst.resolve():raise ValueError('STOP: refuse to patch installed source in place')
    dst.parent.mkdir(parents=True,exist_ok=True)
    staging=Path(tempfile.mkdtemp(prefix='.bboy-lean50-',dir=dst.parent))
    target=staging/dst.name
    try:
        shutil.copytree(app,target,symlinks=True)
        dest_runtime=runtime(target)
        if dest_runtime is None:raise ValueError('STOP: cloned app lost runtime')
        for name,value in changed.items():
            dest=(dest_runtime/name)
            if dest.is_symlink():raise ValueError('STOP: refusing symlinked Python resource')
            dest.write_bytes(value)
        plist=target/'Contents'/'Info.plist'
        with plist.open('rb') as f:info=plistlib.load(f)
        original_id=info.get('CFBundleIdentifier')
        if not isinstance(original_id,str) or not original_id:
            raise ValueError('STOP: source app has no CFBundleIdentifier')
        info['CFBundleIdentifier']=original_id+'.fm785lean50'
        info['CFBundleName']='B-Boy Companion Lean50'
        info['CFBundleDisplayName']='B-Boy Companion Lean50 FM785'
        with plist.open('wb') as f:plistlib.dump(info,f)
        sign=subprocess.run(['codesign','--force','--deep','--sign','-',str(target)],capture_output=True,text=True)
        if sign.returncode:raise RuntimeError('STOP: copied app code signing failed: '+sign.stderr.strip())
        verify=subprocess.run(['codesign','--verify','--deep',str(target)],capture_output=True,text=True)
        if verify.returncode:raise RuntimeError('STOP: copied app signature verification failed: '+verify.stderr.strip())
        for name,value in changed.items():
            if (dest_runtime/name).read_bytes()!=value:raise RuntimeError('STOP: signed resource changed: '+name)
        os.rename(target,dst)
        return dst
    finally:
        shutil.rmtree(staging,ignore_errors=True)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--install',action='store_true')
    ap.add_argument('--source-app',type=Path,help='Explicit existing .app if auto-discovery finds several')
    args=ap.parse_args()
    source=locate(args.source_app)
    patched=prepare(source)
    print('VERIFIED SOURCE:',source)
    print('FM-1_785 Lean50: accepts only 50 original preset IDs; FX + BBP1 format preserved.')
    print('Project upload still uses MIDI RAM; no hardware flash writes. Original app remains untouched.')
    print('Destination:',DEST)
    if args.install:
        dest=install(source,patched)
        print('COPY INSTALLED AND AD-HOC SIGNED:',dest)
    else:
        print('CHECK PASS — no files changed')

if __name__=='__main__':main()
