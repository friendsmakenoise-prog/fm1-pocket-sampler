import importlib.util
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
spec=importlib.util.spec_from_file_location(
    'b295',ROOT/'scripts/beta295_fm856_drum_only_fwsc_candidate_review.py')
b295=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b295)

class FM856CandidateReviewTests(unittest.TestCase):
    def test_exact_owner_b294_pass_and_native_pins(self):
        self.assertEqual(b295.AUDIT_SHA,
            'c5022d83a20beb7ee03c886c3bdee3464af7d11e1d0897faab5444df706bbf3c')
        self.assertEqual(b295.PARENT_SHA,
            '6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf')
        self.assertEqual(b295.NATIVE_SHA,
            '3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304')
        self.assertEqual(b295.VERSION,'FM-1_856')

    def test_identical_program_length_and_exactly_two_relabels(self):
        code=b295.audit.verify_app()
        updated=b295.relabel(code)
        self.assertEqual(len(code),len(updated))
        self.assertEqual(updated.count(b'FM-1_856'),2)
        self.assertNotIn(b'FM-1_994',updated)
        self.assertEqual(
            [i for i,(a,b) in enumerate(zip(code,updated)) if a!=b],
            sorted(i for i in range(len(code)) if any(
                i==start+j for start in (
                    code.find(b'FM-1_994'),code.rfind(b'FM-1_994'))
                for j in range(5,8)
                if code[start+j]!=updated[start+j])))

    def test_wrong_source_identity_is_refused(self):
        with self.assertRaisesRegex(ValueError,'STOP B295'):
            b295.relabel(b'FM-1_994')
        original=b'FM-1_994'+b'X'*(185148-8)
        with self.assertRaisesRegex(ValueError,'STOP B295'):
            b295.relabel(original)

    def test_real_fm854_and_b294_receipt_preflight(self):
        r=b295.exact_inputs()
        self.assertEqual(b295.sha(r['rollback']),b295.PARENT_SHA)
        self.assertEqual(b295.sha(r['native']),b295.NATIVE_SHA)
        self.assertEqual(len(r['members']),8)
        self.assertEqual(r['rows']['VM']['offset'],0x93000)
        self.assertEqual(r['rows']['app.bin']['length'],b295.APP_SIZE)

    def test_full_candidate_in_memory_independent_reparse(self):
        # Actual Mac-side package audit: never persists this candidate to a
        # stand-alone flashable path. Program and rollback are pinned above.
        r=b295.exact_inputs()
        candidate,receipt=b295.make_candidate(r)
        self.assertEqual(len(candidate),699956)
        self.assertEqual(receipt['candidate_sha256'],b295.sha(candidate))
        self.assertTrue(receipt['new_wrapper_and_inner_jlfs_crc_verified'])
        self.assertTrue(receipt['factory_bank_from_fm854_byte_identical'])
        self.assertTrue(receipt['all_non_app_jlfs_rows_byte_identical'])
        self.assertFalse(receipt['flash_approved'])
        self.assertFalse(receipt['companion_fm856_identity_compatibility_verified'])
        self.assertFalse(receipt['onboard_project_backup_verified'])
        self.assertFalse(receipt['installed_fm855_idling_reset_fixed'])
        self.assertTrue(receipt['firmware_generated'])

    def test_review_output_not_a_flash_instruction(self):
        self.assertTrue(b295.OUTPUT_NAME.endswith('REVIEW_ONLY.zip'))
        self.assertTrue(b295.CANDIDATE_NAME.endswith('_DO_NOT_FLASH.fwsc'))
        self.assertEqual(b295.BANK_START-b295.APP_PHYSICAL-185148,166820)
        self.assertEqual(b295.APP_SIZE-185148,396416)
        with self.assertRaisesRegex(ValueError,'STOP B295'):
            b295.need(False,'simulated bank prefix corruption')

if __name__=='__main__':
    unittest.main()
