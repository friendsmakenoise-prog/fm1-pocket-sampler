#!/usr/bin/env python3
"""Stage BI microphone startup fix 4 for installed FM805 Companion 0.14.42.

Creates a separate, freshly compiled macOS app. Does not touch the existing app,
TCC database, firmware, MIDI port settings, or user data. A denied/unrequested
microphone permission must NOT prevent non-recording Companion tools from opening.
All published 0.14.42 Python feature modules are pinned byte-for-byte.

Important: macOS still enforces actual microphone access when recording.
"""
from __future__ import annotations
import argparse
import hashlib
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile

SOURCE_NAME = 'B-Boy Companion FM805 Provisioner Lab.app'
TARGET_NAME = 'B-Boy Companion FM805 Mic-Safe Lab.app'
SOURCE = Path.home() / 'Applications' / SOURCE_NAME
TARGET = Path.home() / 'Applications' / TARGET_NAME
# Native host source was not bundled in some installed 0.14.42 builds.
# Retain the mature architecture-aware native host from the GitHub project.
# Its Git blob ID is pinned, and the source is patched only after recognition.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
ARCHIVED_NATIVE = PROJECT_ROOT / (
    'FM1_BBoy_Companion_v1431_FM784_StageM_FIX2/'
    'Install B-Boy Companion FM784 Stage M.app/Contents/Resources/BBoyNativeHost.m'
)
ARCHIVED_BLOB_SHA1 = '507dc9239a6b3ba3348faa842b45ff3daade0c6e'

PINNED_MODULES = {
    'bboy_crate.py': '4648a0b991b6cc88a010e26315634c44026f66fa282ab26dd0d78ea1c46a260a',
    'bboy_live_803.py': 'c09204ca9f3294494045514c67d3464c23b8313e4bcb33ec9a6c9be1d0a2afb8',
    'bboy_ram_backup_803.py': '1f70e0835a79835a0c7c2bd707b1296398a22334eb7be450c27107a6e021137e',
}
TITLE_42 = "root.title('B-BOY // THE CRATE · Companion 0.14.42 · FM-1_805 Provisioner Lab')"
MIC_READ_ONLY = '''static NSString *BBMicAccess(void) {
    // Startup must not request microphone access or prevent MIDI/project work.
    // AVFoundation/CoreAudio remain responsible for enforcing input privacy.
    AVAuthorizationStatus state = [AVCaptureDevice authorizationStatusForMediaType:AVMediaTypeAudio];
    if (state == AVAuthorizationStatusAuthorized) return @"authorized";
    if (state == AVAuthorizationStatusNotDetermined) return @"not-requested";
    if (state == AVAuthorizationStatusDenied) return @"denied";
    if (state == AVAuthorizationStatusRestricted) return @"restricted";
    return @"unknown";
}

'''

def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def runtime(app: Path) -> Path:
    for folder in (app/'Contents/Resources/CompanionRuntime', app/'Contents/Resources'):
        if all((folder/n).is_file() for n in (*PINNED_MODULES, 'bboy_companion.py')):
            return folder
    raise ValueError('STOP: exact FM805 Companion runtime not found')

def git_blob_sha1(data: bytes) -> str:
    h = hashlib.sha1()
    h.update(b'blob ' + str(len(data)).encode('ascii') + b'\x00' + data)
    return h.hexdigest()


def load_native_source(app: Path) -> tuple[str, str]:
    """Prefer bundled native source; otherwise use pinned GitHub ancestor.

    A missing source file is *normal* for some previously installed apps.
    No source is downloaded, edited in place or taken from arbitrary paths.
    """
    bundled = app/'Contents/Resources/BBoyNativeHost.m'
    if bundled.is_file() and not bundled.is_symlink():
        source = bundled.read_text(encoding='utf-8')
        patch_native(source)  # only known launcher layouts are accepted
        return source, 'existing application source'
    archived = ARCHIVED_NATIVE
    if not archived.is_file() or archived.is_symlink():
        raise ValueError('STOP: native launcher source is not bundled and pinned GitHub source is absent: '
                         + str(archived))
    data = archived.read_bytes()
    got = git_blob_sha1(data)
    if got != ARCHIVED_BLOB_SHA1:
        raise ValueError('STOP: archived GitHub native launcher source fingerprint differs; '
                         f'expected {ARCHIVED_BLOB_SHA1}, got {got}')
    source = data.decode('utf-8')
    patch_native(source)  # exact launch gate still enforced
    return source, 'pinned archived native host'


def patch_native(source: str) -> str:
    """Remove mandatory launch-time mic check; preserve unrelated native host.

    Enforces exactly one old permission gate; refuses unfamiliar host layouts.
    Audio recording is NOT granted any permissions by this patch.
    """
    a = source.find('static NSString *BBMicAccess(void) {')
    b = source.find('static BOOL BBRun(', a)
    if a < 0 or b < a or source.count('static NSString *BBMicAccess(void) {') != 1:
        raise ValueError('STOP: unrecognised native microphone helper')
    original_helper = source[a:b]
    if ('authorizationStatusForMediaType' not in original_helper or
        'requestAccessForMediaType' not in original_helper):
        raise ValueError('STOP: original microphone helper changed; refusing unattended patch')
    source = source[:a] + MIC_READ_ONLY + source[b:]
    anchor = 'NSString *permission = BBMicAccess();'
    if source.count(anchor) != 1:
        raise ValueError('STOP: native launcher permission call not unique')
    start = source.index(anchor)
    end = source.find('NSString *resources =', start)
    if end < 0:
        raise ValueError('STOP: native launcher resources anchor not found')
    gate = source[start:end]
    if (gate.count('Microphone access required') != 1 or
        gate.count('return 3;') != 1 or 'BBShowMessage' not in gate):
        raise ValueError('STOP: unexpected microphone launch gate; no changes made')
    source = source[:start] + '''NSString *permission = BBMicAccess();
        // Microphone denial must not block project, sample, MIDI or backup tools.
        // The native permission status remains visible to the record diagnostics.
        ''' + source[end:]
    # The older verified native host assumes Python modules live at the top
    # level of Contents/Resources. Later installs often use CompanionRuntime/.
    # Choose whichever actually contains the app, without altering its files.
    root_anchor = 'NSString *resources = [[NSBundle mainBundle] resourcePath];'
    if source.count(root_anchor) != 1:
        raise ValueError('STOP: native launcher resource path anchor not unique')
    source = source.replace(root_anchor, root_anchor + '''
        NSString *runtimeDir = [resources stringByAppendingPathComponent:@"CompanionRuntime"];
        if ([[NSFileManager defaultManager] fileExistsAtPath:
             [runtimeDir stringByAppendingPathComponent:@"bboy_companion.py"]]) {
            resources = runtimeDir;
        }''', 1)
    if ('requestAccessForMediaType' in source or
        'Microphone access required' in source or
        source.count('NSString *permission = BBMicAccess();') != 1 or
        'env[@"BBOY_NATIVE_MIC_STATUS"] = permission;' not in source):
        raise ValueError('STOP: mic-safe patch postconditions failed')
    return source

def inspect(app: Path) -> tuple[dict, Path, Path, bytes]:
    if not app.is_dir() or app.is_symlink() or app.name != SOURCE_NAME:
        raise ValueError('STOP: expected installed '+SOURCE_NAME)
    info_path = app/'Contents/Info.plist'
    with info_path.open('rb') as fh:
        info = plistlib.load(fh)
    ident = info.get('CFBundleIdentifier')
    exe_name = info.get('CFBundleExecutable')
    if not isinstance(ident, str) or not ident.endswith('.provisioner1442'):
        raise ValueError('STOP: not the expected 0.14.42 provisioning app bundle')
    if not isinstance(exe_name, str) or not exe_name or Path(exe_name).name != exe_name:
        raise ValueError('STOP: invalid native executable name')
    if not info.get('NSMicrophoneUsageDescription'):
        raise ValueError('STOP: native microphone usage string absent; preserve recording capability')
    exe = app/'Contents/MacOS'/exe_name
    if not exe.is_file():
        raise ValueError('STOP: installed native launcher executable missing or broken: '+str(exe))
    # A signed app may package a native symlink. We only READ its architectures;
    # the new clone gets a freshly compiled *regular* executable.
    source, origin = load_native_source(app)
    rt = runtime(app)
    main = (rt/'bboy_companion.py').read_text(encoding='utf-8')
    if main.count(TITLE_42) != 1:
        raise ValueError('STOP: expected FM805 0.14.42 app title not found')
    for name, expected in PINNED_MODULES.items():
        file = rt/name
        if file.is_symlink() or digest(file) != expected:
            raise ValueError('STOP: FM805 feature module changed: '+name+'; leave original untouched')
    patched = patch_native(source).encode('utf-8')
    return info, exe, origin, patched

def _run(argv: list[str], *, timeout: int = 90):
    cmd = subprocess.run(argv, text=True, capture_output=True, timeout=timeout)
    if cmd.returncode:
        raise RuntimeError('STOP: '+(' '.join(argv[:3]))+': '+(cmd.stderr or cmd.stdout).strip()[-1800:])
    return cmd.stdout.strip()

def macos_sdk() -> Path:
    """Locate real developer headers; never fall back to runtime frameworks.

    Some CLT clang builds have no default SDKROOT and will fail on
    <AppKit/AppKit.h> despite successful `xcrun --find clang`.
    """
    if sys.platform != 'darwin':
        raise RuntimeError('STOP: macOS SDK lookup requires a Mac')
    try:
        raw = _run(['/usr/bin/xcrun', '--sdk', 'macosx', '--show-sdk-path'])
    except (OSError, RuntimeError) as exc:
        raise RuntimeError(
            'STOP: Cannot locate the macOS SDK through xcrun. '
            'Run `xcode-select --install` if Command Line Tools are absent, '
            'or select a complete installed Xcode developer directory. '
            'The source app was not modified. Detail: ' + str(exc)
        ) from exc
    sdk = Path(raw)
    appkit = sdk / 'System/Library/Frameworks/AppKit.framework/Headers/AppKit.h'
    foundation = sdk / 'System/Library/Frameworks/Foundation.framework/Headers/Foundation.h'
    if not sdk.is_dir() or not appkit.is_file() or not foundation.is_file():
        raise RuntimeError(
            'STOP: macOS SDK lacks AppKit/Foundation developer headers: '
            + str(sdk) + '. Run `xcode-select --install` to install/update '
            'Command Line Tools, or choose a complete Xcode installation. '
            'No installed Companion was modified.'
        )
    return sdk


def native_compile_command(compiler: str, sdk: Path, archs: list[str], app: Path, exe: Path) -> list[str]:
    """Build one multi-architecture native launcher using the chosen SDK."""
    if not archs or any(a not in ('arm64', 'x86_64') for a in archs) or len(archs) != len(set(archs)):
        raise ValueError('STOP: unsupported or duplicate launcher architecture: ' + repr(archs))
    command = [compiler, '-isysroot', str(sdk)]
    for arch in archs:
        command.extend(['-arch', arch])
    command += [
        '-fobjc-arc', '-fblocks', '-O2',
        '-framework', 'AppKit', '-framework', 'Foundation',
        '-framework', 'AVFoundation', '-o', str(exe),
        str(app/'Contents/Resources/BBoyNativeHost.m'),
    ]
    return command


def compile_native(app: Path, original: Path, exe: Path):
    if sys.platform != 'darwin':
        raise RuntimeError('STOP: native app compilation must run on macOS')
    # Validate headers before even attempting clang. Restrict changes to the
    # temporary clone; the signed original remains available.
    sdk = macos_sdk()
    archs = _run(['/usr/bin/lipo', '-archs', str(original)]).split()
    compiler = _run(['/usr/bin/xcrun', '--sdk', 'macosx', '--find', 'clang'])
    cmd = native_compile_command(compiler, sdk, archs, app, exe)
    _run(cmd, timeout=180)
    actual = _run(['/usr/bin/lipo', '-archs', str(exe)]).split()
    if set(actual) != set(archs):
        raise RuntimeError('STOP: new host architecture differs from old host')
    exe.chmod(exe.stat().st_mode | 0o111)

def install(src: Path, dst: Path, updates: bytes, original_exe: Path):
    if dst.exists() or dst.is_symlink():
        raise FileExistsError('STOP: target already exists; no overwrite: '+str(dst))
    dst.parent.mkdir(parents=True,exist_ok=True)
    workspace = Path(tempfile.mkdtemp(prefix='.bboy-micsafe-',dir=dst.parent))
    clone = workspace/dst.name
    try:
        shutil.copytree(src,clone,symlinks=True)
        info_path = clone/'Contents/Info.plist'
        with info_path.open('rb') as fh: info=plistlib.load(fh)
        info['CFBundleIdentifier'] += '.micsafe1442'
        info['CFBundleName']='B-Boy FM805 Mic-Safe Lab'
        info['CFBundleDisplayName']='B-Boy Companion FM805 Mic-Safe Lab'
        with info_path.open('wb') as fh: plistlib.dump(info,fh)
        new_native=clone/'Contents/Resources/BBoyNativeHost.m'
        if new_native.is_symlink():
            # Only detach a symlink in the temporary clone, never its target.
            new_native.unlink()
        new_native.write_bytes(updates)
        exe=clone/'Contents/MacOS'/info['CFBundleExecutable']
        if exe.is_symlink():
            exe.unlink()  # never compile through a symlink to the original
        compile_native(clone,original_exe,exe)
        entitlements=clone/'Contents/Resources/AudioInput.entitlements'
        sign=['/usr/bin/codesign','--force','--deep','--sign','-']
        if entitlements.is_file() and not entitlements.is_symlink():
            sign+=['--entitlements',str(entitlements)]
        sign.append(str(clone))
        _run(sign)
        _run(['/usr/bin/codesign','--verify','--deep','--strict','--verbose=2',str(clone)])
        if new_native.read_bytes()!=updates:
            raise ValueError('STOP: repaired native source changed during signing')
        for name,expected in PINNED_MODULES.items():
            if digest(runtime(clone)/name)!=expected:
                raise ValueError('STOP: Python feature module altered: '+name)
        os.rename(clone,dst)
    finally:
        shutil.rmtree(workspace,ignore_errors=True)

def main() -> int:
    ap=argparse.ArgumentParser(description=__doc__)
    g=ap.add_mutually_exclusive_group(required=True)
    g.add_argument('--check',action='store_true')
    g.add_argument('--install',action='store_true')
    ap.add_argument('--source-app',type=Path,default=SOURCE)
    ap.add_argument('--destination-app',type=Path,default=TARGET)
    args=ap.parse_args()
    try:
        src=args.source_app.expanduser()
        dst=args.destination_app.expanduser()
        info, exe, native_origin, patched=inspect(src)
        print('PASS: exact 0.14.42 FM805 Python modules verified')
        print('NATIVE SOURCE:', native_origin)
        print('PASS: native launcher mic startup gate identified and removed in proposed source')
        print('Original app and all recording/MIDI/sample/project Python modules remain unchanged')
        if args.check:
            # Unlike prior versions, --check verifies the selected SDK and
            # native architecture before the user attempts --install.
            if sys.platform == 'darwin':
                sdk = macos_sdk()
                archs = _run(['/usr/bin/lipo', '-archs', str(exe)]).split()
                compiler = _run(['/usr/bin/xcrun', '--sdk', 'macosx', '--find', 'clang'])
                native_compile_command(compiler, sdk, archs, src, exe)
                print('PASS: macOS SDK/AppKit headers:',sdk)
                print('PASS: original launcher architectures:',', '.join(archs))
            print('CHECK ONLY: would create',dst)
        else:
            install(src,dst,patched,exe)
            print('INSTALLED:',dst)
            print('Microphone status is checked, but denial no longer blocks startup.')
            print('Recording still requires macOS microphone approval; no privacy overrides made.')
        return 0
    except Exception as exc:
        print('STOP:',str(exc),file=sys.stderr)
        return 2

if __name__=='__main__':
    sys.exit(main())
