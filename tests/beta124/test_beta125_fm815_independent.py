"""Independent synthetic FM815 UFW/JLFS review tests, strictly off-device."""
from __future__ import annotations
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),str(ROOT/"tests/beta124")]
import stageaz_fwsc as fw
import stagebe_package as be
import beta125_fm815_independent_preflight as review
import beta124_fm813_readonly_drum_bridge as fm813
import bboy_beta124_drum_bank as drums
import test_fm814_distinct_identity as fixture

class FM815IndependentReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.FM814IdentityOnlyTests.setUpClass()
        cls.model=fixture.FM814IdentityOnlyTests()
        cls.rom=cls.model.rom
        cls.bank=cls.model.bank
        cls.root_fw=cls.model.original
        cls.original_plain=cls.model.fake_fm813_plain()
        cls.native_len=340288
        app_old=cls.original_plain[review.APP:review.END]
        # Synthetic previous device firmware: two old identity edits, original
        # linked fallback ROMs and unchanged FM814 static custom Kick01.
        previous=bytearray(cls.original_plain)
        previous[review.APP:review.END]=app_old.replace(b"FM-1_813",b"FM-1_814")
        fw.set_jlfs_crc(previous,0x4020,previous[review.APP:review.END])
        fw.set_jlfs_crc(previous,0x4000,
                        previous[0x4020:review.END+be.CFG_LEN])
        cls.old_flash=bytes(previous)
        cls.good=fw.rewrap(cls.root_fw,cls.model.parent_logical,
                           fw.encrypt_flash(cls.old_flash),"FM-1_814")
        linked=(bytes.fromhex("04818000")+b"FM-1_994"+
                fm813.BRIDGE_MARK+b"FM-1_994"+
                b"".join(cls.rom.samples))
        cls.native=linked.ljust(cls.native_len,b"\x01")
        assert len(cls.native)==cls.native_len
        # A fully reconstructed package, not the reviewed real FM815 file.
        app=(cls.native.replace(b"FM-1_994",b"FM-1_815")+
             b"\xff"*(review.BANK_START-review.APP-len(cls.native))+
             cls.bank+b"\xff"*(review.END-review.BANK_END))
        assert len(app)==review.END-review.APP
        target=bytearray(cls.old_flash)
        target[review.APP:review.END]=app
        fw.set_jlfs_crc(target,0x4020,app)
        fw.set_jlfs_crc(target,0x4000,target[0x4020:review.END+be.CFG_LEN])
        cls.candidate=fw.rewrap(cls.root_fw,cls.model.parent_logical,
                                fw.encrypt_flash(bytes(target)),"FM-1_815")
        cls.report={
            "firmware_identity":"FM-1_815",
            "candidate_fm815_sha256":review.sha(cls.candidate),
            "linked_native_app_sha256":review.sha(cls.native),
            "native_sha256":review.sha(cls.native),
            "linked_app_bytes":cls.native_len,
            "status":"FM815 REVIEW PACKAGE INTEGRITY PASS — DO NOT FLASH",
            "flash_approved":False,"device_access":False,
            "runtime_nor_writer_enabled":False,
            "physical_writer_enabled":False,
            "same_bbd1_bytes_as_fm814":True,
            "boot_cfg_vm_abc_dx7_unchanged":True,
            "free_ram_bytes":3696,
            "app_to_bank_gap_bytes":review.BANK_START-review.APP-cls.native_len,
            "static_current_kick_bbd1_sha256":review.sha(cls.bank),
            "bn25_reader_native_linked":True,
            "only_two_linked_identity_bytes_changed_after_native_build":True
        }

    def audit(self,firmware=None,linked=None,report=None,hashvalue=None):
        return review.audit_bytes(
            self.good, self.candidate if firmware is None else firmware,
            self.native if linked is None else linked,
            self.report if report is None else report, self.rom,
            review.sha(self.bank) if hashvalue is None else hashvalue)

    def test_independent_whole_package_preserves_actual_drum_and_originals(self):
        output=self.audit()
        self.assertTrue(output["bank_preserved"])
        self.assertTrue(output["jlfs_both_valid"])
        self.assertTrue(output["original_16_rom_fallbacks"])
        self.assertEqual(output["native_bytes"],340288)
        self.assertEqual(output["free_ram_bytes"],3696)
        self.assertFalse(output["flash_approved"])

    def test_fails_on_different_native_or_reported_sha(self):
        native=bytearray(self.native)
        native[0]^=1
        with self.assertRaises(review.Stop):
            self.audit(linked=bytes(native))
        report=dict(self.report,candidate_fm815_sha256="0"*64)
        with self.assertRaisesRegex(review.Stop,"manifest"):
            self.audit(report=report)

    def test_rejects_wrong_static_bank_and_firmware_damage(self):
        with self.assertRaisesRegex(review.Stop,"Kick"):
            self.audit(hashvalue="f"*64)
        damaged=bytearray(self.candidate)
        damaged[0]^=1
        with self.assertRaises((ValueError,review.Stop)):
            self.audit(firmware=bytes(damaged))

    def test_rejects_false_flash_permission_or_insufficient_margin(self):
        with self.assertRaisesRegex(review.Stop,"review-only"):
            self.audit(report=dict(self.report,flash_approved=True))
        with self.assertRaisesRegex(review.Stop,"margin"):
            self.audit(report=dict(self.report,free_ram_bytes=2000))

if __name__=="__main__":
    unittest.main()
