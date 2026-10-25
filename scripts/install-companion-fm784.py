#!/usr/bin/env python3
"""Source-only FM-1_784 host compatibility patch for audited FM-1_783 Project Sync.

Inspect an existing Companion 0.14.30 native macOS .app, then optionally COPY
it to a new name, patch only its bundled Python source, and ad-hoc sign the copy.

No USB, MIDI, hardware, firmware, or flash operations. Existing app unchanged.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile

MARKER = '# FM784_PROJECT_SYNC_ALLOWLIST_V1'
APP_NAMES = (Path.home() / 'Applications' / 'B-Boy Companion.app',
             Path('/Applications/B-Boy Companion.app'))
DEST = Path.home() / 'Applications' / 'B-Boy Companion FM784.app'


def unique_replace(s: str, old: str, new: str, what: str) -> str:
    found = s.count(old)
    if found != 1:
        raise ValueError(f'STOP: {what}: expected exactly one verified source anchor; found {found}')
    return s.replace(old, new, 1)


def patch_fx(s: str) -> str:
    """Keep all old constraints; add ONLY the independently audited diagnostic identity."""
    if MARKER in s:
        for needed in ("FX_FIRMWARES = ('FM-1_783', 'FM-1_784')",
                       'firmware not in FX_FIRMWARES',
                       'SUPPORTED_FIRMWARE = LEGACY_FIRMWARE + FX_FIRMWARES'):
            if needed not in s:
                raise ValueError('STOP: prior FM784 marker exists but required guard is missing')
        return s
    s = unique_replace(s, "FX_FIRMWARE = 'FM-1_783'\n", "FX_FIRMWARE = 'FM-1_783'\nFX_FIRMWARES = ('FM-1_783', 'FM-1_784')  " + MARKER + "\n", 'FX identity')
    s = unique_replace(s, 'SUPPORTED_FIRMWARE = LEGACY_FIRMWARE + (FX_FIRMWARE,)',
                       'SUPPORTED_FIRMWARE = LEGACY_FIRMWARE + FX_FIRMWARES', 'firmware whitelist')
    s = unique_replace(s, "if parsed['fx_included'] and firmware != FX_FIRMWARE:",
                       "if parsed['fx_included'] and firmware not in FX_FIRMWARES:", 'FX downgrade guard')
    s = unique_replace(s, "raise ValueError('STOP: FX-complete projects require FM-1_783; do not downgrade them')",
                       "raise ValueError('STOP: FX-complete projects require FM-1_783 or FM-1_784; do not downgrade them')", 'guard wording')
    compile(s,'bboy_fxproject_783.py','exec')
    return s


def patch_sync(s: str) -> str:
    # No protocol reimplementation: the 783 source already validates incoming
    # BBP1/FX and the bank before beginning a RAM transfer.
    for needed in ('import bboy_fxproject_783 as fx783',
                   'SUPPORTED=fx783.SUPPORTED_FIRMWARE',
                   'fx783.validate_target(fw,info)',
                   'fx783.validate_target(fw,parse_bbp1(rec,bank))'):
        if needed not in s:
            raise ValueError('STOP: installed Companion lacks audited FM783 Project Sync guard: ' + needed)
    s = s.replace('STOP: FM-1_783 FX sync or compatible legacy firmware required;',
                  'STOP: FM-1_783/784 FX sync or compatible legacy firmware required;')
    compile(s,'bboy_projectsync.py','exec')
    return s


def patch_ui(s: str) -> str:
    if 'import bboy_fxproject_783 as fx783' not in s:
        raise ValueError('STOP: Project Sync UI is not the vetted FX-aware version')
    for old, new in [
        ('FM-1_783 FX-complete', 'FM-1_783/784 FX-complete'),
        ('On FM-1_783:', 'On FM-1_783/784:'),
        ('FX-complete projects need FM-1_783.', 'FX-complete projects need FM-1_783 or FM-1_784.'),
        ('Ports refreshed; select FM-1_783 or compatible legacy',
         'Ports refreshed; select FM-1_783/784 or compatible legacy'),
    ]:
        if old in s:
            s = s.replace(old, new)
    compile(s,'bboy_projectui.py','exec')
    return s


def locate_app(explicit: Path | None = None) -> Path:
    if explicit:
        app = explicit.expanduser().resolve()
        if app == DEST.resolve():
            raise ValueError('STOP: source cannot be the patched destination')
        if not app.is_dir():
            raise ValueError('STOP: source .app not found: '+str(app))
        return app
    matches = [p for p in APP_NAMES if p.is_dir()]
    if len(matches) != 1:
        raise ValueError('STOP: expected exactly one original B-Boy Companion.app at ~/Applications or /Applications; found %d. Use --source-app PATH.' % len(matches))
    return matches[0]


def prepare(app: Path) -> dict[str, bytes]:
    resources = app / 'Contents' / 'Resources'
    required = ['bboy_companion.py','bboy_fxproject_783.py','bboy_projectsync.py','bboy_projectui.py','bboy_projectfile.py']
    for name in required:
        path = resources / name
        if path.is_symlink() or not path.is_file():
            raise ValueError('STOP: expected actual Python resource missing/unrecognised: '+str(path))
    transforms = {'bboy_fxproject_783.py': patch_fx,
                  'bboy_projectsync.py': patch_sync,
                  'bboy_projectui.py': patch_ui}
    output = {}
    for name, transform in transforms.items():
        target = resources / name
        raw = target.read_bytes()
        try:
            text = raw.decode('utf-8')
        except UnicodeDecodeError as exc:
            raise ValueError('STOP: unrecognised encoded companion source: '+name) from exc
        output[name] = transform(text).encode('utf-8')
    # Force loader sources to retain byte-identical BBP1 validation and sample policy.
    source = (resources / 'bboy_projectsync.py').read_text('utf-8')
    if 'CHUNK=32' not in source or 'LIMIT=7616' not in source:
        raise ValueError('STOP: unexpected project transfer record size or chunk contract')
    return output


def install(original: Path, patched: dict[str,bytes], dest: Path=DEST) -> Path:
    if dest.exists() or dest.is_symlink():
        raise ValueError('STOP: FM784 app destination already exists; refusing to replace: '+str(dest))
    dest.parent.mkdir(parents=True,exist_ok=True)
    # Temporary staging is on the same volume; never modify installed original.
    stage = Path(tempfile.mkdtemp(prefix='.bboy-fm784-', dir=dest.parent))
    staged_app = stage / dest.name
    try:
        shutil.copytree(original, staged_app, symlinks=True)
        resources = staged_app / 'Contents' / 'Resources'
        for name, raw in patched.items():
            (resources / name).write_bytes(raw)
        plist_path = staged_app / 'Contents' / 'Info.plist'
        if not plist_path.is_file():
            raise ValueError('STOP: missing native app Info.plist')
        with plist_path.open('rb') as f: pl = plistlib.load(f)
        original_id = pl.get('CFBundleIdentifier','')
        if not isinstance(original_id,str) or not original_id:
            raise ValueError('STOP: missing original CFBundleIdentifier')
        pl['CFBundleIdentifier'] = original_id + '.fm784'
        pl['CFBundleName'] = 'B-Boy Companion FM784'
        pl['CFBundleDisplayName'] = 'B-Boy Companion FM784'
        with plist_path.open('wb') as f: plistlib.dump(pl,f)
        # Existing code signature is invalidated when resources are updated;
        # ad-hoc sign only the copied app and verify the resulting bundle.
        sign = subprocess.run(['codesign','--force','--deep','--sign','-',str(staged_app)],
                              capture_output=True,text=True)
        if sign.returncode:
            raise RuntimeError('STOP: could not sign copied app; original is untouched: '+sign.stderr.strip())
        verify = subprocess.run(['codesign','--verify','--deep',str(staged_app)],
                                capture_output=True,text=True)
        if verify.returncode:
            raise RuntimeError('STOP: copied app signature verification failed: '+verify.stderr.strip())
        # Check final code bytes again, before exposing the new app to Finder.
        if (resources / 'bboy_fxproject_783.py').read_bytes() != patched['bboy_fxproject_783.py']:
            raise RuntimeError('STOP: staged FX helper changed during app signing')
        os.rename(staged_app,dest)
    finally:
        shutil.rmtree(stage,ignore_errors=True)
    return dest


def main() -> None:
    p=argparse.ArgumentParser(description=__doc__)
    modes=p.add_mutually_exclusive_group(required=True)
    modes.add_argument('--check',action='store_true')
    modes.add_argument('--install',action='store_true')
    p.add_argument('--source-app',type=Path,help='Exact original .app path if more than one installed')
    args=p.parse_args()
    app=locate_app(args.source_app)
    patched=prepare(app)
    print('SOURCE:',app)
    print('FM-1_784: explicit allowlist + 783 validation, 32-byte SysEx chunks, 7616-byte maximum')
    print('No altered project file format, CRC32, sample bank checks, firmware or flash access.')
    if args.check:
        print('PASS: source verified, Python syntax valid, no files modified.')
        print('Destination will be:',DEST)
        return
    path=install(app,patched)
    print('PASS: compatible application COPY created and signed at:',path)
    print('Original B-Boy Companion.app and project files remain untouched.')
    print('Open the NEW B-Boy Companion FM784 app from ~/Applications.')
    print('Project send still changes only device RAM. It is NOT onboard persistence.')


if __name__=='__main__':
    try:main()
    except (ValueError,OSError,RuntimeError) as exc:
        raise SystemExit(str(exc))
