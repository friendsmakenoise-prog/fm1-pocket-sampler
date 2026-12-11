import sys,unittest,subprocess,tempfile,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta207_fm830_sampler_modes_review as p
import beta209_fm831_gate_review as b

class Gates(unittest.TestCase):
    def test_codec(self):
        s=b.codec(p.codec((b.PROJECT/"beta191_bb71_stage_d_fx.c").read_text()))
        self.assertEqual(b.sha(s.encode()),b.B209_CODEC_SHA)
        self.assertEqual(b.sha((b.PROJECT/b.GATE).read_bytes()),b.B209_GATE_SHA)
        self.assertIn("+(size_t)dr+sample_n+",s)
        self.assertLess(s.index("!bb209_gate_valid"),s.index("bb71d_unpack_seq(sections[0].bytes)"))
        self.assertIn("else bb209_gate_load(0,0u)",s)
    def test_exact_owner_source_when_available(self):
        try:s=b.verified_b207()
        except RuntimeError as e:
            if "exact B207 native review ZIP missing" in str(e):self.skipTest("owner native ZIP not in CI")
            raise
        self.assertEqual(b.sha(b.refine(s).encode()),b.B209_SHA)
    def test_actual_gate_c(self):
        cc=shutil.which("cc")
        if not cc:self.skipTest("host C compiler missing")
        with tempfile.TemporaryDirectory() as td:
            out=Path(td)/"gate"
            subprocess.run([cc,"-std=c99","-fsanitize=undefined","-I",str(b.PROJECT),"-o",str(out),str(Path(__file__).with_name("beta209_gate_harness.c"))],check=True)
            subprocess.run([str(out)],check=True)
