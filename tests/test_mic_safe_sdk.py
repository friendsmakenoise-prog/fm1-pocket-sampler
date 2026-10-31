"""FIX4 regression tests: explicit SDK root and early missing-header STOP."""
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

SCRIPT=Path(__file__).resolve().parents[1]/'scripts/install-companion-fm805-micsafe.py'
spec=importlib.util.spec_from_file_location('mic_safe_sdk_installer', SCRIPT)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class MacSDKTests(TestCase):
    def make_sdk(self, path):
        sdk=path/'SDKs/MacOSX.sdk'
        for f in ('AppKit','Foundation'):
            hdr=sdk/f'System/Library/Frameworks/{f}.framework/Headers/{f}.h'
            hdr.parent.mkdir(parents=True,exist_ok=True)
            hdr.write_text('// test header')
        return sdk

    def test_sdk_lookup_requires_complete_headers(self):
        with TemporaryDirectory() as t:
            sdk=self.make_sdk(Path(t))
            with mock.patch.object(m.sys,'platform','darwin'), mock.patch.object(m,'_run',return_value=str(sdk)) as call:
                self.assertEqual(m.macos_sdk(),sdk)
                call.assert_called_once_with(['/usr/bin/xcrun','--sdk','macosx','--show-sdk-path'])

    def test_missing_sdk_fails_with_actionable_message(self):
        with TemporaryDirectory() as t:
            with mock.patch.object(m.sys,'platform','darwin'), mock.patch.object(m,'_run',return_value=str(Path(t)/'no-sdk')):
                with self.assertRaisesRegex(RuntimeError,'lacks AppKit/Foundation developer headers'):
                    m.macos_sdk()

    def test_missing_appkit_fails_before_compiler(self):
        with TemporaryDirectory() as t:
            sdk=self.make_sdk(Path(t))
            (sdk/'System/Library/Frameworks/AppKit.framework/Headers/AppKit.h').unlink()
            with mock.patch.object(m.sys,'platform','darwin'), mock.patch.object(m,'_run',return_value=str(sdk)):
                with self.assertRaisesRegex(RuntimeError,'AppKit/Foundation'):
                    m.macos_sdk()

    def test_xcrun_failure_is_not_silently_ignored(self):
        with mock.patch.object(m.sys,'platform','darwin'), mock.patch.object(m,'_run',side_effect=RuntimeError('not found')):
            with self.assertRaisesRegex(RuntimeError,'Cannot locate the macOS SDK'):
                m.macos_sdk()

    def test_compiler_explicitly_receives_sdk(self):
        with TemporaryDirectory() as t:
            sdk=self.make_sdk(Path(t)); app=Path(t)/'Demo.app'; exe=app/'Contents/MacOS/Demo'
            cmd=m.native_compile_command('/Library/Developer/CommandLineTools/usr/bin/clang',sdk,['arm64','x86_64'],app,exe)
            self.assertEqual(cmd[0:3],['/Library/Developer/CommandLineTools/usr/bin/clang','-isysroot',str(sdk)])
            self.assertEqual(cmd.count('-arch'),2)
            self.assertIn('AppKit',cmd)
            self.assertIn('AVFoundation',cmd)
            self.assertEqual(cmd[-1],str(app/'Contents/Resources/BBoyNativeHost.m'))

    def test_rejects_unrecognised_architectures(self):
        with TemporaryDirectory() as t:
            sdk=self.make_sdk(Path(t))
            for archs in ([],['i386'],['arm64','arm64']):
                with self.assertRaisesRegex(ValueError,'launcher architecture'):
                    m.native_compile_command('clang',sdk,archs,Path(t),Path(t)/'launcher')

    def test_compile_native_uses_sdk_and_preserves_arch(self):
        with TemporaryDirectory() as t:
            base=Path(t); sdk=self.make_sdk(base)
            app=base/'Demo.app';exe=app/'Contents/MacOS/Demo';exe.parent.mkdir(parents=True)
            exe.write_bytes(b'old')
            cmd_list=[]
            def fake_run(cmd,*,timeout=90):
                cmd_list.append(cmd)
                if cmd[:2]==['/usr/bin/lipo','-archs']:
                    return 'arm64' if cmd[-1]==str(exe) else 'arm64'
                if cmd[:3]==['/usr/bin/xcrun','--sdk','macosx']:
                    return '/fake/clang'
                if cmd[0]=='/fake/clang':
                    self.assertEqual(cmd[1:3],['-isysroot',str(sdk)])
                    return ''
                raise AssertionError(cmd)
            with mock.patch.object(m.sys,'platform','darwin'),mock.patch.object(m,'macos_sdk',return_value=sdk),mock.patch.object(m,'_run',side_effect=fake_run):
                m.compile_native(app,exe,exe)
            self.assertTrue(any(cmd[0]=='/fake/clang' for cmd in cmd_list))

if __name__=='__main__':
    import unittest;unittest.main()
