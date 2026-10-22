"""Beta880 resource-helper regressions (no hardware or JieLi toolchain needed)."""
from pathlib import Path
import ast
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'report-beta880-linked-resources.py'

class FinalELFAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text()
        cls.tree = ast.parse(cls.source)
    def test_uses_final_beta43_elf(self):
        self.assertIn("ELF = BUILD / 'bboy_beta43.elf'", self.source)
        self.assertNotIn("ELF = BUILD / 'bboy_beta35.elf'", self.source)
    def test_uses_actual_compiled_app(self):
        self.assertIn("IMAGE = BUILD / 'bboy_beta43.bin'", self.source)
        self.assertIn('compare_prebank_to_packed_app(image, app)', self.source)
    def test_fail_closed_if_binary_mismatch(self):
        self.assertIn('compiled app mismatch before sample bank', self.source)
        self.assertIn('compiled app mismatch after sample bank', self.source)
    def test_preserves_pinned_firmware_and_sample_validation(self):
        self.assertIn('b04e530342a95fe989c84296a2c472bc84d04b26e3874ec5086a56c34e0b299a', self.source)
        self.assertIn('98ca2c82ba5af4e4e2d2367a649a52fb511fc61951990087baea1b05448bba62', self.source)
    def test_new_result_not_old_report(self):
        self.assertIn("Beta880_Linked_Resources_CORRECTED.txt", self.source)
    def test_no_bypass_or_write(self):
        for forbidden in ('subprocess.run(', 'fl_erase', 'fl_prog', 'ota_fwrite', 'open_midi'):
            self.assertNotIn(forbidden, self.source)
    def test_byte_comparison_logic(self):
        ns = {'__name__': 'audit_test', '__file__': str(SCRIPT)}
        # Compilation alone does not execute main or access device files.
        exec(compile(self.source, str(SCRIPT), 'exec'), ns)
        orig=bytes(range(256))*16
        # Use a large geometry matching the exact ROM window in production.
        n=ns['APP_SLOT']; offset=ns['BANK_OFF']; count=ns['BANK_SIZE']
        ref=bytearray(b'\xaa'*n)
        packed=bytearray(ref)
        packed[offset:offset+count]=b'\x12'*count
        ns['compare_prebank_to_packed_app'](bytes(ref), bytes(packed))
        packed[16]^=1
        with self.assertRaises(SystemExit):
            ns['compare_prebank_to_packed_app'](bytes(ref),bytes(packed))

if __name__=='__main__':unittest.main()
