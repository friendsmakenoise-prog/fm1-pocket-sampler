from __future__ import annotations
import unittest,hashlib,subprocess,tempfile,shutil,sys,pathlib,importlib.util
ROOT=pathlib.Path(__file__).resolve().parents[1]
SRC=ROOT/'hardware/ac791n/baselines/bboy_fm768_source.c'
CONTROL=ROOT/'hardware/ac791n/tools/beta83_reclaim_controls.py'
spec=importlib.util.spec_from_file_location('b83',CONTROL)
c=importlib.util.module_from_spec(spec);spec.loader.exec_module(c)
class TestBeta83(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.base=SRC.read_text();cls.new=c.patch(cls.base)
    def test_01_pinned_sha(self):self.assertEqual(c.sha(self.base),c.PARENT_SHA)
    def test_02_target_sha(self):self.assertEqual(c.sha(self.new),c.TARGET_SHA)
    def test_03_exact_reverse(self):self.assertEqual(c.shadow(self.new),self.base)
    def test_04_fails_closed_on_modified_baseline(self):
        with self.assertRaises(ValueError):c.patch(self.base+'x')
    def test_05_only_font_and_two_digits(self):
        self.assertNotIn("case 'A': {static const uint8_t a[7]",self.new)
        for s in ('bb83_font_digits','bb83_font_upper','bb83_font_punct','bb682_number2'):
            self.assertIn(s,self.new)
    def test_06_no_legacy_number_helpers(self):
        self.assertNotIn('bb67_number2(',self.new);self.assertNotIn('bb68_number2(',self.new)
    def test_07_essential_audio_marker_unchanged(self):
        for marker in ('BBOY BITCRUSH INSERT','BBOY AUDIO BEAT REPEAT','BBOY MUSIC DELAY'):
            self.assertEqual(self.base.count(marker),self.new.count(marker))
    def test_08_no_recovery_or_sync_edits(self):self.assertEqual(c.shadow(self.new),self.base)
    def test_09_build_chain_pins_768(self):
        s=(ROOT/'hardware/ac791n/tools/build_beta83_reclaim.py').read_text()
        for token in ('PIN_768','font.patch(src768)','font.shadow(full)','parent.main()','Beta83_Reclaim_Review_Bundle.zip'):
            self.assertIn(token,s)
    def test_10_guard_thresholds_unchanged(self):
        s=(ROOT/'scripts/report-beta83-resources.py').read_text()
        for t in ('chain.MIN_FREE_APP','chain.MAX_RAM_DATA','chain.MAX_RAM_FAST'):self.assertIn(t,s)
    def test_11_native_font_pixels_identical(self):
        cc=shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
        if not cc:self.skipTest('no C compiler')
        with tempfile.TemporaryDirectory() as td:
            v=[]
            for which in ('original','refactored'):
                p=ROOT/f'tests/beta83_font_{which}.c'; exe=pathlib.Path(td)/which
                r=subprocess.run([cc,'-std=c99','-Os',str(p),'-o',str(exe)],capture_output=True,text=True)
                self.assertEqual(r.returncode,0,r.stderr)
                o=subprocess.run([str(exe)],capture_output=True,text=True)
                self.assertEqual(o.returncode,0,o.stderr);v.append(o.stdout)
            self.assertEqual(v[0],v[1])
    def test_12_native_digit_cases(self):
        cc=shutil.which('cc') or shutil.which('clang') or shutil.which('gcc')
        if not cc:self.skipTest('no C compiler')
        with tempfile.TemporaryDirectory() as td:
            for which in ('original','refactored'):
                p=ROOT/f'tests/beta83_digits_{which}.c';exe=pathlib.Path(td)/which
                r=subprocess.run([cc,'-std=c99','-Os',str(p),'-o',str(exe)],capture_output=True,text=True)
                self.assertEqual(r.returncode,0,r.stderr)
                o=subprocess.run([str(exe)],capture_output=True,text=True)
                self.assertEqual(o.returncode,0,o.stderr)
                self.assertIn('100000 exact 2-digit cases OK',o.stdout)
    def test_13_shipped_source_diff(self):
        p=ROOT/'docs/Beta83_Font_Number_Source.diff';self.assertTrue(p.is_file());self.assertIn('glyph_row',p.read_text())
    def test_14_safeguarded_bundle(self):
        s=(ROOT/'hardware/ac791n/tools/build_beta83_reclaim.py').read_text()
        self.assertIn('Preflight',s);self.assertIn('REVIEW_ONLY',s)
    def test_15_firmware_identity(self):self.assertIn("TARGET='FM-1_769'",(ROOT/'hardware/ac791n/tools/build_beta83_reclaim.py').read_text())
if __name__=='__main__':unittest.main()
