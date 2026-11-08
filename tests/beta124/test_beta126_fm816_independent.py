"""FM816 independent full UFW/JLFS writer package audit — host synthetic regression.

Never runs Mac JieLi, MIDI, USB, M-UPGRADE or physical NOR operations.
All synthetic packages reuse original 16 ROM sample arrays and valid UFW.
"""
from __future__ import annotations
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),str(ROOT/"tests/beta124")]
import beta126_fm816_independent_preflight as auditor
import test_beta126_fm816_writer as fm816_test
import test_beta125_fm815_independent as fm815_test

class FM816IndependentPackageAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fm816_test.FM816WriterParity.setUpClass()
        fm815_test.FM815IndependentReviewTests.setUpClass()
        cls.new=fm816_test.FM816WriterParity
        cls.old=fm815_test.FM815IndependentReviewTests
        cls.manifest={
            **cls.new.manifest,
            "status":"FM816 WRITER PACKAGE PASS — REVIEW ONLY / DO NOT FLASH",
            "ram_remaining":3504,
            "app_write_interruption_can_break_boot":True
        }

    def audit(self,firmware=None,linked=None,report=None,old=None,bank_sha=None):
        return auditor.audit_bytes(
            self.old.good if old is None else old,
            self.new.candidate if firmware is None else firmware,
            self.new.native if linked is None else linked,
            self.manifest if report is None else report,
            self.old.rom,
            auditor.sha(self.new.bank) if bank_sha is None else bank_sha)

    def test_exact_physical_app_area_crc_window_matches_JLFS(self):
        from stagebe_package import CFG,CFG_LEN
        adapter=(ROOT/"hardware/ac791n/project/beta126_drum_firmware.c").read_text()
        self.assertEqual(CFG+CFG_LEN-0x4020,582203)
        self.assertEqual(adapter.count(
            "b126_app_crc_window(0x4020u,582203u)"),2)
        self.assertNotIn("b126_app_crc_window(0x4020u,582235u)",adapter)

    def test_full_valid_ufw_and_rom_fallbacks_preserved(self):
        old_sha=auditor.fm814.BBD1_SHA
        try:
            auditor.fm814.BBD1_SHA=auditor.sha(self.new.bank)
            result=self.audit()
        finally:
            auditor.fm814.BBD1_SHA=old_sha
        self.assertTrue(result["all_16_fallback_ROM_sounds_preserved"])
        self.assertTrue(result["protected_boot_CFG_VM_and_sound_regions_unchanged"])
        self.assertTrue(result["both_JLFS_CRCs_valid"])
        self.assertEqual(result["linked_app_bytes"],len(self.new.native))
        self.assertFalse(result["flash_approved"])
        self.assertFalse(result["hardware_writer_verified"])

    def test_no_tampered_program_manifest_or_false_approval(self):
        with self.assertRaises(auditor.Stop):
            self.audit(linked=self.new.native[:-4])
        with self.assertRaisesRegex(auditor.Stop,"review report"):
            self.audit(report=dict(self.manifest,flash_approved=True,
                                   fm816_review_only_fwsc_sha256="0"*64))
        with self.assertRaisesRegex(auditor.Stop,"unsafe physical"):
            self.audit(report=dict(self.manifest,flash_approved=True))
        with self.assertRaisesRegex(auditor.Stop,"RAM"):
            self.audit(report=dict(self.manifest,ram_remaining=128))
        with self.assertRaisesRegex(auditor.Stop,"unsafe physical"):
            self.audit(report=dict(self.manifest,bootloader_power_cut_recovery_proven=True))

    def test_wrong_bank_digest_and_broken_fwsc_fail(self):
        with self.assertRaisesRegex(auditor.Stop,"Kick"):
            self.audit(bank_sha="f"*64)
        bad=bytearray(self.new.candidate)
        bad[0]^=1
        with self.assertRaises((auditor.Stop,ValueError)):
            self.audit(firmware=bytes(bad))

    def test_rom_sample_replacement_does_not_pass_native_audit(self):
        wrong=bytearray(self.new.native)
        # The ROM arrays must be immutable and present exactly once each.
        sample=self.old.rom.samples[0]
        off=wrong.find(sample)
        self.assertGreaterEqual(off,0)
        wrong[off]^=1
        with self.assertRaises(auditor.Stop):
            self.audit(linked=bytes(wrong))

if __name__=="__main__":
    unittest.main()
