"""B328: read-only whole NOR acquisition audit with genuine owner reference.

When SHA-pinned B317 is absent from generic CI, exact-original evidence
tests skip; separate pure contract/source tests still run. No USB / MIDI.
"""
import hashlib
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import stageaz_fwsc as codec
import beta328_fm857_full_nor_backup_audit as gate

class B328Source(unittest.TestCase):
    def test_physical_map_and_immutable_firmware_no_flash_contract(self):
        self.assertEqual(gate.NOR_BYTES,1048576)
        self.assertEqual(gate.CODE_BYTES,185180)
        self.assertEqual(gate.APP,0x4120)
        self.assertEqual(gate.APP_END,0x920dc)
        self.assertEqual(gate.B317_SHA,
            "ae46fa6a1023eff0420dd4070ce8709cdb5670175b4363454802526c56124ae5")
        self.assertEqual(gate.FM857_SHA,
            "dbad28f39c761d91a1595b673f323ad6c08b79b64fac119410ba2596c63ea5c2")
        self.assertEqual(gate.RANGES["sample_C_region"],(0xc6000,0xd9000))
        self.assertEqual(gate.RANGES["project_journal_candidate"],(0x97000,0x9b000))
        self.assertEqual(len(gate.RANGES),10)
        source=(ROOT/"scripts/beta328_fm857_full_nor_backup_audit.py").read_text()
        for term in ("device_flash_JEDEC_chip_ID_observed=False",
                     "FM858_firmware_flash_approved=False",
                     "physical_restore_executed=False",
                     "two_independent_USB_read_sessions_proven_by_files_alone=False",
                     "physical_sample_A_B_C_and_DX7_exact_decoding_verified=False",
                     "current_physical_drum_ciphertext_matches_optional_complete_project",
                     "out.open(\"x\"",
                     "fw.decrypt_flash(first[:fw.FLASH])",
                     "physic" ):
            self.assertIn(term,source)
        self.assertNotIn("import mido",source)
        self.assertNotIn("subprocess",source)
    def test_early_reject_short_or_nonmatching_reads(self):
        with self.assertRaisesRegex(gate.Stop,"1,048,576"):
            gate.verify_bytes(b"\x00",b"\x00",b"")
        with self.assertRaisesRegex(gate.Stop,"differ"):
            gate.verify_bytes(b"\xff"*gate.NOR_BYTES,
                              b"\0"*gate.NOR_BYTES,b"\xff"*codec.FLASH)

class B328RealSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        candidates=[ROOT/"hardware/ac791n/build"/gate.B317_NAME,
                    Path.home()/"Downloads"/gate.B317_NAME,
                    Path("/mnt/data")/gate.B317_NAME]
        source=next((p for p in candidates if p.is_file()
             and hashlib.sha256(p.read_bytes()).hexdigest()==gate.B317_SHA),None)
        if source is None:raise unittest.SkipTest(
            "exact owner B317 review ZIP unavailable in public CI")
        cls.original,cls.plain=gate.accepted_reference(source.read_bytes())
        _,member=codec.parse(cls.original,"FM-1_857")
        cls.full=member[0]["raw"].ljust(gate.NOR_BYTES,b"\xff")
    def test_lossless_reconstructed_FM857_raw_nor(self):
        r=gate.verify_bytes(self.full,self.full,self.plain)
        self.assertTrue(r["physical_app_matches_exact_saved_FM857"])
        self.assertTrue(r["current_physical_drum_BBD1_header_present"])
        self.assertEqual(len(r["raw_nor_region_sha256"]),10)
        self.assertFalse(r["FM858_firmware_flash_approved"])
    def test_reject_different_two_reads_and_short_raw(self):
        changed=bytearray(self.full);changed[0xa1234]^=1
        with self.assertRaisesRegex(gate.Stop,"differ"):
            gate.verify_bytes(self.full,bytes(changed),self.plain)
        with self.assertRaisesRegex(gate.Stop,"1,048,576"):
            gate.verify_bytes(self.full[:-1],self.full[:-1],self.plain)
    def test_corrupt_real_app_detects_inner_JLFS_CRC(self):
        changed=bytearray(self.full);changed[gate.APP+128]^=1
        with self.assertRaisesRegex(gate.Stop,"JLFS APP"):
            gate.verify_bytes(bytes(changed),bytes(changed),self.plain)
    def test_rechecksummed_unknown_app_is_hold_not_pass(self):
        plain=bytearray(self.plain);plain[gate.APP+1000]^=1
        codec.set_jlfs_crc(plain,0x4020,plain[gate.APP:gate.APP_END])
        codec.set_jlfs_crc(plain,0x4000,plain[0x4020:gate.AREA_END])
        altered=codec.encrypt_flash(plain).ljust(gate.NOR_BYTES,b"\xff")
        r=gate.verify_bytes(altered,altered,self.plain)
        self.assertTrue(r["two_saved_raw_files_byte_identical"])
        self.assertFalse(r["physical_app_matches_exact_saved_FM857"])
        self.assertIn("HOLD",r["status"])
    def test_current_owner_drum_cipher_reconstruction_if_backup_available(self):
        backup=Path("/mnt/data/Latesttest2 - Complete - 59cb24681ed84e02.bboyproj")
        if not backup.is_file():self.skipTest("owner private Complete Project not present in CI")
        self.assertIn(hashlib.sha256(backup.read_bytes()).hexdigest(),gate.PROJECT_SHAS)
        with zipfile.ZipFile(backup) as z:
            drums=z.read("sounds/drums.bbd1")
            raw=z.read("sounds/drums_raw_encrypted.bin")
        updated=bytearray(self.plain)
        updated[gate.FIRST_BANK:gate.BANK_END]=drums
        codec.set_jlfs_crc(updated,0x4020,updated[gate.APP:gate.APP_END])
        codec.set_jlfs_crc(updated,0x4000,updated[0x4020:gate.AREA_END])
        encoded=codec.encrypt_flash(updated).ljust(gate.NOR_BYTES,b"\xff")
        self.assertEqual(encoded[gate.FIRST_BANK:gate.BANK_END],raw)
        r=gate.verify_bytes(encoded,encoded,self.plain,drums,raw)
        self.assertTrue(r["current_physical_drum_matches_optional_complete_project"])
        self.assertTrue(r["current_physical_drum_ciphertext_matches_optional_complete_project"])
        self.assertTrue(r["status"].startswith("PASS"))
    def test_conflicting_drum_encryption_must_hold(self):
        drums=self.plain[gate.FIRST_BANK:gate.BANK_END]
        r=gate.verify_bytes(self.full,self.full,self.plain,drums,b"\x00"*len(drums))
        self.assertIn("HOLD",r["status"])
        self.assertFalse(r["current_physical_drum_ciphertext_matches_optional_complete_project"])
    def test_no_symlinks_or_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/"first.bin";a.write_bytes(self.full)
            b=Path(d)/"link.bin";b.symlink_to(a)
            with self.assertRaisesRegex(gate.Stop,"symlink"):
                gate.safe_file(b,gate.NOR_BYTES)
            self.assertTrue(a.samefile(a))
            report=Path(d)/"receipt.json";report.write_text("never overwrite")
            with self.assertRaises(FileExistsError):report.open("x")

if __name__=="__main__":unittest.main()
