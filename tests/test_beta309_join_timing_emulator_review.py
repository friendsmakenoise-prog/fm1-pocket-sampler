"""B309 native breakpoint provenance and fail-closed log parser tests."""
from __future__ import annotations
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta309_join_timing_emulator_review as b309


def make_trace(offset=0,omit=None,reverse=False):
    points=[]
    names=(('b275_snapshot',0,0),('b251_compute',1,10),
           ('b275_worker',1,20),('b309_join',0,40),
           ('b309_cpu1_success',1,60))
    pcs={n:0x2001000+i*4 for i,(n,_,_) in enumerate(names)}
    for j in range(4):
        for key,core,delta in names:
            if (j,key)==omit:continue
            val=1000+300*j+delta+offset
            if reverse and j==2 and key=='b275_worker':val-=55
            points.append((val,core,pcs[key]))
    points.sort()
    log='\n'.join(f'break c{core} pc=0x{pc:x} [{step}]' for step,core,pc in points)
    return log,pcs


class B309DeadlineTraceTests(unittest.TestCase):
    def test_native_disassembly_cpu1_success_marker(self):
        # Both native ZIPs are SHA-pinned through B308 and located by B309.
        a=b309.native_markers(False)
        b=b309.native_markers(True)
        self.assertNotEqual(a['b309_join'],b['b309_join'])
        self.assertNotEqual(a['b309_cpu1_success'],b['b309_cpu1_success'])
        self.assertEqual(b['b309_join'],0x0201e980)
        self.assertEqual(b['b309_cpu1_success'],0x0201e5be)

    def test_trace_fields_and_worker_order(self):
        log,pcs=make_trace()
        data=b309.read_trace(log,pcs,'parallel_16')
        self.assertEqual(len(data['jobs']),4)
        self.assertEqual(data['jobs'][0]['snapshot_to_join_global_steps'],40)
        self.assertEqual(data['jobs'][0]['join_minus_compute_success_global_steps'],-20)
        self.assertTrue(data['jobs'][0]['join_before_compute_success'])
        self.assertTrue(data['global_emulator_steps_not_calibrated_time'])

    def test_missing_success_marker_must_stop(self):
        log,pcs=make_trace(omit=(3,'b309_cpu1_success'))
        with self.assertRaisesRegex(ValueError,'STOP B309'):
            b309.read_trace(log,pcs,'parallel_16')

    def test_unsafe_event_order_must_stop(self):
        log,pcs=make_trace(reverse=True)
        with self.assertRaisesRegex(ValueError,'STOP B309'):
            b309.read_trace(log,pcs,'parallel_16')

    def test_output_is_review_only_with_uncalibrated_timing(self):
        self.assertEqual(len(b309.TRACE),8)
        self.assertTrue(b309.OUTPUT.endswith('REVIEW_ONLY.zip'))
        self.assertIn('parallel_16_retrigger',b309.CASES)
        self.assertIn('parallel_digest_fault',b309.CASES)
        self.assertIn('NOT hardware TIMER ticks',b309.__doc__)

if __name__=='__main__':
    unittest.main()
