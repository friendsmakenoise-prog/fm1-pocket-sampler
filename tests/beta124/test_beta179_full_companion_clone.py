"""B179: full Companion 1.3.11 -> 1.3.12 review-only clone safety.

Build a fake *complete* .app skeleton and verify only source entrypoint,
new read-only modules and bundle name change. NO macOS signing/MIDI/device.
"""
from __future__ import annotations
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from types import SimpleNamespace
import hashlib
import plistlib
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta179_fm821_complete_companion_v1312 as install

class B179FullCompanionCloneTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.source=self.root/"FM821 1.3.11.app"
        self.dest=self.root/"FM821 1.3.12.app"
        self.runtime=self.source/"Contents/Resources/CompanionRuntime"
        self.runtime.mkdir(parents=True)
        self.program=self.source/"Contents/MacOS/B-Boy"
        self.program.parent.mkdir(parents=True)
        self.program.write_bytes(b"ORIGINAL FULL NATIVE APP LAUNCHER / NEVER EDIT")
        self.info={
            "CFBundleIdentifier":"org.example.bboy"+install.parent.SUFFIX,
            "CFBundleName":install.parent.DISPLAY,
            "CFBundleDisplayName":install.parent.DISPLAY,
            "CFBundleExecutable":"B-Boy"}
        (self.source/"Contents/Info.plist").write_bytes(plistlib.dumps(self.info))
        (self.runtime/install.ENTRY).write_text(
            'import bboy_beta132_quick_ui as recovery\n'
            "def launch_full_companion():\n"
            "    return recovery.RecoveryPanel\n")
        for name in ("bboy_beta132_quick_ui.py","bboy_beta131_portable_ui.py",
                     "bboy_beta130_restore_ui.py","bboy_beta129_profiles.py",
                     "beta100_sample_swap.py","beta110_dx7_swap.py",
                     "beta126_drum_swap.py","bboy_beta137_project_backup.py",
                     "bboy_companion.py"):
            (self.runtime/name).write_text(
                ("class RecoveryPanel:\n    pass\n"
                 if name.startswith(("bboy_beta132_","bboy_beta131_","bboy_beta130_"))
                 else "# ORIGINAL COMPLETE COMPANION CODE / BYTE-EXACT\n"))
        self.asset=self.source/"Contents/Resources/fm821_verified/test.fwsc"
        self.asset.parent.mkdir()
        self.asset.write_bytes(b"Original pinned packaged FM821 / no device install")
        self.asset_sha=hashlib.sha256(self.asset.read_bytes()).hexdigest()
        self.originals={p.name:p.read_bytes() for p in self.runtime.glob("*.py")}
        self.stack=[
            patch.object(install.parent,"runtime",
                side_effect=lambda app:Path(app)/"Contents/Resources/CompanionRuntime"),
            patch.object(install.parent,"resource_path",
                side_effect=lambda app:Path(app)/"Contents/Resources/fm821_verified/test.fwsc"),
            patch.object(install.parent,"audit_runtime",
                return_value={"current_physical_identity":"FM-1_821",
                              "current_drum_fwsc_sha256":self.asset_sha,
                              "full_python_modules_ast_checked":len(self.originals)}),
            patch.object(install.parent,"FW_SHA",self.asset_sha),
            patch.object(install.parent,"FW_BYTES",len(self.asset.read_bytes())),
            patch.object(install.parent,"RETAINED_STAGES",()),
            patch.object(install.parent,"signer",return_value=lambda app:None),
        ]
        for p in self.stack:
            p.start()
            self.addCleanup(p.stop)

    def test_read_only_preflight_then_clones_full_app_without_editing_parent(self):
        src,dst,meta,patched,modules,report=install.inspect(self.source,self.dest)
        self.assertEqual(report["bootloader_touched"],False)
        self.assertFalse(report["device_access"])
        self.assertFalse(report["fwsc_generated"])
        self.assertIn(install.NEW_IMPORT,patched)
        self.assertNotIn(install.ORIGINAL_IMPORT,patched)
        self.assertEqual(set(modules),set(install.NEW_FILES))
        self.assertFalse(self.dest.exists())
        # This fixture contains a synthetic TEXT launcher, not a Mach-O.
        # On macOS the real clone MUST still enforce Mach-O + strict codesign,
        # as separately exercised in test_mac_codesign_can_change_...
        # Model the original no-op signer only for this portability test.
        with patch.object(install,"_is_macos",return_value=False):
            copied=install.install(src,dst,meta,patched,modules)
            self.assertEqual(copied,self.dest)
            self.assertTrue(
                install.verify(src,dst,meta,patched,modules)["complete_app_preserved"])
        for name,content in self.originals.items():
            self.assertEqual((self.runtime/name).read_bytes(),content)
            if name!=install.ENTRY:
                self.assertEqual((install.runtime(self.dest)/name).read_bytes(),content)
        self.assertEqual((self.dest/"Contents/MacOS/B-Boy").read_bytes(),
                         self.program.read_bytes())
        self.assertEqual(install.parent.resource_path(self.dest).read_bytes(),
                         self.asset.read_bytes())
        self.assertTrue((install.runtime(self.dest)/install.NEW_FILES[0]).exists())
        self.assertTrue((install.runtime(self.dest)/install.NEW_FILES[1]).exists())
        with self.assertRaisesRegex(install.Stop,"already exists"):
            install.inspect(self.source,self.dest)

    def test_rejects_unexpected_quick_ui_parent_or_wrong_old_app(self):
        path=self.runtime/install.ENTRY
        path.write_text('import bboy_beta128b_recovery as recovery\n')
        with self.assertRaisesRegex(install.Stop,"exactly one B166-supported"):
            install.inspect(self.source,self.dest)
        path.write_text('import bboy_beta132_quick_ui as recovery\n')
        changed=dict(self.info,CFBundleName="not the full 1.3.11")
        (self.source/"Contents/Info.plist").write_bytes(plistlib.dumps(changed))
        with self.assertRaisesRegex(install.Stop,"identity mismatch"):
            install.inspect(self.source,self.dest)

    def test_refuses_preexisting_module_or_preserves_old_assets(self):
        entry=self.runtime/install.NEW_FILES[0]
        entry.write_text("# untrusted previous duplicate add-on\n")
        with self.assertRaisesRegex(install.Stop,"already exists"):
            install.inspect(self.source,self.dest)
        entry.unlink()
        self.asset.write_bytes(b"modified firmware asset")
        with self.assertRaisesRegex(install.Stop,"FM821 FWSC was changed"):
            install.inspect(self.source,self.dest)

    def test_all_three_B166_supported_recovery_panels_keep_original_inheritance(self):
        entry=self.runtime/install.ENTRY
        for active in install.SUPPORTED_RECOVERY_PARENTS:
            with self.subTest(active=active):
                entry.write_text("import "+active+" as recovery\n")
                src,dst,meta,patched,modules,report=install.inspect(
                    self.source,self.dest)
                self.assertEqual(report["new_UI_parent"],active)
                self.assertEqual(patched.count(install.NEW_IMPORT),1)
                self.assertIn("import "+active+" as previous",
                              modules["bboy_beta179_fm821_backup_ui.py"])
                self.assertNotIn("import "+active+" as recovery",patched)
        entry.write_text(
            "import bboy_beta132_quick_ui as recovery\n"
            "import bboy_beta131_portable_ui as recovery\n")
        with self.assertRaisesRegex(install.Stop,"exactly one"):
            install.inspect(self.source,self.dest)

    def test_ui_is_contained_in_existing_complete_quick_compare(self):
        contents=(ROOT/"companion/bboy_beta179_fm821_backup_ui.py").read_text()
        self.assertIn("import bboy_beta132_quick_ui as previous",contents)
        self.assertIn("class RecoveryPanel(previous.RecoveryPanel)",contents)
        self.assertIn("self.companion.bank_transfer",contents)
        self.assertNotIn("drum.send(",contents)
        self.assertNotIn("abc.send(",contents)
        self.assertNotIn("M-UPGRADE(",contents)
        self.assertIn("fm821.read_connected(port,port,progress)",contents)

    def test_mac_codesign_can_change_signature_bytes_after_exact_presign_match(self):
        # The real Mac uses a native Mach-O; ad-hoc codesign changes its
        # LC_CODE_SIGNATURE without changing its original executable code.
        original=b"\xcf\xfa\xed\xfe"+b"EXACT FULL NATIVE MAC EXECUTABLE"
        self.program.write_bytes(original)
        src,dst,meta,patched,modules,_=install.inspect(self.source,self.dest)
        def trusted_codesign(app):
            executable=app/"Contents/MacOS/B-Boy"
            self.assertEqual(executable.read_bytes(),original)
            executable.write_bytes(original+b"APPLE-AD-HOC-CODE-SIGNATURE")
        with patch.object(install.parent,"signer",return_value=trusted_codesign),\
             patch.object(install,"_is_macos",return_value=True),\
             patch.object(install.subprocess,"run",
                          return_value=SimpleNamespace(returncode=0,stderr="")) as check:
            result=install.install(src,dst,meta,patched,modules)
            self.assertEqual(result,self.dest)
            self.assertNotEqual((self.dest/"Contents/MacOS/B-Boy").read_bytes(),
                                self.program.read_bytes())
            check.assert_called()
            command=check.call_args.args[0]
            self.assertEqual(command[:4],
                             ["/usr/bin/codesign","--verify","--deep","--strict"])
            self.assertEqual(Path(command[4]).name,self.dest.name)
            self.assertTrue(Path(command[4]).parent.name.startswith(
                ".bboy-fm821-b179-"))
            self.assertNotEqual(command[4],str(result))
        self.assertEqual(self.program.read_bytes(),original)
        self.assertFalse((self.source/"Contents/Resources/CompanionRuntime"/
                          "bboy_beta179_fm821_readonly_backup.py").exists())

    def test_rejects_changed_native_executable_before_signing(self):
        src,dst,meta,patched,modules,_=install.inspect(self.source,self.dest)
        original_verify=install.verify
        def tamper_before_presign(source,location,original_meta,entry,addons,
                                  *,signed=False):
            if not signed:
                (Path(location)/"Contents/MacOS/B-Boy").write_bytes(
                    b"UNEXPECTED NATIVE PATCH")
            return original_verify(source,location,original_meta,entry,addons,
                                   signed=signed)
        with patch.object(install,"verify",side_effect=tamper_before_presign):
            with self.assertRaisesRegex(install.Stop,"BEFORE codesign"):
                install.install(src,dst,meta,patched,modules)
        self.assertFalse(dst.exists())
        self.assertEqual(self.program.read_bytes(),
                         b"ORIGINAL FULL NATIVE APP LAUNCHER / NEVER EDIT")

    def test_rejects_bad_codesign_after_signed_executable_changes(self):
        original=b"\xcf\xfa\xed\xfe"+b"EXACT FULL NATIVE MAC EXECUTABLE"
        self.program.write_bytes(original)
        src,dst,meta,patched,modules,_=install.inspect(self.source,self.dest)
        def trusted_codesign(app):
            executable=app/"Contents/MacOS/B-Boy"
            self.assertEqual(executable.read_bytes(),original)
            executable.write_bytes(original+b"BAD-SIGNATURE")
        with patch.object(install.parent,"signer",return_value=trusted_codesign),\
             patch.object(install,"_is_macos",return_value=True),\
             patch.object(install.subprocess,"run",
                          return_value=SimpleNamespace(returncode=1,
                                                       stderr="invalid signature")):
            with self.assertRaisesRegex(install.Stop,"strict deep codesign"):
                install.install(src,dst,meta,patched,modules)
        self.assertFalse(dst.exists())
        self.assertEqual(self.program.read_bytes(),original)

    def test_nonmac_signer_must_not_change_executable(self):
        src,dst,meta,patched,modules,_=install.inspect(self.source,self.dest)
        def invalid_signer(app):
            (app/"Contents/MacOS/B-Boy").write_bytes(b"UNEXPECTED REWRITE")
        with patch.object(install.parent,"signer",return_value=invalid_signer),\
             patch.object(install,"_is_macos",return_value=False):
            with self.assertRaisesRegex(install.Stop,"unexpectedly changed outside macOS"):
                install.install(src,dst,meta,patched,modules)
        self.assertFalse(dst.exists())

    def test_installer_cannot_write_any_device_or_firmware(self):
        text=(ROOT/"scripts/install_beta179_fm821_complete_companion_v1312.py").read_text()
        for forbidden in ("mido.open_output(","fw.rewrap(","flash_device(",
                          "fl_erase(","ota_fwrite(","M-UPGRADE("):
            self.assertNotIn(forbidden,text)
        self.assertIn('command=["/usr/bin/codesign","--verify","--deep","--strict",str(dest)]',text)
        self.assertIn("verify(source,staged,meta,patched,modules,signed=False)",text)
        self.assertIn("verify(source,staged,meta,patched,modules,signed=True)",text)
        self.assertIn("shutil.copytree(source,staged,symlinks=True)",text)
        self.assertIn("not dest.exists()",text)
        self.assertIn("mode.add_argument(\"--preflight\"",text)
        self.assertIn("mode.add_argument(\"--install\"",text)

if __name__=="__main__":
    unittest.main()
