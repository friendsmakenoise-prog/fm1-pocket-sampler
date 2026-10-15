"""Stage F tests: never write flash or use USB/device drivers."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

HERE=Path(__file__).resolve().parents[1]
MOD=HERE/'hardware/ac791n/tools/beta71_stage_f_evidence.py'
spec=importlib.util.spec_from_file_location('stage_f_test',MOD)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class StageFEvidenceTests(unittest.TestCase):
    def test_report_gate_keeps_writes_blocked(self):
        s='Physical storage authorisation: 0 BYTES\nPotential gap:\n0x93000..0x97000\nNO FWSC OUTPUT\nFM-1_999\nhardware writer does not exist\nTHIS GAP HAS NO VERIFIED STORAGE OWNERSHIP'
        self.assertIsNone(m.evaluate_report(s))
    def test_malformed_report_rejected(self):
        with self.assertRaisesRegex(ValueError,'STOP'):
            m.evaluate_report('safe to write VM')
    def test_missing_stage_d_firmware_rejected(self):
        with tempfile.TemporaryDirectory() as p:
            with self.assertRaisesRegex(ValueError,'candidate missing'):
                m.inspect(Path(p))
    def test_hash(self):
        with tempfile.TemporaryDirectory() as p:
            f=Path(p)/'file';f.write_bytes(b'abc')
            self.assertEqual(m.digest(f),'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')
    def test_source_match_line_numbers_only(self):
        with tempfile.TemporaryDirectory() as p:
            f=Path(p)/'x.c';f.write_text('a\nfl_erase(0);\nb\n')
            self.assertEqual(m.safe_source_lines(f,('fl_erase(',)),[(2,'fl_erase(')])
    def test_updater_does_not_claim_version(self):
        s='\n'.join(m.optional_updater_evidence(None))
        self.assertIn('UNKNOWN',s)
    def test_no_hardware_flash_code_in_module(self):
        src=MOD.read_text()
        self.assertNotIn('import serial',src)
        self.assertNotIn('import mido',src)
        self.assertNotIn('subprocess.run',src)
        self.assertNotIn('flash.bin.write_bytes',src)
    def test_caps_are_exact(self):
        self.assertEqual(m.VM_START-m.FLASH_END,0x4000)
        self.assertEqual(m.CAP,7936)
        self.assertEqual(m.BASE_SHA,'7bbb7179c472e18cbcfe58a3985d2e28de78c499f0e53613f33304125077231c')

if __name__=='__main__':unittest.main()
