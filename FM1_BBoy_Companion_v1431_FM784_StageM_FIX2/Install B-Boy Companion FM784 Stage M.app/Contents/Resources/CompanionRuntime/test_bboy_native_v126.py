import pathlib, unittest, plistlib
P=pathlib.Path(__file__).resolve().parent.parent
class NativeInstallerTests(unittest.TestCase):
    def test_no_swift_dependency(self):
        host=(P/'BBoyNativeHost.m').read_text()
        script=(P.parent/'MacOS'/'InstallBBoyCompanion').read_text()
        self.assertNotIn('swiftc',script)
        self.assertIn('xcrun --sdk macosx --find clang',script)
        self.assertIn('-x objective-c',script)
        self.assertIn('Compiling Objective-C host',script)
        self.assertIn('AVCaptureDevice',host)
    def test_app_plist(self):
        data=plistlib.loads((P/'NativeInfo.plist').read_bytes())
        self.assertEqual(data['CFBundleExecutable'],'BBoyCompanion')
        self.assertEqual(data['CFBundleShortVersionString'],'0.14.29')
        self.assertIn('NSMicrophoneUsageDescription',data)
    def test_permission_on_native_host(self):
        host=(P/'BBoyNativeHost.m').read_text()
        self.assertIn('authorizationStatusForMediaType:AVMediaTypeAudio',host)
        self.assertIn('requestAccessForMediaType:AVMediaTypeAudio',host)
        self.assertIn('BBOY_NATIVE_MIC_STATUS',host)
    def test_private_runtime_is_used(self):
        host=(P/'BBoyNativeHost.m').read_text()
        self.assertIn('env[@"PYTHONPATH"] = resources',host)
        self.assertIn('bboy_record; bboy_record.list_inputs()',host)
    def test_installer_keeps_prior_app(self):
        s=(P.parent/'MacOS'/'InstallBBoyCompanion').read_text()
        self.assertIn('codesign --verify --strict',s)
        self.assertLess(s.index('codesign --verify --strict'), s.index('OLD="$DEST_DIR'))
        self.assertIn('BACKUP=',s)
        self.assertIn('CompanionRuntime/.',s)
if __name__=='__main__': unittest.main()
