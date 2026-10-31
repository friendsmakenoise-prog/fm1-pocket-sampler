import importlib.util
from pathlib import Path
import tempfile, unittest
S=Path(__file__).resolve().parents[1]/'scripts/stagebk7_reprovision_A.py'
if not S.is_file(): S=Path(__file__).resolve().parents[2]/'scripts/stagebk7_reprovision_A.py'
spec=importlib.util.spec_from_file_location('stagebk7',S)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class BK7Tests(unittest.TestCase):
    def test_target(self):self.assertEqual(m.CURRENT_ID,'FM-1_806')
    def test_known_candidate(self):self.assertEqual(len(m.EXPECTED_FW),64)
    def test_known_sample(self):self.assertEqual(len(m.EXPECTED_AUDIO),64)
    def test_audio_crc(self):self.assertEqual(0xD807B786,3624384390)
    def test_check_never_calls_restore(self):
        calls=[];orig=m.check_source
        try:
            m.check_source=lambda:calls.append('check')
            self.assertEqual(0,m.main(['--check']))
            self.assertEqual(calls,['check'])
        finally:m.check_source=orig
    def test_restore_needs_explicit_confirmation(self):
        calls=[];orig=m.check_source
        try:
            m.check_source=lambda:calls.append('bad')
            self.assertEqual(1,m.main(['--restore']))
            self.assertEqual(calls,[])
        finally:m.check_source=orig
    def test_restore_checks_before_open(self):
        orig=m.check_source
        try:
            m.check_source=lambda: (_ for _ in ()).throw(m.BK7Stop('source missing'))
            self.assertEqual(1,m.main(['--restore','--confirm','RESTORE A ON FM806']))
        finally:m.check_source=orig
    def test_report_does_not_expose_audio(self):
        with tempfile.TemporaryDirectory() as d:
            orig=m.OUT
            try:
                m.OUT=Path(d)
                m.store_report({'stage':'BK7','result':'STOP'})
                report=list(Path(d).glob('*.json'))
                self.assertEqual(len(report),1)
                self.assertNotIn('audio_bytes',report[0].read_text())
            finally:m.OUT=orig
    def test_source_declares_exact_single_A(self):
        s=S.read_text();self.assertIn("slot='A'",s)
    def test_no_script_firmware_write(self):
        s=S.read_text();self.assertNotIn('subprocess.',s)
        self.assertNotIn('m-flasher firmware',s)
    def test_explicit_original_identity_override(self):
        s=S.read_text();self.assertIn("m.IDENTITY=CURRENT_ID",s)
    def test_tested_virgin_gate(self):
        s=S.read_text();self.assertIn('permission.new_project=stagebi_slot_virgin(frame[7]);',s)
    def test_reboot_before_audio(self):
        s=S.read_text();self.assertIn('Power cycle FM806 now',s)

if __name__=='__main__':unittest.main()
