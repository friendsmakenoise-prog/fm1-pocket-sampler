"""B313 portable CI: validate the real native probe C compiles fail-closed."""
from __future__ import annotations
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta313_native_timer_pretrial_review as b313

class NativeProbePretrial(unittest.TestCase):
    def test_zero_calibration_always_denies_extra_voice(self):
        c=b313.TARGET_APPEND
        self.assertIn("v.next_voice_wcet_ticks=0u;",c)
        self.assertIn("v.join_reserve_ticks=0u;",c)
        self.assertIn("b312_probe_can_add_voice(&v)",c)
        self.assertIn("v.published_sequence_inverse=M.seq_inv",c)
        self.assertIn("v.ack=M.ack",c)
        self.assertIn("v.now=TIMER",c)
        self.assertNotRegex(c,r"\bM\.(?:seq|seq_inv|ack|bad)\s*=[^=]")
        self.assertIn("if(sent)b313_voice_begin();",b313.HEAD_NEW)
        self.assertIn("if(sent)b313_voice_end();",b313.HEAD_NEW)
        self.assertEqual(b313.OUTPUT.endswith("REVIEW_ONLY.zip"),True)

    def test_target_c_probe_and_timer_code_compiles_without_sdk(self):
        cc=shutil.which("cc")
        if cc is None:self.skipTest("No host compiler")
        source=r'''
#include <assert.h>
#include <stdint.h>
static volatile uint32_t sample_timer=1000u;
#define TIMER sample_timer
#define SYNC() do {} while(0)
typedef struct { volatile uint32_t seq,seq_inv,ack,bad; } fake_mailbox;
static fake_mailbox mailbox={1u,~1u,0u,0u};
#define M mailbox
static uint32_t job_start=0u,half_start=0u;
static uint32_t enabled=1u,failed=0u,inflight=1u,sequence=1u;
''' + b313.TARGET_APPEND + r'''
int main(void){
    b313_voice_begin();
    sample_timer=1055u;
    b313_voice_end();
    assert(b313_voice_count==1u && b313_peak_voice_ticks==55u);
    b313_voice_begin();
    sample_timer=1122u;
    b313_voice_end();
    assert(b313_voice_count==2u && b313_peak_voice_ticks==67u);
    assert(b313_last_voice_ticks==67u);
    assert(b312_probe_pending()==0);
    assert(b313_probe_count==1u);
    assert(M.seq==1u && M.ack==0u && M.bad==0u);
    M.ack=1u;assert(b312_probe_pending()==0);
    M.ack=0u;M.seq_inv=0u;assert(b312_probe_pending()==0);
    M.seq_inv=~1u;
    sample_timer=24000u;assert(b312_probe_pending()==0);
    sample_timer=120000u;assert(b312_probe_pending()==0);
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            f=p/"probe.c";exe=p/"probe"
            f.write_text(source)
            c=subprocess.run([cc,"-std=c11","-O2","-Wall","-Wextra","-Werror",
                 "-fsanitize=undefined","-fno-sanitize-recover=all",
                 "-I",str(ROOT/"hardware/ac791n/review/b312"),
                 str(f),"-o",str(exe)],
                 capture_output=True,text=True,timeout=60)
            self.assertEqual(c.returncode,0,c.stderr)
            run=subprocess.run([str(exe)],capture_output=True,text=True,timeout=60)
            self.assertEqual(run.returncode,0,run.stderr)

    def test_regenerate_exact_fm812_bass_validator_without_b242_tree(self):
        """The original FM812 generator restores only the required include."""
        import hashlib
        import beta123_fm812_with_bass as b123
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)
            (out/"main_b300.c").write_text(
                '#include "Beta123_BK11B_DX7_BASS_VALIDATOR.c"\\n')
            proof=b313.stage_exact_bass_validator(out)
            v=out/b123.INCLUDE
            self.assertEqual(proof,hashlib.sha256(v.read_bytes()).hexdigest())
            self.assertIn("b123_tail_check",v.read_text())
            self.assertIn("bk11b_bank_validate",v.read_text())
            self.assertTrue(v.is_file())
            with self.assertRaisesRegex(ValueError,"pre-existing B313 validator"):
                b313.stage_exact_bass_validator(out)

    def test_regenerate_exact_b242_sampler_mode_codec(self):
        """Use B207's SHA-pinned codec and B242's original preview change."""
        import hashlib
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)
            (out/"main_b300.c").write_text(
                '#include "beta207_bb71_stage_d_modes.c"\\n')
            proof=b313.stage_exact_sampler_mode_codec(out)
            generated=out/"beta207_bb71_stage_d_modes.c"
            self.assertTrue(generated.is_file())
            self.assertEqual(proof,hashlib.sha256(generated.read_bytes()).hexdigest())
            self.assertIn("bb237_reset();",generated.read_text())
            with self.assertRaisesRegex(ValueError,"pre-existing B313 sampler-mode codec"):
                b313.stage_exact_sampler_mode_codec(out)

    def test_b313_does_not_modify_device_firmware_or_companion(self):
        c=(ROOT/"scripts/beta313_native_timer_pretrial_review.py").read_text()
        self.assertNotIn("fwsc",b313.OUTPUT.lower())
        self.assertIn('"firmware_generated":False',c)
        self.assertIn('"flash_approved":False',c)
        self.assertIn("b308.emulator_pass(",c)
        self.assertIn('b307.hook_sites(',c)
        self.assertIn('b307.prior.write_ld(',c)
        self.assertIn("B288 authentic native source acceptance",c)
        self.assertIn("B288 source is NOT the actual B307 native transport object",c)

if __name__=="__main__":
    unittest.main()
