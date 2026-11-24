"""B181 Mac 1.3.13 signed parent audit: ONLY .pyc-only drift may be copied.

Synthetic .app fixtures, signed envelope and simulated codesign status only.
Never touch owner Mac bundle, audio or connected hardware.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
import plistlib
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta181_mac_b180_parent_seal_diagnostic as diag

class B181B180MacParentTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app=Path(temp.name)/"Original Complete FM821 B180 1.3.13.app"
        self.rt=self.app/"Contents/Resources/CompanionRuntime"
        self.rt.mkdir(parents=True)
        mac=self.app/"Contents/MacOS"
        mac.mkdir(parents=True)
        self.exe=mac/"BBoyNative"
        self.exe.write_bytes(b"\xcf\xfa\xed\xfe"+"SYNTHETIC MAC".encode())
        self.meta={
            "CFBundleName":diag.parent.DISPLAY,
            "CFBundleDisplayName":diag.parent.DISPLAY,
            "CFBundleIdentifier":"org.bboy.test"+diag.parent.SUFFIX,
            "CFBundleExecutable":"BBoyNative"}
        (self.app/"Contents/Info.plist").write_bytes(plistlib.dumps(self.meta))
        self.files=[]
        for n in range(45):
            self.files.append(self.rt/f"module_{n:03}.py")
            self.files[-1].write_bytes(f"# signed file {n}\n".encode())
        self.boot=self.rt/"bboy_companion.py"
        self.boot.write_text(
            "from __future__ import annotations\n"
            "import sys as _bboy_b180_sys\n"
            "_bboy_b180_sys.dont_write_bytecode = True\n")
        self.files.append(self.boot)
        self.cache=self.rt/"__pycache__"/"module_01.cpython-313.pyc"
        self.cache.parent.mkdir()
        self.cache.write_bytes(b"SIGNED PYC BEFORE EXECUTION")
        self.files.append(self.cache)
        self.fw=self.app/"Contents/Resources/original_fm821.fwsc"
        self.fw.write_bytes(b"SIGNED FM821 FIRMWARE")
        self.files.append(self.fw)
        self.sources=diag.parent.read_modules()
        for name,src in self.sources.items():
            f=self.rt/name
            f.write_text(src)
            self.files.append(f)
        self.sig=self.app/"Contents/_CodeSignature/CodeResources"
        self.sig.parent.mkdir()
        self.rewrite_signature()
        patches=[
            patch.object(diag.parent,"runtime",return_value=self.rt),
            patch.object(diag.resource_audit.parent,"runtime",
                         return_value=self.rt),
            patch.object(diag.parent.prior.parent,"audit_runtime",
                         return_value={
                             "current_physical_identity":"FM-1_821",
                             "current_drum_fwsc_sha256":
                                 diag.parent.prior.parent.FW_SHA,
                             "full_python_modules_ast_checked":len(self.files)}),
        ]
        for p in patches:
            p.start();self.addCleanup(p.stop)

    def rewrite_signature(self):
        files={}
        for f in self.files:
            key=f.relative_to(self.app/"Contents").as_posix()
            files[key]={"hash2":hashlib.sha256(f.read_bytes()).digest()}
        self.sig.write_bytes(plistlib.dumps({"files2":files}))

    def check(self,strict_pass=False,native_pass=True):
        def codesign(app,ignore_resources=False):
            if ignore_resources:
                return native_pass,("signed native invalid" if not native_pass
                                    else "")
            return strict_pass,("a sealed resource is missing or invalid"
                                if not strict_pass else "")
        with patch.object(diag.sys,"platform","darwin"),\
             patch.object(diag.resource_audit,"_codesign",
                          side_effect=codesign):
            return diag.inspect(self.app)

    def test_only_signed_pyc_drift_plus_two_new_generated_caches_is_accepted(self):
        self.cache.write_bytes(b"RUNTIME RECOMPILED A PYC")
        other=self.cache.parent/"extra_one.cpython-313.pyc"
        third=self.cache.parent/"extra_two.cpython-313.pyc"
        other.write_bytes(b"new cache 1");third.write_bytes(b"new cache 2")
        original={p.relative_to(self.app).as_posix():p.read_bytes()
                  for p in self.app.rglob("*") if p.is_file()}
        result=self.check()
        self.assertEqual(
            result["status"],
            "PASS_B180_1313_SIGNED_NATIVE_AND_NONCACHE_SEAL__PYC_ONLY_DRIFT")
        self.assertTrue(result["accepted_for_macOS_clone"])
        self.assertTrue(result["source_macOS_native_signature_verified"])
        self.assertFalse(result["source_macOS_strict_signature_verified"])
        self.assertTrue(result["source_cache_only_drift_verified"])
        self.assertEqual(result["changed_signed_bytecode_count"],1)
        self.assertEqual(result["new_generated_bytecode_count"],2)
        self.assertEqual(result["changed_non_cache_resources_count"],0)
        self.assertFalse(result["B177_flash_approved"])
        after={p.relative_to(self.app).as_posix():p.read_bytes()
               for p in self.app.rglob("*") if p.is_file()}
        self.assertEqual(original,after)

    def test_original_full_strict_signature_is_preferred_and_keeps_readonly(self):
        result=self.check(strict_pass=True)
        self.assertEqual(result["status"],
                         "PASS_B180_1313_FULL_STRICT_SIGNATURE")
        self.assertTrue(result["source_macOS_strict_signature_verified"])
        self.assertFalse(result["source_modified"])
        self.assertFalse(result["physical_access"])

    def test_modified_signed_B180_python_source_stops(self):
        self.cache.write_bytes(b"recompiled pyc")
        p=self.rt/next(iter(self.sources))
        p.write_text("# modified original B180 reader\n")
        with self.assertRaisesRegex(diag.Stop,"B180 read-only module changed"):
            self.check()

    def test_modified_noncache_signed_fwsc_stops_despite_valid_native(self):
        self.cache.write_bytes(b"recompiled pyc")
        self.fw.write_bytes(b"CHANGED SIGNED FWSC")
        with self.assertRaisesRegex(diag.Stop,"non-cache resource seal"):
            self.check()

    def test_unsigned_new_python_in_signed_resources_stops(self):
        self.cache.write_bytes(b"recompiled pyc")
        (self.app/"Contents/Resources/new_hidden_code.py").write_text(
            "print('unsealed')")
        with self.assertRaisesRegex(diag.Stop,"non-cache resource seal"):
            self.check()

    def test_native_signature_failure_stops_even_if_only_pyc_changed(self):
        self.cache.write_bytes(b"recompiled pyc")
        with self.assertRaisesRegex(diag.Stop,"native host"):
            self.check(native_pass=False)

    def test_no_cache_evidence_with_failed_full_seal_stops(self):
        with self.assertRaisesRegex(diag.Stop,"NOT proven cache-only"):
            self.check()

    def test_wrong_parent_version_stops_before_any_signed_cache_fallback(self):
        bad=dict(self.meta,CFBundleDisplayName="Companion 1.3.12")
        (self.app/"Contents/Info.plist").write_bytes(plistlib.dumps(bad))
        with self.assertRaisesRegex(diag.Stop,"NOT the exact"):
            self.check()

    def test_displaced_runtime_directory_stops(self):
        with patch.object(diag.parent,"runtime",
                          return_value=self.app/"Contents/MacOS"):
            with self.assertRaisesRegex(diag.Stop,"approved full runtime"):
                self.check()

    def test_report_is_readonly_and_source_never_flash_or_resigns(self):
        txt=(ROOT/"scripts/beta181_mac_b180_parent_seal_diagnostic.py").read_text()
        for forbidden in ("ota_fwrite(", "fl_erase(", "mflasher.",
                          "os.rename(", ".unlink(", "mido.open_output(",
                          '["--force"]'):
            self.assertNotIn(forbidden,txt)
        self.assertIn("resource_audit.audit_resource_envelope(app)",txt)
        self.assertIn("parent.read_modules()",txt)
        self.assertIn("source_modified",txt)

if __name__=="__main__":
    unittest.main()
