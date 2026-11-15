"""B159 offline regressions for exact FM819->FM820 package isolation.

Synthetic native/flash fixtures prove app-only transformation and failure
paths. Real JieLi binary and UFW verification run on owner's Mac at --package.
No device, MIDI, USB or updater access.
"""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/"scripts"), str(ROOT/"hardware/ac791n/tools")]
import beta159_fm820_reviewed_package as p


def fake_native(size, value):
    data = bytearray([value]) * size
    data[:4] = bytes.fromhex("04818000")
    for offset in (0x200, 0x400):
        data[offset:offset+len(p.NATIVE_ID)] = p.NATIVE_ID
    return bytes(data)


class B159PackageReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = fake_native(p.PARENT_BYTES, 0x55)
        cls.new = fake_native(p.NEW_BYTES, 0x56)
        data = bytearray(b"\x33" * p.fw.FLASH)
        data[p.original.APP:p.original.BASE] = (
            cls.old.replace(p.NATIVE_ID, p.PARENT_ID) +
            b"\xff" * (p.original.BASE-p.original.APP-len(cls.old)))
        data[p.original.BASE:p.original.BANK_END] = (
            b"\x72" * (p.original.BANK_END-p.original.BASE))
        cls.flash = bytes(data)

    def test_owner_mac_and_physical_parent_pinned(self):
        self.assertEqual(p.PARENT_FWSC_SHA,
          "cbf4b11587cdd7b1f0f5fec336cc38b71ffc33f9dadb2d99447dcc31cc68dec3")
        self.assertEqual(p.PARENT_APP_SHA, p.b158.PARENT_NATIVE_SHA)
        self.assertEqual(p.SOURCE_SHA,
          "a05b0cd597af0907a928d7eb891c9cb016fe3c90dc69fd1206d98e4b3d99964e")
        self.assertEqual(p.FM819_FWSC,
            p.b156.DEST / ("fwsc-"+p.PARENT_FWSC_SHA) / p.b156.TRIAL_NAME)
        self.assertEqual(p.NATIVE_PATH,p.LINK_DIR/p.original.LINKED)
        self.assertEqual(p.LINK_RECEIPT,
                         p.LINK_DIR/"Beta158_FX_Context_Link_Review.json")

    def test_memory_and_identity_gates(self):
        self.assertEqual(p.NEW_BYTES-p.PARENT_BYTES, 16)
        self.assertEqual(p.FREE_RAM, 10896)
        self.assertEqual(p.BBD1_GAP, 5952)
        self.assertEqual(p.original.BASE-p.original.APP-p.NEW_BYTES,
                         p.BBD1_GAP)
        self.assertGreaterEqual(p.BBD1_GAP, p.original.LINK_GAP)
        self.assertEqual(p.FWSC_BYTES,699956)
        self.assertEqual((p.PARENT_ID,p.TARGET_ID,p.NATIVE_ID),
                         (b"FM-1_819",b"FM-1_820",b"FM-1_994"))

    def test_splice_changes_only_application(self):
        out=p.splice_plain(self.flash,self.old,self.new)
        newer=self.new.replace(p.NATIVE_ID,p.TARGET_ID)
        self.assertEqual(len(out),p.fw.FLASH)
        self.assertEqual(out[:p.original.APP],self.flash[:p.original.APP])
        self.assertEqual(out[p.original.BASE:],self.flash[p.original.BASE:])
        self.assertEqual(out[p.original.APP:p.original.APP+len(newer)],newer)
        self.assertEqual(out[p.original.APP+len(newer):p.original.BASE],
                         b"\xff"*p.BBD1_GAP)
        self.assertEqual(out[p.original.APP:p.original.BASE].count(p.TARGET_ID),2)

    def test_preserve_drum_bank_cfg_vm_ota_and_flash_tail(self):
        out=p.splice_plain(self.flash,self.old,self.new)
        for begin,end in ((0,p.original.APP),
                          (p.original.BASE,p.original.BANK_END),
                          (p.original.BANK_END,p.original.END),
                          (p.original.END,p.fw.FLASH)):
            with self.subTest(begin=begin,end=end):
                self.assertEqual(out[begin:end],self.flash[begin:end])

    def test_corrupt_parent_app_fails(self):
        bad=bytearray(self.flash)
        bad[p.original.APP]^=1
        with self.assertRaisesRegex(p.Stop,"parent executable"):
            p.splice_plain(bytes(bad),self.old,self.new)

    def test_nonblank_app_gap_fails(self):
        bad=bytearray(self.flash)
        bad[p.original.APP+len(self.old)+3]=0x77
        with self.assertRaisesRegex(p.Stop,"blank app margin"):
            p.splice_plain(bytes(bad),self.old,self.new)

    def test_tampered_or_incompatible_new_app_size_fails(self):
        with self.assertRaisesRegex(p.Stop,"new app size"):
            p.splice_plain(self.flash,self.old,self.new+b"\x00"*16)
        with self.assertRaisesRegex(p.Stop,"new app size"):
            p.splice_plain(self.flash,self.old[:-4],self.new)

    def test_native_identity_must_be_unretagged_and_exactly_twice(self):
        bad=self.new.replace(p.NATIVE_ID,p.TARGET_ID,1)
        with self.assertRaisesRegex(p.Stop,"identity markers"):
            p.splice_plain(self.flash,self.old,bad)
        old=self.old.replace(p.NATIVE_ID,p.PARENT_ID,1)
        with self.assertRaisesRegex(p.Stop,"identity markers"):
            p.splice_plain(self.flash,old,self.new)

    def test_reject_wrong_flash_length(self):
        with self.assertRaisesRegex(p.Stop,"plaintext flash length"):
            p.splice_plain(self.flash[:512],self.old,self.new)

    def test_stale_parent_firmware_is_rejected_before_unpacking(self):
        with patch.object(p,"safe_read",return_value=b"unreviewed firmware"):
            with patch.object(p.b156,"linked_b155",
                              return_value=(b"src",self.old,{})):
                with self.assertRaisesRegex(p.Stop,"FM819 FWSC SHA/length"):
                    p.verified_fm819_parent()

    def test_linked_binary_receipt_is_required_and_hash_checked(self):
        source=(ROOT/"scripts/beta159_fm820_reviewed_package.py").read_text()
        markers=(
            'native_sha == sha(native)',
            'receipt.get("source_sha256") == SOURCE_SHA',
            'receipt.get("free_static_ram") == FREE_RAM',
            'receipt.get("gap_to_BBD1") == BBD1_GAP',
            'receipt.get("delta_app_bytes_vs_FM819") == 16',
            'receipt.get("mixer_fx_cycle") == "MIXER > DELAY > CRUSH > MIXER"',
            'receipt.get("sequencer_fx_dark_when_recording_or_countin") is True',
            'native.count(original.MARK) == 1',
            'native.count(bridge.BRIDGE_MARK) == 1',
            'receipt.get("flash_approved") is False',
        )
        for marker in markers:
            with self.subTest(marker=marker):
                self.assertIn(marker,source)

    def test_jlfs_ufw_crc_and_drum_bank_reopen_mandatory(self):
        source=(ROOT/"scripts/beta159_fm820_reviewed_package.py").read_text()
        for marker in (
            'fw.set_jlfs_crc(image, 0x4020',
            'fw.set_jlfs_crc(image, 0x4000',
            'fw.rewrap(parent_fwsc, header, fw.encrypt_flash(new_plain)',
            'fw.parse(result, TARGET_ID.decode("ascii"))',
            'decoded == new_plain',
            'sha(decoded[original.BASE:original.BANK_END]) == fm814.BBD1_SHA',
            'new_plain[original.BASE:] == plain[original.BASE:]',
            '[p["raw"] for p in members[1:]] ==',
        ):
            with self.subTest(marker=marker):
                self.assertIn(marker,source)

    def test_review_only_archive_and_no_device_actions(self):
        source=(ROOT/"scripts/beta159_fm820_reviewed_package.py").read_text()
        for forbidden in (
            "mido.open_input(", "mido.open_output(", "usb_write(",
            "fl_erase(", "ota_fwrite(", "M-UPGRADE(", "send_firmware(",
            "flash_device(",
        ):
            self.assertNotIn(forbidden,source)
        self.assertIn('guard.safe_write(zip_path, buffer.getvalue())',source)
        self.assertIn('z.read(FWSC_NAME) == result',source)
        self.assertIn('"matching_complete_companion_required_before_trial": True',source)
        self.assertIn('"flash_approved": False',source)
        self.assertIn('"physical_writes": False',source)
        self.assertIn("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO FLASH",source)


if __name__=="__main__":
    unittest.main()
