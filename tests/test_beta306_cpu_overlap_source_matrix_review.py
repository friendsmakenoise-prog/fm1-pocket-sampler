"""B306 pinned FM857 actual renderer scheduling source/fail-closed checks."""
from __future__ import annotations
import sys
import unittest
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta306_cpu_overlap_source_matrix_review as b306

class CPUOverlapSourceOnlyReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        archive=b306.find(b306.SOURCE,b306.SOURCE_SHA,'B288_DRUM_ONLY_NATIVE_*')
        with zipfile.ZipFile(archive) as z:
            cls.header=z.read('b250_render.h').decode()
            cls.fixture=z.read('b288_protocol_host.c').decode()

    def test_pinned_actual_fm857_source(self):
        self.assertEqual(b306.sha(self.header.encode()),b306.HEADER_SHA)
        self.assertEqual(self.header.count('    b250_voice(v[0],o[0]);'),1)
        self.assertEqual(self.header.count(b306.KEEP),1)

    def test_four_ordering_variants_preserve_all_safety_paths(self):
        for voices in b306.COUNTS:
            with self.subTest(cpu0_voices_before_join=voices):
                header=b306.variant(self.header,voices)
                self.assertIn(f'i<{voices}u;i++',header)
                self.assertIn(f'i={voices}u;i<7u',header)
                self.assertEqual(header.count('result=link->join(link->ctx,&digest);'),1)
                self.assertEqual(header.count('b283_note_digest();'),1)
                self.assertEqual(header.count('link->retire(link->ctx)'),1)
                self.assertEqual(header.count('if(sent<0)return B250_FATAL;'),1)
                mock=b306.test_fixture(self.fixture,voices)
                self.assertEqual(mock.count(f'assert(rendered=={voices}u);'),2)

    def test_original_worker_deadline_is_not_relaxed(self):
        first=b306.deadline_model(1,(8000,)*7,16000)
        second=b306.deadline_model(2,(8000,)*7,16000)
        third=b306.deadline_model(3,(8000,)*7,16000)
        fourth=b306.deadline_model(4,(8000,)*7,16000)
        self.assertTrue(first['ack_can_be_observed_before_original_guard'])
        self.assertEqual(first['estimated_join_spin_ticks_if_accepted'],8000)
        self.assertTrue(second['ack_can_be_observed_before_original_guard'])
        self.assertEqual(second['estimated_join_spin_ticks_if_accepted'],0)
        self.assertFalse(third['retire_even_if_cpu1_finished_before_join'])
        self.assertFalse(fourth['ack_can_be_observed_before_original_guard'])
        self.assertTrue(fourth['retire_even_if_cpu1_finished_before_join'])

    def test_unexpected_source_and_invalid_policy_fail_closed(self):
        with self.assertRaisesRegex(ValueError,'STOP B306'):
            b306.variant(self.header.replace('b283_note_digest();',''),2)
        with self.assertRaisesRegex(ValueError,'STOP B306'):
            b306.variant(self.header,5)
        with self.assertRaisesRegex(ValueError,'STOP B306'):
            b306.deadline_model(2,(8000,)*6,16000)

if __name__=='__main__':
    unittest.main()
