"""Beta 1.2.0 full Companion integration / no-flash regression suite."""
from __future__ import annotations
import ast
import importlib.util
import pathlib
import plistlib
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODULE = ROOT / 'scripts' / 'install_beta120_companion.py'
spec = importlib.util.spec_from_file_location('beta120_install', MODULE)
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)

MAIN = '''#!/usr/bin/env python3
from __future__ import annotations
import tkinter as tk
from tkinter import ttk
import bboy_banklibrary as banklibrary
class Companion:
    def __init__(self,root):
        self.root=root
        self.tabs=ttk.Notebook(root)
        self.sample_frame=ttk.Frame(self.tabs)
        self.prepare_button=None
        self.firmware_tab=None
        self.tabs.add(self.firmware_tab.frame,text='  Build & Install  ')
    def _build_ui(self):
        buttons=[]
        self.prepare_button.pack(side='left',padx=(0,9))
    def prepare(self):
        pass
    def build_bank(self):
        pass
    def close(self):
        pass
def main():
    pass
if __name__=='__main__':main()
'''


class Beta120(unittest.TestCase):
    def test_patch_inserts_one_tab_and_same_slot_shortcut(self):
        updated = installer.patch_main(MAIN).decode()
        self.assertEqual(updated.count('BankTransferTab(self.tabs, root, self)'), 1)
        self.assertEqual(updated.count('self.bank_transfer.open_prepared_slot()'), 1)
        self.assertIn('self.tabs.add(self.firmware_tab.frame', updated)
        self.assertIn('def prepare(self):', updated)
        self.assertEqual(updated.count('def main():'), 1)
        self.assertIn('Do not close Companion during a NOR upload', updated)
        self.assertTrue(installer.MARKER in updated)

    def test_unknown_main_refused(self):
        for bad in (MAIN.replace('self.tabs=ttk.Notebook(root)', 'self.tabs=None'),
                    MAIN.replace('Build & Install', 'Firmware Update'),
                    MAIN.replace('self.prepare_button.pack(side=\'left\',padx=(0,9))', 'pass')):
            with self.assertRaisesRegex(RuntimeError, 'STOP BETA 1.2.0'):
                installer.patch_main(bad)

    def test_duplicate_ui_refused(self):
        one = installer.patch_main(MAIN).decode()
        with self.assertRaisesRegex(RuntimeError, 'already integrated'):
            installer.patch_main(one)

    def test_no_loss_of_existing_methods_or_title(self):
        updated = installer.patch_main(MAIN).decode()
        original_methods = [m.name for n in ast.parse(MAIN).body
                            if isinstance(n, ast.ClassDef) for m in n.body
                            if isinstance(m, ast.FunctionDef)]
        changed_methods = [m.name for n in ast.parse(updated).body
                           if isinstance(n, ast.ClassDef) for m in n.body
                           if isinstance(m, ast.FunctionDef)]
        self.assertEqual(original_methods, changed_methods)
        self.assertIn('self.tabs.add(self.firmware_tab.frame', updated)

    def create_mock_app(self, base):
        src = base / 'Existing Full Companion.app'
        rt = src / 'Contents/Resources/CompanionRuntime'
        rt.mkdir(parents=True)
        main = rt / 'bboy_companion.py'
        main.write_text(MAIN)
        for name in installer.APP_REQUIRED:
            if name != main.name:
                (rt / name).write_text(
                    'def list_ports():pass\ndef likely_pair():pass\ndef probe_identity():pass\ndef _mido():pass\n'
                    if name == 'bboy_usb.py' else '# unchanged existing Companion feature\n')
        exe = src / 'Contents/MacOS/CompanionHost'
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b'EXISTING NATIVE HOST')
        info = {'CFBundleIdentifier': 'org.example.bboy.full', 'CFBundleExecutable': 'CompanionHost',
                'CFBundleName': 'Original B-Boy'}
        with (src / 'Contents/Info.plist').open('wb') as f:
            plistlib.dump(info, f)
        return src, rt

    def test_clone_full_app_keeps_original_and_adds_dependencies(self):
        with tempfile.TemporaryDirectory() as d:
            base = pathlib.Path(d)
            src, rt = self.create_mock_app(base)
            original = (rt / 'bboy_companion.py').read_bytes()
            # The real project checkout supplies the three existing protocol modules.
            repo = base / 'repo'
            (repo / 'companion').mkdir(parents=True)
            for name in installer.FEATURES:
                (repo / 'companion' / name).write_bytes((ROOT / 'companion' / name).read_bytes())
            for name in installer.NEW_DEPS:
                (repo / 'companion' / name).write_text('# offline contract mock\n')
            with patch.object(installer, 'ROOT', repo):
                recognised, _, info, patch_blob, to_copy = installer.inspect(src)
                self.assertEqual(recognised, src)
                self.assertIn('bboy_dx7_wire.py', to_copy)
                target = base / 'Beta Full Companion.app'
                installed = installer.install(src, target, patch_blob, to_copy)
                self.assertEqual(installed, target)
                self.assertEqual((rt / 'bboy_companion.py').read_bytes(), original)
                self.assertEqual((src / 'Contents/MacOS/CompanionHost').read_bytes(), b'EXISTING NATIVE HOST')
                clone_rt = installer.runtime(installed)
                self.assertTrue((clone_rt / 'bboy_beta120_banks.py').exists())
                self.assertIn('BankTransferTab(self.tabs, root, self)',
                              (clone_rt / 'bboy_companion.py').read_text())
                with (installed / 'Contents/Info.plist').open('rb') as f:
                    self.assertTrue(plistlib.load(f)['CFBundleIdentifier'].endswith(installer.BUNDLE_ID_SUFFIX))
                self.assertFalse((rt / 'bboy_beta120_banks.py').exists())

    def test_existing_destination_never_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            base = pathlib.Path(d)
            source, rt = self.create_mock_app(base)
            target = base / 'Already Exists.app'
            target.mkdir()
            (target / 'marker').write_text('keep me')
            with self.assertRaisesRegex(RuntimeError, 'Destination exists'):
                installer.install(source, target, installer.patch_main(MAIN), {})
            self.assertEqual((target / 'marker').read_text(), 'keep me')

    def test_ui_is_not_an_independent_app(self):
        tab = (ROOT / 'companion/bboy_beta120_banks.py').read_text()
        self.assertIn('class BankTransferTab:', tab)
        self.assertIn('self.companion.slot', tab)
        self.assertIn('self.companion.destination.get()', tab)
        self.assertNotIn('tk.Tk()', tab)
        self.assertNotIn('root.mainloop()', tab)
        self.assertNotIn('.fwsc', tab)

    def test_client_interfaces_reused(self):
        tab = (ROOT / 'companion/bboy_beta120_banks.py').read_text()
        for expected in ('samples.send(', 'recovery.recover(', 'dx7.send(',
                         'bboy_usb.probe_identity(', 'samples.preview(',
                         'recovery.verified_backup(', 'dx7.inspect_file('):
            self.assertIn(expected, tab)

    def test_clients_reject_fm808_prior_to_mido_open(self):
        sys.path.insert(0, str(ROOT / 'companion'))
        import beta100_sample_swap as sample
        import beta110_dx7_swap as dx
        class FakeUSB:
            @staticmethod
            def list_ports():return types.SimpleNamespace(inputs=('Felucca',), outputs=('Felucca',))
            @staticmethod
            def probe_identity(*args, **kwargs):return 'FM-1_808'
            @staticmethod
            def _mido():raise AssertionError('MIDI should not be opened for FM808')
        usb = FakeUSB()
        fake_wire = types.SimpleNamespace(PFX=b'\x7d\x42\x42\x03', COUNT=2400, BYTES=76800)
        with tempfile.TemporaryDirectory() as d:
            sample_file = pathlib.Path(d)/'A.ulaw'
            sample_file.write_bytes(b'\xff'*76800)
            with patch.object(sample, 'modules', return_value=(fake_wire, usb)):
                with self.assertRaisesRegex(sample.Stop, 'requires firmware FM-1_811'):
                    sample.send('A', sample_file, 'Felucca', 'replace-anyway', 'REPLACE ANYWAY A')
        fake_dx_wire = types.SimpleNamespace(PFX=b'\x7d\x42\x42\x04', SIZE=8192,
                    CHUNKS=256, CHUNK=32, read_bank=lambda path: b'X'*8192)
        with patch.object(dx, '_wire_and_usb', return_value=(fake_dx_wire, usb)):
            with self.assertRaisesRegex(dx.Stop, 'requires FM-1_811'):
                dx.send(pathlib.Path('unused'), 'Felucca', 'REPLACE DX7 BANK')

    def test_no_updater_in_install_scripts(self):
        installer_text = MODULE.read_text()
        self.assertIn('shutil.copytree(src, staged', installer_text)
        self.assertIn('codesign', installer_text)
        self.assertNotIn('m-upgrade', installer_text.lower())
        self.assertNotIn('fl_erase', installer_text)


if __name__ == '__main__':
    unittest.main()
