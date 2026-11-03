#!/usr/bin/env python3
"""Clone COMPLETE installed B-Boy Companion and add Beta 1.2.0 Bank Transfer tab.

Unlike earlier standalone Beta panels, this modifies a separate clone of the
actual full app's runtime. The source app, user samples, macOS privacy database,
firmware, connected MIDI device and project data are NOT modified.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
APP_BASE = Path.home() / 'Applications'
SOURCES = (
    'B-Boy Companion FM805 Library-Safe Lab.app',
    'B-Boy Companion FM805 Mic-Safe Lab.app',
    'B-Boy Companion FM805 Provisioner Lab.app',
    'B-Boy Companion FM803-804 Project Lab.app',
)
TARGET = APP_BASE / 'B-Boy Companion Beta 1.2.0.app'
BUNDLE_ID_SUFFIX = '.beta120.banks'
FEATURES = (
    'bboy_beta120_banks.py',
    'beta100_sample_swap.py',
    'beta101_recovery.py',
    'beta110_dx7_swap.py',
)
NEW_DEPS = (
    'bboy_dx7_wire.py',
    'bboy_onecopy_wire.py',
    'bboy_swap_staging.py',
)
APP_REQUIRED = (
    'bboy_companion.py', 'bboy_usb.py', 'bboy_audio.py',
    'bboy_banklibrary.py', 'bboy_drumui.py', 'bboy_recordui.py',
    'bboy_projectui.py', 'bboy_storageui.py', 'bboy_fwui13.py',
)
MARKER = 'BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER'


def require(condition, reason):
    if not condition:
        raise RuntimeError('STOP BETA 1.2.0: ' + reason)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_source():
    for name in SOURCES:
        path = APP_BASE / name
        if path.is_dir() and not path.is_symlink():
            return path
    raise RuntimeError('No known full Companion app in ~/Applications. '
                       'Pass --source-app with its exact path; no app was changed.')


def runtime(app):
    resources = app / 'Contents' / 'Resources'
    for path in (resources / 'CompanionRuntime', resources):
        if all((path / name).is_file() for name in APP_REQUIRED):
            return path
    raise RuntimeError('Expected full B-Boy Companion runtime is missing.')


def patch_main(original: str) -> bytes:
    require(MARKER not in original, 'Beta 1.2.0 already integrated; refusing duplicate UI hooks')
    before = ast.parse(original, 'bboy_companion.py')
    classes = [node for node in before.body if isinstance(node, ast.ClassDef) and node.name == 'Companion']
    require(len(classes) == 1, 'Expected exactly one existing Companion class')
    methods = {node.name for node in classes[0].body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
    require({'__init__', '_build_ui', 'prepare', 'build_bank', 'close'}.issubset(methods),
            'Full Companion sampler/recording contract has changed')
    require('self.tabs=ttk.Notebook(root)' in original and
            'self.sample_frame=ttk.Frame(self.tabs)' in original,
            'Existing main Notebook or sampler frame changed')
    require('from bboy_beta120_banks import BankTransferTab' not in original,
            'Bank Transfer already imported')

    # Preserve the complete original source; only add one import and two UI hooks.
    import_anchor = 'import bboy_banklibrary as banklibrary\n'
    require(original.count(import_anchor) == 1, 'Full Companion bank library import changed')
    source = original.replace(import_anchor,
        import_anchor + 'from bboy_beta120_banks import BankTransferTab  # ' + MARKER + '\n', 1)
    lines = source.splitlines(keepends=True)
    targets = [i for i, line in enumerate(lines)
               if 'self.tabs.add(self.firmware_tab.frame' in line and
               'Build & Install' in line]
    require(len(targets) == 1, 'Could not locate existing Build & Install tab for insertion')
    i = targets[0]
    indent = lines[i][:len(lines[i])-len(lines[i].lstrip())]
    hook = (indent + 'self.bank_transfer = BankTransferTab(self.tabs, root, self)\n' +
            indent + "self.tabs.add(self.bank_transfer.frame, text='  Bank Transfer  ')\n")
    lines.insert(i + 1, hook)
    source = ''.join(lines)
    # The shortcut is executed later, after bank_transfer is constructed.
    button_anchor = "        self.prepare_button.pack(side='left',padx=(0,9))\n"
    require(source.count(button_anchor) == 1,
            'Expected existing Sampler Prepare button changed; refusing incomplete integration')
    shortcut = ("        ttk.Button(buttons, text='Send prepared slot…', "
                "command=lambda:self.bank_transfer.open_prepared_slot())"
                ".pack(side='left',padx=(0,9))\n")
    source = source.replace(button_anchor, button_anchor + shortcut, 1)
    # An accidental Cmd+Q while a one-copy write is running would interrupt
    # the only physical sample. Guard normal window close, not hard power loss.
    close_anchor = '    def close(self):\n'
    require(source.count(close_anchor) == 1,
            'Expected existing Companion close handler changed')
    close_guard = ("        if getattr(self, 'bank_transfer', None) is not None and self.bank_transfer.running:\n"
                   "            messagebox.showwarning('Bank transfer running',\n"
                   "                'Do not close Companion during a NOR upload or readback.')\n"
                   "            return\n")
    source = source.replace(close_anchor, close_anchor + close_guard, 1)
    after = ast.parse(source, 'bboy_companion.py')
    classes_after = [node for node in after.body if isinstance(node, ast.ClassDef) and node.name == 'Companion']
    require(len(classes_after) == 1 and
            {node.name for node in classes_after[0].body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))} == methods,
            'Original Companion methods changed unexpectedly')
    require(source.count('BankTransferTab(self.tabs, root, self)') == 1 and
            source.count('self.bank_transfer.open_prepared_slot()') == 1,
            'UI integration not unique')
    compile(source, 'bboy_companion.py', 'exec')
    return source.encode('utf-8')


def inspect(source_app):
    src = Path(source_app).expanduser()
    require(src.is_dir() and not src.is_symlink() and src.suffix == '.app',
            'Full Companion app folder not found')
    info_file = src / 'Contents' / 'Info.plist'
    require(info_file.is_file() and not info_file.is_symlink(), 'Source app Info.plist missing')
    with info_file.open('rb') as stream:
        info = plistlib.load(stream)
    bundle = info.get('CFBundleIdentifier')
    exe = info.get('CFBundleExecutable')
    require(isinstance(bundle, str) and bundle and not bundle.endswith(BUNDLE_ID_SUFFIX),
            'Unexpected or already-integrated app bundle identifier')
    require(isinstance(exe, str) and exe and Path(exe).name == exe and
            (src / 'Contents' / 'MacOS' / exe).is_file(), 'Native launcher missing')
    rt = runtime(src)
    script = rt / 'bboy_companion.py'
    require(not script.is_symlink(), 'Main Companion runtime is a symlink')
    modified = patch_main(script.read_text(encoding='utf-8'))
    # The existing identity handshake is kept EXACTLY, not replaced.
    usb = (rt / 'bboy_usb.py').read_text(encoding='utf-8')
    for function in ('def list_ports(', 'def likely_pair(', 'def probe_identity(', 'def _mido('):
        require(function in usb, 'Installed Companion USB module lacks ' + function)
    to_copy = {}
    for filename in FEATURES + NEW_DEPS:
        path = ROOT / 'companion' / filename
        require(path.is_file() and not path.is_symlink(), 'Repo feature file missing: ' + str(path))
        compile(path.read_text(encoding='utf-8'), filename, 'exec')
        # If an installed app already carries the same-named dependency,
        # preserve it only if byte-identical. No silent replacement of legacy modules.
        current = rt / filename
        require(not current.is_symlink(), 'Existing runtime dependency is a symlink: ' + filename)
        if current.exists():
            require(digest(current) == digest(path),
                    'Installed runtime differs from repository file: ' + filename)
        else:
            to_copy[filename] = path
    return src, rt, info, modified, to_copy


def _run(command):
    result = subprocess.run(command, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, timeout=120)
    if result.returncode:
        raise RuntimeError('Signing/verification failed: ' +
                           (result.stderr or result.stdout).strip()[-1600:])


def install(src, target, modified, to_copy):
    target = Path(target).expanduser()
    require(target.suffix == '.app' and not target.exists() and not target.is_symlink(),
            'Destination exists or is not an .app; never overwrite another Companion')
    require(target.parent.is_dir(), 'Destination ~/Applications does not exist')
    temp = Path(tempfile.mkdtemp(prefix='.bboy-beta120-', dir=target.parent))
    staged = temp / target.name
    try:
        shutil.copytree(src, staged, symlinks=True)
        rt = runtime(staged)
        main = rt / 'bboy_companion.py'
        main.write_bytes(modified)
        for name, original in to_copy.items():
            dest = rt / name
            require(not dest.exists() and not dest.is_symlink(),
                    'Feature unexpectedly appeared during cloning: ' + name)
            shutil.copy2(original, dest)
        info_path = staged / 'Contents' / 'Info.plist'
        with info_path.open('rb') as stream:
            info = plistlib.load(stream)
        info['CFBundleIdentifier'] = info['CFBundleIdentifier'] + BUNDLE_ID_SUFFIX
        info['CFBundleName'] = 'B-Boy Companion Beta 1.2.0'
        info['CFBundleDisplayName'] = 'B-Boy Companion Beta 1.2.0'
        with info_path.open('wb') as stream:
            plistlib.dump(info, stream)
        require(main.read_bytes() == modified and
                all((rt / name).read_bytes() == path.read_bytes() for name, path in to_copy.items()),
                'Cloned runtime byte verification failed')
        # Preserve original entitlements including audio-input; macOS grants
        # permissions separately to this new bundle ID as usual.
        if sys.platform == 'darwin':
            entitlements = staged / 'Contents' / 'Resources' / 'AudioInput.entitlements'
            command = ['/usr/bin/codesign', '--force', '--deep', '--sign', '-']
            if entitlements.is_file() and not entitlements.is_symlink():
                command += ['--entitlements', str(entitlements)]
            command += [str(staged)]
            _run(command)
            _run(['/usr/bin/codesign', '--verify', '--deep', '--strict', str(staged)])
        require(not target.exists(), 'Destination unexpectedly appeared during install')
        os.rename(staged, target)
    finally:
        shutil.rmtree(temp, ignore_errors=True)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument('--check', action='store_true')
    actions.add_argument('--install', action='store_true')
    parser.add_argument('--source-app', type=Path, default=None)
    parser.add_argument('--destination-app', type=Path, default=TARGET)
    args = parser.parse_args()
    try:
        src = args.source_app or find_source()
        src, rt, info, modified, new_files = inspect(src)
        print('PASS: full Companion app recognised:', src)
        print('PASS: recording, sample editor, bank library, project sync, USB and firmware modules left intact')
        print('PASS: Bank Transfer integrated into the SAME Companion window + sampler shortcut')
        print('PASS: runtime dependencies validated; FM808 writes still rejected by client')
        print('ADDING:', ', '.join(new_files) or 'no missing dependencies')
        if args.check:
            print('CHECK ONLY. No installed app, USB, firmware or samples changed.')
        else:
            installed = install(src, args.destination_app, modified, new_files)
            print('INSTALLED FULL COMPANION:', installed)
            print('Launch with: open ' + repr(str(installed)))
            print('The original Companion app was NOT modified.')
        return 0
    except Exception as exc:
        print('STOP BETA 1.2.0:', exc, file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
