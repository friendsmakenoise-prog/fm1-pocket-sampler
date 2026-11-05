"""Offline simulation of FM812 full-Companion clone. NEVER accesses a device."""
from __future__ import annotations
import importlib.util
import hashlib
import json
from pathlib import Path
import plistlib
import tempfile
import unittest
from unittest.mock import patch

inst_hash = '65266c4c7d6848cc74ddd466b459a75d687ebd9da593fda6f13985565df1d917'
ROOT = Path(__file__).resolve().parents[2]
MOD = ROOT / 'scripts/install_beta123_fm812_companion.py'
spec = importlib.util.spec_from_file_location('fm812_companion_installer', MOD)
inst = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inst)


def test_source():
    return {
        'bboy_beta120_banks.py': (
            "import bboy_dx7_patch_prep as patches\n"
            "class BankTransferTab:\n"
            "    def __init__(self):\n"
            "        ttk.Separator(dx).pack(fill='x', pady=(8, 10))\n"
            "    def read_dx7_base(self): pass\n"
            "    def send_dx7(self): pass\n"
            "    def probe(self): return 'FM-1_811'\n"),
        'beta100_sample_swap.py': (
            "IDENTITY='FM-1_811'\n"
            "def send(*args, **kwargs): return IDENTITY\n"),
        'beta101_recovery.py': (
            "IDENTITY='FM-1_811'\n"
            "def recover(*args, **kwargs): return IDENTITY\n"),
        'beta110_dx7_swap.py': (
            "IDENTITY = 'FM-1_811'\n"
            "expected_previous_bank = None\n"
            "def send(filename):\n"
            "    expected_previous_bank = patches.verify_prepared(Path(filename), data)\n"
            "def snapshot_current(*args, **kwargs): return IDENTITY\n"),
    }


class InstallerTests(unittest.TestCase):
    def fixture(self, top):
        original = top / 'B-Boy Companion Beta 1.2.2 DX7 Patches.app'
        native = original/'Contents/MacOS/Host'
        native.parent.mkdir(parents=True)
        native.write_bytes(b'ORIGINAL NATIVE HOST')
        with (original/'Contents/Info.plist').open('wb') as f:
            plistlib.dump({'CFBundleIdentifier':'org.bboy.full.beta122',
                           'CFBundleExecutable':'Host'}, f)
        runtime = original/'Contents/Resources/CompanionRuntime'
        runtime.mkdir(parents=True)
        (runtime/'bboy_companion.py').write_text(
            '# BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER\n')
        (runtime/'bboy_dx7_patch_prep.py').write_text('# offline module remains unchanged\n')
        (runtime/'bboy_dx7_wire.py').write_text('# original FM811 wire module\n')
        self.seed=top/'bass_seed.bin'
        self.seed.write_bytes(bytes(1550))
        self.seed.with_name('Bass10_Seed_Report.json').write_text(json.dumps({'firmware_source_sha256':inst_hash,'bass_seed_bytes':1550,'voices':10,'device_access':False,'flash_approved':False,'bass_seed_sha256':hashlib.sha256(self.seed.read_bytes()).hexdigest()}))
        for name, source in test_source().items():
            (runtime/name).write_text(source)
        return original, runtime

    def test_check_and_install_cloned_companion(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source, rt = self.fixture(root)
            target = root/'B-Boy Companion Beta 1.2.3 FM812 NOR Only.app'
            with patch.object(inst,'SEED',self.seed):
                src, dest, info, changes = inst.inspect(source, target)
            self.assertEqual(src, source)
            self.assertTrue(all('FM-1_812' in v and 'FM-1_811' not in v
                                for v in changes.values()))
            self.assertIn("IDENTITY='FM-1_811'",
                          (rt/'beta100_sample_swap.py').read_text())
            with patch.object(inst, 'sign'), patch.object(inst,'SEED',self.seed):
                self.assertEqual(inst.install(src, dest, info, changes), target)
            self.assertEqual((target/'Contents/MacOS/Host').read_bytes(),
                             b'ORIGINAL NATIVE HOST')
            self.assertEqual((source/'Contents/MacOS/Host').read_bytes(),
                             b'ORIGINAL NATIVE HOST')
            self.assertEqual((rt/'beta110_dx7_swap.py').read_text(),
                             test_source()['beta110_dx7_swap.py'])
            self.assertIn("IDENTITY = 'FM-1_812'",
                          (inst.runtime(target)/'beta110_dx7_swap.py').read_text())
            with (target/'Contents/Info.plist').open('rb') as f:
                self.assertTrue(plistlib.load(f)['CFBundleIdentifier'].endswith(inst.SUFFIX))
            self.assertTrue((inst.runtime(target)/'bboy_dx7_wire_legacy.py').is_file())
            self.assertTrue((inst.runtime(target)/'bboy_beta123_bass_bank.py').is_file())
            self.assertEqual((inst.runtime(target)/'BBOY_Bass10_seed.bin').read_bytes(),bytes(1550))
            self.assertIn('import bboy_beta123_bass_ui as bass_ui',
                          (inst.runtime(target)/'bboy_beta120_banks.py').read_text())
            self.assertIn("prepared_bass_bank.bin",
                          (inst.runtime(target)/'beta110_dx7_swap.py').read_text())
            with patch.object(inst,'SEED',self.seed):
                with self.assertRaisesRegex(RuntimeError, 'destination must be a new'):
                    inst.inspect(source, target)

    def test_refuse_unexpected_ui(self):
        with tempfile.TemporaryDirectory() as d:
            source, runtime = self.fixture(Path(d))
            (runtime/'bboy_beta120_banks.py').write_text('class BankTransferTab: pass\n')
            with self.assertRaisesRegex(RuntimeError, 'expected FM811'):
                inst.inspect(source, Path(d)/'FM812.app')

    def test_refuse_missing_provenance_guard(self):
        with tempfile.TemporaryDirectory() as d:
            source, runtime = self.fixture(Path(d))
            (runtime/'beta110_dx7_swap.py').write_text(
                "IDENTITY = 'FM-1_811'\ndef snapshot_current(): pass\n")
            with self.assertRaisesRegex(RuntimeError, 'stale-bank protection'):
                inst.inspect(source, Path(d)/'FM812.app')


if __name__ == '__main__':
    unittest.main()
