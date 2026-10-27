import hashlib
import importlib.util
from pathlib import Path
import unittest
P=Path(__file__).resolve().parents[1]/'scripts/audit-fm1-stageQ-storage.py'
spec=importlib.util.spec_from_file_location('stq',P)
audit=importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
class StageQTest(unittest.TestCase):
    def test_layout_is_exact(self):
        self.assertEqual(audit.SIZE,1<<20)
        self.assertEqual(audit.RANGES[2][1:],(0x93000,0xE9000))
        self.assertEqual(audit.RANGES[3][1:],(0xE9000,0xEA000))
        self.assertEqual(audit.RANGES[4][1:],(0xEA000,0xFC000))
    def test_refuses_unverified_backup(self):
        with self.assertRaisesRegex(ValueError,'unverified'):
            audit.scan_flash(b'\xff'*audit.SIZE)
    def test_no_flash_write_or_backup_dump(self):
        src=P.read_text()
        self.assertNotIn('.write_bytes(',src)
        self.assertNotIn('flash.bin',src)
        self.assertIn('NO VM ID OR NOR SECTOR AUTHORISED',src)
if __name__=='__main__':unittest.main()
