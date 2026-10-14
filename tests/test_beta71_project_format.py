"""Host build and run; no firmware binary is built by this test."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
C=ROOT/'hardware/ac791n/project/bb71_project_format.c'
TEST=ROOT/'tests/test_beta71_project_format.c'
INVENTORY=ROOT/'hardware/ac791n/tools/beta71_state_inventory.py'

class ProjectFormatTests(unittest.TestCase):
    def test_host_c_save_roundtrip(self):
        compiler=shutil.which('cc') or shutil.which('clang')
        if not compiler:self.fail('C compiler required; Xcode Command Line Tools on Mac')
        with tempfile.TemporaryDirectory() as td:
            exe=Path(td)/'bb71_test'
            subprocess.run([compiler,'-std=c99','-Wall','-Wextra','-Werror','-pedantic',
                            '-O2',str(C),str(TEST),'-o',str(exe)],
                           check=True,capture_output=True,text=True)
            run=subprocess.run([str(exe)],capture_output=True,text=True)
            self.assertEqual(run.returncode,0,run.stderr+run.stdout)
            self.assertIn('TEST PASS',run.stdout)
    def test_source_writes_no_flash(self):
        code=C.read_text()
        for token in ['ota_erase(', 'ota_write(', 'fl_write(', 'fl_erase(',
                      'flash_erase(', 'flash_write(', 'ota_commit(', 'ota_prog(']:
            self.assertNotIn(token,code)
        self.assertIn('BB71_BANK_MISMATCH',code)
        self.assertIn('bb71_choose_latest',code)
    def test_inventory_does_not_edit_input(self):
        with tempfile.TemporaryDirectory() as td:
            source=Path(td)/'source.c'
            report=Path(td)/'report.txt'
            payload=b'static uint8_t bb430_seq_event[5][64];\n#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)\n'
            source.write_bytes(payload)
            subprocess.run([os.environ.get('PYTHON','python3'),str(INVENTORY),
                            '--source',str(source),'--report',str(report)],
                           check=True,capture_output=True,text=True)
            self.assertEqual(source.read_bytes(),payload)
            self.assertIn('OFFLINE INVENTORY ONLY',report.read_text())
            self.assertIn('Core sequencer 5-track events: bb430_seq_event — occurrences 1',report.read_text())

if __name__=='__main__':unittest.main()
