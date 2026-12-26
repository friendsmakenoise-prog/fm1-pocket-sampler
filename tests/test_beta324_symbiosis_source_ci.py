"""B324 bounded mix-aware symbiosis policy and historical trace tests."""
from __future__ import annotations
import hashlib,json,shutil,subprocess,sys,tempfile,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import beta324_cpu_symbiosis_trace_review as b324

class B324Symbiosis(unittest.TestCase):
    def test_build_original_c_admission_300k_adversarial_cases(self):
        cc=shutil.which("cc")
        if not cc:self.skipTest("C compiler absent")
        with tempfile.TemporaryDirectory(prefix="b324-host-") as d:
            for opt in ("-O0","-O2"):
                binary=Path(d)/("b324"+opt[1:])
                c=subprocess.run([cc,"-std=c11",opt,"-Wall","-Wextra",
                    "-Werror","-fsanitize=undefined","-fno-sanitize-recover=all",
                    "-I",str(ROOT/"scripts"),
                    str(ROOT/"tests/b324_mix_aware_admission_host.c"),
                    "-o",str(binary)],capture_output=True,text=True,timeout=60)
                self.assertEqual(c.returncode,0,c.stderr)
                r=subprocess.run([str(binary)],capture_output=True,
                                 text=True,timeout=90)
                self.assertEqual(r.returncode,0,r.stderr)
                self.assertIn("PASS B324 guarded admission",r.stdout)
                self.assertIn("300000 random cases",r.stdout)
    def test_fail_closed_source_and_original_ABI_untouched(self):
        h=(ROOT/"scripts/b324_mix_aware_admission.h").read_text()
        self.assertIn("!s->calibration_valid",h)
        self.assertIn("post_join_cpu0_wcet_ticks",h)
        self.assertIn("cpu1_remaining_wcet_ticks",h)
        self.assertIn("uint64_t to_finish=",h)
        self.assertIn("B324_REVIEW_JOB_TICKS 24000u",h)
        self.assertIn("B324_REVIEW_HALF_TICKS 120000u",h)
        self.assertNotIn("b251_submit(",h)
        self.assertNotIn("b228_mb =",h)
        self.assertNotIn(".fwsc",b324.OUTPUT)
        self.assertEqual(b324.SHA309,
            "8a9b708b648a2bd18c222dca0889a867bb7c4212fb24bc271c85d4be6cf73bc6")
        self.assertEqual(b324.SHA310,
            "57a14085d680963d0b0509757d478ed6975a06e7710ed6e898c5d78e923ad52e")
    def test_real_b309_b310_correlation_if_archive_available(self):
        a=ROOT/"hardware/ac791n/build"/b324.B309
        b=ROOT/"hardware/ac791n/build"/b324.B310
        if not a.is_file() or not b.is_file():
            a=Path("/mnt/data")/b324.B309
            b=Path("/mnt/data")/b324.B310
        if not a.is_file() or not b.is_file():
            self.skipTest("pinned owner B309+B310 ZIPs absent from generic CI")
        if hashlib.sha256(a.read_bytes()).hexdigest()!=b324.SHA309 or (
             hashlib.sha256(b.read_bytes()).hexdigest()!=b324.SHA310):
            self.fail("Present input ZIP differs from exact pinned owner SHA")
        with zipfile.ZipFile(a) as za,zipfile.ZipFile(b) as zb:
            rows_a=json.loads(za.read("job_timeline_global_steps.json"))
            rows_b=json.loads(zb.read("cpu0_join_cpu1_ack_global_steps.json"))
        r=b324.interpret(rows_a,rows_b)
        self.assertEqual(r["counts"]["b301"]["join_before_ack"],17)
        self.assertEqual(r["counts"]["b307"]["join_before_ack"],8)
        self.assertEqual(len(r["jobs"]),34)
        self.assertFalse(r["hardware_deadline_safe_proven"])
        self.assertFalse(r["adaptive_cpu0_second_voice_enabled"])
        altered=json.loads(json.dumps(rows_b))
        altered["parallel_16"]["b307"]["jobs"][0][
             "cpu1_ack_store_instruction_global_step"]=-1
        with self.assertRaisesRegex(ValueError,"ordering receipt mismatch|trace mismatch"):
            b324.interpret(rows_a,altered)

if __name__=="__main__":unittest.main()
