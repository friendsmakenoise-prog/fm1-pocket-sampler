import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta303_fast_drum_silent_flash_emulator_review as b303
import beta302_fast_drum_integrated_emulator_review as b302
import beta292_integrated_silent_flash_emulator_review as b292
import beta286_fm855_diagnostic_emulator_review as b286

class B303FastDrumQuietTests(unittest.TestCase):
    def test_exact_owner_b302_evidence_and_all_nine_log_hashes(self):
        r=b303.validate_b302()
        self.assertTrue(r['guards_pass'])
        self.assertEqual(r['emulator_cases_passed'],9)
        self.assertEqual(len(r['cases']),9)
        self.assertEqual(r['b301_integrated_app_sha256'],b302.APP_SHA)
        self.assertEqual(b303.B302_SHA,
            '496822172a537d4aaad1c86f20183b5f813b0d26469419f1660806c12d0fa513')

    def test_real_b301_flash_quiet_symbol_and_boot_hook(self):
        image,headers,aliases,pcs=b303.fixture()
        self.assertIn('b265_flash_quiet',aliases)
        self.assertEqual(aliases['b265_flash_quiet'],pcs['b265_flash_quiet'])
        self.assertTrue(b302.APP+b302.PARENT_BYTES <=
                        pcs['b265_flash_quiet'] <
                        b302.APP+b302.APP_BYTES)
        self.assertEqual(int(b302.RESULTS['boot_hook'],16),0x0201cf26)
        self.assertEqual(b303.sha(image[b302.APP-b302.BASE:
                   b302.APP-b302.BASE+b302.APP_BYTES]),b302.APP_SHA)

    def test_three_original_b292_silent_and_flash_modes(self):
        self.assertEqual(b303.PASSES,(
            (14,'serial_silent_32'),
            (12,'cpu1_silent_32'),
            (13,'cpu1_silent_then_flash_quiet')))
        self.assertEqual(b303.TRACE,(
            'b253_run','b265_flash_quiet','b250_audio_fault'))
        self.assertEqual(len(b292.FIELDS),32)
        self.assertEqual(b303.EXPECTED_B302_CASES[0],(0,'serial_4'))
        self.assertEqual(len(b303.EXPECTED_B302_CASES),9)

    def test_original_generator_not_recursively_monkeypatched(self):
        self.assertIs(b286.retrigger_source,b303.ORIGINAL_GENERATOR)
        generated=b303.source()
        self.assertIn(b'for(unsigned n=1u;n<32u;n++)',generated)
        self.assertIn(b'Q[29]=(uint32_t)b265_flash_quiet()',generated)
        self.assertIn(b'b253_case!=14u',generated)
        self.assertEqual(generated,b292.source())

    def test_no_firmware_no_real_time_claim(self):
        self.assertTrue(b303.B303_OUTPUT.endswith('_REVIEW_ONLY.zip'))
        self.assertNotIn('.fwsc',b303.B303_OUTPUT)
        self.assertEqual(b303.REPORT if hasattr(b303,'REPORT') else b292.REPORT,0x01c1f2a0)

if __name__=='__main__':unittest.main()
