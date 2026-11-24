"""B182 exact signed 1.3.14 Mac parent: only bytecode-cache drift permitted.

No real Mac codesign; simulated envelope and positive/negative device-free
source checks. An unsigned .py/FWSC must always STOP even with .pyc drift.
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
import beta182_mac_b181_parent_seal_diagnostic as diag

class B182ExactParentSealTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory();self.addCleanup(t.cleanup)
        self.app=Path(t.name)/"Complete Signed B181 1.3.14.app"
        self.rt=self.app/"Contents/Resources/CompanionRuntime"
        self.rt.mkdir(parents=True)
        self.exe=self.app/"Contents/MacOS/BBoyNative"
        self.exe.parent.mkdir(parents=True)
        self.exe.write_bytes(b"\xcf\xfa\xed\xfe"+b"SYNTHETIC-BBOY")
        meta={"CFBundleName":diag.parent.DISPLAY,
              "CFBundleDisplayName":diag.parent.DISPLAY,
              "CFBundleIdentifier":"org.test.bboy"+diag.parent.SUFFIX,
              "CFBundleExecutable":"BBoyNative"}
        (self.app/"Contents/Info.plist").write_bytes(plistlib.dumps(meta))
        self.boot=self.rt/"bboy_companion.py"
        self.boot.write_text(
            "from __future__ import annotations\n"
            "import sys as _bboy_b180_sys\n"
            "_bboy_b180_sys.dont_write_bytecode = True\n")
        self.files=[self.boot]
        for i in range(43):
            p=self.rt/f"original_{i:02}.py"
            p.write_text(f"# original verified module {i}\n")
            self.files.append(p)
        for name in diag.ACCEPTED_B181_GIT_BLOBS:
            p=self.rt/name
            p.write_text(
                (ROOT/"companion"/name).read_text(encoding="utf-8"))
            self.files.append(p)
        for name,content in diag.parent.prior.read_modules().items():
            p=self.rt/name
            p.write_text(content)
            self.files.append(p)
        for name in diag.parent.prior.prior.NEW_FILES:
            p=self.rt/name
            p.write_text("# stable signed B179 module\n")
            self.files.append(p)
        self.fw=self.app/"Contents/Resources/OriginalFM821.fwsc"
        self.fw.write_bytes(b"ORIGINAL STRICT FM821")
        self.files.append(self.fw)
        self.cache=self.rt/"__pycache__/original_00.cpython-313.pyc"
        self.cache.parent.mkdir()
        self.cache.write_bytes(b"ORIGINAL-SIGNED-CACHE")
        self.files.append(self.cache)
        self.seal=self.app/"Contents/_CodeSignature/CodeResources"
        self.seal.parent.mkdir()
        self.seal.write_bytes(plistlib.dumps({"files2":{
            p.relative_to(self.app/"Contents").as_posix():
                {"hash2":hashlib.sha256(p.read_bytes()).digest()}
            for p in self.files}}))
        firmware_hash=hashlib.sha256(self.fw.read_bytes()).hexdigest()
        patches=[
            patch.object(diag.parent,"runtime",return_value=self.rt),
            patch.object(diag.seal.parent,"runtime",return_value=self.rt),
            patch.object(diag.parent.prior.prior.parent,"audit_runtime",
                return_value={
                    "current_physical_identity":"FM-1_821",
                    "current_drum_fwsc_sha256":firmware_hash,
                    "full_python_modules_ast_checked":len(self.files)}),
            patch.object(diag.parent.prior.prior.parent,"resource_path",
                         return_value=self.fw),
            patch.object(diag.parent.prior.prior.parent,"FW_SHA",
                         firmware_hash),
            patch.object(diag.parent.prior.prior.parent,"RETAINED_STAGES",()),
        ]
        for p in patches:p.start();self.addCleanup(p.stop)

    def check(self,*,strict=False,native=True):
        def fake_codesign(app,ignore_resources=False):
            if ignore_resources:
                return native,("" if native else "native code invalid")
            return strict,("" if strict else "a sealed resource is missing")
        with patch.object(diag.sys,"platform","darwin"),\
             patch.object(diag.seal,"_codesign",side_effect=fake_codesign):
            return diag.inspect(self.app)

    def test_valid_native_source_with_exact_cache_only_changes_is_accepted(self):
        self.cache.write_bytes(b"RECOMPILED PYC")
        extra=self.cache.parent/"extra.cpython-313.pyc"
        extra.write_bytes(b"new python cache")
        original={p.relative_to(self.app).as_posix():p.read_bytes()
                  for p in self.app.rglob("*") if p.is_file()}
        result=self.check()
        self.assertEqual(result["status"],
            "PASS_B181_1314_SIGNED_NATIVE_AND_NONCACHE_SHA__PYC_ONLY_DRIFT")
        self.assertTrue(result["accepted_for_mac_clone"])
        self.assertTrue(result["macOS_parent_signed_native_verified"])
        self.assertFalse(result["macOS_parent_full_signature_verified"])
        self.assertEqual(result["changed_signed_pycs"],1)
        self.assertEqual(result["new_unsigned_pycs"],1)
        self.assertFalse(result["B177_flash_approved"])
        self.assertFalse(result["source_modified"])
        after={p.relative_to(self.app).as_posix():p.read_bytes()
               for p in self.app.rglob("*") if p.is_file()}
        self.assertEqual(original,after)

    def test_valid_full_signed_app_accepted_without_cache_drift(self):
        result=self.check(strict=True)
        self.assertTrue(result["macOS_parent_full_signature_verified"])
        self.assertFalse(result["parent_cache_only_seal_drift_verified"])

    def test_modified_B181_sound_reader_source_stops_before_codesign(self):
        path=self.rt/"bboy_beta181_fm821_abc_readonly.py"
        path.write_text("# malicious modified reader")
        with self.assertRaisesRegex(diag.Stop,"reviewed versions"):
            self.check(strict=True)

    def test_modified_signed_FWSC_stops_even_if_native_signed(self):
        self.cache.write_bytes(b"RECOMPILED PYC")
        self.fw.write_bytes(b"FWSC CONTENT TAMPER")
        with self.assertRaisesRegex(diag.Stop,"FWSC"):
            self.check()

    def test_unsealed_python_script_stops_cache_exception(self):
        self.cache.write_bytes(b"RECOMPILED PYC")
        (self.app/"Contents/Resources/unsigned.py").write_text(
            "print('unsealed')")
        with self.assertRaisesRegex(diag.Stop,"non-cache signed resource"):
            self.check()

    def test_native_codesign_failure_stops_even_if_only_cache_drift(self):
        self.cache.write_bytes(b"RECOMPILED PYC")
        with self.assertRaisesRegex(diag.Stop,"signed native host"):
            self.check(native=False)

    def test_no_demonstrable_pyc_drift_means_stop(self):
        with self.assertRaisesRegex(diag.Stop,"no proven cache-only"):
            self.check()

    def test_macos_owner_source_always_requires_original_macho(self):
        self.exe.write_bytes(b"FAKE UNVERIFIED EXECUTABLE")
        with self.assertRaisesRegex(diag.Stop,"not Mach-O"):
            self.check(strict=True)

    def test_exact_pre_post_popup_releases_accepted_no_other_hashes(self):
        for name,allowed in diag.ACCEPTED_B181_GIT_BLOBS.items():
            self.assertEqual(len(allowed),2)
            p=self.rt/name
            self.assertIn(diag.git_blob_hash(p.read_bytes()),allowed)
            self.assertEqual(len(next(iter(allowed))),40)

if __name__=="__main__":
    unittest.main()
