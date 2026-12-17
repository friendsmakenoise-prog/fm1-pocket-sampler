import importlib.util
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location(
    'b285',ROOT/'scripts/beta285_fm855_retirement_overlay_native_review.py')
b285=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(b285)

class B285NativeReviewTests(unittest.TestCase):
    def test_pin_known_uploaded_B284_archive(self):
        self.assertEqual(b285.B284_SHA,
           'd9c969f871c5f5961bd5d608a5eced28c8b9e41b03bca3db0ee0ba774a0ba858')
        self.assertEqual(b285.B284_ELF_SHA,
           'e4fa405da38b7e8447115885cdd97fccc9526c3902c9026ab0a91129b82a3b40')

    def test_nine_verified_hook_roles(self):
        self.assertEqual(len(b285.AUTO_HOOKS),8)
        self.assertEqual(len(b285.AUTO_HOOKS)+(b285.FILTER_HOOK is not None),9)
        self.assertEqual(len(set(x[0] for x in (*b285.AUTO_HOOKS,b285.FILTER_HOOK))),9)
        self.assertEqual([x[2] for x in b285.AUTO_HOOKS].count('b265_footer'),4)

    def test_nonidentical_to_B276_displaced_sites(self):
        self.assertNotEqual(b285.AUTO_HOOKS,b285.ORIGINAL_B276_HOOKS)
        self.assertEqual(b285.FILTER_HOOK,b285.ORIGINAL_B276_FILTER)
        self.assertEqual(b285.AUTO_HOOKS[2][0],0x0201f1aa)
        self.assertEqual(b285.AUTO_HOOKS[0][0],0x0201cf22)

    def test_overlay_replacement_only_changes_one_input(self):
        class Reader:
            def read(self,name):
                return ('ORIGINAL:'+name).encode()
            def close(self):
                return 0
        r=b285.OverlaySourceZip(Reader(),b'REVIEW-ONLY')
        self.assertEqual(r.read('b265_live.c'),b'REVIEW-ONLY')
        self.assertEqual(r.read('runtime.c'),b'ORIGINAL:runtime.c')
        self.assertEqual(r.read('overlay_symbols.txt'),b'ORIGINAL:overlay_symbols.txt')

    def test_report_not_fwsc(self):
        self.assertTrue(b285.RECEIPT_NAME.endswith('.zip'))
        self.assertIn('REVIEW_ONLY',b285.RECEIPT_NAME)
        self.assertNotIn('.fwsc',b285.RECEIPT_NAME)
        with self.assertRaisesRegex(ValueError,'STOP B285'):
            b285.need(False,'expected fail-closed')

if __name__=='__main__':
    unittest.main()
