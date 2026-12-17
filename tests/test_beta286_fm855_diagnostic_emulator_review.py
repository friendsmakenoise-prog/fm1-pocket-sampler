import importlib.util
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location(
    'b286',ROOT/'scripts/beta286_fm855_diagnostic_emulator_review.py')
b286=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(b286)

class B286EmulatorReviewTests(unittest.TestCase):
    def test_exact_b284_b285_pins(self):
        self.assertEqual(b286.B284_SHA,
            'd9c969f871c5f5961bd5d608a5eced28c8b9e41b03bca3db0ee0ba774a0ba858')
        self.assertEqual(b286.B285_SHA,
            '6b7441ad14192aee239932a795524a4ca3a43d2967a2c5c19964a21ce85b48f2')
        self.assertEqual(b286.B285_APP_SHA,
            '758bba7c20d2eae78bd98befef2d26ee563e44204128fd6b4276abd1774d5ddc')

    def test_nine_cases_unique(self):
        self.assertEqual(len(b286.CASES),9)
        self.assertEqual(len(set(x[0] for x in b286.CASES)),9)
        self.assertEqual(len(set(x[1] for x in b286.CASES)),9)
        self.assertEqual(b286.CASES[-1],(2,'parallel_digest_fault'))

    def test_emulator_retrigger_source_has_a_real_pending_voice(self):
        source=b286.retrigger_source().decode()
        self.assertIn('extern const volatile uint32_t b253_case;',source)
        self.assertLess(source.index('extern const volatile uint32_t b253_case;'),
                        source.index('static void b278_set_drums(unsigned n){'))
        self.assertIn('bb_sample_voice[i].pending=1u',source)
        self.assertIn('bb_sample_voice[i].retrigger_rem=i==0u?1u:16u',source)
        self.assertIn('Q[22]=b228_mb.pad0[6]',source)
        self.assertIn('b253_case!=8u',source)
        self.assertIn('b253_case!=10u',source)

    def test_ser_and_parallel_pair_require_output_state_parity(self):
        self.assertIn('audio_hash',b286.FIELDS)
        self.assertIn('first_failure',b286.FIELDS)
        self.assertIn('b283_note_digest',b286.TRACE)
        self.assertEqual(b286.FIELDS.index('first_failure'),22)
        self.assertEqual(b286.REPORT,0x01c1f2a0)

    def test_synthetic_parse_rejects_insufficient_evidence(self):
        evidence=b286.parse('no breakpoint or report',{},9)
        self.assertFalse(evidence['case_pass'])

    def test_no_hardware_image(self):
        self.assertTrue(b286.OUTNAME.endswith('REVIEW_ONLY.zip'))
        self.assertNotIn('.fwsc',b286.OUTNAME)
        with self.assertRaisesRegex(ValueError,'STOP B286'):
            b286.need(False,'fail-closed')

if __name__=='__main__':
    unittest.main()
