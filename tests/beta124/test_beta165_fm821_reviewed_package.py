"""B165: read-only source/parent FWSC packaging guards and negative cases.

Does NOT require Mac original firmware/build. The real run additionally
verifies SHA of exact owner's complete Companion FM820 and linked B164.
"""
from pathlib import Path
import hashlib
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"hardware/ac791n/tools")]
import beta165_fm821_reviewed_package as p

def h(x):return hashlib.sha256(x).hexdigest()

def native(size,identity,fill):
    b=bytearray(bytes([fill])*size)
    b[:4]=bytes.fromhex("04818000")
    b[1024:1032]=identity
    b[4096:4104]=identity
    return bytes(b)

class FM821B165Packaging(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old=native(p.OLD_NATIVE_LEN,p.OLD,0x12)
        cls.new=native(p.NEW_NATIVE_LEN,p.PLACE,0x34)
        flash=bytearray(b"\x76"*p.fw.FLASH)
        flash[p.APP:p.BASE]=cls.old+b"\xff"*(p.BASE-p.APP-len(cls.old))
        cls.flash=bytes(flash)

    def call_splice(self,flash=None,new=None,old_sha=None,new_sha=None):
        with patch.object(p,"OLD_NATIVE_SHA",old_sha or h(self.old.replace(p.OLD,p.PLACE))), \
             patch.object(p,"NEW_NATIVE_SHA",new_sha or h(self.new)):
            return p.splice_plain(
                self.flash if flash is None else flash,
                self.new if new is None else new)

    def test_exact_fm820_and_verified_fm821_hashes_and_firmware_size(self):
        self.assertEqual(p.OLD_FWSC_SHA,
            "3ace31c3409134b10bfe6e89f8247ee74a69f808bca7922dbebeeec03cf43bb5")
        self.assertEqual(p.OLD_NATIVE_SHA,
            "2fe577532a2568ea63345396d31a90369b63b5d5f45f74fe4e0b740d8ac3c3c4")
        self.assertEqual(p.NEW_FWSC_SHA,
            "3f1eca2a0971ed0895c23d3b957ea34b3026926a5c386b9e210dbe013b9e80a2")
        self.assertEqual(p.NEW_NATIVE_SHA,
            "23fae5e14dfd69e0903410bcc7953a271b9d058a33a7801d072d4cc72ec4593d")
        self.assertEqual(p.NEW_SOURCE_SHA,
            "37c9b63aae15b249e9391582832760f2f62f9938c4ff0fa6a70ec3a615c37b12")
        self.assertEqual(p.NEW_ELF_SHA,
            "1ee16958b668384dce405bf01cfdc5dc3d6da2769875c3afea9976c78367d4fe")
        self.assertEqual((p.OLD,p.NEW,p.PLACE),
            (b"FM-1_820",b"FM-1_821",b"FM-1_994"))
        self.assertEqual((p.OLD_NATIVE_LEN,p.NEW_NATIVE_LEN,p.GAP,p.FWSC_LEN),
            (346016,345904,6064,699956))
        self.assertEqual(p.BBD1_SHA,
            "93aa1902440805e70aeb40d41ceec128175833ecaae325c05bc3958daa4f54db")

    def test_owner_source_paths_and_real_mac_native_receipts_required(self):
        self.assertEqual(p.SOURCE_DIR,p.b164.DEST/("source-"+p.NEW_SOURCE_SHA))
        self.assertEqual(p.SOURCE_PATH,p.SOURCE_DIR/p.b164.SOURCE_NAME)
        self.assertEqual(p.NATIVE_PATH,p.SOURCE_DIR/p.orig.LINKED)
        self.assertTrue(p.LINK_RECEIPT.name.startswith("Beta164_"))
        self.assertIn("complete.app",str(p.COMPANION).lower())

    def test_only_app_is_replaced_and_gap_padded_ff(self):
        new=self.call_splice()
        self.assertEqual(len(new),len(self.flash))
        self.assertEqual(new[:p.APP],self.flash[:p.APP])
        self.assertEqual(new[p.BASE:],self.flash[p.BASE:])
        self.assertEqual(new[p.APP:p.APP+p.NEW_NATIVE_LEN],
                         self.new.replace(p.PLACE,p.NEW))
        self.assertEqual(new[p.APP+p.NEW_NATIVE_LEN:p.BASE],
                         b"\xff"*p.GAP)
        self.assertEqual(bytes(new[p.APP:p.BASE]).count(p.NEW),2)
        self.assertEqual(bytes(new[p.APP:p.BASE]).count(p.OLD),0)

    def test_bbd1_bank_and_firmware_tail_never_touched(self):
        out=self.call_splice()
        for begin,end in ((p.BASE,p.BANK_END),(p.BANK_END,p.fw.FLASH)):
            self.assertEqual(bytes(out[begin:end]),self.flash[begin:end])

    def test_parent_non_blank_gap_fails_closed(self):
        bad=bytearray(self.flash)
        bad[p.APP+p.OLD_NATIVE_LEN+16]=3
        with self.assertRaisesRegex(p.Stop,"original FF bank gap"):
            self.call_splice(flash=bytes(bad))

    def test_wrong_owner_parent_native_hash_fails(self):
        with self.assertRaisesRegex(p.Stop,"parent native"):
            self.call_splice(old_sha="0"*64)

    def test_wrong_new_linked_native_sha_fails(self):
        with self.assertRaisesRegex(p.Stop,"new actual B164 linked"):
            self.call_splice(new_sha="0"*64)

    def test_bad_new_image_length_fails(self):
        with self.assertRaisesRegex(p.Stop,"new actual B164 linked"):
            self.call_splice(new=self.new[:-4])

    def test_old_prepromoted_native_identity_fails(self):
        bad=bytearray(self.flash)
        bad[p.APP+1024:p.APP+1032]=p.PLACE
        with self.assertRaisesRegex(p.Stop,"parent native"):
            self.call_splice(flash=bytes(bad))

    def test_candidate_prepromoted_or_duplicate_identity_fails(self):
        bad=self.new.replace(p.PLACE,p.NEW,1)
        with self.assertRaisesRegex(p.Stop,"new actual B164 linked"):
            self.call_splice(new=bad,new_sha=h(bad))

    def test_corrupt_boot_area_cannot_change_image_length(self):
        with self.assertRaisesRegex(p.Stop,"motherboard manufacturer JLFS geometry|owner"):
            self.call_splice(flash=self.flash[:-32])

    def test_all_8_member_fwsc_and_jlfs_crc_crosschecks_present(self):
        code=(ROOT/"scripts/beta165_fm821_reviewed_package.py").read_text()
        for anchor in (
            'fw.parse(parent,OLD.decode())',
            'oldplain=fw.decrypt_flash(oldparts[0]["raw"])',
            'fw.set_jlfs_crc(out,0x4020,out[APP:be.CFG])',
            'fw.set_jlfs_crc(out,0x4000,out[0x4020:be.CFG+be.CFG_LEN])',
            'fw.rewrap(parent,oldlogical,fw.encrypt_flash(newplain),NEW.decode())',
            'sha(fwsc)==NEW_FWSC_SHA',
            'actual==newplain',
            'sha(newplain[BASE:BANK_END])==BBD1_SHA',
            '[p["raw"] for p in newparts[1:]]==',
            'all(i in allowed or APP<=i<BASE for i,(x,y) in',
            '"full_companion_update_needed_before_physical_trial":True',
        ):
            self.assertIn(anchor,code)

    def test_new_b164_native_elf_and_app_from_real_owner_link_only(self):
        code=(ROOT/"scripts/beta165_fm821_reviewed_package.py").read_text()
        for anchor in (
            'sha(src)==NEW_SOURCE_SHA',
            'sha(native)==NEW_NATIVE_SHA',
            'sha(elf)==NEW_ELF_SHA',
            'link.get("cache_symbol_bytes")==64',
            'link.get("audio_renderer_remains_in_flash") is True',
            'native.count(orig.MARK)==1',
            'native.count(orig.previous.BRIDGE_MARK)==1',
            'link.get("flash_approved") is False',
        ):
            self.assertIn(anchor,code)

    def test_parent_source_sha_explicitly_pinned_to_complete_companion(self):
        self.assertEqual(p.COMPANION.name,
                         "B-Boy Companion Beta 1.3.10 FM820 Complete.app")
        self.assertEqual(p.APP_PARENT.name,
                         "FM820_Beta159_FX_Context_Sequencer_LED_REVIEW_ONLY_DO_NOT_FLASH.fwsc")
        code=(ROOT/"scripts/beta165_fm821_reviewed_package.py").read_text()
        for anchor in ('"fm820_verified/"','sha(data)==OLD_FWSC_SHA',
                       "need(len(valid)>=1,"):
            self.assertIn(anchor,code)

    def test_explicit_review_only_cli_no_physical_io_or_flash(self):
        code=(ROOT/"scripts/beta165_fm821_reviewed_package.py").read_text()
        for forbidden in ("mido.open_input(","mido.open_output(","fl_erase(",
                          "ota_fwrite(","usb_write(","M-UPGRADE(",
                          "send_firmware(","flash_device("):
            self.assertNotIn(forbidden,code)
        for anchor in ('args.package_review_only','"flash_approved":False',
                       '"hardware_access":False','"physical_writes":False',
                       'new,report=package(parent_fwsc,native)',
                       'guard.safe_write(zipfile_path,zipped)'):
            self.assertIn(anchor,code)


if __name__=="__main__":
    unittest.main()
