#!/usr/bin/env python3
"""Clone the COMPLETE installed Beta 1.2.0 Companion with DX7 patch import.

Never touches the original .app, hardware, firmware, personal data or MIDI.
--check is read-only. --install creates a NEW, separately signed macOS app.
"""
from __future__ import annotations
import argparse
import hashlib
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path.home()/'Applications/B-Boy Companion Beta 1.2.0.app'
TARGET = Path.home()/'Applications/B-Boy Companion Beta 1.2.2 DX7 Patches.app'
RUNTIME = Path('Contents/Resources/CompanionRuntime')
REPLACEMENTS = {'bboy_beta120_banks.py': 'bboy_beta122_banks.py',
                'beta110_dx7_swap.py': 'beta122_dx7_swap.py'}
ADDITIONS = ('bboy_dx7_patch_prep.py',)
SUFFIX = '.beta122.dx7patches'


def runtime(app):
    for relative in (RUNTIME, Path('Contents/Resources')):
        candidate = app / relative
        if all((candidate / name).is_file() for name in
               ('bboy_companion.py', 'bboy_beta120_banks.py', 'beta110_dx7_swap.py')):
            return candidate
    raise RuntimeError('STOP Beta 1.2.2: complete CompanionRuntime not found')


def require(ok, message):
    if not ok:
        raise RuntimeError('STOP Beta 1.2.2: ' + message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(source, destination):
    source, destination = Path(source).expanduser(), Path(destination).expanduser()
    require(source.is_dir() and not source.is_symlink() and source.suffix=='.app',
            'complete Beta 1.2.0 source app not found: '+str(source))
    require(destination.suffix=='.app' and not destination.exists() and
            not destination.is_symlink(), 'destination already exists or is not an .app')
    require(destination.parent.is_dir(), 'Applications folder missing')
    with (source/'Contents/Info.plist').open('rb') as stream:
        info=plistlib.load(stream)
    executable=info.get('CFBundleExecutable')
    bundle=info.get('CFBundleIdentifier')
    require(isinstance(executable,str) and executable and
            (source/'Contents/MacOS'/executable).is_file(), 'native Companion host missing')
    require(isinstance(bundle,str) and bundle and not bundle.endswith(SUFFIX),
            'unexpected/already-patched app ID')
    rt=runtime(source)
    require(not rt.is_symlink(), 'CompanionRuntime is a symlink')
    main=(rt/'bboy_companion.py').read_text(encoding='utf-8')
    require('BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER' in main and
            'BankTransferTab(self.tabs, root, self)' in main,
            'complete integrated Beta 1.2.0 Companion is required')
    old=(rt/'bboy_beta120_banks.py').read_text(encoding='utf-8')
    require('class BankTransferTab:' in old and
            'def send_dx7(self):' in old and
            'import bboy_dx7_patch_prep as patches' not in old,
            'existing bank transfer differs from expected Beta 1.2.0')
    old_dx=(rt/'beta110_dx7_swap.py').read_text(encoding='utf-8')
    require('def send(filename:' in old_dx and 'def _read_bank(' in old_dx and
            'def snapshot_current(' not in old_dx,
            'existing DX7 transport differs from expected Beta 1.1.0')
    for filename in tuple(REPLACEMENTS.values())+ADDITIONS:
        new=ROOT/'companion'/filename
        require(new.is_file() and not new.is_symlink(), 'missing repo update: '+filename)
        compile(new.read_text(encoding='utf-8'),filename,'exec')
    for filename in ADDITIONS:
        require(not (rt/filename).exists() and not (rt/filename).is_symlink(),
                'patch dependency already in source Companion: '+filename)
    return source,destination,info


def sign(staged):
    if sys.platform!='darwin':return
    entitlements=staged/'Contents/Resources/AudioInput.entitlements'
    args=['/usr/bin/codesign','--force','--deep','--sign','-']
    if entitlements.is_file():args+=['--entitlements',str(entitlements)]
    args.append(str(staged))
    for cmd in (args,['/usr/bin/codesign','--verify','--deep','--strict',str(staged)]):
        process=subprocess.run(cmd,capture_output=True,text=True,timeout=120)
        require(process.returncode==0,'macOS codesign failed: '+process.stderr[-1200:])


def install(source,destination,info):
    staging_dir=Path(tempfile.mkdtemp(prefix='.bboy-beta122-',dir=destination.parent))
    staged=staging_dir/destination.name
    try:
        shutil.copytree(source,staged,symlinks=True)
        rt=runtime(staged)
        for dest_name, source_name in list(REPLACEMENTS.items()) + [(s,s) for s in ADDITIONS]:
            shutil.copyfile(ROOT/'companion'/source_name,rt/dest_name)
            require(sha(ROOT/'companion'/source_name)==sha(rt/dest_name),
                    'copy verification failed for '+dest_name)
        info=dict(info)
        info['CFBundleIdentifier']=info['CFBundleIdentifier']+SUFFIX
        info['CFBundleName']='B-Boy Companion Beta 1.2.2 DX7 Patches'
        info['CFBundleDisplayName']=info['CFBundleName']
        with (staged/'Contents/Info.plist').open('wb') as stream:
            plistlib.dump(info,stream)
        sign(staged)
        require(not destination.exists(), 'destination appeared during install')
        os.rename(staged,destination)
    finally:
        shutil.rmtree(staging_dir,ignore_errors=True)
    return destination


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check',action='store_true')
    mode.add_argument('--install',action='store_true')
    parser.add_argument('--source-app',type=Path,default=SOURCE)
    parser.add_argument('--destination-app',type=Path,default=TARGET)
    args=parser.parse_args(argv)
    try:
        source,destination,info=inspect(args.source_app,args.destination_app)
        print('PASS: complete Beta 1.2.0 Companion and native host verified')
        print('PASS: offline DX7 patch import and existing FM811 transfer kept in same app')
        if args.check:
            print('READ-ONLY CHECK. No app, samples, NOR, USB or firmware changed.')
        else:
            print('INSTALLED:', install(source,destination,info))
            print('Original Beta 1.2.0 Companion remains untouched.')
        return 0
    except (RuntimeError,OSError,ValueError,plistlib.InvalidFileException) as exc:
        print('STOP Beta 1.2.2:',exc,file=sys.stderr)
        return 1


if __name__=='__main__':raise SystemExit(main())
