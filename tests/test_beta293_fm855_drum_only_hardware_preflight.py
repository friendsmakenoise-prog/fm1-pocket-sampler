import importlib.util
import sys
import unittest
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
spec=importlib.util.spec_from_file_location(
    'b293',ROOT/'scripts/beta293_fm855_drum_only_hardware_preflight.py')
b293=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b293)

class B293HardwarePreflightTests(unittest.TestCase):
    def test_pinned_accepted_review_hashes(self):
        self.assertEqual(b293.SHAS['b292'],
          'ae54285edc46ab23d3477ec7c7c9e6c3b9842720657c18ba9f7213728e3bab52')
        self.assertEqual(b293.SHAS['rollback'],
          '6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf')
        self.assertEqual(b293.APP_SHA,
          '3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304')

    def test_exact_B290_original_and_overlays(self):
        with b293.safe_zip(b293.locate('b288')) as a, \
             b293.safe_zip(b293.locate('b290')) as b:
            checked=b293.check_images(a,b)
        self.assertEqual(checked['overlay_call_sites_checked'],9)
        self.assertEqual(checked['static_ram_free'],5876)
        self.assertEqual(checked['static_ram_margin'],2804)
        self.assertEqual(checked['app_to_bank_gap'],166820)
        self.assertEqual(checked['flash_guarded_wrapper_calls_in_source'],13)
        self.assertFalse(checked['installed_firmware_verified'])

    def test_three_owner_B292_logs_independently_verified(self):
        with b293.safe_zip(b293.locate('b292')) as z:
            results=b293.check_b292(z)
        self.assertEqual(results['cases_passed'],3)
        self.assertEqual(results['worker_jobs_per_CPU1_case'],128)
        self.assertEqual(results['silent_render_blocks_per_case'],32)
        self.assertEqual(results['flash_quiet_result'],1)
        self.assertFalse(results['post_flash_natural_play_relaunch_tested'])

    def test_review_output_not_a_firmware_file(self):
        self.assertTrue(b293.OUTPUT.endswith('_REVIEW_ONLY.zip'))
        self.assertNotIn('.fwsc',b293.OUTPUT)
        self.assertEqual(b293.RAM_MIN,3072)
        self.assertEqual(b293.APP_GAP_MIN,4096)

    def test_failed_conditions_refuse_preflight(self):
        with self.assertRaisesRegex(ValueError,'STOP B293'):
            b293.need(False,'simulated changed input')

if __name__=='__main__':
    unittest.main()
