"""Offline B156 FM819 firmware package review: strict FM818 ancestry and data.

Does not require a local Mac toolchain, the physical FM-1, sound backup,
or owner-generated B155 binary. Full actual file checks run at --package.
"""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta156_fm819_reviewed_package as p


def fake_native(size,fill):
    """Native app placeholder layout at two different safe offsets."""
    raw=bytearray([fill])*size
    raw[:4]=bytes.fromhex("04818000")
    for off in (0x200,0x400):
        raw[off:off+len(p.UNLINKED_ID)]=p.UNLINKED_ID
    return bytes(raw)


class B156Packaging(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=fake_native(p.b153.B152_NATIVE_BYTES,0x55)
        cls.new=fake_native(p.NATIVE_BYTES,0x56)
        raw=bytearray(b"\x33"*p.fw.FLASH)
        raw[p.original.APP:p.original.BASE]=(
            cls.old.replace(p.UNLINKED_ID,p.OLD_ID)+
            b"\xff"*(p.original.BASE-p.original.APP-len(cls.old)))
        raw[p.original.BASE:p.original.BANK_END]=(
            b"\x72"*(p.original.BANK_END-p.original.BASE))
        cls.flash=bytes(raw)

    def test_exact_verified_fm818_firmware_and_b155_owner_link_source(self):
        self.assertEqual(p.OLD_FWSC_SHA,
          "88b43a9c9794b5b931c65ef38733189bb8a0b25e01091c5f0d1499541391e039")
        self.assertEqual(p.OLD_NATIVE_SHA,
          "d23c8166e0b34b397edb14bbd1b5fcce686bf39d01958325db1f5d5b4e4ce097")
        self.assertEqual(p.SOURCE_SHA,
          "657f56b55b6446bfd67130068a695f7945cd103ebc93c8eaa9bb62714f066ad8")
        self.assertEqual(p.FWSC_BYTES,699956)
        self.assertEqual(p.NATIVE_BYTES,346000)
        self.assertEqual(p.FREE_RAM,10896)
        self.assertEqual(p.BBD1_GAP,5968)
        self.assertEqual(p.OLD_ID,b"FM-1_818")
        self.assertEqual(p.NEW_ID,b"FM-1_819")
        self.assertEqual(p.UNLINKED_ID,b"FM-1_994")

    def test_review_files_are_real_mac_b155_link_not_fm793_fixture(self):
        self.assertEqual(p.SOURCE_DIR,
                         p.b155.DEST/("source-"+p.SOURCE_SHA))
        self.assertEqual(p.SOURCE_PATH,p.SOURCE_DIR/p.b155.SOURCE_NAME)
        self.assertEqual(p.LINK_PATH,p.SOURCE_DIR/p.original.LINKED)
        self.assertEqual(p.LINK_REPORT,
                         p.SOURCE_DIR/"Beta155_FX_Glow_Link_Review.json")
        self.assertEqual(p.OLD_NATIVE_PATH,p.b153.LINK_PATH)
        self.assertEqual(p.FM818_FWSC,
                         p.b153.DEST/("fwsc-"+p.OLD_FWSC_SHA)/
                         p.b153.TRIAL_NAME)
        self.assertEqual(p.FREE_RAM,p.b155.B152_FREE_RAM)
        self.assertEqual(p.NATIVE_BYTES-p.b153.B152_NATIVE_BYTES,80)
        self.assertEqual(p.original.BASE-p.original.APP-p.NATIVE_BYTES,
                         p.BBD1_GAP)
        self.assertGreaterEqual(p.BBD1_GAP,p.original.LINK_GAP)

    def test_new_application_replaces_only_expected_bytes(self):
        after=p.splice_plain(self.flash,self.old,self.new)
        replacement=self.new.replace(p.UNLINKED_ID,p.NEW_ID)
        self.assertEqual(len(after),p.fw.FLASH)
        self.assertEqual(after[:p.original.APP],self.flash[:p.original.APP])
        self.assertEqual(after[p.original.BASE:],self.flash[p.original.BASE:])
        self.assertEqual(after[p.original.APP:p.original.APP+len(replacement)],
                         replacement)
        self.assertEqual(after[p.original.APP+len(replacement):p.original.BASE],
                         b"\xff"*p.BBD1_GAP)
        self.assertEqual(after[p.original.APP:p.original.BASE].count(p.NEW_ID),2)
        self.assertNotIn(p.OLD_ID,after[p.original.APP:p.original.BASE])

    def test_entire_16_drum_bank_and_flash_tail_are_untouched(self):
        after=p.splice_plain(self.flash,self.old,self.new)
        for start,stop in (
                (0,p.original.APP),
                (p.original.BASE,p.original.BANK_END),
                (p.original.BANK_END,p.original.END),
                (p.original.END,p.fw.FLASH)):
            with self.subTest(lo=start,hi=stop):
                self.assertEqual(after[start:stop],self.flash[start:stop])

    def test_corrupt_first_byte_of_real_parent_is_rejected(self):
        bad=bytearray(self.flash)
        bad[p.original.APP]^=1
        with self.assertRaisesRegex(p.Stop,"parent app or untouched"):
            p.splice_plain(bytes(bad),self.old,self.new)

    def test_nonvirgin_0xff_app_gap_fails_closed(self):
        bad=bytearray(self.flash)
        bad[p.original.APP+len(self.old)+15]=0x42
        with self.assertRaisesRegex(p.Stop,"parent app or untouched"):
            p.splice_plain(bytes(bad),self.old,self.new)

    def test_unreviewed_new_size_or_identity_is_rejected(self):
        with self.assertRaisesRegex(p.Stop,"native app length/bank safety"):
            p.splice_plain(self.flash,self.old,self.new+b"\x00"*128)
        bad=self.new.replace(p.UNLINKED_ID,p.NEW_ID,1)
        with self.assertRaisesRegex(p.Stop,"unretagged native identity"):
            p.splice_plain(self.flash,self.old,bad)

    def test_old_parent_identity_or_flash_shape_drift_rejected(self):
        with self.assertRaisesRegex(p.Stop,"old plaintext flash"):
            p.splice_plain(self.flash[:512],self.old,self.new)
        old=self.old.replace(p.UNLINKED_ID,p.OLD_ID,1)
        with self.assertRaisesRegex(p.Stop,"unretagged native identity"):
            p.splice_plain(self.flash,old,self.new)

    def test_fm818_original_not_rebuilt_from_scratch(self):
        with patch.object(p,"safe_read",return_value=b"not reviewed firmware"):
            with self.assertRaisesRegex(p.Stop,
                                        "FM818 owner-working firmware/native"):
                p.proven_fm818_parent()

    def test_sha_pinned_native_and_consent_receipts_must_match(self):
        source=(ROOT/"scripts/beta156_fm819_reviewed_package.py").read_text()
        for critical in (
                'receipt.get("native_sha256")==sha(native)',
                'receipt.get("trial_glow_ns")==6000',
                'receipt.get("fx_short_cycle")==b155.PAGE_RETURN',
                'receipt.get("global_fx_dim_landmark_on_non_home_non_seq") is True',
                'receipt.get("source_sha256")==SOURCE_SHA',
                'native.count(original.MARK)==1',
                'native.count(bridge.BRIDGE_MARK)==1',
                'receipt.get("flash_approved") is False',
                'sha(plain[original.BASE:original.BANK_END])==fm814.BBD1_SHA'):
            self.assertIn(critical,source)

    def test_independent_ufw_and_jlfs_integrity_readback_in_packager(self):
        source=(ROOT/"scripts/beta156_fm819_reviewed_package.py").read_text()
        for critical in (
                'fw.set_jlfs_crc(image,0x4020',
                'fw.set_jlfs_crc(image,0x4000',
                'fw.rewrap(old_fwsc,logical,fw.encrypt_flash(modified)',
                'fw.parse(raw,NEW_ID.decode("ascii"))',
                'fw.decrypt_flash(parts[0]["raw"])',
                'decoded==modified',
                'sha(decoded[original.BASE:original.BANK_END])==fm814.BBD1_SHA',
                '[p["raw"] for p in parts[1:]]==',
                'modified[original.BASE:]==old_plain[original.BASE:]',
                'rows["app"]["data_crc"]'):
            self.assertIn(critical,source)

    def test_output_is_offline_sha_addressed_and_review_bundle_only(self):
        source=(ROOT/"scripts/beta156_fm819_reviewed_package.py").read_text()
        for forbidden in (
            "mido.open_input(","mido.open_output(","fl_erase(","ota_fwrite(",
            "usb_write(","M-UPGRADE(","send_firmware(","flash_device("):
            self.assertNotIn(forbidden,source)
        self.assertIn("output=DEST/(\"fwsc-\"+digest)",source)
        self.assertIn("guard.safe_write(target,candidate)",source)
        self.assertIn('guard.safe_write(zip_path,zip_data)',source)
        self.assertIn("z.read(TRIAL_NAME)==candidate",source)
        self.assertIn('"must_update_complete_companion_before_trial":True',source)
        self.assertIn('"flash_approved":False',source)
        self.assertIn('"physical_writes":False',source)
        self.assertIn("NO USB / NO MIDI / NO NOR / NO M-UPGRADE / NO FLASH",source)


if __name__=="__main__":
    unittest.main()
