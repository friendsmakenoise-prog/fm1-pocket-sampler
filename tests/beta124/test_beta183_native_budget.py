"""B183 non-flashable native budget, owner bootloader and Tx source gates."""
from __future__ import annotations
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts")]
import beta183_fm821_bulk_read_native_review as review

class B183BudgetTests(unittest.TestCase):
    def test_exact_original_B176_app_growth_left_for_new_protocol(self):
        x=review.model()
        self.assertEqual(x["original_B176_linked_app_bytes"],347152)
        self.assertEqual(x["original_B176_BBD1_gap_bytes"],4816)
        self.assertEqual(x["additional_app_growth_without_space_harvest_bytes"],720)
        self.assertEqual(x["required_BBD1_gap_bytes"],4096)
        self.assertFalse(x["new_271B_ota_tx_compatible_verified"])
        self.assertFalse(x["new_native_link_completed"])
        self.assertFalse(x["bootloader_independent_recovery_proven"])
        self.assertFalse(x["already_flashable"])
        self.assertFalse(x["FWSC_created"])
        self.assertFalse(x["device_access"])
        self.assertFalse(x["B177_ROM_light_flash_approved"])
        self.assertEqual(x["new_drum_read_replies_if_native_128B_is_proven"],3584)

    def test_all_original_B126_B174_services_byte_exact_and_source_only(self):
        self.assertTrue(review.check_sources())
        self.assertEqual(len(review.ORIGINAL_LEGACY_BLOBS),3)
        self.assertTrue(review.model()["legacy_0x06_restore_authorisation_preserved_by_hash"])
        self.assertFalse(review.model()["new_0x07_native_namespace_ambiguity_scanned_in_full_linked_source"])
        core=(ROOT/"hardware/ac791n/project/beta183_drum_bulk_read_core.h").read_text()
        adapter=(ROOT/"hardware/ac791n/project/beta183_drum_bulk_native_review.inc").read_text()
        self.assertIn("#ifndef B183_NATIVE_TX_271_AUDITED",adapter)
        self.assertIn("#ifndef B183_EXISTING_B126_HAL_AUDITED",adapter)
        self.assertIn("b126_flash_read(",adapter)
        self.assertIn("ota_wire_send(",adapter)
        self.assertIn("B183_BLOCK 128u",core)
        self.assertIn("B183_ACK 0x60u",core)
        self.assertIn("req[3]!=0x07u",core)
        self.assertIn("frame[3]!=0x07u",adapter)

    def test_changed_legacy_writer_even_one_byte_fails_review(self):
        with TemporaryDirectory() as temp:
            target=Path(temp)
            ps=["beta126_drum_wire_core.h",
                "beta174_drum_restore_service.c",
                "beta174_restore_auth_service.c",
                "beta183_drum_bulk_read_core.h",
                "beta183_drum_bulk_native_review.inc"]
            project=target/"hardware/ac791n/project"
            project.mkdir(parents=True)
            for filename in ps:
                src=ROOT/"hardware/ac791n/project"/filename
                shutil.copyfile(src,project/filename)
            companion=target/"companion";companion.mkdir()
            shutil.copyfile(
                ROOT/"companion/bboy_beta183_drum_bulk_wire.py",
                companion/"bboy_beta183_drum_bulk_wire.py")
            self.assertTrue(review.check_sources(target))
            mod=project/"beta126_drum_wire_core.h"
            mod.write_bytes(mod.read_bytes()+b"\n/* modified */")
            with self.assertRaisesRegex(review.Stop,"was changed"):
                review.check_sources(target)

    def test_nonflashable_model_never_modifies_or_formats_a_FWSC(self):
        script=(ROOT/"scripts/beta183_fm821_bulk_read_native_review.py").read_text()
        for forbidden in ("mido.open_output(", "fl_erase(", "fw.rewrap(",
                          "os.rename(", "flash_writable(", "ota_fwrite(",
                          "mflasher."):
            self.assertNotIn(forbidden,script)
        self.assertIn('"new_native_link_completed":False',script)
        self.assertIn('"FWSC_created":False',script)

if __name__=="__main__":
    unittest.main()
