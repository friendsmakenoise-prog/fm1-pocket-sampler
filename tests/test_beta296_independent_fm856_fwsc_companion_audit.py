import importlib.util
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
spec=importlib.util.spec_from_file_location(
    'b296',ROOT/'scripts/beta296_independent_fm856_fwsc_companion_audit.py')
b296=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b296)

class FM856IndependentReviewTests(unittest.TestCase):
    def test_exact_owner_uploaded_zip_and_fwsc_hashes(self):
        self.assertEqual(b296.B295_SHA,
          '384cb46efeb810c3d30d0d8dd946d0f8a666e2b9f8a01a5349c3517e76548f71')
        self.assertEqual(b296.NEW_SHA,
          '178024628fdf28d327d434feff31654a76fd7c38181e103614e7b95f9980d4dc')
        self.assertEqual(b296.OLD_SHA,
          '6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf')
        self.assertEqual(b296.NATIVE_SHA,
          '3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304')

    def test_standalone_crc_xor_roundtrip(self):
        self.assertEqual(b296.crc(b'123456789'),0x31c3)
        b=bytes(range(256))
        self.assertEqual(b296.decode_xor(b296.decode_xor(b,0x980f),0x980f),b)
        self.assertEqual(len(b296.decode_xor(b,0xffff)),len(b))

    def test_real_package_independent_byte_mask(self):
        result=b296.audit_bytes(b296.located())
        self.assertEqual(result['flash_changed_positions'],172738)
        self.assertEqual(result['app_slot_free_bytes'],396416)
        self.assertEqual(result['bank_gap_bytes'],166820)
        self.assertTrue(result['seven_nonflash_UFW_members_byte_identical'])
        self.assertTrue(result['protected_JLFS_rows_preserved'])
        self.assertTrue(result['protected_boot_and_factory_bank_byte_identical'])
        self.assertTrue(result['original_app_suffix_byte_identical'])
        self.assertEqual(result['original_b290_native_sha256'],b296.NATIVE_SHA)
        self.assertFalse(result['live_device_storage_read_back'])
        self.assertFalse(result['flash_approved'])

    def test_mutated_firmware_is_rejected(self):
        result=b296.negative_controls(b296.located())
        self.assertEqual(result['negative_mutations_rejected'],
                         ['outer_identity','UFW_header','flash_payload'])

    def test_exact_companion_host_suite(self):
        self.assertEqual(len(b296.WEB_TESTS),4)
        for file in b296.WEB_TESTS:
            self.assertTrue((ROOT/file).is_file(),file)
        self.assertTrue(b296.NEW_NAME.endswith('DO_NOT_FLASH.fwsc'))

    def test_no_firmware_generated_and_fail_closed(self):
        self.assertEqual(b296.OUTPUT.split('.')[-1],'zip')
        self.assertNotIn('.fwsc',b296.OUTPUT)
        with self.assertRaisesRegex(ValueError,'STOP B296'):
            b296.need(False,'simulated changed bank')

if __name__=='__main__':
    unittest.main()
