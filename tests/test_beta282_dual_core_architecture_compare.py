import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    'b282', ROOT / 'scripts/beta282_dual_core_architecture_compare.py')
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)


class ArchitectureComparisonTests(unittest.TestCase):
    def test_six_voice_unoptimized_batch_fails_ram_floor(self):
        result = mod.compare()['candidate_A_cpu1_six_fm']
        self.assertEqual(result['additional_remote_batch_bytes'], 2184)
        self.assertEqual(result['estimated_static_free_bytes'], 1824)
        self.assertEqual(result['margin_above_reserve_bytes'], -1248)
        self.assertFalse(result['passes_reserve_on_naive_batch'])

    def test_four_independent_buses_have_conditional_margin(self):
        result = mod.compare()['candidate_B_cpu1_drums_and_abc']
        self.assertEqual(result['new_four_mono_bus_bytes'], 1024)
        self.assertEqual(result['estimated_static_free_before_new_sampler_state_bytes'], 5100)
        self.assertEqual(result['margin_for_new_snapshots_and_overhead_bytes'], 2028)
        self.assertTrue(result['conditional_reserve_pass'])

    def test_drum_only_is_more_memory_tolerant(self):
        result = mod.compare()['candidate_B0_cpu1_drums_only']
        self.assertEqual(result['estimated_static_free_before_new_overhead_bytes'], 5868)
        self.assertEqual(result['margin_above_reserve_before_new_overhead_bytes'], 2796)

    def test_result_does_not_claim_timing_win(self):
        report = mod.compare()
        self.assertIsNone(report['interpretation']['measured_audio_winner'])
        self.assertIn('OFFLINE SIZING ONLY', report['status'])

    def test_source_guard_fails_closed_on_absent_sources(self):
        with self.assertRaises((FileNotFoundError, RuntimeError)):
            mod.verify_sources(Path('/no-such-fm1-repository'))


if __name__ == '__main__':
    unittest.main()
