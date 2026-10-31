#!/usr/bin/env python3
"""FM-1_805 Stage BI host recovery: diagnostic and local helper recovery only.

NO MIDI output is opened, NO SysEx is sent, NO firmware/NOR touched.
Only files under the known repository are written when --recover-helper is used.
The only acceptable helper source is a *local installed* FM805 Companion .app.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zlib

PROJECT = Path.home() / 'Documents/GitHub/fm1-pocket-sampler'
AUDIO_DIR = Path.home() / 'Documents/FM1 B-Boy/Prepared Samples'
EXPECTED_SHA = '45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6'
EXPECTED_CRC = 'd807b786'
EXPECTED_BYTES = 76800
APP_NAMES = (
    'B-Boy Companion FM805 Library-Safe Lab.app',
    'B-Boy Companion FM805 Mic-Safe Lab.app',
    'B-Boy Companion FM805 Provisioner Lab.app',
)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def helper_ok(path: Path) -> tuple[bool, str, str]:
    """Static-only validation. Never import the candidate during recovery."""
    try:
        if path.is_symlink() or not path.is_file():
            return False, 'missing or symlink', ''
        data = path.read_bytes()
        if len(data) > 200000 or len(data) < 40:
            return False, 'unexpected file length', ''
        source = data.decode('utf-8')
        tree = ast.parse(source, filename=path.name)
        funcs = {x.name for x in tree.body if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef))}
        needed = {'list_ports', 'probe_identity', '_mido'}
        if not needed.issubset(funcs):
            return False, 'missing helper functions: ' + ', '.join(sorted(needed - funcs)), ''
        compile(tree, str(path), 'exec')  # Compile ONLY; never execute.
        return True, 'static contract OK', sha(data)
    except (OSError, SyntaxError, UnicodeError, ValueError) as exc:
        return False, f'invalid: {exc}', ''


def discover_apps(home: Path) -> list[Path]:
    found = []
    for root in (home / 'Applications', Path('/Applications')):
        for name in APP_NAMES:
            app = root / name
            if app.is_symlink() or not app.is_dir():
                continue
            for suffix in ('Contents/Resources/CompanionRuntime/bboy_usb.py',
                           'Contents/Resources/bboy_usb.py'):
                path = app / suffix
                if path.is_file():
                    found.append(path)
    return found


def existing_helpers(repo: Path) -> list[Path]:
    return [p for p in (repo/'scripts/bboy_usb.py', repo/'companion/bboy_usb.py')
            if p.exists() or p.is_symlink()]


def recover_helper(repo: Path, home: Path, out=print) -> bool:
    """Copy from existing installed app ONLY; never overwrites or runs code."""
    if repo.is_symlink() or not (repo/'scripts/stagebi_provision_test.py').is_file() or not (repo/'companion/bboy_onecopy_wire.py').is_file():
        out('STOP: repository Stage BI files not found; no changes made')
        return False
    existing = existing_helpers(repo)
    if existing:
        out('STOP: helper already exists; will not replace: ' + ', '.join(map(str, existing)))
        return False
    candidates = []
    for path in discover_apps(home):
        ok, message, digest = helper_ok(path)
        out(('CANDIDATE ' if ok else 'SKIP ') + str(path) + ' — ' + message + ((' SHA256 ' + digest) if ok else ''))
        if ok:
            candidates.append((path, digest))
    if not candidates:
        out('STOP: no suitable bboy_usb.py in installed FM805 Companion applications; no files changed')
        out('Check whether your previous Stage BI Host Uploader FIX1 ZIP is still in Downloads; do not invent a helper.')
        return False
    if len({digest for _, digest in candidates}) != 1:
        out('STOP: installed apps contain DIFFERENT USB helper versions; no automatic choice')
        return False
    source, digest = candidates[0]
    dest = repo/'companion/bboy_usb.py'
    created = False
    try:
        # Exclusive create refuses silently replacing existing modules.
        with source.open('rb') as inp, dest.open('xb') as output:
            created = True
            shutil.copyfileobj(inp, output)
        if sha(dest.read_bytes()) != digest:
            dest.unlink(missing_ok=True)
            out('STOP: copied helper failed SHA256; partial file removed')
            return False
        ok, reason, _ = helper_ok(dest)
        if not ok:
            dest.unlink(missing_ok=True)
            out('STOP: installed helper failed static validation: ' + reason)
            return False
    except OSError as exc:
        if created:
            try: dest.unlink()
            except OSError: pass
        out('STOP: unable to install helper safely: '+str(exc))
        return False
    out('PASS: restored EXISTING installed-app helper to ' + str(dest))
    out('PASS: exact SHA256: ' + digest)
    out('NOT VERIFIED: this is a static compatibility check, not a live identity handshake')
    return True


def usb_names() -> list[str] | None:
    """Read only macOS USB product labels, never serial numbers."""
    if sys.platform != 'darwin':
        return None
    try:
        result = subprocess.run(['/usr/sbin/system_profiler', 'SPUSBDataType', '-json'],
                                capture_output=True, text=True, timeout=35)
        if result.returncode:
            return None
        tree = json.loads(result.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None
    found: list[str] = []
    def walk(obj):
        if isinstance(obj, dict):
            val = obj.get('_name')
            if isinstance(val, str) and any(term in val.lower() for term in ('fm-1', 'm-vave', 'mvave', 'midi')):
                found.append(val[:100])
            for value in obj.values():
                walk(value)
        elif isinstance(obj, list):
            for item in obj:
                walk(item)
    walk(tree)
    return sorted(set(found))


def diagnose(repo: Path, folder: Path, home: Path, *, check_usb=True, out=print) -> bool:
    out('STAGE BI HOST RECOVERY FIX3 — READ ONLY; NO MIDI SENDS')
    out('Python: '+sys.executable)
    out('Repository: '+str(repo))
    issues=[]
    if not (repo/'scripts/stagebi_provision_test.py').is_file() or not (repo/'companion/bboy_onecopy_wire.py').is_file():
        issues.append('Stage BI repository uploader/wire module missing')
    audio=folder/'A.ulaw'
    if not audio.is_file():
        issues.append('A.ulaw missing')
    else:
        data=audio.read_bytes()
        digest=sha(data);crc=f'{zlib.crc32(data)&0xffffffff:08x}'
        out(f'A.ulaw: {len(data):,} bytes | SHA256 {digest} | CRC32 {crc}')
        if len(data)!=EXPECTED_BYTES or digest!=EXPECTED_SHA or crc!=EXPECTED_CRC:
            issues.append('A.ulaw is not the exact passed 31 October sample')
    metadata=folder/'A.json'
    try:
        val=json.loads(metadata.read_text(encoding='utf-8'))
        if not isinstance(val, (dict, list)):
            raise ValueError('JSON top-level invalid')
        out('PASS: A.json parses')
    except (OSError, ValueError, UnicodeError) as exc:
        issues.append('A.json invalid: '+str(exc))
    found=existing_helpers(repo)
    if found:
        for p in found:
            ok,reason,digest=helper_ok(p)
            out(('PASS' if ok else 'STOP') + ': USB helper ' + str(p) + ' — ' + reason + (' SHA256 '+digest if ok else ''))
            if not ok:
                issues.append('Existing USB helper failed static check')
    else:
        issues.append('No repository bboy_usb.py helper installed')
        apps=discover_apps(home)
        out('Installed-app USB helper candidates: '+str(len(apps)))
        for p in apps:
            ok,reason,digest=helper_ok(p)
            out('  '+str(p)+' — '+reason+(' SHA256 '+digest if ok else ''))
    ports_ok=False
    try:
        import mido
        out('mido module: '+str(getattr(mido, '__file__', '(unknown)')))
        out('mido backend: '+str(mido.backend))
        inputs=mido.get_input_names()
        outputs=mido.get_output_names()
        out('CoreMIDI via mido INPUTS: '+repr(inputs))
        out('CoreMIDI via mido OUTPUTS: '+repr(outputs))
        ports_ok=bool(inputs and outputs)
        if not ports_ok:
            issues.append('No complete MIDI input/output pair in the active Terminal Python environment')
    except Exception as exc:
        issues.append('MIDI enumeration unavailable: '+repr(exc))
    if check_usb:
        names=usb_names()
        if names is not None:
            out('macOS USB names matching FM-1/M-VAVE/MIDI: '+repr(names))
        else:
            out('macOS USB report: unavailable (or this is not macOS)')
    out('Device operations: NONE; NO PROVISION/BEGIN/ERASE/COMMIT permitted by this tool.')
    if issues:
        for item in issues:
            out('STOP: '+item)
        out('RESULT: STOP — host gate remains closed; no NOR write.')
        return False
    out('PASS: host files and MIDI endpoints detected, but device identity NOT YET VERIFIED.')
    out('HOLD: confirm factory A/B/C playback and standalone SAVE/LOAD before further device testing.')
    return True


def main() -> int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=PROJECT)
    p.add_argument('--folder',type=Path,default=AUDIO_DIR)
    p.add_argument('--recover-helper',action='store_true',help='Copy static-verified local installed-app helper if absent; NO MIDI operations')
    p.add_argument('--skip-usb',action='store_true',help='Skip macOS system_profiler USB name query')
    a=p.parse_args()
    repo=a.repo.expanduser();folder=a.folder.expanduser()
    if a.recover_helper:
        if not recover_helper(repo, Path.home()):
            return 2
    return 0 if diagnose(repo,folder,Path.home(),check_usb=not a.skip_usb) else 2

if __name__=='__main__':
    raise SystemExit(main())
