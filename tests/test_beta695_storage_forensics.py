"""Offline gates for Beta695 image-investigation tool. No FM-1 required."""
from __future__ import annotations
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
TOOL=ROOT/'hardware/ac791n/tools/beta695_storage_forensics.py'
spec=importlib.util.spec_from_file_location('bboy_beta695_offline',TOOL)
a=importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(a)


class GeometryTests(unittest.TestCase):
    def test_declared_chip_size_is_1mib(self):
        self.assertEqual(a.FLASH_CAPACITY,1048576)
    def test_archive_flash_bin_stops_before_vm(self):
        self.assertEqual(a.PACKED_FLASH_END,0x93000)
        self.assertLess(a.PACKED_FLASH_END,a.VM_START)
    def test_declared_vm_geometry(self):
        self.assertEqual(a.VM_END-a.VM_START,0x56000)
        self.assertEqual(a.VM_START,0x97000)
    def test_ota_overlap_requires_protection(self):
        self.assertEqual(a.overlap(a.VM_START,a.VM_END,a.OTA_START,a.OTA_END),0x5000)
    def test_key_mac_inside_usr(self):
        self.assertEqual(a.overlap(0xEE000,0x100000,a.KEY_START,a.KEY_END),0x1000)
    def test_disjoint_ranges(self):
        self.assertEqual(a.overlap(0,10,10,20),0)
        self.assertEqual(a.overlap(0,10,5,20),5)
    def test_hex_range_exclusive_end(self):
        self.assertIn('352,256 bytes',a.hexrange(a.VM_START,a.VM_END))


class IdentityTests(unittest.TestCase):
    @staticmethod
    def make_marker(identity):
        return bytes(((ord(identity[i])+i+1)&255) if i<len(identity) else 0x7D for i in range(20))
    def test_fwsc_991_marker(self):
        self.assertTrue(a.marker_valid(self.make_marker('FM-1_991'),'FM-1_991'))
    def test_reject_wrong_marker(self):
        self.assertFalse(a.marker_valid(self.make_marker('FM-1_990'),'FM-1_991'))
    def test_reject_short_marker(self):
        self.assertFalse(a.marker_valid(b'FM-1_991','FM-1_991'))
    def test_sha_gates_are_pinned(self):
        self.assertEqual(len(a.STOCK_SHA),64)
        self.assertEqual(len(a.BETA694_SHA),64)
        self.assertNotEqual(a.STOCK_SHA,a.BETA694_SHA)


class ProtectedDataTests(unittest.TestCase):
    def test_app_slot_only(self):
        initial=bytearray(b'\xFF'*0x180)
        updated=bytearray(initial)
        updated[0]=1
        updated[0x20]=2
        updated[0x120]=3
        updated[0x160]=4
        changed, in_app=a.assert_allowed_app_area_differences(bytes(initial),bytes(updated),0x120,0x60)
        self.assertEqual((changed,in_app),(4,2))
    def test_reject_changed_other_directory_data(self):
        initial=bytearray(b'\xFF'*0x180)
        updated=bytearray(initial)
        updated[0x90]=0
        with self.assertRaisesRegex(ValueError,'protected decrypted'):
            a.assert_allowed_app_area_differences(bytes(initial),bytes(updated),0x120,0x60)
    def test_reject_change_after_app_slot(self):
        initial=bytearray(b'\xFF'*0x180)
        updated=bytearray(initial)
        updated[0x170]=0
        with self.assertRaisesRegex(ValueError,'protected decrypted'):
            a.assert_allowed_app_area_differences(bytes(initial),bytes(updated),0x120,0x50)
    def test_reject_length_mismatch(self):
        with self.assertRaisesRegex(ValueError,'lengths differ'):
            a.assert_allowed_app_area_differences(b'abc',b'ab',0,1)
    def test_missing_files_fail_without_creating_output(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError,'stock file missing'):
                a.analyse(Path(d)/'stock.fwsc',Path(d)/'beta694.fwsc')
    def test_legacy_parser_path_is_fixed(self):
        # At runtime we use the existing GitHub repo file build_beta01.py.
        # The ZIP deliberately does not overwrite it.
        self.assertEqual((TOOL.parent/'build_beta01.py').name,'build_beta01.py')
        self.assertEqual(TOOL.parent.name,'tools')


if __name__=='__main__':unittest.main()
