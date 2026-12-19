import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta302_fast_drum_integrated_emulator_review as b302
import beta286_fm855_diagnostic_emulator_review as b286

class B302IntegratedFastDrumTests(unittest.TestCase):
    def test_owner_image_sha_and_original_proof_pinned(self):
        self.assertEqual(b302.sha(b302.locate().read_bytes()),b302.SOURCE_SHA)
        self.assertEqual(b302.SOURCE_SHA,
          '72c4d4d6590f2c4f58af4775ddb1a368c83e7e6b4acde0fd5629ebad2b1d60c6')
        self.assertEqual(b302.APP_SHA,
          '1b9c1fb6d04c81c120b65b4c565903f19b7e5c555c39016c672c3f6b78846ece')

    def test_sole_original_normal_loop_hook_relocated_correctly(self):
        image,headers,aliases,pcs=b302.native_fixture()
        self.assertEqual(b302.RESULTS['boot_hook'],'0x201cf26')
        self.assertEqual(pcs['normal_loop'],0x0201758a)
        self.assertEqual(pcs['b251_compute'],0x0201e5aa)
        self.assertEqual(pcs['b275_worker'],0x02000772)
        self.assertEqual(pcs['b283_note_digest'],0x0201e59a)
        self.assertEqual(b302.RESULTS['native_parent_bytes'],182264)
        self.assertEqual(b302.RESULTS['integrated_app_sha256'],b302.APP_SHA)
        self.assertTrue(b302.RESULTS['exact_nine_overlay_hooks_verified'])
        self.assertTrue(b302.RESULTS['original_B288_filter_restored'])

    def test_b286_emulator_cases_all_required_nine(self):
        self.assertEqual(len(b286.CASES),9)
        self.assertEqual(set(n for _,n in b286.CASES),
             {'serial_4','parallel_4','serial_16','parallel_16',
              'serial_4_retrigger','parallel_4_retrigger',
              'serial_16_retrigger','parallel_16_retrigger',
              'parallel_digest_fault'})
        self.assertEqual(b302.OUTPUT,
            'B302_FAST_DRUM_INTEGRATED_EMULATOR_EVIDENCE_REVIEW_ONLY.zip')
        self.assertEqual(b302.REPORT,0x01c1f2a0)

if __name__=='__main__':unittest.main()
