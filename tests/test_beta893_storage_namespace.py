"""All tests are offline; no physical FM-1 access or NOR driver."""
from __future__ import annotations
import importlib.util
from pathlib import Path
import unittest

PATH=Path(__file__).resolve().parents[1]/'scripts/report-beta893-storage-namespace.py'
s=importlib.util.spec_from_file_location('beta893_storage',PATH)
m=importlib.util.module_from_spec(s);s.loader.exec_module(m)

class Beta893EvidenceTests(unittest.TestCase):
    def sample_details(self):
        si={'vm_begin':0x97000,'vm_end':0xED000,'ota_hash':'a'}
        fi=dict(si)
        main='FL_IN((off), (n), 0x000E0000u, 0x000E5000u)\n#define BBOY_PERFORMANCE_GAP_READ_DISABLED 1'
        stage='BB721_WIRE_CAP 7616u\nBB71D_MIX_LEN==78u'
        class Model:
            CAP=7616
        return si,fi,main,stage,Model()
    def render(self,*args,**kwargs):
        p=self.sample_details()
        return m.summary(*p[:4], 'historical verified', None, None, p[4])
    def test_no_device_imports(self):
        src=PATH.read_text()
        self.assertNotIn('import mido',src)
        self.assertNotIn('import usb',src)
        self.assertNotIn('erase4k(',src)
        self.assertNotIn('flash_write(',src)
    def test_pinned_current(self):
        self.assertEqual(len(m.PIN['fw783']),64)
        self.assertEqual(len(m.PIN['bank']),64)
    def test_otp_write_gate_required(self):
        a=list(self.sample_details());a[2]='different flash write range'
        with self.assertRaisesRegex(ValueError,'OTA-only'):
            m.summary(*a[:4],'historical',None,None,a[4])
    def test_vm_mismatch_blocks(self):
        a=list(self.sample_details());a[1]['vm_begin']=0x98000
        with self.assertRaisesRegex(ValueError,'geometry'):
            m.summary(*a[:4],'historical',None,None,a[4])
    def test_ota_mismatch_blocks(self):
        a=list(self.sample_details());a[1]['ota_hash']='different'
        with self.assertRaisesRegex(ValueError,'OTA member'):
            m.summary(*a[:4],'historical',None,None,a[4])
    def test_read_service_mismatch_blocks(self):
        a=list(self.sample_details());a[2]=a[2].replace('BBOY_PERFORMANCE_GAP_READ_DISABLED','unknown')
        with self.assertRaisesRegex(ValueError,'read-only gate'):
            m.summary(*a[:4],'historical',None,None,a[4])
    def test_bad_full_dump_blocks(self):
        with self.assertRaisesRegex(ValueError,'1,048,576'):
            m.analyse_dump(b'\xff'*0xFFFFF)
    def test_1mb_dump_clean_reports_ff(self):
        report='\n'.join(m.analyse_dump(b'\xff'*0x100000))
        self.assertIn('16384/16384 FF',report)
        self.assertIn('not the known stock marker',report)
    def test_stock_settings_marker_reports(self):
        data=bytearray(b'\xff'*0x100000)
        data[0x93000:0x93004]=bytes.fromhex('55AAAA55')
        s='\n'.join(m.analyse_dump(bytes(data)))
        self.assertIn('Stock-settings marker at 0x93000: 55 AA AA 55',s)
    def test_candidate_regions_no_overlap_firmware_code(self):
        self.assertEqual(m.REGIONS[0][1:],(0x93000,0x97000))
        self.assertEqual(m.REGIONS[2][1:],(0x99000,0x9D000))
        self.assertGreaterEqual(m.REGIONS[0][1],0x93000)
    def test_summary_still_denies_write(self):
        s=self.render()
        self.assertIn('WRITES BLOCKED',s)
        self.assertIn('REJECT FOR WRITES',s)
        self.assertIn('within our manufacturer VM',s)
    def test_stock_and_custom_identity_profiles(self):
        self.assertEqual(m.require_expected_identity(b'abcFM-1_015def', 'FM-1_015'), 1)
        self.assertEqual(m.require_expected_identity(b'FM-1_783/other/FM-1_783', 'FM-1_783'), 2)
        for image, profile in ((b'FM-1_015/FM-1_015', 'FM-1_015'),
                               (b'FM-1_783', 'FM-1_783'),
                               (b'FM-1_783'*3, 'FM-1_783'),
                               (b'', 'FM-1_015')):
            with self.subTest(profile=profile, image=image), self.assertRaisesRegex(ValueError, 'count changed'):
                m.require_expected_identity(image, profile)
        with self.assertRaisesRegex(ValueError, 'unrecognised'):
            m.require_expected_identity(b'FM-1_999', 'FM-1_999')

    def test_pinned_package_end_to_end_when_repo_available(self):
        """Mac integration checks real stock + FM783 CRCs if local inputs exist."""
        root = m.ROOT
        stock = root/'hardware/ac791n/reference/FM-1.fwsc'
        fw = root/'hardware/ac791n/build/FM1_BBoy_Beta891_HomeSave_FM-1_783_REVIEW_ONLY.fwsc'
        parser = root/'hardware/ac791n/tools/beta71_fwsc_format.py'
        if not all(p.is_file() for p in (stock, fw, parser)):
            self.skipTest('Pinned firmware inputs not mounted here; Stage K script verifies these on Mac')
        decoder = m.load_py(parser, 'beta893_test_parser')
        a = m.decode_package(decoder, m.pinned_read(stock, m.PIN['stock']), 'FM-1_015')
        b = m.decode_package(decoder, m.pinned_read(fw, m.PIN['fw783']), 'FM-1_783')
        self.assertEqual((a['vm_begin'],a['vm_end']), (0x97000,0xED000))
        self.assertEqual((b['vm_begin'],b['vm_end']), (0x97000,0xED000))
        self.assertEqual(a['ota_hash'],b['ota_hash'])
        damaged = bytearray(fw.read_bytes());damaged[1088] ^= 1
        with self.assertRaises(ValueError):
            m.decode_package(decoder, bytes(damaged), 'FM-1_783')

    def test_report_no_unauthorised_grant(self):
        self.assertNotIn('WRITE PERMITTED',self.render())

if __name__ == '__main__':unittest.main()
