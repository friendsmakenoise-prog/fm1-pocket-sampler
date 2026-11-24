"""B181 COMPLETE Mac Companion 1.3.14 isolated clone tests.

No real Mac application, physical MIDI or firmware touched. Rejects source
drift, checksum/identity mismatch, unsigned clone and attempted overwrite.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
import plistlib
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta181_fm821_complete_companion_v1314 as app

class CompleteB181Tests(unittest.TestCase):
    def setUp(self):
        td=TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.folder=Path(td.name)
        self.src=self.folder/"Complete B180 1.3.13.app"
        self.dst=self.folder/"Complete B181 1.3.14.app"
        self.rt=self.src/"Contents/Resources/CompanionRuntime"
        self.rt.mkdir(parents=True)
        self.exe=self.src/"Contents/MacOS/B-Boy"
        self.exe.parent.mkdir(parents=True)
        self.exe.write_bytes(b"ORIGINAL-BBOY-MACHO-SYNTHETIC")
        self.meta={
            "CFBundleName":app.prior.DISPLAY,
            "CFBundleDisplayName":app.prior.DISPLAY,
            "CFBundleIdentifier":"org.example.bboy"+app.prior.SUFFIX,
            "CFBundleExecutable":"B-Boy"}
        (self.src/"Contents/Info.plist").write_bytes(plistlib.dumps(self.meta))
        (self.rt/app.ENTRY).write_text(
            "import bboy_beta180_fm821_backup_ui as recovery\n"
            "def run():return recovery.RecoveryPanel\n")
        (self.rt/"bboy_companion.py").write_text(
            "from __future__ import annotations\n"
            "import sys as _bboy_b180_sys\n"
            "_bboy_b180_sys.dont_write_bytecode = True\n")
        for name,contents in app.prior.read_modules().items():
            (self.rt/name).write_text(contents)
        for name in app.prior.prior.NEW_FILES:
            (self.rt/name).write_text("# preserved installed B179 code\n")
        (self.rt/"bboy_bank_transfer.py").write_text(
            "# ORIGINAL REAL WRITER NEVER MODIFIED\n")
        self.firmware=self.src/"Contents/Resources/fm821_sound.fwsc"
        self.firmware.write_bytes(b"EXACT ORIGINAL FIRMWARE")
        fw_sha=hashlib.sha256(self.firmware.read_bytes()).hexdigest()
        patches=[
            patch.object(app.prior,"runtime",
                side_effect=lambda folder:Path(folder)/
                    "Contents/Resources/CompanionRuntime"),
            patch.object(app.prior.prior.parent,"audit_runtime",
                return_value={
                    "current_physical_identity":"FM-1_821",
                    "current_drum_fwsc_sha256":fw_sha,
                    "full_python_modules_ast_checked":len(list(self.rt.glob("*.py")))
                }),
            patch.object(app.prior.prior.parent,"resource_path",
                side_effect=lambda folder:Path(folder)/
                    "Contents/Resources/fm821_sound.fwsc"),
            patch.object(app.prior.prior.parent,"FW_SHA",fw_sha),
            patch.object(app.prior.prior.parent,"RETAINED_STAGES",()),
            patch.object(app.prior.prior.parent,"signer",
                return_value=lambda path:None),
            patch.object(app.prior.prior,"verify_signed_native_host",
                return_value={"macOS_signed_host_verified":False}),
            patch.object(app.prior.prior,"_is_macos",return_value=False),
            patch.object(app.parent_seal,"inspect",return_value={
                "status":"NON_MAC_READONLY_SOURCE_INSPECTION",
                "accepted_for_macOS_clone":False,
                "source_macOS_strict_signature_verified":False,
                "source_macOS_native_signature_verified":False,
                "source_cache_only_drift_verified":False,
                "source_modified":False,"physical_access":False}),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def test_complete_preflight_and_new_clone_preserve_owner_files(self):
        old={p.name:p.read_bytes() for p in self.rt.glob("*.py")}
        src,dst,meta,entry,mods,report=app.inspect(self.src,self.dst)
        self.assertIn("PASS B181",report["status"])
        self.assertTrue(report["original_physical_writer_modules_unchanged"])
        self.assertFalse(report["physical_usb_access"])
        self.assertFalse(report["B177_flash_approved"])
        self.assertEqual(len(mods),2)
        self.assertFalse(dst.exists())
        new=app.install(src,dst,meta,entry,mods)
        self.assertEqual(new,self.dst)
        verified=app.verify(src,dst,meta,entry,mods)
        self.assertTrue(verified["full_original_companion_writers_projects_byte_exact"])
        self.assertEqual(self.exe.read_bytes(),
                         (new/"Contents/MacOS/B-Boy").read_bytes())
        self.assertEqual(self.firmware.read_bytes(),
                         (new/"Contents/Resources/fm821_sound.fwsc").read_bytes())
        self.assertEqual({p.name:p.read_bytes() for p in self.rt.glob("*.py")},
                         old)
        for name,bytes_ in old.items():
            actual=(app.runtime(new)/name).read_bytes()
            self.assertEqual(actual,(entry.encode() if name==app.ENTRY
                                     else bytes_))
        self.assertEqual((app.runtime(new)/app.NEW_FILES[0]).read_text(),
                         mods[app.NEW_FILES[0]])
        self.assertEqual((app.runtime(new)/app.NEW_FILES[1]).read_text(),
                         mods[app.NEW_FILES[1]])
        self.assertFalse(any((self.rt/name).exists() for name in app.NEW_FILES))
        with self.assertRaisesRegex(app.Stop,"already exists"):
            app.inspect(self.src,self.dst)

    def test_detects_non_original_b180_runtime_and_fwsc(self):
        original=self.rt/app.prior.NEW_FILES[0]
        original.write_text("# BAD CHANGED DRUM BACKUP CLIENT")
        with self.assertRaisesRegex(app.Stop,"B180 read-only sound module"):
            app.inspect(self.src,self.dst)
        original.write_text(app.prior.read_modules()[app.prior.NEW_FILES[0]])
        self.firmware.write_bytes(b"WRONG")
        with self.assertRaisesRegex(app.Stop,"FWSC changed"):
            app.inspect(self.src,self.dst)
        self.assertFalse(self.dst.exists())

    def test_invalid_entry_or_device_identity_stops_before_clone(self):
        rt_entry=self.rt/app.ENTRY
        rt_entry.write_text("import bboy_beta179_fm821_backup_ui as recovery\n")
        with self.assertRaisesRegex(app.Stop,"RecoveryPanel import"):
            app.inspect(self.src,self.dst)
        rt_entry.write_text("import bboy_beta180_fm821_backup_ui as recovery\n")
        with patch.object(app.prior.prior.parent,"audit_runtime",
                          return_value={
                             "current_physical_identity":"FM-1_820",
                             "current_drum_fwsc_sha256":"wrong",
                             "full_python_modules_ast_checked":0}):
            with self.assertRaisesRegex(app.Stop,"identity"):
                app.inspect(self.src,self.dst)

    def test_original_python_no_bytecode_launcher_is_mandatory(self):
        p=self.rt/"bboy_companion.py"
        p.write_text("from __future__ import annotations\n")
        with self.assertRaisesRegex(app.Stop,"early bytecode"):
            app.inspect(self.src,self.dst)

    def test_real_mac_parent_cache_audit_failure_is_fatal_before_publish(self):
        with patch.object(app.prior.prior,"_is_macos",return_value=True),\
             patch.object(app.parent_seal,"inspect",
                          side_effect=app.parent_seal.Stop(
                              "unexpected non-cache sealed FWSC change")):
            with self.assertRaisesRegex(app.parent_seal.Stop,"FWSC change"):
                app.inspect(self.src,self.dst)
        self.assertFalse(self.dst.exists())
        self.assertTrue(self.exe.is_file())

    def test_source_cache_only_drift_is_eligible_only_with_signed_native(self):
        with patch.object(app.prior.prior,"_is_macos",return_value=True),\
             patch.object(app.parent_seal,"inspect",return_value={
                 "status":"PASS_B180_1313_SIGNED_NATIVE_AND_NONCACHE_SEAL__PYC_ONLY_DRIFT",
                 "accepted_for_macOS_clone":True,
                 "source_macOS_strict_signature_verified":False,
                 "source_macOS_native_signature_verified":True,
                 "source_cache_only_drift_verified":True,
                 "source_modified":False}):
            _,_,_,_,_,report=app.inspect(self.src,self.dst)
        self.assertFalse(report["macOS_parent_full_signature_valid"])
        self.assertTrue(report["parent_cache_only_resource_drift_verified"])
        self.assertTrue(report["macOS_parent_signed_native_verified"])
        self.assertFalse(self.dst.exists())

    def test_native_signature_refusal_never_publishes_cloned_app(self):
        def invalid_sign(source,dest,exe):
            if source==dest:
                return {"macOS_signed_host_verified":True}
            raise app.Stop("Apple strict signature failed")
        with patch.object(app.prior.prior,"verify_signed_native_host",
                          side_effect=invalid_sign),\
             patch.object(app.prior.prior,"_is_macos",return_value=True),\
             patch.object(app.parent_seal,"inspect",return_value={
                 "status":"PASS_B180_1313_FULL_STRICT_SIGNATURE",
                 "accepted_for_macOS_clone":True,
                 "source_macOS_strict_signature_verified":True,
                 "source_macOS_native_signature_verified":True,
                 "source_cache_only_drift_verified":False,
                 "source_modified":False}):
            src,dst,meta,entry,mods,_=app.inspect(self.src,self.dst)
            with self.assertRaisesRegex(app.Stop,"signature failed"):
                app.install(src,dst,meta,entry,mods)
        self.assertFalse(self.dst.exists())

    def test_only_new_staged_app_caches_deleted(self):
        folder=self.rt/"__pycache__";folder.mkdir()
        source_cache=folder/"bboy_beta180.cpython-313.pyc"
        source_cache.write_bytes(b"generated file")
        src,dst,meta,entry,mods,_=app.inspect(self.src,self.dst)
        new=app.install(src,dst,meta,entry,mods)
        self.assertEqual(source_cache.read_bytes(),b"generated file")
        self.assertFalse((app.runtime(new)/"__pycache__").exists())

    def test_installer_source_has_no_physical_midi_or_firmware_writes(self):
        s=(ROOT/"scripts/install_beta181_fm821_complete_companion_v1314.py").read_text()
        for forbidden in ("mido.open_output(","fl_erase(","fw.rewrap(",
                          "ota_fwrite(","mflasher."):
            self.assertNotIn(forbidden,s)
        self.assertIn("shutil.copytree(source,clone,symlinks=True)",s)
        self.assertIn("prior.remove_only_staged_bytecode_cache(clone)",s)
        self.assertIn("verify(source,clone,meta,patched,added,signed=False)",s)
        self.assertIn("verify(source,clone,meta,patched,added,signed=True)",s)
        self.assertIn("not dest.exists()",s)

if __name__=="__main__":
    unittest.main()
