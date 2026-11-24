"""B182 1.3.15 COMPLETE Companion signed Mac clone and original-source tests.

Synthetic .app fixture only; no real app, device, firmware or MIDI touched.
Use reviewed B181 sources and preserve all inherited native/restore code.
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
import install_beta182_fm821_complete_companion_v1315 as app

class B182CompleteCompanionTests(unittest.TestCase):
    def setUp(self):
        d=TemporaryDirectory();self.addCleanup(d.cleanup)
        self.folder=Path(d.name)
        self.src=self.folder/"Original B181 1.3.14.app"
        self.dst=self.folder/"New B182 1.3.15.app"
        self.rt=self.src/"Contents/Resources/CompanionRuntime"
        self.rt.mkdir(parents=True)
        self.exe=self.src/"Contents/MacOS/BBoyNative"
        self.exe.parent.mkdir(parents=True)
        self.exe.write_bytes(b"ORIGINAL TEST NATIVE EXECUTABLE NEVER EDIT")
        self.meta={"CFBundleName":app.prior.DISPLAY,
            "CFBundleDisplayName":app.prior.DISPLAY,
            "CFBundleIdentifier":"org.bboy.test"+app.prior.SUFFIX,
            "CFBundleExecutable":"BBoyNative"}
        (self.src/"Contents/Info.plist").write_bytes(plistlib.dumps(self.meta))
        (self.rt/app.ENTRY).write_text(
            "import bboy_beta181_fm821_backup_ui as recovery\n"
            "def start(): return recovery.RecoveryPanel\n")
        (self.rt/app.prior.prior.BOOT_ENTRY).write_text(
            "from __future__ import annotations\n"
            "import sys as _bboy_b180_sys\n"
            "_bboy_b180_sys.dont_write_bytecode = True\n")
        for name,value in app.prior.modules().items():
            (self.rt/name).write_text(value,encoding="utf-8")
        for name,value in app.prior.prior.read_modules().items():
            (self.rt/name).write_text(value,encoding="utf-8")
        for name in app.prior.prior.prior.NEW_FILES:
            (self.rt/name).write_text("# ORIGINAL B179 SOUND BACKUP MODULE\n")
        (self.rt/"bboy_original_writer.py").write_text(
            "# original physical writer MUST NEVER CHANGE\n")
        self.fw=self.src/"Contents/Resources/FM821_original.fwsc"
        self.fw.write_bytes(b"EXACT CURRENT FM821 FIRMWARE")
        original_sha=hashlib.sha256(self.fw.read_bytes()).hexdigest()
        self.original={
            p.name:p.read_bytes() for p in self.rt.glob("*.py")}
        patches=[
            patch.object(app.prior,"runtime",
                side_effect=lambda folder:Path(folder)/
                     "Contents/Resources/CompanionRuntime"),
            patch.object(app.prior.prior.prior.parent,"audit_runtime",
                return_value={
                    "current_physical_identity":"FM-1_821",
                    "current_drum_fwsc_sha256":original_sha,
                    "full_python_modules_ast_checked":len(self.original)}),
            patch.object(app.prior.prior.prior.parent,"resource_path",
                side_effect=lambda folder:Path(folder)/
                    "Contents/Resources/FM821_original.fwsc"),
            patch.object(app.prior.prior.prior.parent,"FW_SHA",original_sha),
            patch.object(app.prior.prior.prior.parent,"RETAINED_STAGES",()),
            patch.object(app.prior.prior.prior.parent,"signer",
                return_value=lambda path:None),
            patch.object(app.prior.prior.prior,"_is_macos",
                         return_value=False),
            patch.object(app.prior.prior.prior,"verify_signed_native_host",
                         return_value={"macOS_signed_host_verified":False}),
            patch.object(app.parent_seal,"inspect",return_value={
                "status":"NON_MAC_HOST_SYNTHETIC_REVIEW",
                "macOS_parent_full_signature_verified":False,
                "macOS_parent_signed_native_verified":False,
                "parent_cache_only_seal_drift_verified":False,
                "accepted_for_mac_clone":False,
                "source_modified":False,
                "device_access":False})
        ]
        for p in patches:p.start();self.addCleanup(p.stop)

    def test_exact_original_complete_clone_writers_and_fwsc_unchanged(self):
        src,dst,meta,patched,added,receipt=app.inspect(self.src,self.dst)
        self.assertIn("PASS B182",receipt["status"])
        self.assertFalse(receipt["no_device_access"] is False)
        self.assertFalse(receipt["FWSC_generated"])
        self.assertFalse(receipt["B177_flash_approved"])
        self.assertEqual(len(added),2)
        self.assertEqual(patched.count(app.NEW_IMPORT),1)
        new=app.install(src,dst,meta,patched,added)
        self.assertEqual(new,self.dst)
        result=app.verify(src,dst,meta,patched,added)
        self.assertTrue(result["full_original_companion_writers_projects_byte_exact"])
        self.assertEqual(self.exe.read_bytes(),
                         (new/"Contents/MacOS/BBoyNative").read_bytes())
        self.assertEqual(self.fw.read_bytes(),
                         (new/"Contents/Resources/FM821_original.fwsc").read_bytes())
        for name,raw in self.original.items():
            self.assertEqual((self.rt/name).read_bytes(),raw)
            self.assertEqual((app.runtime(new)/name).read_bytes(),
                             patched.encode() if name==app.ENTRY else raw)
        self.assertTrue((app.runtime(new)/app.NEW_FILES[0]).is_file())
        self.assertTrue((app.runtime(new)/app.NEW_FILES[1]).is_file())
        self.assertFalse(any((self.rt/name).exists() for name in app.NEW_FILES))
        with self.assertRaisesRegex(app.Stop,"destination unsafe"):
            app.inspect(self.src,self.dst)

    def test_old_owner_B181_1_3_14_modules_must_be_exactly_known_variants(self):
        for name,blobs in app.parent_seal.ACCEPTED_B181_GIT_BLOBS.items():
            self.assertEqual(len(blobs),2)
            p=self.rt/name
            self.assertIn(app.parent_seal.git_blob_hash(p.read_bytes()),blobs)
        old=self.rt/"bboy_beta181_fm821_backup_ui.py"
        old.write_text("# arbitrary tampered B181 RecoveryPanel source\n")
        with self.assertRaisesRegex(app.Stop,"B181 source differs"):
            app.inspect(self.src,self.dst)

    def test_approved_pre_popup_source_hash_path_is_retained(self):
        # Existing 1.3.14 was signed prior to repo popup fix: both exact
        # recorded release blobs are accepted, not arbitrary modifications.
        expected=app.parent_seal.ACCEPTED_B181_GIT_BLOBS
        self.assertIn("f3290d8c549539e5e5fda79badd81d7292d72ae4",
                      expected["bboy_beta181_fm821_backup_ui.py"])
        self.assertIn("e2bc3d2232be39ea0a32dec508f1d267e5243175",
                      expected["bboy_beta181_fm821_abc_readonly.py"])
        self.assertIn("77f7128955609913af9036fb300a585b1af54010",
                      expected["bboy_beta181_fm821_backup_ui.py"])

    def test_change_in_writer_asset_or_parent_signature_stops(self):
        self.fw.write_bytes(b"DIFFERENT")
        with self.assertRaisesRegex(app.Stop,"firmware asset SHA changed"):
            app.inspect(self.src,self.dst)
        self.fw.write_bytes(b"EXACT CURRENT FM821 FIRMWARE")
        with patch.object(app.parent_seal,"inspect",
                          side_effect=app.parent_seal.Stop(
                              "untrusted changed signed Python")):
            with self.assertRaisesRegex(app.parent_seal.Stop,"untrusted"):
                app.inspect(self.src,self.dst)
        self.assertFalse(self.dst.exists())

    def test_approved_signed_cache_only_parent_status_for_real_mac(self):
        with patch.object(app.prior.prior.prior,"_is_macos",
                          return_value=True),\
             patch.object(app.parent_seal,"inspect",return_value={
                "status":"PASS_B181_1314_SIGNED_NATIVE_AND_NONCACHE_SHA__PYC_ONLY_DRIFT",
                "macOS_parent_full_signature_verified":False,
                "macOS_parent_signed_native_verified":True,
                "parent_cache_only_seal_drift_verified":True,
                "accepted_for_mac_clone":True,
                "source_modified":False}):
            *_,receipt=app.inspect(self.src,self.dst)
        self.assertFalse(receipt["original_mac_full_signature_verified"])
        self.assertTrue(receipt["original_mac_signed_native_verified"])
        self.assertTrue(receipt["original_cache_only_drift_verified"])
        self.assertFalse(self.dst.exists())

    def test_invalid_NEW_app_codesign_stops_before_publishing(self):
        def reject(source,dest,exe):
            if source==dest:return {"macOS_signed_host_verified":True}
            raise app.Stop("strict signed clone rejected")
        with patch.object(app.prior.prior.prior,"_is_macos",return_value=True),\
             patch.object(app.prior.prior.prior,"verify_signed_native_host",
                          side_effect=reject),\
             patch.object(app.parent_seal,"inspect",return_value={
                 "status":"PASS_B181_1314_FULL_STRICT_MACOS_SIGNATURE",
                 "macOS_parent_full_signature_verified":True,
                 "macOS_parent_signed_native_verified":True,
                 "parent_cache_only_seal_drift_verified":False,
                 "accepted_for_mac_clone":True,
                 "source_modified":False}):
            src,dst,meta,patched,added,_=app.inspect(self.src,self.dst)
            with self.assertRaisesRegex(app.Stop,"strict signed clone rejected"):
                app.install(src,dst,meta,patched,added)
        self.assertFalse(self.dst.exists())
        self.assertTrue(self.exe.exists())

    def test_clone_only_python_bytecode_cleanup_no_original_deletion(self):
        cache=self.rt/"__pycache__";cache.mkdir()
        old=cache/"original_user_companion.cpython-313.pyc"
        old.write_bytes(b"owner runtime generated bytecode")
        src,dst,meta,patched,added,_=app.inspect(self.src,self.dst)
        cloned=app.install(src,dst,meta,patched,added)
        self.assertEqual(old.read_bytes(),b"owner runtime generated bytecode")
        self.assertFalse((app.runtime(cloned)/"__pycache__").exists())

    def test_reviewed_ui_owns_popup_no_inherited_B181_missing_filename(self):
        pane=(ROOT/"companion/bboy_beta182_fm821_backup_ui.py").read_text()
        backend=(ROOT/"companion/bboy_beta182_fm821_drum_readonly.py").read_text()
        self.assertIn("def fm821_poll(self):",pane)
        self.assertIn("folder/profile.REPORT_FILE",pane)
        self.assertIn("REPORT_FILE=previous.previous.REPORT_FILE",backend)
        self.assertIn("def fm821_back_up(self):",pane)
        self.assertIn("profile.verify_snapshot(",pane)

if __name__=="__main__":
    unittest.main()
