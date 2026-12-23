"""B312 portable, archive-independent static safety CI tests."""
from __future__ import annotations
import sys
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta312_abi_safe_readiness_review as b312

class B312StaticPreflight(unittest.TestCase):
    def test_python_budget_boundaries_and_unknown_time(self):
        self.assertTrue(b312.decision_sim(1000,1000,False,4000,1000))
        self.assertFalse(b312.decision_sim(19000,1000,False,4000,1000))
        self.assertTrue(b312.decision_sim(18999,1000,False,4000,1000))
        self.assertFalse(b312.decision_sim(1000,115000,False,4000,1000))
        self.assertTrue(b312.decision_sim(1000,114999,False,4000,1000))
        self.assertFalse(b312.decision_sim(1000,1000,True,4000,1000))
        self.assertFalse(b312.decision_sim(1000,1000,False,0,1000))
        self.assertFalse(b312.decision_sim(1000,1000,False,4000,0))
        self.assertFalse(b312.decision_sim(1000,1000,False,4000,0xffffffff))

    def test_pure_c_probes_stay_read_only(self):
        source=b312.SOURCE.read_text()
        self.assertNotIn("#define TIMER",source)
        self.assertNotIn("0x10804",source)
        self.assertNotIn("volatile",source)
        self.assertIn("s->ack==s->sequence",source)
        self.assertIn("s->published_sequence_inverse!=~s->sequence",source)
        self.assertIn("#define B312_JOB_TICKS 24000u",source)
        self.assertIn("#define B312_HALF_TICKS 120000u",source)

    def test_native_style_c_boundary_conditions(self):
        cc=shutil.which("cc")
        if cc is None:self.skipTest("No host C compiler")
        program=r'''
#include <assert.h>
#include <stdint.h>
#include "hardware/ac791n/review/b312/b312_probe.h"
int main(void){
 b312_probe_view x={0};
 x.now=1000u;x.sequence=1u;x.published_sequence=1u;
 x.published_sequence_inverse=~1u;x.enabled=1u;x.inflight=1u;
 x.next_voice_wcet_ticks=4000u;x.join_reserve_ticks=1000u;
 assert(b312_probe_can_add_voice(&x)==1u);
 x.now=19000u;assert(b312_probe_can_add_voice(&x)==0u);
 x.now=18999u;assert(b312_probe_can_add_voice(&x)==1u);
 x.ack=1u;assert(b312_probe_can_add_voice(&x)==0u);x.ack=0u;
 x.published_sequence_inverse=0;assert(b312_probe_can_add_voice(&x)==0u);
 x.published_sequence_inverse=~1u;
 x.next_voice_wcet_ticks=0u;assert(b312_probe_can_add_voice(&x)==0u);
 x.next_voice_wcet_ticks=4000u;
 x.now=12u;x.job_start=0xfffffff0u;x.half_start=0xfffffff0u;
 assert(b312_probe_can_add_voice(&x)==1u);
 return 0;
}
'''
        with tempfile.TemporaryDirectory() as t:
            src=Path(t)/"probe.c";exe=Path(t)/"probe"
            src.write_text(program)
            compile=subprocess.run([cc,"-std=c11","-O2","-Wall","-Wextra","-Werror",
                "-fsanitize=undefined","-fno-sanitize-recover=all",
                "-I",str(ROOT),str(src),"-o",str(exe)],
                capture_output=True,text=True,timeout=90)
            self.assertEqual(compile.returncode,0,compile.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=90)
            self.assertEqual(run.returncode,0,run.stderr)


if __name__=="__main__":unittest.main()
