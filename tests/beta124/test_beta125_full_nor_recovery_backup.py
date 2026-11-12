"""Pure-host FM814 two raw whole-chip backup verifier mutation tests.

Uses synthetic UFW/JLFS with original drum bytes. No external M-Flasher
installed and no USB/SCSI operation.
"""
from __future__ import annotations
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),str(ROOT/"tests/beta124")]
import stageaz_fwsc as fw
import stagebe_package as be
import beta125_verify_raw_nor_double_backup as gate
import test_beta125_fm815_independent as fixture

class FullNORBackupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.FM815IndependentReviewTests.setUpClass()
        cls.fixture=fixture.FM815IndependentReviewTests
        cls.raw=fw.encrypt_flash(cls.fixture.old_flash).ljust(gate.NOR_BYTES,b"\xff")
        cls.original=cls.fixture.good
        cls.expected=gate.sha(cls.fixture.bank)
        assert len(cls.raw)==gate.NOR_BYTES

    def verify(self,a=None,b=None):
        with patch.object(gate.version,"BBD1_SHA",self.expected):
            return gate.verify_bytes(
                self.raw if a is None else a,
                self.raw if b is None else b,
                self.original,
                self.expected)

    def test_identical_complete_raw_reads_validate_real_format(self):
        info=self.verify()
        self.assertEqual(info["physical_firmware_identity"],"FM-1_814")
        self.assertEqual(info["flash_bytes"],0x100000)
        self.assertEqual(len(info["backup_ranges_included"]),5)
        self.assertEqual(info["custom_kick_bank_sha256"],self.expected)
        self.assertTrue(info["full_flash_double_file_byte_exact"])
        self.assertFalse(info["all_sound_banks_semantically_verified"])
        self.assertFalse(info["recovery_from_invalid_app_crc_physically_proven"])
        self.assertFalse(info["firmware_flash_approved"])
        self.assertFalse(info["device_access"])

    def test_refuses_nonidentical_or_short_raw_read(self):
        bad=bytearray(self.raw);bad[0xA1000]^=1
        with self.assertRaisesRegex(gate.Stop,"DISAGREE"):
            self.verify(b=bytes(bad))
        with self.assertRaisesRegex(gate.Stop,"1,048,576"):
            self.verify(a=self.raw[:-1])

    def test_refuses_corrupted_encrypted_drum_area(self):
        bad=bytearray(self.raw);bad[gate.BANK_START+9000]^=1
        with self.assertRaisesRegex(gate.Stop,"ciphertext"):
            self.verify(a=bytes(bad),b=bytes(bad))

    def test_refuses_undecodable_app_or_wrong_identity(self):
        bad=bytearray(self.raw);bad[gate.APP+100]^=1
        with self.assertRaisesRegex(gate.Stop,"JLFS"):
            self.verify(a=bytes(bad),b=bytes(bad))
        # A correctly rechecksummed but wrong native identity must still fail.
        plain=bytearray(self.fixture.old_flash)
        plain[gate.APP:gate.APP+340128]=plain[gate.APP:gate.APP+340128].replace(
            b"FM-1_814",b"FM-1_813")
        fw.set_jlfs_crc(plain,0x4020,plain[gate.APP:gate.APP_END])
        fw.set_jlfs_crc(plain,0x4000,plain[0x4020:gate.APP_END+be.CFG_LEN])
        altered=fw.encrypt_flash(bytes(plain)).ljust(gate.NOR_BYTES,b"\xff")
        with self.assertRaisesRegex(gate.Stop,"identity"):
            self.verify(a=altered,b=altered)

if __name__=="__main__":
    unittest.main()
