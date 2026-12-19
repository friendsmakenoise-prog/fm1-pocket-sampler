"""B304 source and wrapper acceptance. Host-only: NEVER flash a device."""
from __future__ import annotations
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta304_fm857_fast_drum_fwsc_candidate_review as b304
import beta294_fm854_fwsc_wrapper_native_dryrun as audit

class FM857NativePackagingTests(unittest.TestCase):
    def test_pinned_owner_emulator_and_real_native_app(self):
        app=b304.evidence()
        self.assertEqual(b304.sha(app),b304.APP_SHA)
        self.assertEqual(len(app),185180)
        self.assertEqual(app.count(b'FM-1_994'),2)

    def test_b304_review_identity_and_separate_fwsc(self):
        self.assertEqual(b304.VERSION,'FM-1_857')
        self.assertEqual(b304.APP_BYTES,185180)
        self.assertEqual(b304.APP_SLOT,0x8dfbc)
        self.assertEqual(b304.FIRST_BANK-b304.APP-b304.APP_BYTES,166788)
        self.assertEqual(b304.B303_SHA,
            'b5b79df151cd9bd3433e5abd3e427a04473aab0e0a2a2776b8f76422a6a2ae24')
        self.assertEqual(audit.ROLLBACK_SHA,
            '6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf')
        self.assertTrue(b304.FWSC_NAME.endswith('_DO_NOT_FLASH.fwsc'))
        self.assertTrue(b304.OUTPUT.endswith('_REVIEW_ONLY.zip'))

    def test_source_only_two_exact_version_markers(self):
        app=b304.evidence()
        code=app.replace(b304.PLACEHOLDER,b304.VERSION.encode())
        self.assertEqual(len(app),len(code))
        self.assertEqual(code.count(b'FM-1_857'),2)
        self.assertEqual(code.count(b'FM-1_994'),0)
        self.assertNotEqual(b304.sha(app),b304.sha(code))

    def test_bad_source_or_wrong_backup_is_refused(self):
        # Invalid native app must STOP before any wrapper fields are read.
        with self.assertRaisesRegex(ValueError,'STOP B304: candidate app geometry'):
            b304.package(b'garbage',{'rollback':b'', 'plain':b''})
        # Valid app with a missing wrapper field must also STOP explicitly,
        # never leak a KeyError during our fail-closed acceptance gate.
        with self.assertRaisesRegex(ValueError,'STOP B304: missing authenticated FM854 wrapper inputs'):
            b304.package(b304.evidence(),{'rollback':b'', 'plain':b''})
        self.assertFalse(b304.APP+b304.APP_BYTES>=b304.FIRST_BANK)

if __name__=='__main__':
    unittest.main()
