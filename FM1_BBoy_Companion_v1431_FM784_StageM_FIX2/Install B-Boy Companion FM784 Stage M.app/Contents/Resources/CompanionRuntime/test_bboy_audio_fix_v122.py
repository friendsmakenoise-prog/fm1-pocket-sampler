"""Regression tests: app-private audio install + precise error detection."""
import builtins
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import bboy_record as r

class AudioFix122Tests(unittest.TestCase):
    def test_target_is_version_and_arch_specific(self):
        target=r.audio_dependency_path()
        self.assertIn('B-Boy Companion',str(target))
        self.assertIn('python',target.parent.name)
        self.assertEqual(target.name,'site-packages')

    def test_activate_audio_folder(self):
        import sys
        with tempfile.TemporaryDirectory() as t:
            old=list(sys.path)
            try:
                result=r.activate_audio_dependencies(Path(t))
                self.assertEqual(str(result),t)
                self.assertEqual(sys.path[0],t)
            finally:
                sys.path[:]=old

    def test_nested_missing_dependency_not_mislabelled_as_missing_sd(self):
        orig=builtins.__import__
        def broken(name,*args,**kw):
            if name=='sounddevice':
                e=ModuleNotFoundError("No module named '_cffi_backend'")
                e.name='_cffi_backend'
                raise e
            return orig(name,*args,**kw)
        with patch('builtins.__import__',side_effect=broken):
            with self.assertRaisesRegex(RuntimeError,"_cffi_backend"):
                r._sounddevice()

    def test_setup_never_reports_success_just_from_pip_exit_zero(self):
        class R:
            returncode=0
            stdout='Successfully installed'
            stderr=''
        with tempfile.TemporaryDirectory() as t:
            with patch.object(r,'probe_audio_install',side_effect=RuntimeError('PortAudio device init failed')):
                with self.assertRaisesRegex(RuntimeError,'PortAudio device init failed'):
                    r.install_audio_support(runner=lambda *a,**k:R(),target_dir=t)

    def test_setup_success_requires_real_device_query(self):
        class R:
            returncode=0
            stdout='Successfully installed'
            stderr=''
        good={'architecture':'x86_64','numpy':'2.5.4','inputs':[{'name':'EVO 4','channels':4}]}
        with tempfile.TemporaryDirectory() as t:
            with patch.object(r,'probe_audio_install',return_value=good):
                out=r.install_audio_support(runner=lambda *a,**k:R(),target_dir=t)
        self.assertIn('1 input devices',out)
        self.assertIn('Close and reopen Companion',out)

    def test_ui_does_not_claim_pip_success_without_verification(self):
        ui=(Path(__file__).parent/'bboy_recordui.py').read_text()
        self.assertIn("details=r.install_audio_support()",ui)
        self.assertIn("'setup_done',details",ui)
        self.assertIn('Audio Support Verified',ui)

    def test_copy_diagnostics_available(self):
        text=(Path(__file__).parent/'bboy_recordui.py').read_text()
        self.assertIn('Copy Diagnostics',text)
        self.assertIn('clipboard_append(r.capture_diagnostics())',text)

    def test_launcher_probes_app_runtime(self):
        s=(Path(__file__).resolve().parent.parent/'BBoyNativeHost.m').read_text()
        self.assertIn('env[@"PYTHONPATH"] = resources',s)
        self.assertIn('bboy_record.list_inputs()',s)

if __name__=='__main__':unittest.main()
