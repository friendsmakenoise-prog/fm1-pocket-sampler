"""Tests for architecture-aware NumPy repair and atomic private install."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import bboy_record as r


def write_mock_audio(stage:Path,broken:bool=False):
    np=stage/'numpy';(np/'_core').mkdir(parents=True)
    if broken:
        (np/'__init__.py').write_text('raise ImportError("mach-o incompatible architecture (have arm64, need x86_64)")')
    else:
        (np/'__init__.py').write_text("__version__='2.test'\n")
    (np/'_core'/'__init__.py').write_text('')
    (np/'_core'/'_multiarray_umath.py').write_text('')
    (stage/'sounddevice.py').write_text("__version__='test'\ndef query_devices(): return [{'name':'EVO 4','max_input_channels':4}]\n")
    (stage/'cffi.py').write_text('')

class AudioFix123Tests(unittest.TestCase):
    def test_clean_probe_uses_only_private_numpy(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)/'site-packages';folder.mkdir()
            write_mock_audio(folder)
            data=r.probe_audio_install(sys.executable,folder)
            self.assertEqual(data['numpy'],'2.test')
            self.assertEqual(data['inputs'][0]['name'],'EVO 4')
            self.assertTrue(Path(data['numpy_file']).is_relative_to(folder))

    def test_wrong_arch_is_rejected_from_child(self):
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)/'site-packages';folder.mkdir()
            write_mock_audio(folder,True)
            with self.assertRaisesRegex(RuntimeError,'incompatible architecture'):
                r.probe_audio_install(sys.executable,folder)

    def test_setup_can_repair_without_touching_global_site(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'site-packages';target.mkdir()
            (target/'old_marker').write_text('old')
            class P:
                returncode=0
                stdout='Mock wheel install succeeded'
                stderr=''
            seen=[]
            def pip_stub(cmd,**kw):
                seen.append(cmd)
                stage=Path(cmd[cmd.index('--target')+1])
                write_mock_audio(stage)
                return P()
            msg=r.install_audio_support(target_dir=target,runner=pip_stub)
            self.assertEqual(len(seen),1)
            self.assertFalse((target/'old_marker').exists())
            self.assertTrue((target/'numpy'/'__init__.py').exists())
            self.assertFalse((target.parent/'site-packages.previous').exists())
            self.assertIn('VERIFIED',msg)

    def test_probe_failure_keeps_previous_install(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'site-packages';target.mkdir()
            (target/'old_marker').write_text('keep')
            class P:
                returncode=0
                stdout='Installed'
                stderr=''
            def bad_pip(cmd,**kw):
                write_mock_audio(Path(cmd[cmd.index('--target')+1]),True)
                return P()
            with self.assertRaisesRegex(RuntimeError,'incompatible architecture'):
                r.install_audio_support(target_dir=target,runner=bad_pip)
            self.assertTrue((target/'old_marker').exists())

    def test_installer_includes_native_numpy_and_only_binary(self):
        text=Path(r.__file__).read_text()
        self.assertIn("'numpy','sounddevice','cffi'",text)
        self.assertIn("'--only-binary=:all:'",text)
        self.assertIn("'-I'",text)
        self.assertIn('Close and reopen Companion',text)

    def test_app_resource_mirrored(self):
        folder=Path(r.__file__).parent
        for name in ('bboy_record.py','bboy_recordui.py','bboy_companion.py'):
            self.assertTrue((folder/name).is_file())
            installer=(folder.parent.parent/'MacOS'/'InstallBBoyCompanion').read_text()
            self.assertIn('CompanionRuntime/.',installer)

if __name__=='__main__': unittest.main()
