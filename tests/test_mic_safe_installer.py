"""Fast, non-macOS regression checks for native mic startup fix."""
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main, mock
import hashlib
import plistlib
import zipfile
import sys

SCRIPT=Path(__file__).resolve().parents[1]/'scripts/install-companion-fm805-micsafe.py'
spec=importlib.util.spec_from_file_location('mic_safe_installer',SCRIPT)
m=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

HOST='''#import <AppKit/AppKit.h>
#import <AVFoundation/AVFoundation.h>
#import <Foundation/Foundation.h>
#import <dispatch/dispatch.h>
static NSString *BBMicAccess(void) {
    AVAuthorizationStatus state = [AVCaptureDevice authorizationStatusForMediaType:AVMediaTypeAudio];
    if (state == AVAuthorizationStatusNotDetermined) {
        __block BOOL granted = NO;
        [AVCaptureDevice requestAccessForMediaType:AVMediaTypeAudio completionHandler:^(BOOL allow) { granted = allow; }];
        return granted ? @"authorized" : @"denied";
    }
    if (state == AVAuthorizationStatusAuthorized) return @"authorized";
    return @"denied";
}
static BOOL BBRun(NSString *path) { return YES; }
int main(void) {
    NSString *permission = BBMicAccess();
    if (![permission isEqualToString:@"authorized"]) {
        BBShowMessage(@"Microphone access required",
                      [NSString stringWithFormat:@"macOS reports microphone permission: %@", permission]);
        return 3;
    }
    NSString *resources = [[NSBundle mainBundle] resourcePath];
    NSMutableDictionary *env = [NSMutableDictionary dictionary];
    env[@"BBOY_NATIVE_MIC_STATUS"] = permission;
    return resources.length ? 0 : 4;
}
'''

class TestMicSafe(TestCase):
    def test_native_removes_gate_and_request(self):
        revised=m.patch_native(HOST)
        self.assertIn('not-requested',revised)
        self.assertIn('authorizationStatusForMediaType',revised)
        self.assertNotIn('requestAccessForMediaType',revised)
        self.assertNotIn('Microphone access required',revised)
        self.assertIn('env[@"BBOY_NATIVE_MIC_STATUS"] = permission;',revised)
        self.assertIn('NSString *resources',revised)
        self.assertIn('CompanionRuntime',revised)
        self.assertIn('static BOOL BBRun',revised)
    def test_no_blind_patch_of_foreign_gate(self):
        with self.assertRaisesRegex(ValueError,'launch gate'):
            m.patch_native(HOST.replace('Microphone access required','Unknown dialog'))
    def test_no_blind_patch_of_changed_helper(self):
        with self.assertRaisesRegex(ValueError,'helper changed'):
            m.patch_native(HOST.replace('requestAccessForMediaType','aDifferentAccessCall'))
    def test_idempotence_refusal(self):
        with self.assertRaises(ValueError):m.patch_native(m.patch_native(HOST))
    def test_packaged_module_sha_pins_match_authentic_1442(self):
        fixture=Path(__file__).resolve().parent/'fixtures'/'FM805_python_modules.zip'
        with zipfile.ZipFile(fixture) as z:
            self.assertEqual(set(z.namelist()),set(m.PINNED_MODULES))
            for name,expected in m.PINNED_MODULES.items():
                self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(),expected)
    def make_app(self,base:Path):
        app=base/m.SOURCE_NAME
        res=app/'Contents/Resources'
        rt=res/'CompanionRuntime'
        exe=app/'Contents/MacOS'/'BBoyCompanion'
        rt.mkdir(parents=True)
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b'test-executable')
        (res/'BBoyNativeHost.m').write_text(HOST)
        (res/'AudioInput.entitlements').write_text('entitlements-fixture')
        with (app/'Contents/Info.plist').open('wb') as f:
            plistlib.dump({'CFBundleIdentifier':'org.example.project804.provisioner1442',
              'CFBundleName':'Test','CFBundleExecutable':'BBoyCompanion',
              'NSMicrophoneUsageDescription':'Record when requested'},f)
        with zipfile.ZipFile(Path(__file__).parent/'fixtures'/'FM805_python_modules.zip') as z:
            for name in z.namelist(): (rt/name).write_bytes(z.read(name))
        (rt/'bboy_companion.py').write_text(m.TITLE_42+'\n')
        return app
    def test_check_original_untouched(self):
        with TemporaryDirectory() as t:
            src=self.make_app(Path(t))
            before=hashlib.sha256((src/'Contents/Resources/BBoyNativeHost.m').read_bytes()).digest()
            info,exe,origin,patched=m.inspect(src)
            self.assertIn(b'not-requested',patched)
            self.assertEqual(origin,'existing application source')
            self.assertEqual(before,hashlib.sha256((src/'Contents/Resources/BBoyNativeHost.m').read_bytes()).digest())
            self.assertEqual(info['CFBundleExecutable'],'BBoyCompanion')
    def test_missing_native_source_falls_back_to_exact_git_blob(self):
        with TemporaryDirectory() as t:
            base=Path(t)
            src=self.make_app(base)
            (src/'Contents/Resources/BBoyNativeHost.m').unlink()
            archived=base/'old_native.m'
            archived.write_text(HOST)
            with mock.patch.object(m,'ARCHIVED_NATIVE',archived), \
                 mock.patch.object(m,'ARCHIVED_BLOB_SHA1',m.git_blob_sha1(archived.read_bytes())):
                info,exe,origin,patched=m.inspect(src)
                self.assertEqual(origin,'pinned archived native host')
                self.assertIn(b'CompanionRuntime',patched)
                self.assertIn(b'not-requested',patched)
                self.assertNotIn(b'Microphone access required',patched)
                dst=base/m.TARGET_NAME
                with mock.patch.object(m,'compile_native',side_effect=lambda a,o,e:e.write_bytes(b'mach-o')), \
                     mock.patch.object(m,'_run',return_value=''):
                    m.install(src,dst,patched,exe)
                self.assertTrue((dst/'Contents/Resources/BBoyNativeHost.m').is_file())
                self.assertEqual((dst/'Contents/MacOS/BBoyCompanion').read_bytes(),b'mach-o')
                self.assertFalse((src/'Contents/Resources/BBoyNativeHost.m').exists())

    def test_missing_archive_refuses_without_touching_original(self):
        with TemporaryDirectory() as t:
            base=Path(t);src=self.make_app(base)
            (src/'Contents/Resources/BBoyNativeHost.m').unlink()
            with mock.patch.object(m,'ARCHIVED_NATIVE',base/'missing.m'):
                with self.assertRaisesRegex(ValueError,'pinned GitHub source is absent'):m.inspect(src)
            self.assertTrue((src/'Contents/MacOS/BBoyCompanion').exists())

    def test_modified_archive_fingerprint_refused(self):
        with TemporaryDirectory() as t:
            base=Path(t);src=self.make_app(base)
            (src/'Contents/Resources/BBoyNativeHost.m').unlink()
            archived=base/'old_native.m';archived.write_text(HOST+'\n// tamper')
            with mock.patch.object(m,'ARCHIVED_NATIVE',archived):
                with self.assertRaisesRegex(ValueError,'fingerprint differs'):m.inspect(src)

    def test_symlink_source_fallback_does_not_follow_arbitrary_source(self):
        with TemporaryDirectory() as t:
            base=Path(t);src=self.make_app(base)
            src_native=src/'Contents/Resources/BBoyNativeHost.m'
            src_native.unlink();src_native.symlink_to('/dev/null')
            archive=base/'archived.m';archive.write_text(HOST)
            with mock.patch.object(m,'ARCHIVED_NATIVE',archive), \
                 mock.patch.object(m,'ARCHIVED_BLOB_SHA1',m.git_blob_sha1(archive.read_bytes())):
                _,_,origin,patched=m.inspect(src)
                self.assertEqual(origin,'pinned archived native host')
                dst=base/m.TARGET_NAME
                with mock.patch.object(m,'compile_native',side_effect=lambda a,o,e:e.write_bytes(b'new')), \
                     mock.patch.object(m,'_run',return_value=''):
                    m.install(src,dst,patched,src/'Contents/MacOS/BBoyCompanion')
                self.assertEqual((dst/'Contents/Resources/BBoyNativeHost.m').read_bytes(),patched)
                self.assertTrue(src_native.is_symlink())

    def test_symlink_executable_becomes_regular_file_in_clone(self):
        with TemporaryDirectory() as t:
            base=Path(t);src=self.make_app(base)
            original=src/'Contents/MacOS/BBoyCompanion'
            original.unlink();original.symlink_to('/bin/echo')
            _,exe,_,patched=m.inspect(src)
            dst=base/m.TARGET_NAME
            with mock.patch.object(m,'compile_native',side_effect=lambda a,o,e:e.write_bytes(b'new')), \
                 mock.patch.object(m,'_run',return_value=''):
                m.install(src,dst,patched,exe)
            self.assertFalse((dst/'Contents/MacOS/BBoyCompanion').is_symlink())
            self.assertTrue(original.is_symlink())

    def test_changed_module_refused(self):
        with TemporaryDirectory() as t:
            src=self.make_app(Path(t))
            (m.runtime(src)/'bboy_crate.py').write_text('tamper')
            with self.assertRaisesRegex(ValueError,'module changed'):m.inspect(src)
    def test_mock_install_clones_and_preserves_original(self):
        with TemporaryDirectory() as t:
            src=self.make_app(Path(t))
            _,original_exe,origin,patched=m.inspect(src)
            dst=Path(t)/m.TARGET_NAME
            def fake_compile(app,orig,exe):
                self.assertEqual(orig,original_exe)
                exe.write_bytes(b'fake-macho')
            with mock.patch.object(m,'compile_native',side_effect=fake_compile),\
                 mock.patch.object(m,'_run',return_value='') as fake_run:
                m.install(src,dst,patched,original_exe)
            self.assertTrue(dst.exists())
            self.assertEqual((src/'Contents/Resources/BBoyNativeHost.m').read_text(),HOST)
            self.assertEqual(original_exe.read_bytes(),b'test-executable')
            self.assertEqual((dst/'Contents/MacOS/BBoyCompanion').read_bytes(),b'fake-macho')
            self.assertIn('not-requested',(dst/'Contents/Resources/BBoyNativeHost.m').read_text())
            plist=plistlib.loads((dst/'Contents/Info.plist').read_bytes())
            self.assertEqual(plist['CFBundleIdentifier'],'org.example.project804.provisioner1442.micsafe1442')
            self.assertEqual(plist['NSMicrophoneUsageDescription'],'Record when requested')
            self.assertTrue(any('--entitlements' in call.args[0] for call in fake_run.call_args_list))
            for name,sha in m.PINNED_MODULES.items():
                self.assertEqual(m.digest(m.runtime(dst)/name),sha)
            with mock.patch.object(m,'compile_native',side_effect=fake_compile),\
                 mock.patch.object(m,'_run',return_value=''):
                with self.assertRaises(FileExistsError):m.install(src,dst,patched,original_exe)

if __name__=='__main__':main()
