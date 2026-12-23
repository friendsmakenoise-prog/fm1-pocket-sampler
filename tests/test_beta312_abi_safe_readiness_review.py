"""B312 exact ABI-safe scheduler and deadline preflight (host/source only)."""
from __future__ import annotations
import json
import sys
import unittest
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta312_abi_safe_readiness_review as b312


class B312Gates(unittest.TestCase):
    def test_cannot_accidentally_grow_native_transport_link(self):
        with zipfile.ZipFile(b312.locate(b312.B307,b312.B307_SHA,None)) as z:
            old=z.read('b250_render.h')
            sy=z.read('symbols.txt').decode()
        new=b312.candidate(old).decode()
        oldtext=old.decode()
        self.assertIn(b312.OLD_TYPE,new)
        self.assertIn(b312.OLD_TYPE,oldtext)
        self.assertEqual(new.count('b312_probe_pending()'),1)
        self.assertNotIn('b311_allow_extra',new)
        self.assertNotIn('b311_second_voice_wcet_ticks',new)
        self.assertIn('00000014 link',sy)
        self.assertIn('for(unsigned i=b312_prejoin;i<7u;i++)',new)
        self.assertNotIn(b312.LOOP_PRE,new)
        with self.assertRaisesRegex(ValueError,'STOP B312'):
            b312.candidate(old.replace(b312.LOOP_PRE.encode(),
                b'    for(unsigned i=0u;i<3u;i++)b250_voice(v[i],o[i]);'))
        with self.assertRaisesRegex(ValueError,'STOP B312'):
            b312.candidate(old+b'\n')

    def test_safe_new_host_fixture_drops_b311_abi_fields(self):
        with zipfile.ZipFile(b312.locate(b312.B311,b312.B311_SHA,None)) as z:
            old=z.read('b311_host.c')
        new=b312.mock(old).decode()
        self.assertIn('int b312_probe_pending(void)',new)
        self.assertIn('b312_probe_can_add_voice',new)
        self.assertNotIn('link.b311_allow_extra',new)
        # Source contains the C printf format, not its runtime-expanded count.
        self.assertIn('PASS B312 %u ABI-safe host handoff cases',new)
        self.assertIn('for(int p=0;p<=6;p++)for(int m=1;m<=8;m++)one(p,m);',new)
        self.assertIn('no_link();',new)

    def test_timing_budget_boundary_deny_and_always_fail_closed_without_bound(self):
        self.assertTrue(b312.decision_sim(1000,1000,False,4000,1000))
        for a in (19000,24000,30000):
            self.assertFalse(b312.decision_sim(a,1000,False,4000,1000))
        self.assertTrue(b312.decision_sim(18999,1000,False,4000,1000))
        self.assertFalse(b312.decision_sim(1000,115000,False,4000,1000))
        self.assertTrue(b312.decision_sim(1000,114999,False,4000,1000))
        self.assertFalse(b312.decision_sim(1000,1000,True,4000,1000))
        self.assertFalse(b312.decision_sim(1000,1000,False,0,1000))
        self.assertFalse(b312.decision_sim(1000,1000,False,4000,0))
        self.assertFalse(b312.decision_sim(1000,1000,False,4000,0xffffffff))

    def test_real_b310_ack_event_is_not_mislabelled_hardware_timer(self):
        with zipfile.ZipFile(b312.locate(b312.B310,b312.B310_SHA,None)) as z:
            counts=b312.verify_timelines(z)
        self.assertEqual(counts['total_jobs'],17)
        self.assertEqual(counts['four_drum_candidate_ack_before_join'],8)
        self.assertEqual(counts['sixteen_drum_candidate_join_before_ack'],8)

    def test_unimplemented_native_clock_calibration_is_not_flash_approval(self):
        c=b312.SOURCE.read_text()
        self.assertIn('#define B312_JOB_TICKS 24000u',c)
        self.assertIn('#define B312_HALF_TICKS 120000u',c)
        self.assertIn('s->published_sequence_inverse!=~s->sequence',c)
        self.assertIn('!s->next_voice_wcet_ticks',c)
        self.assertIn('s->ack==s->sequence',c)
        self.assertTrue(b312.OUTPUT.endswith('REVIEW_ONLY.zip'))


if __name__=='__main__':
    unittest.main()
