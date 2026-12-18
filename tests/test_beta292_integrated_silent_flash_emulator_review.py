import importlib.util
import sys
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
spec=importlib.util.spec_from_file_location(
    'b292',ROOT/'scripts/beta292_integrated_silent_flash_emulator_review.py')
b292=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b292)

class IntegratedSilentFlashEmulatorTests(unittest.TestCase):
    def test_exact_reference_image_and_evidence_pins(self):
        self.assertEqual(
            b292.B291_EVIDENCE_SHA,
            '616b5f44d69ffd24a64f805ac939af9bfb6f438c9bb038bc86ae1bfef71c29c2')
        self.assertEqual(b292.b291.B290_APP_SHA,
            '3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304')

    def test_32_block_serial_cpu1_flash_cases(self):
        self.assertEqual(len(b292.PASSES),3)
        self.assertEqual({m for m,_ in b292.PASSES},{12,13,14})
        self.assertEqual(len(b292.FIELDS),32)
        self.assertEqual(b292.FIELDS[23],'silence_confirmed')
        self.assertEqual(b292.FIELDS[30],'reason_before_audio_stop')
        self.assertEqual(b292.FIELDS[31],'reason_after_audio_stop')
        self.assertEqual(b292.TRACE,
             ('b253_run','bb_fm_render','b265_flash_quiet','b250_audio_fault'))

    def test_emulator_only_source_keeps_b251_deadlines(self):
        c=b292.source().decode()
        self.assertIn('extern int b265_flash_quiet(void);',c)
        self.assertIn('Q[29]=(uint32_t)b265_flash_quiet();',c)
        self.assertIn('for(unsigned n=1u;n<32u;n++)',c)
        self.assertIn('bb_sample_voice[j].active=0u;',c)
        self.assertIn('Q[30]=b228_mb.pad0[4];',c)
        self.assertIn('Q[31]=b228_mb.pad0[4];',c)
        self.assertIn('b253_case!=14u',c)
        self.assertIn('b251_begin_half(TIMER);',c)
        self.assertNotIn('JOB_TICKS 48000',c)

    def test_real_b290_flash_quiet_symbol_is_bound_for_emulator_linker(self):
        image,headers,aliases,pcs=b292.fixture()
        self.assertIn('b265_flash_quiet',aliases)
        self.assertEqual(aliases['b265_flash_quiet'],pcs['b265_flash_quiet'])
        self.assertGreater(pcs['b265_flash_quiet'],b292.b291.APP)
        self.assertLess(pcs['b265_flash_quiet'],
                        b292.b291.APP+b292.b291.B290_LEN)

    def test_original_generator_survives_shared_harness_hook(self):
        # Regression for the owner's B292 STOP archive: after the runner
        # assigns harness.retrigger_source=source, source() must not call
        # itself recursively (RecursionError before any emulator case).
        self.assertIsNot(b292.ORIGINAL_RETRIGGER_SOURCE,b292.source)
        original=b292.ORIGINAL_RETRIGGER_SOURCE
        self.assertIs(b292.harness.retrigger_source,original)
        with patch.object(b292.harness,'retrigger_source',b292.source):
            generated=b292.source().decode()
            self.assertIn('Q[29]=(uint32_t)b265_flash_quiet();',generated)
            self.assertIn('for(unsigned n=1u;n<32u;n++)',generated)
        self.assertIs(b292.harness.retrigger_source,original)

    def test_fail_closed_parser_on_missing_log(self):
        for mode,_ in b292.PASSES:
            r=b292.parse('',{},mode)
            self.assertFalse(r['case_pass'])

    def test_serial_and_parallel_evidence_different_requirements(self):
        self.assertEqual(b292.PASSES[0],(14,'serial_silent_32'))
        self.assertEqual(b292.PASSES[2],(13,'cpu1_silent_then_flash_quiet'))
        self.assertEqual(b292.REPORT,0x01c1f2a0)

    def test_refuse_unpinned_result(self):
        with self.assertRaisesRegex(ValueError,'STOP B292'):
            b292.need(False,'missing exact input')
        self.assertTrue(b292.B292_OUTPUT.endswith('REVIEW_ONLY.zip'))
        self.assertNotIn('.fwsc',b292.B292_OUTPUT)

if __name__=='__main__':
    unittest.main()
