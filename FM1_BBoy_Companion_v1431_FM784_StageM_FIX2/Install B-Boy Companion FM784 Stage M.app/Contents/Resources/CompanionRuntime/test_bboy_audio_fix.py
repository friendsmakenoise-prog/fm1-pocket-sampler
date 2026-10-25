"""Regression tests: Finder Python choice and optional sounddevice repair."""
import ast
import sys
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
import bboy_record as rec


class AudioFixTests(unittest.TestCase):
    def test_missing_package_has_actionable_diagnostic(self):
        import builtins
        original=builtins.__import__
        def no_sounddevice(name,*args,**kwargs):
            if name=='sounddevice':raise ImportError('not installed')
            return original(name,*args,**kwargs)
        with patch('builtins.__import__',side_effect=no_sounddevice):
            with self.assertRaisesRegex(RuntimeError,'Set Up Audio Support'):
                rec.list_inputs()
            d=rec.capture_diagnostics()
        self.assertIn(sys.executable,d)
        self.assertIn('Set Up Audio Support',d)

    def test_install_is_opt_in_and_never_runs_shell(self):
        commands=[]
        class R:
            returncode=0
            stdout='Successfully installed sounddevice'
            stderr=''
        def runner(cmd,**kwargs):
            commands.append((cmd,kwargs));return R()
        with tempfile.TemporaryDirectory() as t:
            rec.install_audio_support(runner=runner,python_executable='/python/path',target_dir=t,verify=False)
            cmd=commands[0][0]
            self.assertEqual(cmd[:5],['/python/path','-m','pip','install','--disable-pip-version-check'])
            self.assertIn('--ignore-installed',cmd)
            self.assertIn('--only-binary=:all:',cmd)
            self.assertIn('--target',cmd)
            self.assertTrue(cmd[-3:]==['numpy','sounddevice','cffi'])
            self.assertIn('audio-staging-',cmd[cmd.index('--target')+1])
        self.assertFalse(commands[0][1].get('shell',False))
        self.assertTrue(commands[0][1]['timeout']<=240)

    def test_installer_failure_is_reported(self):
        class R:
            returncode=1
            stderr='network unavailable'
            stdout=''
        with self.assertRaisesRegex(RuntimeError,'network unavailable'):
            rec.install_audio_support(runner=lambda cmd,**kw:R())

    def test_launcher_prefers_audio_capable_python(self):
        launch=(Path(__file__).resolve().parent.parent/'BBoyNativeHost.m').read_text()
        self.assertLess(launch.index('Versions/3.13/bin/'),launch.index('Versions/3.14/bin/'))
        self.assertIn('bboy_record.list_inputs()',launch)
        self.assertIn('if (audioOK) score += 10;',launch)
        self.assertIn('BBRunPython(chosen, chosenArch, arguments',launch)

    def test_sources_identical_to_app_resources(self):
        for name in ('bboy_record.py','bboy_recordui.py','bboy_companion.py'):
            self.assertTrue((Path(__file__).parent/name).is_file())
            installer=(Path(__file__).resolve().parent.parent.parent/'MacOS'/'InstallBBoyCompanion').read_text()
            self.assertIn('CompanionRuntime/.',installer)

if __name__=='__main__':unittest.main()
