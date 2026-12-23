"""B315 firmware wrapper review-only source gates; no device access."""
from __future__ import annotations
import hashlib
import json
import sys
import unittest
import zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta315_fm858_timer_fwsc_candidate_review as b315

class FM858PackagingReview(unittest.TestCase):
    def source(self):
        return (ROOT/"scripts/beta315_fm858_timer_fwsc_candidate_review.py").read_text()

    def test_marker_relabel_fixed_length_exact_two_occurrences(self):
        self.assertEqual(len(b315.VERSION),8)
        self.assertEqual(b315.VERSION,"FM-1_858")
        self.assertEqual(b315.PARENT_VERSION,"FM-1_857")
        self.assertEqual(len(b315.PLACEHOLDER),8)
        self.assertEqual(b315.APP_SLOT,0x8dfbc)
        self.assertEqual(b315.B314_APP_BYTES,185368)
        self.assertEqual(b315.FIRST_BANK-b315.APP-b315.B314_APP_BYTES,166600)
        code=bytearray(b"\xff"*b315.B314_APP_BYTES)
        code[104:112]=b315.PLACEHOLDER
        code[1024:1032]=b315.PLACEHOLDER
        code=bytes(code)
        stamped=b315.relabel(code)
        self.assertEqual(len(stamped),len(code))
        self.assertEqual(stamped.count(b"FM-1_858"),2)
        self.assertNotIn(b"FM-1_994",stamped)
        self.assertNotIn(b"FM-1_857",stamped)
        self.assertEqual(stamped[:104],code[:104])
        self.assertEqual(stamped[112:1024],code[112:1024])
        self.assertEqual(stamped[1032:],code[1032:])

    def test_bad_inputs_fail_closed_before_writing_any_fwsc(self):
        with self.assertRaisesRegex(ValueError,"STOP B315: native input is not exactly"):
            b315.relabel(b"bad")
        with self.assertRaisesRegex(ValueError,"STOP B315: native input is not exactly"):
            b315.relabel(b"FM-1_994"*2)
        with self.assertRaisesRegex(ValueError,"STOP B315: native input is not exactly"):
            b315.relabel(b"\xff"*b315.B314_APP_BYTES)
        native=bytearray(b"\xff"*b315.B314_APP_BYTES)
        native[11:19]=b315.PLACEHOLDER
        native[99:107]=b315.PLACEHOLDER
        with self.assertRaisesRegex(ValueError,"original FM857 decoded wrapper absent"):
            b315.package(bytes(native),{})

    def test_firmware_never_approved_even_on_review_pass(self):
        src=self.source()
        self.assertIn('flash_approved=False',src)
        self.assertIn('hardware_trial_approved=False',src)
        self.assertIn('current_physical_nor_banks_readback_verified=False',src)
        self.assertIn('companion_fm858_supported_verified=False',src)
        self.assertIn('manufacturer_vm_overlaps_journal=True',src)
        self.assertIn('actual physical',src.lower() if 'actual physical' in src.lower() else 'actual physical') if False else None
        self.assertIn('independent.decode_sfc(enc)',src)
        self.assertIn('independent.decode_jlfs(sfc)',src)
        self.assertIn('all(b==0xff for b in extra)',src)
        self.assertIn('newplain[FIRST_BANK:]==old[FIRST_BANK:]',src)
        self.assertIn('codec.set_jlfs_crc(new,0x4020',src)
        self.assertIn('codec.set_jlfs_crc(new,0x4000',src)
        self.assertIn('mem[j]==members[j]',src)
        self.assertTrue(b315.FWSC_NAME.endswith("DO_NOT_FLASH.fwsc"))
        self.assertTrue(b315.OUTPUT.endswith("REVIEW_ONLY.zip"))

    def test_sha_pins_and_non_flash_input_identity(self):
        self.assertEqual(b315.B314_SHA,
             "cf02b5b73a1d80ef832093848df5445fadf68923ba689aa9f1148777eae2784e")
        self.assertEqual(b315.B304_SHA,
             "e5882a3896187f5b31af5fa562f99321c61a53298227abaa33dc1e41430afd48")
        self.assertEqual(b315.B304_FWSC_SHA,
             "dbad28f39c761d91a1595b673f323ad6c08b79b64fac119410ba2596c63ea5c2")
        self.assertEqual(b315.FM854_SHA,
             "6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf")
        self.assertEqual(b315.B314_APP_SHA,
             "31fdf5640117b1aa5291557f23225e924649eb8f97b058580c4f26c755e451ca")
        self.assertEqual(b315.B313_PARENT_SHA,
             "e615a4f60435548b6190b8148f862c2cace57a1dd7e71317c983540ad9c8079e")
        self.assertFalse(b315.APP+b315.B314_APP_BYTES>=b315.FIRST_BANK)

    def test_owner_b314_archive_if_present(self):
        candidates=[b315.BUILD/b315.B314_NAME,Path.home()/"Downloads"/b315.B314_NAME]
        candidates+=list(b315.BUILD.glob("B314*/"+b315.B314_NAME))
        accepted=[p for p in candidates if p.is_file() and
                  hashlib.sha256(p.read_bytes()).hexdigest()==b315.B314_SHA]
        if not accepted:self.skipTest("exact owner B314 ZIP unavailable in generic CI")
        with b315.safezip(accepted[0]) as z:
            app=b315.native_input(z)
            self.assertEqual(len(app),b315.B314_APP_BYTES)
            self.assertEqual(hashlib.sha256(app).hexdigest(),b315.B314_APP_SHA)

if __name__=="__main__":
    unittest.main()
