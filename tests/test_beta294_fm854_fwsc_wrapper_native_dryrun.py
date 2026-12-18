import importlib.util
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
spec=importlib.util.spec_from_file_location(
    'b294',ROOT/'scripts/beta294_fm854_fwsc_wrapper_native_dryrun.py')
b294=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b294)

class FirmwareWrapperDryrunTests(unittest.TestCase):
    def test_sha_pins_from_owner_preflight(self):
        self.assertEqual(b294.B293_SHA,
            '242f2fd78d0af540d6e08354efa36b6596ab9e749c1696f47b3f9edc6681d100')
        self.assertEqual(b294.ROLLBACK_SHA,
            '6b44f4304ed31d7a8024b2257e977aad52a802a573ef1cafbd2a39fc12142baf')
        self.assertEqual(b294.APP_SHA,
            '3826190bbf31ac60b40cac53e11760612c884e37f20b6a05403ea0fbe02c8304')

    def test_decoder_host_primitives(self):
        self.assertEqual(b294.crc(b'123456789'),0x31c3)
        data=bytes(range(256))
        self.assertEqual(b294.lfsr(b294.lfsr(data,0x980f),0x980f),data)
        self.assertEqual(len(b294.lfsr(data,0xffff)),256)

    def test_fixed_protected_geometry(self):
        self.assertEqual(b294.FLASH_START,0x4000)
        self.assertEqual(b294.FLASH_END,0x93000)
        self.assertEqual(b294.APP_START,0x120)
        self.assertEqual(b294.APP_SLOT,0x8dfbc)
        self.assertEqual(b294.AREA_LENGTH,0x8e25b)
        self.assertEqual(b294.EXPECTED_VERSION,'FM-1_854')

    def test_exact_real_rollback_and_review_preflight(self):
        baseline=b294.open_located(b294.ROLLBACK_NAME,b294.ROLLBACK_SHA)
        self.assertEqual(b294.sha(baseline.read_bytes()),b294.ROLLBACK_SHA)
        pre=b294.verify_preflight()
        self.assertTrue(pre['guards_pass'])
        app=b294.verify_app()
        self.assertEqual(len(app),185148)

    def test_parse_and_inventory_are_read_only_and_fail_closed(self):
        r=b294.inventory()
        self.assertTrue(r['guards_pass'])
        self.assertEqual(r['rollback_version'],'FM-1_854')
        self.assertEqual(r['new_native_prefix_bytes'],185148)
        self.assertEqual(r['source_identity_placeholder'],'FM-1_994')
        self.assertFalse(r['candidate_FWSC_constructed'])
        self.assertFalse(r['firmware_generated'])
        self.assertFalse(r['flash_approved'])
        self.assertFalse(r['project_backup_verified'])
        self.assertEqual(r['manufacturer_VM_start'],0x93000)
        self.assertTrue(r['experimental_journal_overlaps_manufacturer_VM'])

    def test_product_marker_corruption_refused(self):
        raw=b294.open_located(b294.ROLLBACK_NAME,b294.ROLLBACK_SHA).read_bytes()
        changed=bytearray(raw)
        changed[47]^=1
        with self.assertRaisesRegex(ValueError,'STOP B294'):
            b294.identify(bytes(changed))

    def test_header_corruption_refused(self):
        raw=b294.open_located(b294.ROLLBACK_NAME,b294.ROLLBACK_SHA).read_bytes()
        changed=bytearray(raw)
        changed[0]^=1
        with self.assertRaisesRegex(ValueError,'STOP B294'):
            b294.unwrap_ufw(bytes(changed))

    def test_no_flashable_output(self):
        self.assertTrue(b294.OUTPUT.endswith('_REVIEW_ONLY.zip'))
        self.assertNotIn('.fwsc',b294.OUTPUT)
        self.assertEqual(b294.KNOWN_ABC_OFFSETS,
                         (0x45007,0x57c07,0x6a807))

if __name__=='__main__':
    unittest.main()
