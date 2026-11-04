"""Beta 1.2.2 macOS full-Companion installer safety, simulated filesystem only."""
import importlib.util
from pathlib import Path
import plistlib
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('beta122_installer', ROOT/'scripts/install_beta122_dx7_patches.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class TestInstaller(unittest.TestCase):
    def make_fixture(self, root):
        src=root/'B-Boy Companion Beta 1.2.0.app'
        rt=src/installer.RUNTIME
        rt.mkdir(parents=True)
        host=src/'Contents/MacOS/B-BoyHost'
        host.parent.mkdir(parents=True)
        host.write_bytes(b'NATIVE HOST UNCHANGED')
        (src/'Contents/Info.plist').write_bytes(plistlib.dumps({
            'CFBundleIdentifier':'org.bboy.companion.beta120',
            'CFBundleExecutable':'B-BoyHost', 'CFBundleName':'B-Boy Companion',
        }))
        (rt/'bboy_companion.py').write_text('# BBOY_BETA_1_2_0_FULL_COMPANION_BANK_TRANSFER\n'
            '# BankTransferTab(self.tabs, root, self)\n')
        (rt/'bboy_beta120_banks.py').write_text('class BankTransferTab:\n'
            '    def send_dx7(self):\n        pass\n')
        (rt/'beta110_dx7_swap.py').write_text('def send(filename: str): pass\n'
            'def _read_bank(a,b): pass\n')
        repo=root/'repo'
        (repo/'companion').mkdir(parents=True)
        for filename in tuple(installer.REPLACEMENTS.values())+installer.ADDITIONS:
            (repo/'companion'/filename).write_text('# New patch code\n')
        return src, repo

    def test_clone_preserves_complete_companion(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); source,repo=self.make_fixture(root)
            dest=root/'B-Boy Companion Beta 1.2.2 DX7 Patches.app'
            before=(source/installer.RUNTIME/'bboy_beta120_banks.py').read_bytes()
            with patch.object(installer,'ROOT',repo),patch.object(installer,'sign'):
                src,target,info=installer.inspect(source,dest)
                self.assertEqual(installer.install(src,target,info),dest)
            self.assertEqual((source/installer.RUNTIME/'bboy_beta120_banks.py').read_bytes(),before)
            self.assertTrue((dest/installer.RUNTIME/'bboy_dx7_patch_prep.py').is_file())
            self.assertEqual((dest/'Contents/MacOS/B-BoyHost').read_bytes(),b'NATIVE HOST UNCHANGED')
            with (dest/'Contents/Info.plist').open('rb') as f:
                self.assertTrue(plistlib.load(f)['CFBundleIdentifier'].endswith(installer.SUFFIX))
            with patch.object(installer,'ROOT',repo):
                with self.assertRaisesRegex(RuntimeError, 'destination already exists'):
                    installer.inspect(source,dest)

    def test_wrong_companion_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); source,repo=self.make_fixture(root)
            (source/installer.RUNTIME/'bboy_companion.py').write_text('# not Beta1.2.0\n')
            with patch.object(installer,'ROOT',repo):
                with self.assertRaisesRegex(RuntimeError, 'Beta 1.2.0'):
                    installer.inspect(source,root/'New.app')


if __name__ == '__main__':unittest.main()
