"""FM815 real-FWSC offline one-pad rehearsal, synthetic full-package tests."""
from __future__ import annotations
import sys
from pathlib import Path
from unittest.mock import patch
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),str(ROOT/"tests/beta124")]
import stageaz_fwsc as fw
import beta125_crc_neutral_drum as neutral
import beta125_fm815_real_fwsc_pad_rehearsal as rehearsal
import test_beta125_fm815_independent as fixture

class FM815OfflineRehearsalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.FM815IndependentReviewTests.setUpClass()
        cls.package=fixture.FM815IndependentReviewTests
        _,members=fw.parse(cls.package.candidate,"FM-1_815")
        cls.plain=fw.decrypt_flash(members[0]["raw"])

    def test_exact_encrypted_sector_exposure_with_first_and_last_pads(self):
        with patch.object(neutral,"BBD1_SHA",rehearsal.digest(self.package.bank)):
            for key in (1,2,16):
                state=rehearsal.rehearse(self.plain,key)
                self.assertTrue(state["app_crc16_preserved"])
                self.assertTrue(state["area_crc16_preserved"])
                self.assertTrue(state["both_bn25_headers_valid"])
                self.assertTrue(state["all_other_15_drums_unchanged"])
                self.assertEqual(state["physical_key"],key)
                self.assertTrue(state["modified_physical_4k_sectors"])
                self.assertGreater(state["intermediate_states_with_invalid_boot_crc"],0)
                self.assertLessEqual(
                    state["intermediate_states_with_invalid_boot_crc"],
                    state["intermediate_complete_sector_states_tested"])
                self.assertFalse(state["manufacturer_bootloader_recovery_proven"])
                self.assertFalse(state["ram_executed_xip_flash_writes_proven"])
                self.assertFalse(state["flash_approved"])
                self.assertFalse(state["runtime_transfer_implemented"])

    def test_reject_corrupt_boot_area_and_wrong_bank(self):
        changed=bytearray(self.plain)
        changed[0x4120]^=1
        with patch.object(neutral,"BBD1_SHA",rehearsal.digest(self.package.bank)):
            with self.assertRaises(rehearsal.Stop):
                rehearsal.rehearse(bytes(changed),2)
        with self.assertRaisesRegex(rehearsal.Stop,"custom Kick"):
            rehearsal.rehearse(self.plain,2)
        with self.assertRaisesRegex(rehearsal.Stop,"key"):
            rehearsal.rehearse(self.plain,0)

    def test_legacy_kit_reconstitution_matches_every_voice(self):
        source=self.plain[neutral.BASE:neutral.END]
        kit=rehearsal.current_kit(source)
        self.assertEqual(kit.samples,self.package.model.kit.samples)
        self.assertEqual(len(kit.samples),16)
        self.assertEqual(len(kit.names),16)

if __name__=="__main__":
    unittest.main()
