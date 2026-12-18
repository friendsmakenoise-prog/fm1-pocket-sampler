import importlib.util
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
SPEC=importlib.util.spec_from_file_location(
    'b291',ROOT/'scripts/beta291_integrated_drum_only_emulator_review.py')
b291=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(b291)

class IntegratedEmulatorTests(unittest.TestCase):
    def test_uploaded_b290_exact_pins(self):
        self.assertEqual(b291.B290_SHA,
          'e2760aec34fdd1fc9947de5a55a75884bbf06c0f28b6238393e0735569d534fd')
        self.assertEqual(b291.B290_APP_SHA,
          '3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304')
        self.assertEqual(b291.B290_LEN,185148)
        self.assertEqual(b291.PARENT_SHA,b291.b289.NATIVE_APP_SHA)

    def test_actual_integrated_app_is_reconstructed_and_verified(self):
        image,headers,aliases,pcs=b291.fixture()
        self.assertEqual(len(image),b291.b289.OVERLAY-b291.BASE)
        self.assertEqual(b291.sha(bytes(image[
            b291.APP-b291.BASE:
            b291.APP-b291.BASE+b291.B290_LEN])),b291.B290_APP_SHA)
        self.assertEqual(len(headers),3)
        self.assertEqual(pcs['normal_loop'],0x02017562)
        self.assertIn('b253_report',aliases)

    def test_source_harness_has_nine_cases_and_digest_failure(self):
        self.assertEqual(len(b291.b289.harness.CASES),9)
        self.assertIn((2,'parallel_digest_fault'),b291.b289.harness.CASES)
        self.assertIn('b283_note_digest',b291.b289.harness.TRACE)

    def test_emulator_boot_hook_unchanged(self):
        self.assertEqual(b291.HOOK,0x0201cefe)
        self.assertEqual(b291.b289.call(b291.HOOK,0x02017562),
                         bytes.fromhex('bfea30d3'))

    def test_no_unapproved_hardware_output(self):
        self.assertTrue(b291.OUTNAME.endswith('REVIEW_ONLY.zip'))
        self.assertNotIn('.fwsc',b291.OUTNAME)
        with self.assertRaisesRegex(ValueError,'STOP B291'):
            b291.need(False,'should not silently pass')

if __name__=='__main__':
    unittest.main()
