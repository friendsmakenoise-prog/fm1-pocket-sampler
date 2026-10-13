"""Strict offline Beta701 contracts; no device access or firmware builds."""
from __future__ import annotations
import hashlib
import importlib.util
from pathlib import Path
import tempfile
import unittest
import sys

HERE=Path(__file__).resolve().parents[1]
TOOL=HERE/'hardware/ac791n/tools/beta701_ownership_gate.py'
spec=importlib.util.spec_from_file_location('bb701_under_test',TOOL)
b=importlib.util.module_from_spec(spec);sys.modules[spec.name]=b;spec.loader.exec_module(b)


def survey(mod_page=None,addr_offset=0,pages=960,write=0):
    lines=['FM-1 B-BOY BETA 6.9.8 / FM-1_993 — READ-ONLY VM PAGE SURVEY',
           'Pages completed: 960/960 = 245760/245760 bytes',
           'All checked bytes FF: YES',
           f'Authorised persistent sample capacity: {write} bytes',
           'GET_CAPS: JEDEC=1, flash=1048576, VM=0x97000..0xED000, writable=0',
           'PAGE DETAILS (counts/fingerprints only, not raw data)',
           'SLOT PAGE ADDRESS FF ZERO FNV32']
    for i in range(pages):
        s,p=divmod(i,320)
        a=b.CANDIDATE[0]+i*b.PAGE_BYTES+(addr_offset if i==7 else 0)
        f=0x00 if i==mod_page else b.FNV_ALL_FF
        lines.append(f'{s} {p:03d} 0x{a:05X} 256 0 0x{f:08X}')
    lines.append('FINAL: NO FLASH WRITES/ERASES AUTHORISED; REPORT IS EVIDENCE ONLY.')
    return '\n'.join(lines)+'\n'


class Beta701SourceTests(unittest.TestCase):
    def test_geometry_and_no_candidate_overlay(self):
        self.assertEqual(b.CANDIDATE[1]-b.CANDIDATE[0],245760)
        self.assertGreater(b.CANDIDATE[0],b.FLASH_PACKED_END)
        self.assertGreaterEqual(b.CANDIDATE[0],b.VM[0])
        self.assertLessEqual(b.CANDIDATE[1],b.VM[1])
        self.assertLess(b.CANDIDATE[1],b.OTA[0])
        self.assertLess(b.CANDIDATE[1],b.BTIF[0])
    def test_positive_control_accepts_only_pinned_matches(self):
        t='\n'.join([b.B699_SHA,'0 0x04000 1 1 0x2BA4315E 0x2BA4315E MATCH',
                      '1 0x05000 0 0 0xF52991C0 0xF52991C0 MATCH',
                      'RESULT: POSITIVE FLASH READ CONTROLS MATCH 2/2'])
        b.verify_positive_control(t)
        with self.assertRaises(b.GateError):b.verify_positive_control(t.replace('2/2','1/2'))
        with self.assertRaises(b.GateError):b.verify_positive_control(t.replace('0xF52991C0','0x06A34AC5'))
        with self.assertRaises(b.GateError):b.verify_positive_control(t.replace(b.B699_SHA,b.B698_SHA))
    def test_valid_survey(self):
        rows=b.parse_page_survey(survey())
        self.assertEqual(len(rows),960)
        self.assertEqual(rows[0][2],0xA0000)
        self.assertEqual(rows[-1][2],0xDBF00)
    def test_missing_page_rejected(self):
        with self.assertRaisesRegex(b.GateError,'page row count'):b.parse_page_survey(survey(pages=959))
    def test_address_change_rejected(self):
        with self.assertRaisesRegex(b.GateError,'address changed'):b.parse_page_survey(survey(addr_offset=256))
    def test_fingerprint_change_rejected(self):
        with self.assertRaisesRegex(b.GateError,'not verified all FF'):b.parse_page_survey(survey(mod_page=19))
    def test_write_authorisation_claim_rejected(self):
        with self.assertRaises(b.GateError):b.parse_page_survey(survey(write=1))
    def test_caps_mismatch_rejected(self):
        with self.assertRaises(b.GateError):b.parse_page_survey(survey().replace('writable=0','writable=4096'))
    def test_incomplete_claim_rejected(self):
        with self.assertRaises(b.GateError):b.parse_page_survey(survey().replace('960/960','959/960'))
    def test_ambiguity_both_possible_with_empty_region(self):
        ff=bytes([255])*4096
        got=b.all_ff_retention_ambiguity(ff,ff)
        self.assertTrue(got['same_observed_result'] and got['occupied_would_differ'])
    def test_ambiguity_rejects_different_data(self):
        with self.assertRaises(b.GateError):b.all_ff_retention_ambiguity(bytes([1])*4096,bytes([255])*4096)
    def test_report_blocks_writes(self):
        result=b.render({'protected':[]})
        txt=result['Beta701_Ownership_Gate.txt']
        self.assertIn('VM OWNERSHIP GATE BLOCKED',txt)
        self.assertIn('PERSISTENT WRITABLE SAMPLE CAPACITY AUTHORISED: 0 BYTES',txt)
        self.assertIn('Scenario B: firmware update ERASES sector',txt)
        restore=result['Beta701_Stock_Restore_Contract.txt']
        self.assertIn('VM dump is NOT present',restore)
        self.assertIn('RESTORE GATE: BLOCKED',restore)
    def test_runner_is_offline_only(self):
        text=(HERE/'scripts/run-beta701-ownership-gate-macos.sh').read_text()
        self.assertIn('beta701_ownership_gate.py',text)
        self.assertNotIn('miditool',text.lower())
        self.assertNotIn('flash-',text.lower())
        self.assertNotIn('fwsc ',text.lower())
    def test_no_device_libraries(self):
        source=TOOL.read_text()
        for forbidden in ('import mido','import serial','import rtmidi','subprocess','ota_fread(', 'fl_erase(', 'fl_prog('):
            self.assertNotIn(forbidden,source)
    def test_identity_encoding(self):
        self.assertEqual(len(b.identity_marker('FM-1_994')),20)
        self.assertNotEqual(b.identity_marker('FM-1_993'),b.identity_marker('FM-1_994'))
    def test_package_length_rejected(self):
        with self.assertRaisesRegex(b.GateError,'length changed'):b.parse_fwsc(b'fake','FM-1_994')
    def test_sha256_pin_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            x=Path(d)/'bad.fwsc';x.write_bytes(bytes([255])*b.OUTER_LEN)
            with self.assertRaisesRegex(b.GateError,'SHA-256 mismatch'):b.read_pinned(x,b.B699_SHA,'FM-1_994')
    def test_actual_available_firmware_cases(self):
        # Self-contained if no hardware artifacts mounted; on user's Mac build/ has these.
        candidates=[HERE.parent/'FM1_BBoy_Hardware_Beta698.fwsc',
                    HERE.parent/'FM1_BBoy_Hardware_Beta699.fwsc',
                    b.BUILD/'FM1_BBoy_Hardware_Beta698.fwsc',
                    b.BUILD/'FM1_BBoy_Hardware_Beta699.fwsc']
        for f in candidates:
            if f.is_file():
                identity='FM-1_993' if '698' in f.name else 'FM-1_994'
                pin=b.B698_SHA if '698' in f.name else b.B699_SHA
                self.assertEqual(b.read_pinned(f,pin,identity)['raw_sha'],pin)
    def test_actual_survey_cases(self):
        candidates=[HERE.parent/'Beta698_Full_960_Pages.txt',
                    HERE.parent/'Beta700_After_Upgrade_960_Pages.txt',
                    b.BUILD/'Beta698_Full_960_Pages.txt',
                    b.BUILD/'Beta700_After_Upgrade_960_Pages.txt']
        for f in candidates:
            if f.is_file():self.assertEqual(len(b.parse_page_survey(f.read_text())),960)

if __name__=='__main__': unittest.main()
