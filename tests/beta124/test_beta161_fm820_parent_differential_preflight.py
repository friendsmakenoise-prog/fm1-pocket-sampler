"""B161: strict offline byte-differential preflight before any FM820 trial.

No real FWSC, Companion app, updater, USB or hardware is required for
unit tests. Owner Mac --check authenticates the actual installed apps.
"""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/"scripts"),str(ROOT/"companion")]
import beta161_fm820_parent_differential_preflight as p


def native(size, fill, identity):
    data=bytearray([fill])*size
    data[:4]=bytes.fromhex("04818000")
    for at in (0x200,0x400):
        data[at:at+8]=identity
    return bytes(data)


def fixture():
    old=bytearray(b"\x42"*p.fw.FLASH)
    old[0x4000:0x4040]=b"\x00"*64
    source=native(p.PARENT_BYTES,0x55,b"FM-1_819")
    old[p.APP:p.BASE]=source+b"\xff"*(p.BASE-p.APP-len(source))
    old[p.BASE:p.BANK_END]=b"\x73"*(p.BANK_END-p.BASE)
    p.fw.set_jlfs_crc(old,0x4020,old[p.APP:p.be.CFG])
    p.fw.set_jlfs_crc(old,0x4000,old[0x4020:p.be.CFG+p.be.CFG_LEN])
    new=bytearray(old)
    dest=native(p.NEW_BYTES,0x56,b"FM-1_820")
    new[p.APP:p.BASE]=dest+b"\xff"*(p.BASE-p.APP-len(dest))
    p.fw.set_jlfs_crc(new,0x4020,new[p.APP:p.be.CFG])
    p.fw.set_jlfs_crc(new,0x4000,new[0x4020:p.be.CFG+p.be.CFG_LEN])
    return bytes(old),bytes(new)


class ParentFirmwareDifferential(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old,cls.new=fixture()

    def test_expected_fm819_and_fm820_sha_are_hard_pinned(self):
        self.assertEqual(p.PARENT_HASH,
            "cbf4b11587cdd7b1f0f5fec336cc38b71ffc33f9dadb2d99447dcc31cc68dec3")
        self.assertEqual(p.NEW_HASH,
            "3ace31c3409134b10bfe6e89f8247ee74a69f808bca7922dbebeeec03cf43bb5")
        self.assertEqual(p.BANK_HASH,
            "93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db")

    def test_approved_application_replacement_and_crc_pair_only(self):
        report=p.compare_plain(self.old,self.new)
        self.assertTrue(report["other_plaintext_flash_bytes_unchanged"])
        self.assertEqual(report["native_growth_bytes"],16)
        self.assertEqual(report["gap_to_original_bbd1_bytes"],5952)
        self.assertGreater(report["changed_plaintext_app_bytes"],0)

    def test_original_boot_head_must_not_change(self):
        new=bytearray(self.new)
        new[0x120]^=1
        with self.assertRaisesRegex(p.Stop,"unexpected decoded flash"):
            p.compare_plain(self.old,bytes(new))

    def test_original_bbd1_drum_bank_must_not_change(self):
        new=bytearray(self.new)
        new[p.BASE+24]^=1
        with self.assertRaisesRegex(p.Stop,"unexpected decoded flash"):
            p.compare_plain(self.old,bytes(new))

    def test_original_VM_and_area_tail_must_not_change(self):
        new=bytearray(self.new)
        new[p.be.CFG+50]^=1
        with self.assertRaisesRegex(p.Stop,"unexpected decoded flash"):
            p.compare_plain(self.old,bytes(new))

    def test_original_header_metadata_not_free_to_mutate(self):
        new=bytearray(self.new)
        new[0x4024]^=1
        with self.assertRaisesRegex(p.Stop,"unexpected decoded flash"):
            p.compare_plain(self.old,bytes(new))

    def test_original_app_gap_must_be_ff(self):
        old=bytearray(self.old)
        old[p.APP+p.PARENT_BYTES+15]=0x12
        with self.assertRaisesRegex(p.Stop,"FM819 app gap"):
            p.compare_plain(bytes(old),self.new)

    def test_new_app_gap_must_be_ff(self):
        new=bytearray(self.new)
        new[p.APP+p.NEW_BYTES+17]=0x12
        with self.assertRaisesRegex(p.Stop,"FM820 bank gap"):
            p.compare_plain(self.old,bytes(new))

    def test_two_app_identity_markers_required(self):
        new=bytearray(self.new)
        at=p.APP+0x400
        new[at:at+8]=b"FM-1_819"
        with self.assertRaisesRegex(p.Stop,"identity markers"):
            p.compare_plain(self.old,bytes(new))

    def test_jlfs_crc_recompute_must_match_exactly(self):
        new=bytearray(self.new)
        new[0x4002]^=1
        with self.assertRaisesRegex(p.Stop,"unexpected decoded flash"):
            p.compare_plain(self.old,bytes(new))

    def test_wrong_plain_length_rejected(self):
        with self.assertRaisesRegex(p.Stop,"plaintext flash size"):
            p.compare_plain(self.old,self.new[:-1])

    def test_requires_both_distinct_complete_companions_and_real_assets(self):
        self.assertNotEqual(p.complete.SOURCE,p.complete.DEST)
        self.assertEqual(p.complete.prior.FW_SHA,p.PARENT_HASH)
        self.assertEqual(p.complete.FW_SHA,p.NEW_HASH)
        impl=(ROOT/"scripts/beta161_fm820_parent_differential_preflight.py").read_text()
        for marker in (
            "complete.inspect(",
            "complete.verify(",
            "complete.prior.resource_path(src)",
            "complete.prior.resource_path(dst)",
            "complete.prior.verified_firmware(old_source)",
            "complete.verified_firmware(candidate_path)",
            "fw.rewrap(",
            "reconstructed == new",
            '"flash_approved": False',
        ):
            self.assertIn(marker,impl)

    def test_rejects_symlinked_fwsc_resource(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp); (base/"real.fwsc").write_bytes(b"abc")
            (base/"bad.fwsc").symlink_to(base/"real.fwsc")
            with self.assertRaisesRegex(p.Stop,"missing or symlinked"):
                p.safe_read(base/"bad.fwsc")

    def test_no_device_or_staging_actions(self):
        text=(ROOT/"scripts/beta161_fm820_parent_differential_preflight.py").read_text()
        for forbidden in ("mido.open_input(","mido.open_output(",
                          "usb_write(","fl_erase(","ota_fwrite(",
                          "subprocess.run(","shutil.copyfile(","os.rename(",
                          "send_firmware(","flash_device("):
            self.assertNotIn(forbidden,text)
        self.assertIn("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO FLASH",text)
        self.assertIn("parser.add_argument(\"--check\"",text)


if __name__=="__main__":
    unittest.main()
