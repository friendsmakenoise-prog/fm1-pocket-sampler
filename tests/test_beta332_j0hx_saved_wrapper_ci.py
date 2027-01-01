"""B332 saved-FM857 FM858 wrapper source-only regression tests.

Generic GitHub runners do not have private accepted B317/B326/B327/B331
owner archives; those specific tests are explicitly SKIPPED on CI rather
than mistaken for hardware acceptance.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta332_j0hx_fm858_saved_wrapper_review as b332

class B332SavedWrapper(unittest.TestCase):
    def test_original_immutable_native_and_fwsc_hashes_pinned(self):
        self.assertEqual(b332.INPUTS["b317"][1],
            "ae46fa6a1023eff0420dd4070ce8709cdb5670175b4363454802526c56124ae5")
        self.assertEqual(b332.INPUTS["b326"][1],
            "327183a2917350d20a0232a621727995735cd14fab2dad7dbe5e310c0fa7c2ec")
        self.assertEqual(b332.INPUTS["b327"][1],
            "25025e16e7b4224ca9cc8a6bea5cb4fe735d28b316d5b00360f96fc8aced7f1c")
        self.assertEqual(b332.INPUTS["b331"][1],
            "cfdd36b693f01aef958b9ef135aeb2fa1033187b513a165de5b0c6c1dcef00f3")
        self.assertEqual(b332.B331_NATIVE_BYTES,185096)
        self.assertLess(b332.B331_NATIVE_BYTES,b332.MAX_FM857_ORIGINAL_EXE)
        self.assertEqual(b332.MAX_FM857_ORIGINAL_EXE-b332.B331_NATIVE_BYTES,84)
        self.assertEqual(b332.B331_NATIVE_SHA,
            "f4435749617addc582e17a00009515844b3ba47449cac8a57d51a35a4a425c39")
        self.assertEqual(b332.B332_FWSC_SHA,
            "eda9557d897fb8753c8eec334408357db2c4b5a96e2fce1924b1a0668bfb45e0")
        self.assertIn("REVIEW_ONLY",b332.OUTPUT)
    def test_no_unsafe_firmware_approval_and_positive_controls(self):
        source=(ROOT/"scripts/beta332_j0hx_fm858_saved_wrapper_review.py").read_text()
        for phrase in (
            "b327.generate(z317,z326)",
            "second_positive_fwsc==z327.read(b327.B327_FWSC)",
            "b315.package(app,old,app_bytes=B331_NATIVE_BYTES)",
            "app==z331.read(\"B313_TIMER_PROBE_REBASED_APP_REVIEW_ONLY_DO_NOT_FLASH.bin\")",
            "original_B331_legacy_B314_named_app_is_not_final=True",
            "newplain" if False else "fresh[b315.APP+B331_NATIVE_BYTES:]==unchanged",
            "len(header_changes)==8",
            "report.pop(stale,None)",
            "flash_approved=False",
            "hardware_trial_approved=False",
            "device_access=False",
            "current_physical_1MiB_NOR_readback_proven=False",
            "DO NOT FLASH",
        ):
            self.assertIn(phrase,source)
        self.assertNotIn("import mido",source)
        self.assertNotIn("import serial",source)
        self.assertNotIn("subprocess",source)
    def test_explicit_bad_archive_does_not_fall_back_to_good_copy(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            bad=Path(folder)/b332.INPUTS["b331"][0]
            bad.write_bytes(b"incorrect B331")
            with self.assertRaisesRegex(ValueError,"explicit SHA-pinned"):
                b332.locate("b331",bad)
    def test_actual_owner_four_archive_positive_controls_when_local(self):
        names={}
        for label,(filename,digest) in b332.INPUTS.items():
            dirs=[ROOT/"hardware/ac791n/build",Path.home()/"Downloads",Path("/mnt/data")]
            candidates=[d/filename for d in dirs]
            candidates+=list((ROOT/"hardware/ac791n/build").glob("B3*/"+filename))
            matches=[path for path in candidates
                     if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==digest]
            if not matches:self.skipTest("private SHA-pinned owner ZIPs absent in public CI")
            names[label]=matches[0]
        with b332.safezip(names["b317"]) as z317, \
             b332.safezip(names["b326"]) as z326, \
             b332.safezip(names["b327"]) as z327, \
             b332.safezip(names["b331"]) as z331:
            fwsc,report=b332.assemble(z317,z326,z327,z331)
            self.assertEqual(hashlib.sha256(fwsc).hexdigest(),b332.B332_FWSC_SHA)
            self.assertTrue(report["original_B317_FWSC_reproduced_byte_exact"])
            self.assertTrue(report["original_B327_FWSC_reproduced_byte_exact"])
            self.assertEqual(report["changed_decoded_flash_bytes_outside_approved_regions"],0)
            self.assertTrue(report["seven_nonflash_ufw_members_byte_identical"])
            self.assertEqual(report["saved_original_FM857_occupied_executable_headroom"],84)
            self.assertFalse(report["flash_approved"])
            self.assertFalse(report["current_physical_1MiB_NOR_readback_proven"])
            class AlteredB331:
                def read(self,name):
                    b=z331.read(name)
                    if name==b332.B331_NATIVE_NAME:
                        return b[:-1]+bytes((b[-1]^1,))
                    return b
            with self.assertRaisesRegex(ValueError,"B331 final J0HX app"):
                b332.assemble(z317,z326,z327,AlteredB331())

if __name__=="__main__":unittest.main()
