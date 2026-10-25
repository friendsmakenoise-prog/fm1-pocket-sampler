"""Host-only synthetic safety tests; no USB/MIDI, device, firmware or flash writes."""
from pathlib import Path
import importlib.util,tempfile,unittest
ROOT=Path(__file__).resolve().parents[1]
MODULE=ROOT/'scripts/report-beta895-stageM-backup.py'
spec=importlib.util.spec_from_file_location('stageM_verifier',MODULE)
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
class VerifierTests(unittest.TestCase):
    def test_empty_firmware_option(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIsNone(v.pinned_firmware_flash(Path(d)/'missing.fwsc'))
    def test_fullsize_good_pair(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/'a';b=Path(d)/'b';data=b'\xff'*v.SIZE
            a.write_bytes(data);b.write_bytes(data)
            self.assertEqual(v.verified_pair(a,b),data)
            report=v.analyse(data)
            self.assertIn('0/4 occupied 4KiB sectors',report)
            self.assertIn('NO WRITES AUTHORIZED',report)
            self.assertNotIn('project content',report)
    def test_mismatched_files_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/'a';b=Path(d)/'b'
            a.write_bytes(b'\xff'*v.SIZE);b.write_bytes(b'\x00'+b'\xff'*(v.SIZE-1))
            with self.assertRaisesRegex(v.Stop,'differ'):v.verified_pair(a,b)
    def test_short_file_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'short';p.write_bytes(b'\xff'*1024)
            with self.assertRaisesRegex(v.Stop,'exactly'):v.read_image(p)
    def test_symlinks_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/'a';dest=Path(d)/'b'
            source.write_bytes(b'\xff'*v.SIZE);dest.symlink_to(source)
            with self.assertRaisesRegex(v.Stop,'symlink'):v.read_image(dest)
    def test_identical_file_path_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'same';p.write_bytes(b'\xff'*v.SIZE)
            with self.assertRaisesRegex(v.Stop,'different files'):v.verified_pair(p,p)
    def test_firmware_sector_difference_detection(self):
        data=b'\xff'*v.SIZE;fw=b'\xff'*0x93000
        rep=v.analyse(data,fw)
        self.assertIn('0/143',rep)
        different=bytearray(fw);different[0x4000]=0
        self.assertIn('1/143',v.analyse(data,bytes(different)))
    def test_guard_region_ownership_even_when_erased(self):
        result=v.analyse(b'\xff'*v.SIZE)
        self.assertIn('occupancy does not establish ownership',result)
        self.assertIn('factory settings',result)
    def test_report_no_usb_or_midi_imports(self):
        text=MODULE.read_text()
        self.assertNotIn('import mido',text)
        self.assertNotIn('import rtmidi',text)
        self.assertNotIn('serial.Serial',text)
        self.assertNotIn('flash_erase',text)
        self.assertNotIn('flash_write',text)
if __name__=='__main__':unittest.main(verbosity=2)
