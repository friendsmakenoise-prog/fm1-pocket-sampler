"""Stage I offline-only C journal and source safety checks."""
from pathlib import Path
import subprocess, tempfile, hashlib, unittest, shutil
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'hardware/ac791n/project'
C=ROOT/'tests/beta71_stage_i_host.c'
D='926b71ab7be16206ad69522a93f225ef6066ef891571297c98c69603bb39f063'
class StageI(unittest.TestCase):
    def test_real_stage_d_is_pinned(self):
        p=P/'bb71_stage_d.c'
        self.assertTrue(p.exists(),'Stage D project source missing; do not guess layout')
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),D)
    def test_independent_stage_d_capacity(self):
        cc=shutil.which('cc')
        self.assertTrue(cc,'Host C compiler unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'capacity_check'
            r=subprocess.run([cc,'-std=c11','-O0','-I',str(P),str(ROOT/'tests/beta71_stage_i_capacity_host.c'),'-o',str(out)],capture_output=True,text=True,timeout=60)
            self.assertEqual(r.returncode,0,r.stderr)
            r=subprocess.run([str(out)],capture_output=True,text=True,timeout=60)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            self.assertIn('COMPILED STAGE D MAX: 7473',r.stdout)
    def test_layout_and_no_hardware_io(self):
        h=(P/'bb71_project_journal2.h').read_text()
        s=(P/'bb71_project_journal2.c').read_text()
        self.assertIn('#define BB71J2_HEADER_SIZE 64u',h)
        self.assertIn('#define BB71J2_FIRST_CAP (4096u-256u-64u)',h)
        self.assertIn('#define BB71J2_SECOND_CAP (4096u-256u)',h)
        self.assertIn('slot[BB71J2_SECTOR-BB71J2_PAGE+i]',s)
        for bad in ['ota_erase(', 'ota_prog(', 'fl_erase(', 'fl_write(', 'fl_prog(', 'FL_RANGE_OK', 'usb_midi', 'ota_commit(']:
            self.assertNotIn(bad,s)
    def test_host_compiler_and_recovery(self):
        cc=shutil.which('cc')
        self.assertTrue(cc,'Host C compiler unavailable (install Apple Command Line Tools)')
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'bb71_stage_i'
            cmd=[cc,'-std=c11','-Wall','-Wextra','-Werror','-O0','-I',str(P),
                 str(C),str(P/'bb71_project_format.c'),str(P/'bb71_project_journal2.c'),'-o',str(out)]
            r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=60)
            self.assertEqual(r.returncode,0,r.stderr)
            r=subprocess.run([str(out)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=60)
            self.assertEqual(r.returncode,0,r.stdout+r.stderr)
            self.assertIn('HOST TESTS PASS',r.stdout)
if __name__=='__main__':unittest.main()
