"""B180 separate COMPLETE Mac Companion 1.3.13 clone/rollback host tests.

Synthetic .app fixtures only, using old B179 1.3.12 audited code modules.
NO real app installed, no device, no USB, no FWSC packaging.
"""
from __future__ import annotations
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import hashlib
import plistlib
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import install_beta180_fm821_complete_companion_v1313 as mod

class B180CloneTests(unittest.TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        self.src=self.root/"FM821 1.3.12.app"
        self.dest=self.root/"FM821 1.3.13.app"
        self.folder=self.src/"Contents/Resources/CompanionRuntime"
        self.folder.mkdir(parents=True)
        self.executable=self.src/"Contents/MacOS/B-Boy"
        self.executable.parent.mkdir(parents=True)
        self.executable.write_bytes(b"EXACT fake native launcher, no Mach-O in fixture")
        self.meta={
            "CFBundleName":mod.prior.DISPLAY,
            "CFBundleDisplayName":mod.prior.DISPLAY,
            "CFBundleIdentifier":"org.bboy.test"+mod.prior.SUFFIX,
            "CFBundleExecutable":"B-Boy",
        }
        (self.src/"Contents/Info.plist").write_bytes(plistlib.dumps(self.meta))
        (self.folder/mod.ENTRY).write_text(
            "import bboy_beta179_fm821_backup_ui as recovery\n"
            "def start():return recovery.RecoveryPanel\n")
        (self.folder/mod.BOOT_ENTRY).write_text(
            "#!/usr/bin/env python3\n"
            "from __future__ import annotations\n"
            "import math\n"
            "import bboy_audio as audio\n")
        self.old_files=mod.prior.module_content()
        for name,contents in self.old_files.items():
            (self.folder/name).write_text(contents)
        for name in ("bboy_beta132_quick_ui.py",
                     "bboy_beta131_portable_ui.py",
                     "bboy_beta130_restore_ui.py",
                     "bboy_projectui.py",
                     "bboy_beta128b_recovery.py",
                     "bboy_beta120_banks.py"):
            (self.folder/name).write_text("# original complete FM821 module\n")
        self.fw=self.src/"Contents/Resources/FW821_original.fwsc"
        self.fw.write_bytes(b"Original read-only FM821 firmware bytes")
        self.fwsha=hashlib.sha256(self.fw.read_bytes()).hexdigest()
        self.orig={
            p.name:p.read_bytes() for p in self.folder.glob("*.py")}
        patches=[
            patch.object(mod.prior,"runtime",
                         side_effect=lambda app:Path(app)/"Contents/Resources/CompanionRuntime"),
            patch.object(mod.prior.parent,"audit_runtime",
                         return_value={"current_physical_identity":"FM-1_821",
                            "current_drum_fwsc_sha256":self.fwsha,
                            "full_python_modules_ast_checked":len(self.orig)}),
            patch.object(mod.prior.parent,"resource_path",
                         side_effect=lambda app:Path(app)/"Contents/Resources/FW821_original.fwsc"),
            patch.object(mod.prior.parent,"FW_SHA",self.fwsha),
            patch.object(mod.prior.parent,"RETAINED_STAGES",()),
            patch.object(mod.prior.parent,"signer",
                         return_value=lambda app:None),
            patch.object(mod.prior,"_is_macos",return_value=False),
            patch.object(mod.prior,"verify_signed_native_host",
                         return_value={"macOS_signed_host_verified":False}),
            patch.object(mod.parent_seal,"verify_parent",return_value={
                "status":"PASS_FULL_STRICT_APP_SIGNATURE",
                "macOS_full_signature_verified":False,
                "macOS_native_signature_verified":False,
                "cache_only_resource_drift_verified":False,
                "parent_accepted_for_clone_on_this_host":True}),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def test_preflight_and_clone_leave_all_parent_modules_resources_unchanged(self):
        src,dst,meta,entry,newmods,report=mod.inspect(self.src,self.dest)
        self.assertEqual(report["status"],
                         "PASS B180 full 1.3.12 parent / read-only 1.3.13 preflight")
        self.assertFalse(report["FWSC_generated"])
        self.assertFalse(report["device_contact"])
        self.assertFalse(report["B177_flash_approved"])
        self.assertFalse(self.dest.exists())
        installed=mod.install(src,dst,meta,entry,newmods)
        self.assertEqual(installed,self.dest)
        after=mod.verify(src,dst,meta,entry,newmods)
        self.assertTrue(after["full_companion_original_modules_byte_exact"])
        self.assertEqual(self.fw.read_bytes(),
                         (installed/"Contents/Resources/FW821_original.fwsc").read_bytes())
        self.assertEqual(self.executable.read_bytes(),
                         (installed/"Contents/MacOS/B-Boy").read_bytes())
        for name,bytes_ in self.orig.items():
            self.assertEqual((self.folder/name).read_bytes(),bytes_)
            if name not in (mod.ENTRY,mod.BOOT_ENTRY):
                self.assertEqual((mod.runtime(installed)/name).read_bytes(),bytes_)
        self.assertIn(
            b"_bboy_b180_sys.dont_write_bytecode = True",
            (mod.runtime(installed)/mod.BOOT_ENTRY).read_bytes())
        for name in mod.NEW_FILES:
            self.assertTrue((mod.runtime(installed)/name).is_file())
        self.assertFalse(any((self.folder/name).exists() for name in mod.NEW_FILES))
        with self.assertRaisesRegex(mod.Stop,"already exists"):
            mod.inspect(self.src,self.dest)

    def test_staged_bytecode_only_removed_and_original_owner_cache_untouched(self):
        cache=self.folder/"__pycache__"
        cache.mkdir()
        original=cache/"bboy_beta179_fm821_backup_ui.cpython-313.pyc"
        original.write_bytes(b"owner signed bytecode cache changed after launch")
        src,dst,meta,entry,newmods,report=mod.inspect(self.src,self.dest)
        self.assertFalse(report["device_contact"])
        clone=mod.install(src,dst,meta,entry,newmods)
        self.assertTrue(original.exists())
        self.assertEqual(original.read_bytes(),
                         b"owner signed bytecode cache changed after launch")
        self.assertFalse((mod.runtime(clone)/"__pycache__").exists())
        self.assertFalse((mod.runtime(clone)/mod.BOOT_ENTRY).read_bytes()==
                         (self.folder/mod.BOOT_ENTRY).read_bytes())

    def test_non_bytecode_inside_staged_cache_rejected_without_parent_change(self):
        cache=self.folder/"__pycache__"
        cache.mkdir()
        forbidden=cache/"do-not-delete.txt"
        forbidden.write_bytes(b"KEEP ME; NOT A CACHE")
        src,dst,meta,entry,newmods,_=mod.inspect(self.src,self.dest)
        with self.assertRaisesRegex(mod.Stop,"unexpected non-bytecode"):
            mod.install(src,dst,meta,entry,newmods)
        self.assertEqual(forbidden.read_bytes(),b"KEEP ME; NOT A CACHE")
        self.assertFalse(dst.exists())

    def test_parent_signature_or_authenticated_seal_failure_stops_preflight(self):
        with patch.object(mod.parent_seal,"verify_parent",
                          side_effect=mod.parent_seal.Stop("altered signed .py")):
            with self.assertRaisesRegex(mod.parent_seal.Stop,"altered"):
                mod.inspect(self.src,self.dest)
        self.assertFalse(self.dest.exists())

    def test_early_bytecode_suppression_must_be_unique_pinned_main_entry(self):
        main=self.folder/mod.BOOT_ENTRY
        main.write_text("import os\nimport tkinter\n")
        with self.assertRaisesRegex(mod.Stop,"not eligible"):
            mod.inspect(self.src,self.dest)

    def test_wrong_source_version_or_moved_entry_stops(self):
        meta=dict(self.meta,CFBundleName="Mismatched 1.3.12")
        (self.src/"Contents/Info.plist").write_bytes(plistlib.dumps(meta))
        with self.assertRaisesRegex(mod.Stop,"not exact B179"):
            mod.inspect(self.src,self.dest)
        (self.src/"Contents/Info.plist").write_bytes(plistlib.dumps(self.meta))
        (self.folder/mod.ENTRY).write_text(
            "import bboy_beta132_quick_ui as recovery\n")
        with self.assertRaisesRegex(mod.Stop,"one exact B179"):
            mod.inspect(self.src,self.dest)

    def test_parent_B179_backup_file_mutation_refused(self):
        script=self.folder/mod.prior.NEW_FILES[0]
        script.write_text("# altered previous FM821 backup reader\n")
        with self.assertRaisesRegex(mod.Stop,"backup backend altered"):
            mod.inspect(self.src,self.dest)

    def test_unexpected_module_before_parent_or_deleted_backup_refused(self):
        (self.folder/mod.NEW_FILES[0]).write_text("# previous run\n")
        with self.assertRaisesRegex(mod.Stop,"already exists"):
            mod.inspect(self.src,self.dest)
        (self.folder/mod.NEW_FILES[0]).unlink()
        (self.folder/mod.prior.NEW_FILES[1]).unlink()
        with self.assertRaisesRegex(mod.Stop,"RecoveryPanel missing"):
            mod.inspect(self.src,self.dest)

    def test_current_FWSC_sha_drift_stops_no_publish(self):
        self.fw.write_bytes(b"not original firmware")
        with self.assertRaisesRegex(mod.Stop,"FWSC asset differs"):
            mod.inspect(self.src,self.dest)
        self.assertFalse(self.dest.exists())

    def test_codesign_checker_rejects_invalid_clone_before_publish(self):
        original=self.executable.read_bytes()
        def fake_sign(app):
            self.assertEqual((app/"Contents/MacOS/B-Boy").read_bytes(),original)
            (app/"Contents/MacOS/B-Boy").write_bytes(
                original+b"NEW UNSAFE SIGNATURE")
        def verified(src,dst,exe):
            if src==dst:
                return {"macOS_signed_host_verified":True}
            raise mod.Stop("signed native Mac app rejected")
        with patch.object(mod.prior.parent,"signer",return_value=fake_sign),\
             patch.object(mod.prior,"verify_signed_native_host",
                          side_effect=verified),\
             patch.object(mod.prior,"_is_macos",return_value=True):
            src,dst,meta,entry,newmods,_=mod.inspect(self.src,self.dest)
            with self.assertRaisesRegex(mod.Stop,"signed native Mac app rejected"):
                mod.install(src,dst,meta,entry,newmods)
        self.assertFalse(self.dest.exists())
        self.assertEqual(self.executable.read_bytes(),original)

    def test_current_complete_backup_ui_inheritance_and_no_firmware_writes(self):
        contents=(ROOT/"companion/bboy_beta180_fm821_backup_ui.py").read_text()
        self.assertIn("import bboy_beta179_fm821_backup_ui as previous",contents)
        self.assertIn("class RecoveryPanel(previous.RecoveryPanel):",contents)
        self.assertIn("profile.read_connected(",contents)
        self.assertIn("profile.verify_snapshot(",contents)
        self.assertNotIn("drum.send(",contents)
        self.assertNotIn("ota_fwrite(",contents)
        installer=(ROOT/"scripts/install_beta180_fm821_complete_companion_v1313.py").read_text()
        self.assertIn("shutil.copytree(source,staged,symlinks=True)",installer)
        self.assertIn("not dest.exists()",installer)
        self.assertIn("verify(source,staged,meta,patched,modules,signed=False)",installer)
        self.assertIn("verify(source,staged,meta,patched,modules,signed=True)",installer)
        self.assertIn("parent_seal.verify_parent(source)",installer)
        self.assertIn("remove_only_staged_bytecode_cache(staged)",installer)
        self.assertIn("BOOT_REPLACEMENT",installer)
        self.assertNotIn("fw.rewrap(",installer)
        self.assertNotIn("mido.open_output(",installer)

if __name__=="__main__":
    unittest.main()
