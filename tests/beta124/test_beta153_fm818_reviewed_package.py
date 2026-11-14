"""Offline-only B153 FM818 packaging regression: strict lineage + bank preservation.

Tests never open MIDI, USB or firmware updater, nor require a Mac toolchain
or the already built B148/B152 private local firmware packages.
"""
from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta153_fm818_reviewed_package as p


def native(length,byte):
    """Synthetic linked native with two distinct 994 identity strings."""
    data=bytearray(bytes([byte])*length)
    data[:4]=bytes.fromhex("04818000")
    for offset in (0x200,0x400):
        data[offset:offset+len(p.UNLINKED_ID)]=p.UNLINKED_ID
    return bytes(data)


class PackageB153Review(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=native(p.parent.B147_BYTES,0x45)
        cls.new=native(p.B152_NATIVE_BYTES,0x46)
        flash=bytearray(b"\x33"*p.fw.FLASH)
        flash[p.original.APP:p.original.BASE]=(
            cls.old.replace(p.UNLINKED_ID,p.OLD_ID)+
            b"\xff"*(p.original.BASE-p.original.APP-len(cls.old)))
        flash[p.original.BASE:p.original.BANK_END]=(
            b"\x72"*(p.original.BANK_END-p.original.BASE))
        cls.flash=bytes(flash)

    def test_pinned_owner_mac_link_evidence_not_a_guess(self):
        self.assertEqual(p.B152_SOURCE_SHA,
          "907e1a2f837506766b9ee709693666407b9f26213a0790aa5ffa9763c9758080")
        self.assertEqual(p.B152_NATIVE_BYTES,345920)
        self.assertEqual(p.B152_RAM_FREE,10896)
        self.assertEqual(p.B152_GAP,6048)
        self.assertEqual(p.OLD_FWSC_SHA,
          "d6b9f2ea38d4061d6c703129841b036af50c7f70017f826018e48864dcbd1b19")
        self.assertEqual(p.OLD_FWSC_BYTES,699956)
        self.assertEqual(p.parent.B147_NATIVE,
          "fdfe12a7946fc50a6973408b009f26c4a9badf86cbf3d34bb02993071e6b628c")
        self.assertEqual(p.NEW_ID,b"FM-1_818")
        self.assertEqual(p.OLD_ID,b"FM-1_817")

    def test_splice_changes_only_app_and_0xff_padding(self):
        after=p.splice_plain(self.flash,self.old,self.new)
        self.assertEqual(len(after),p.fw.FLASH)
        self.assertEqual(after[:p.original.APP],self.flash[:p.original.APP])
        self.assertEqual(after[p.original.BASE:],self.flash[p.original.BASE:])
        patched=self.new.replace(p.UNLINKED_ID,p.NEW_ID)
        self.assertEqual(after[p.original.APP:p.original.APP+len(patched)],patched)
        self.assertEqual(after[p.original.APP+len(patched):p.original.BASE],
                         b"\xff"*(p.B152_GAP))
        self.assertEqual(after.count(p.NEW_ID),2)
        self.assertNotIn(p.OLD_ID,
                         after[p.original.APP:p.original.APP+len(patched)])

    def test_preserves_bbd1_16_drums_and_every_other_flash_byte(self):
        after=p.splice_plain(self.flash,self.old,self.new)
        for lo,hi in ((0,p.original.APP),
                      (p.original.BASE,p.original.BANK_END),
                      (p.original.BANK_END,p.original.END),
                      (p.original.END,p.fw.FLASH)):
            with self.subTest(region=(hex(lo),hex(hi))):
                self.assertEqual(self.flash[lo:hi],after[lo:hi])
        self.assertEqual(after[p.original.BASE:p.original.BANK_END],
                         b"\x72"*(p.original.BANK_END-p.original.BASE))

    def test_refuse_preexisting_nonempty_ff_gap(self):
        bad=bytearray(self.flash)
        bad[p.original.APP+len(self.old)+4]=0x11
        with self.assertRaisesRegex(p.Stop,"old FM817 app cannot be proved"):
            p.splice_plain(bytes(bad),self.old,self.new)

    def test_refuse_any_other_old_linked_app(self):
        bad=bytearray(self.flash)
        bad[p.original.APP+16]^=0x01
        with self.assertRaisesRegex(p.Stop,"old FM817 app cannot be proved"):
            p.splice_plain(bytes(bad),self.old,self.new)

    def test_refuse_oversized_or_moved_new_native(self):
        with self.assertRaisesRegex(p.Stop,
                                    "linked application or 4KiB BBD1 protection"):
            p.splice_plain(self.flash,self.old,self.new+b"\x42"*4096)
        with self.assertRaisesRegex(p.Stop,"parent plaintext flash"):
            p.splice_plain(b"\x00"*256,self.old,self.new)

    def test_refuse_missing_identity_patch_anchors(self):
        stale=self.new.replace(p.UNLINKED_ID,b"FM-1_817")
        with self.assertRaisesRegex(p.Stop,"identity marker precondition"):
            p.splice_plain(self.flash,self.old,stale)
        with self.assertRaisesRegex(p.Stop,"identity marker precondition"):
            p.splice_plain(self.flash,self.old,self.new.replace(
                p.UNLINKED_ID,b"FM-1_818",1))

    def test_fail_closed_on_nonowner_firmware_before_UFW_parse(self):
        with patch.object(p,"read",return_value=b"unknown-firmware"):
            with self.assertRaisesRegex(p.Stop,"working FM817 owner firmware"):
                p.existing_fm817()

    def test_all_parent_assets_are_explicit_and_no_unverified_firmware_rebuild(self):
        self.assertEqual(p.OLD_FWSC,
           p.parent.OUTPUT/("fwsc-"+p.OLD_FWSC_SHA)/p.parent.TRIAL_NAME)
        self.assertEqual(p.SOURCE_PATH,
                         p.SOURCE_DIR/p.b152.SOURCE_NAME)
        self.assertEqual(p.LINK_PATH,p.SOURCE_DIR/p.original.LINKED)
        self.assertEqual(p.NEW_IDENTITY,"FM-1_818")
        self.assertEqual(p.B152_GAP,
                         p.original.BASE-p.original.APP-p.B152_NATIVE_BYTES)
        self.assertGreaterEqual(p.B152_GAP,p.original.LINK_GAP)

    def test_source_guards_nor_usb_midi_and_companion_handshake(self):
        src=(ROOT/"scripts/beta153_fm818_reviewed_package.py").read_text()
        for action in ("mido.open_input(","mido.open_output(","fl_erase(",
                       "usb_write(","ota_fwrite(","M-UPGRADE(",
                       "send_firmware("):
            self.assertNotIn(action,src)
        self.assertIn('must_update_complete_companion_before_trial":True',src)
        self.assertIn('companion_FWSC_sha256_required":digest',src)
        self.assertIn('rollback_firmware_sha256":OLD_FWSC_SHA',src)
        self.assertIn('physical_writes":False',src)
        self.assertIn('flash_approved":False',src)
        self.assertIn("guard.safe_write(target,candidate)",src)


if __name__=="__main__":
    unittest.main()
