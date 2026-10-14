import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'hardware/ac791n/tools/beta71_capture_current.py'
spec=importlib.util.spec_from_file_location('beta71_capture_current',SCRIPT)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.root=Path(self.t.name)
        self.src=self.root/'hardware/ac791n/build/beta43_src/bboy_beta43.c'
        self.src.parent.mkdir(parents=True)
        self.src.write_bytes((b'static uint8_t bb430_seq_event[5][64];\n'
                              b'static uint16_t bb430_bpm;\n'
                              b'static uint8_t bb65_state[64];\n'
                              b'#define FL_RANGE_OK(off, n) FL_IN((off),(n),0x000E0000u,0x000E5000u)\n'
                              b'FM-1_994\n')*2100)
        self.fw=self.root/'FM1_BBoy_CustomROM_FM-1_997_ABC.fwsc'
        self.fw.write_bytes(b'FWSC'+b'\xA5'*500_000)
        self.out=self.root/'hardware/ac791n/build/Beta71_StageB_Source_And_Firmware.zip'
    def test_capture_includes_exact_files(self):
        result=mod.run(self.root,self.fw,self.out)
        self.assertTrue(result.is_file())
        with zipfile.ZipFile(result) as z:
            self.assertEqual(z.testzip(),None)
            self.assertEqual(z.read('bboy_beta43.c'),self.src.read_bytes())
            self.assertEqual(z.read(self.fw.name),self.fw.read_bytes())
            self.assertIn('NO FLASH WRITE',z.read('Beta71_StageB_Source_Map.txt').decode())
        self.assertTrue(self.out.with_suffix('.txt').is_file())
    def test_no_overwrite_or_mutation(self):
        original=self.src.read_bytes(),self.fw.read_bytes()
        mod.run(self.root,self.fw,self.out)
        with self.assertRaisesRegex(ValueError,'already exists'):
            mod.run(self.root,self.fw,self.out)
        self.assertEqual(original,(self.src.read_bytes(),self.fw.read_bytes()))
    def test_missing_generated_source_fails(self):
        self.src.unlink()
        with self.assertRaisesRegex(ValueError,'generated source missing'):
            mod.run(self.root,self.fw,self.out)
        self.assertFalse(self.out.exists())
    def test_missing_write_gate_fails(self):
        self.src.write_bytes((b'bb430_seq_event bb430_bpm bb65_\n')*9000)
        with self.assertRaisesRegex(ValueError,'write-gate'):
            mod.run(self.root,self.fw,self.out)
        self.assertFalse(self.out.exists())
    def test_bad_firmware_name_rejected(self):
        other=self.root/'bad.fwsc';other.write_bytes(self.fw.read_bytes())
        with self.assertRaisesRegex(ValueError,'not a Companion'):
            mod.run(self.root,other,self.out)
        self.assertFalse(self.out.exists())
    def test_candidates_ignore_non_companion(self):
        (self.root/'XYZ.fwsc').write_bytes(b'1')
        self.assertEqual([p.name for p in mod.find_candidates(self.root)],[self.fw.name])

if __name__=='__main__':unittest.main()
