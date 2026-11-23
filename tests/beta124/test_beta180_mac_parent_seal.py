"""B180 signed .app parent: strict resources and Python-cache-only fallback.

Synthetic CodeResources manifest and fake codesign outcomes only.
Does NOT contact user Mac, run codesign, import or write to owner bundle.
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
import beta180_mac_parent_seal_diagnostic as audit

class B180OriginalMacSealTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app=Path(tmp.name)/"FM821 1.3.12.app"
        self.r=self.app/"Contents/Resources/CompanionRuntime"
        self.r.mkdir(parents=True)
        self.exe=self.app/"Contents/MacOS/B-Boy"
        self.exe.parent.mkdir(parents=True)
        self.exe.write_bytes(b"\xcf\xfa\xed\xfe"+"TEST-ONLY-MACHO".encode())
        self.meta={
            "CFBundleName":audit.parent.DISPLAY,
            "CFBundleDisplayName":audit.parent.DISPLAY,
            "CFBundleIdentifier":"org.example.bboy"+audit.parent.SUFFIX,
            "CFBundleExecutable":"B-Boy"}
        (self.app/"Contents/Info.plist").write_bytes(plistlib.dumps(self.meta))
        self.entries={}
        (self.r/"bboy_companion.py").write_bytes(
            b"from __future__ import annotations\n")
        self.entries["Resources/CompanionRuntime/bboy_companion.py"]={
            "hash2":hashlib.sha256(
                (self.r/"bboy_companion.py").read_bytes()).digest()}
        for n in range(44):
            f=self.r/f"module_{n:02}.py"
            f.write_bytes(f"# signed module {n}\n".encode())
            key="Resources/CompanionRuntime/"+f.name
            self.entries[key]={"hash2":hashlib.sha256(f.read_bytes()).digest()}
        self.cached=self.r/"__pycache__/module_01.cpython-313.pyc"
        self.cached.parent.mkdir()
        self.cached.write_bytes(b"INITIAL SIGNED PYC")
        self.cache_key="Resources/CompanionRuntime/__pycache__/"+self.cached.name
        self.entries[self.cache_key]={
            "hash2":hashlib.sha256(self.cached.read_bytes()).digest()}
        sealed=self.app/"Contents/_CodeSignature/CodeResources"
        sealed.parent.mkdir()
        sealed.write_bytes(plistlib.dumps({"files2":self.entries}))
        self.calls=[]
        def fake_codesign(app,ignore_resources=False):
            self.calls.append(ignore_resources)
            return ((True,"") if ignore_resources else
                    (False,"a sealed resource is missing or invalid"))
        self.fake=fake_codesign
        resolver=patch.object(audit.parent,"runtime",return_value=self.r)
        resolver.start()
        self.addCleanup(resolver.stop)

    def test_resources_root_runtime_variant_from_B166_is_supported(self):
        # Real installed Companion can put bboy_companion.py directly in
        # Contents/Resources (not under /CompanionRuntime). Preserve the
        # B166-approved runtime choice rather than guessing one directory.
        resources=self.r.parent
        for child in list(self.r.iterdir()):
            child.rename(resources/child.name)
        self.r.rmdir()
        self.r=resources
        self.cached=resources/"__pycache__/module_01.cpython-313.pyc"
        self.cache_key="Resources/__pycache__/"+self.cached.name
        new_entries={}
        for oldkey,info in self.entries.items():
            new_entries[oldkey.replace(
                "Resources/CompanionRuntime/","Resources/",1)]=info
        self.entries=new_entries
        (self.app/"Contents/_CodeSignature/CodeResources").write_bytes(
            plistlib.dumps({"files2":self.entries}))
        self.cached.write_bytes(b"REGENERATED ROOT RESOURCE PYC")
        with patch.object(audit.parent,"runtime",return_value=resources),\
             patch.object(audit.sys,"platform","darwin"),\
             patch.object(audit,"_codesign",side_effect=self.fake):
            result=audit.verify_parent(self.app)
        self.assertEqual(result["cache_mismatches"],1)
        self.assertEqual(result["source_modified"],False)
        self.assertTrue(result["cache_only_resource_drift_verified"])

    def test_wrong_runtime_layout_stops_even_with_cache_only_changes(self):
        self.cached.write_bytes(b"REGENERATED PYC")
        with patch.object(audit.parent,"runtime",
                          return_value=self.app/"Contents/MacOS"),\
             patch.object(audit.sys,"platform","darwin"),\
             patch.object(audit,"_codesign",side_effect=self.fake):
            with self.assertRaisesRegex(audit.Stop,"B166-approved"):
                audit.verify_parent(self.app)

    def test_valid_native_with_exact_signed_noncache_allows_only_pyc_drift(self):
        self.cached.write_bytes(b"REGENERATED PYC after first GUI launch")
        with patch.object(audit.sys,"platform","darwin"),\
             patch.object(audit,"_codesign",side_effect=self.fake):
            verdict=audit.verify_parent(self.app)
        self.assertEqual(self.calls,[False,True])
        self.assertEqual(verdict["cache_mismatches"],1)
        self.assertEqual(verdict["new_cache_files"],0)
        self.assertTrue(verdict["parent_accepted_for_clone_on_this_host"])
        self.assertTrue(verdict["cache_only_resource_drift_verified"])
        self.assertTrue(verdict["macOS_native_signature_verified"])
        self.assertFalse(verdict["macOS_full_signature_verified"])
        self.assertFalse(verdict["source_modified"])

    def test_new_unsealed_python_cache_allowed_after_signed_native_verification(self):
        self.cached.unlink()
        key=self.cache_key
        self.entries.pop(key)
        sealed=self.app/"Contents/_CodeSignature/CodeResources"
        sealed.write_bytes(plistlib.dumps({"files2":self.entries}))
        newcache=self.r/"__pycache__/module_05.cpython-314.pyc"
        newcache.write_bytes(b"UNSIGNED GENERATED CACHE")
        with patch.object(audit.sys,"platform","darwin"),\
             patch.object(audit,"_codesign",side_effect=self.fake):
            result=audit.verify_parent(self.app)
        self.assertEqual(result["new_cache_files"],1)
        self.assertEqual(result["cache_mismatches"],0)

    def test_changed_signed_python_source_must_stop_even_with_valid_native(self):
        self.cached.write_bytes(b"REGENERATED PYC")
        (self.r/"module_10.py").write_bytes(b"UNEXPECTED SOURCE CHANGE")
        with patch.object(audit.sys,"platform","darwin"),\
             patch.object(audit,"_codesign",side_effect=self.fake):
            with self.assertRaisesRegex(audit.Stop,"non-cache SIGNED resource"):
                audit.verify_parent(self.app)

    def test_missing_signed_source_must_stop_even_if_bytecode_modified(self):
        self.cached.write_bytes(b"REGENERATED PYC")
        (self.r/"module_11.py").unlink()
        with patch.object(audit.sys,"platform","darwin"),\
             patch.object(audit,"_codesign",side_effect=self.fake):
            with self.assertRaisesRegex(audit.Stop,"non-cache SIGNED resource"):
                audit.verify_parent(self.app)

    def test_unsealed_new_python_script_must_stop(self):
        self.cached.write_bytes(b"REGENERATED PYC")
        (self.r/"malicious_new.py").write_bytes(b"do not trust me")
        with patch.object(audit.sys,"platform","darwin"),\
             patch.object(audit,"_codesign",side_effect=self.fake):
            with self.assertRaisesRegex(audit.Stop,"non-cache SIGNED resource"):
                audit.verify_parent(self.app)

    def test_unsealed_firmware_file_must_stop(self):
        self.cached.write_bytes(b"REGENERATED PYC")
        (self.r/"fake_extra.fwsc").write_bytes(b"NOT an authorised firmware")
        with patch.object(audit.sys,"platform","darwin"),\
             patch.object(audit,"_codesign",side_effect=self.fake):
            with self.assertRaisesRegex(audit.Stop,"non-cache SIGNED resource"):
                audit.verify_parent(self.app)

    def test_unsealed_python_at_resources_root_is_also_refused(self):
        self.cached.write_bytes(b"REGENERATED PYC")
        (self.app/"Contents/Resources/sneaky.py").write_bytes(
            b"# unsigned Python outside CompanionRuntime")
        with patch.object(audit.sys,"platform","darwin"),\
             patch.object(audit,"_codesign",side_effect=self.fake):
            with self.assertRaisesRegex(audit.Stop,"non-cache SIGNED resource"):
                audit.verify_parent(self.app)

    def test_native_signature_rejection_must_stop_despite_sole_pyc_drift(self):
        self.cached.write_bytes(b"REGENERATED PYC")
        def broken(app,ignore_resources=False):
            return False,"signed code directory invalid"
        with patch.object(audit.sys,"platform","darwin"),\
             patch.object(audit,"_codesign",side_effect=broken):
            with self.assertRaisesRegex(audit.Stop,"native code/Info.plist"):
                audit.verify_parent(self.app)

    def test_no_cache_drift_still_stop_when_strict_signature_fails(self):
        with patch.object(audit.sys,"platform","darwin"),\
             patch.object(audit,"_codesign",side_effect=self.fake):
            with self.assertRaisesRegex(audit.Stop,"NO demonstrable Python"):
                audit.verify_parent(self.app)

    def test_full_codesign_pass_keeps_strict_success_path(self):
        with patch.object(audit.sys,"platform","darwin"),\
             patch.object(audit,"_codesign",return_value=(True,"")) as check:
            verdict=audit.verify_parent(self.app)
        self.assertTrue(verdict["macOS_full_signature_verified"])
        self.assertFalse(verdict["cache_only_resource_drift_verified"])
        self.assertEqual(check.call_count,1)

    def test_code_resources_path_escape_is_always_refused(self):
        with self.assertRaisesRegex(audit.Stop,"unsafe/non-Resources"):
            audit._safe_resource_key("Resources/../MacOS/B-Boy")
        with self.assertRaisesRegex(audit.Stop,"unsafe/non-Resources"):
            audit._safe_resource_key("MacOS/B-Boy")

    def test_never_edits_parent_on_cache_audit(self):
        self.cached.write_bytes(b"REGENERATED PYC")
        before={p.relative_to(self.app).as_posix():p.read_bytes()
                for p in self.app.rglob("*") if p.is_file()}
        with patch.object(audit.sys,"platform","darwin"),\
             patch.object(audit,"_codesign",side_effect=self.fake):
            audit.verify_parent(self.app)
        after={p.relative_to(self.app).as_posix():p.read_bytes()
               for p in self.app.rglob("*") if p.is_file()}
        self.assertEqual(before,after)

if __name__=="__main__":
    unittest.main()
