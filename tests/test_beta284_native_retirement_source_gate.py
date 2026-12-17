import importlib.util
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location(
    'b284',ROOT/'scripts/beta284_fm855_retirement_native_review.py')
b284=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(b284)

class B284NativeSourceTests(unittest.TestCase):
    def test_tampered_transport_rejected_before_build(self):
        with self.assertRaisesRegex(ValueError,'STOP B284'):
            b284.compose_base('','changed transport','changed render')

    def test_source_pins_match_current_repository(self):
        for key,path in [
            ('transport','hardware/ac791n/project/b251_transport.c'),
            ('render','hardware/ac791n/project/b250_render.h'),
            ('policy','scripts/b265_live.c'),
        ]:
            self.assertEqual(
                b284.sha((ROOT/path).read_text()),b284.SOURCE_SHA[key])

    def test_policy_includes_flash_guard_and_worker_reasons(self):
        proposed=b284.prepare_policy()
        self.assertIn('WORK/FLASH',proposed)
        self.assertIn('WORK/JOB',proposed)
        self.assertIn('WORK/DIGEST',proposed)
        self.assertIn('if(!gate()[6])gate()[6]=11u',proposed)

    def test_native_review_never_packages_fwsc(self):
        self.assertTrue(b284.ARTIFACT.endswith('_REVIEW_ONLY.zip'))
        self.assertFalse(b284.ARTIFACT.endswith('.fwsc'))
        self.assertEqual(b284.parent.ARCH_SHA,
            '4d4a67784c491a496445f0a47b227a4c78fadfdae236eb334fdf562dd6a39929')

if __name__=='__main__':
    unittest.main()
