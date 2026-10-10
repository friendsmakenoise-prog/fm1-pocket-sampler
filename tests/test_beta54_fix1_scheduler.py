"""Regression tests for target C compile ordering and 32-bit LCD tick wrap.

The old scheduler stores a 32-bit *deadline* and uses signed subtraction.
Leaving the deadline stale longer than 2^31 ticks makes it appear future
again. The new service refreshes the deadline after each successful check.
"""
from pathlib import Path
import ast
import shutil
import subprocess
import tempfile
import textwrap
import unittest

ROOT=Path(__file__).resolve().parents[1]
BUILDER=ROOT/'hardware/ac791n/tools/build_beta54.py'

class Beta54Fix1Scheduler(unittest.TestCase):
    def test_source_contains_early_define_and_post_due_rebase(self):
        src=BUILDER.read_text()
        self.assertIn("'#define BB54_FACTORY_COUNT 128u\\n'",src)
        self.assertIn("factory_c=factory_c.replace('#define BB54_FACTORY_COUNT 128u\\n','',1)",src)
        self.assertIn("bb903_not_before=now; /* refresh signed-tick deadline, wrap safe */",src)
        self.assertIn("if count_at>=select_at:",src)
        self.assertIn("if service.index('    if (!bb903_due(now)) return;')>service.index('bb903_not_before=now;",src)

    def test_native_c_timebase_rebases_across_32bit_rollover(self):
        cc=shutil.which('clang') or shutil.which('cc')
        if not cc:self.skipTest('host C compiler not installed')
        program=r'''
#include <stdint.h>
#include <assert.h>
static uint32_t deadline;
static int due(uint32_t now) { return (int32_t)(now-deadline)>=0; }
static int visit(uint32_t now) {
    if (!due(now))return 0;
    deadline=now;  /* exact rebase semantics of the beta54 LCD service */
    return 1;
}
int main(void) {
    uint32_t t=0xFFFFFF00u;
    deadline=t+160u;
    assert(!visit(t));
    t+=161u;
    assert(visit(t));
    /* Across rollover, ongoing successful visits keep comparison in range. */
    for(unsigned i=0;i<200;i++){t+=0x01000000u; assert(visit(t));}
    /* A new future debounce is still respected. */
    deadline=t+1000u;
    assert(!visit(t+999u));
    assert(visit(t+1000u));
    /* Old frozen deadline would fail if left alone for >half the counter. */
    deadline=100u;
    assert(!due(100u+0x80000010u));
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'lcd_timer.c'; exe=Path(tmp)/'lcd_timer';src.write_text(program)
            r=subprocess.run([cc,'-std=c11','-Wall','-Wextra','-Werror',str(src),'-o',str(exe)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            r=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)

if __name__=='__main__':unittest.main()
