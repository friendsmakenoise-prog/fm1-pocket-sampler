#!/usr/bin/env python3
"""Create a separate FULL Companion for the experimental FM-1_812 NOR-only firmware.

The installed Beta 1.2.2 FM811 app is NEVER modified. Clone it, change ONLY
the pinned identity gate in existing sample/DX7 clients and Bank Transfer text,
re-sign the clone. This script never performs any USB, NOR, or firmware action.
"""
from __future__ import annotations
import argparse
import ast
import os
import plistlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

SOURCE = Path.home() / 'Applications/B-Boy Companion Beta 1.2.2 DX7 Patches.app'
DEST = Path.home() / 'Applications/B-Boy Companion Beta 1.2.3 FM812 NOR Only.app'
RUNTIME_CANDIDATES = ('Contents/Resources/CompanionRuntime', 'Contents/Resources')
FILES = {
    'bboy_beta120_banks.py': 'BankTransferTab',
    'beta100_sample_swap.py': "IDENTITY='FM-1_811'",
    'beta101_recovery.py': "IDENTITY='FM-1_811'",
    'beta110_dx7_swap.py': "IDENTITY = 'FM-1_811'",
}
OLD = 'FM-1_811'
NEW = 'FM-1_812'
SUFFIX = '.beta123.fm812.noronly'


def need(ok, reason):
    if not ok:
        raise RuntimeError('STOP Beta 1.2.3 Companion: ' + reason)


def runtime(app):
    for candidate in RUNTIME_CANDIDATES:
        folder = app / candidate
        if folder.is_dir() and all((folder / f).is_file() for f in FILES):
            return folder
    raise RuntimeError('STOP Beta 1.2.3 Companion: full Beta 1.2.2 runtime missing')


def edits(folder):
    result = {}
    for name, marker in FILES.items():
        path = folder / name
        need(not path.is_symlink(), 'symlinked client source '+name)
        src = path.read_text(encoding='utf-8')
        need(src.count(marker) == 1, 'unexpected client signature: '+name)
        need(src.count(OLD) >= 1, 'expected FM811 gate missing: '+name)
        updated = src.replace(OLD, NEW).replace('FM811', 'FM812')
        ast.parse(updated, name)
        result[name] = updated
    ui = result['bboy_beta120_banks.py']
    need('import bboy_dx7_patch_prep as patches' in ui and
         'def read_dx7_base(self):' in ui and
         'def send_dx7(self):' in ui,
         'Beta 1.2.2 complete DX7 patch-import UI missing')
    need((folder / 'bboy_dx7_patch_prep.py').is_file(),
         'offline .syx patch-import module missing')
    need('def snapshot_current(' in result['beta110_dx7_swap.py'] and
         'expected_previous_bank' in result['beta110_dx7_swap.py'],
         'DX7 readback or stale-bank protection missing')
    need('def recover(' in result['beta101_recovery.py'] and
         'def send(' in result['beta100_sample_swap.py'],
         'sample swap/recovery client missing')
    return result


def inspect(source, destination):
    source, destination = Path(source).expanduser(), Path(destination).expanduser()
    need(source.is_dir() and not source.is_symlink(),
         'original Beta 1.2.2 app missing: '+str(source))
    need(destination.suffix == '.app' and not destination.exists() and
         not destination.is_symlink(), 'destination must be a new .app')
    need(destination.parent.is_dir(), 'destination Applications folder absent')
    with (source / 'Contents/Info.plist').open('rb') as f:
        info = plistlib.load(f)
    native = info.get('CFBundleExecutable')
    bid = info.get('CFBundleIdentifier')
    need(isinstance(native, str) and (source / 'Contents/MacOS' / native).is_file(),
         'full native Companion launcher missing')
    need(isinstance(bid, str) and bid and not bid.endswith(SUFFIX),
         'unexpected source bundle identifier')
    rt = runtime(source)
    need(not rt.is_symlink(), 'runtime is symlinked')
    main = (rt / 'bboy_companion.py').read_text(encoding='utf-8')
    need('BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER' in main,
         'not the integrated full Companion')
    changes = edits(rt)
    return source, destination, info, changes


def sign(path):
    if sys.platform != 'darwin':
        return
    entitlements = path / 'Contents/Resources/AudioInput.entitlements'
    command = ['/usr/bin/codesign', '--force', '--deep', '--sign', '-']
    if entitlements.is_file():
        command += ['--entitlements', str(entitlements)]
    command.append(str(path))
    for step in (command, ['/usr/bin/codesign', '--verify', '--deep', '--strict', str(path)]):
        result = subprocess.run(step, capture_output=True, text=True, timeout=120)
        need(result.returncode == 0, 'codesign failed: '+result.stderr[-1000:])


def install(source, destination, info, changes):
    staging_root = Path(tempfile.mkdtemp(prefix='.bboy-beta123-', dir=destination.parent))
    staged = staging_root / destination.name
    try:
        shutil.copytree(source, staged, symlinks=True)
        rt = runtime(staged)
        for name, updated in changes.items():
            (rt / name).write_text(updated, encoding='utf-8')
        meta = dict(info)
        meta['CFBundleIdentifier'] = info['CFBundleIdentifier'] + SUFFIX
        meta['CFBundleName'] = 'B-Boy Companion Beta 1.2.3 FM812 NOR Only'
        meta['CFBundleDisplayName'] = meta['CFBundleName']
        with (staged / 'Contents/Info.plist').open('wb') as f:
            plistlib.dump(meta, f)
        sign(staged)
        need(not destination.exists(), 'destination appeared during cloning')
        os.rename(staged, destination)
    finally:
        shutil.rmtree(staging_root, ignore_errors=True)
    return destination


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    m = ap.add_mutually_exclusive_group(required=True)
    m.add_argument('--check', action='store_true')
    m.add_argument('--install', action='store_true')
    ap.add_argument('--source-app', type=Path, default=SOURCE)
    ap.add_argument('--destination-app', type=Path, default=DEST)
    args = ap.parse_args(argv)
    try:
        src, dst, info, changes = inspect(args.source_app, args.destination_app)
        print('PASS: verified full Beta 1.2.2 Companion and FM811-only clients')
        print('PASS: proposed separate FM812 clients preserve existing NOR protocols')
        if args.install:
            print('INSTALLED NEW FM812 app:', install(src, dst, info, changes))
            print('Original working FM811 Companion is unchanged.')
        else:
            print('READ-ONLY CHECK: no app, USB, NOR or firmware modifications')
        return 0
    except (OSError, ValueError, RuntimeError, plistlib.InvalidFileException) as exc:
        print('STOP Beta 1.2.3 Companion:', exc, file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
