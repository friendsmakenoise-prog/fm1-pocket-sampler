"""B311 source-only conservative scheduler/guard regression tests."""
from __future__ import annotations
import sys
import unittest
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta311_budgeted_nonblocking_overlap_review as b311
import beta308_two_voice_emulator_compare as b308


class B311SourceBudgetTests(unittest.TestCase):
    def test_exact_b307_derived_candidate(self):
        with zipfile.ZipFile(b308.locate()) as z:
            original=z.read('b250_render.h')
        result=b311.candidate(original).decode()
        self.assertEqual(result.count('b311_allow_extra'),3)
        self.assertIn('if(b311_allowed==1)',result)
        self.assertIn('unsigned b311_prejoin=1u',result)
        self.assertIn('for(unsigned i=b311_prejoin;i<7u;i++)',result)
        self.assertNotIn(b311.BEFORE,result)
        self.assertNotIn(b311.AFTER,result)
        for guard in b311.RETAIN:
            self.assertIn(guard,result)

    def test_reject_unpinned_or_mutated_native_header(self):
        with zipfile.ZipFile(b308.locate()) as z:
            original=z.read('b250_render.h')
        with self.assertRaisesRegex(ValueError,'STOP B311'):
            b311.candidate(original.replace(b'for(unsigned i=0u;i<2u;i++)',
                                          b'for(unsigned i=0u;i<3u;i++)'))
        with self.assertRaisesRegex(ValueError,'STOP B311'):
            b311.candidate(original+b'\n')

    def test_budget_denies_deadline_equality_and_overflow(self):
        self.assertTrue(b311.budget_model(1000,2000,4000,1000,True))
        self.assertFalse(b311.budget_model(19000,2000,4000,1000,True))
        self.assertTrue(b311.budget_model(18999,2000,4000,1000,True))
        self.assertFalse(b311.budget_model(0,115000,4000,1000,True))
        self.assertTrue(b311.budget_model(0,114999,4000,1000,True))
        self.assertFalse(b311.budget_model(0,0,0,1000,True))
        self.assertFalse(b311.budget_model(0,0,4000,0,True))
        self.assertFalse(b311.budget_model(0,0,4000,1000,False))
        self.assertFalse(b311.budget_model(0,0,4000,1000,True,True))
        self.assertFalse(b311.budget_model(0,0,4000,0xffffffff,True))

    def test_grid_includes_safe_select_and_late_join_denial(self):
        sweep=b311.synthetic_sweep()
        self.assertEqual(len(sweep),16)
        self.assertTrue(any(x['second_prejoin_voice_allowed'] for x in sweep))
        self.assertTrue(any(not x['second_prejoin_voice_allowed'] for x in sweep))
        self.assertTrue(any(
            x['two_voice_model']['retire_even_if_cpu1_finished_before_join']
            and not x['second_prejoin_voice_allowed'] for x in sweep))
        self.assertFalse(any(
            x['second_prejoin_voice_allowed'] and
            x['two_voice_model']['retire_even_if_cpu1_finished_before_join']
            for x in sweep))

    def test_source_only_no_uncalibrated_native_candidate(self):
        self.assertTrue(b311.OUT.endswith('REVIEW_ONLY.zip'))
        self.assertTrue((b311.SRC/'b311_budget.h').is_file())
        self.assertTrue((b311.SRC/'b311_host.c').is_file())
        source=(b311.SRC/'b311_budget.h').read_text()
        self.assertIn('#define B311_WORKER_TICKS 24000u',source)
        self.assertIn('#define B311_HALF_TICKS 120000u',source)
        self.assertIn('v->cpu1_pending',source)
        self.assertIn('v->invalid_mailbox',source)
        self.assertIn('v->join_reserve_ticks',source)


if __name__=='__main__':
    unittest.main()
