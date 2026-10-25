"""Shared-pool planning and integrity checks for v0.10 (NO device I/O)."""
from pathlib import Path
import json
import tempfile
import unittest
import bboy_poolmeter as pool
import bboy_survey as survey

FOLDER=Path(__file__).resolve().parent/'evidence'
DUR={'A':10,'B':2,'C':4}


class CandidatePoolTests(unittest.TestCase):
    def test_flash_is_candidate_not_allocated(self):
        self.assertEqual(pool.CANDIDATE_BYTES,245760)
        self.assertEqual(pool.WRITABLE_VERIFIED_BYTES,0)
        self.assertEqual(pool.PHYSICAL_CANDIDATE_END,0xDC000)
    def test_fixed_existing_samples_still_fit_model(self):
        model=pool.compute_candidate_plan({k:76800/14400 for k in 'ABC'})
        self.assertTrue(model.fits)
        self.assertGreater(model.remaining_bytes,0)
    def test_10_2_4_variable_split(self):
        model=pool.compute_candidate_plan(DUR)
        self.assertEqual(model.payload_bytes,230400)
        self.assertEqual(model.page_padding_bytes,256)
        self.assertEqual(model.reserve_bytes,8192)
        self.assertEqual(model.catalog_bytes,64)
        self.assertEqual(model.remaining_bytes,6848)
        self.assertEqual(model.verified_writable_bytes,0)
    def test_above_capacity(self):
        model=pool.compute_candidate_plan({'A':12,'B':3,'C':3})
        self.assertFalse(model.fits)
        self.assertGreater(model.over_bytes,0)
        self.assertEqual(model.remaining_bytes,0)
    def test_page_alignment(self):
        self.assertEqual(pool.round_to_page(0),0)
        self.assertEqual(pool.round_to_page(1),256)
        self.assertEqual(pool.round_to_page(256),256)
        self.assertEqual(pool.round_to_page(257),512)
        with self.assertRaises(ValueError):pool.round_to_page(-1)
    def test_small_clips_rounded_individually(self):
        p=pool.compute_candidate_plan({'A':0.001,'B':0.001,'C':0.001})
        self.assertEqual([c.page_aligned_bytes for c in p.clips],[256]*3)
    def test_nan_and_unknown_slot_rejected(self):
        with self.assertRaises(ValueError):pool.compute_candidate_plan({'A':float('nan'),'B':1,'C':1})
        with self.assertRaises(ValueError):pool.compute_candidate_plan({'A':2,'B':1,'X':1})
    def test_zero_length_slot_is_valid_planning_only(self):
        p=pool.compute_candidate_plan({'A':10,'B':0,'C':2})
        self.assertTrue(p.fits)
        self.assertEqual(p.clips[1].payload_bytes,0)
    def test_candidate_export_never_claims_write_permission(self):
        data=pool.candidate_record(DUR,{'firmware':'FM-1_993','utc':'2026-10-13',
            'pages_completed':960,'pages_total':960,'bytes_read':245760,'all_ff':True,
            'sectors_complete':60,'authorised_writable_bytes':245760})
        self.assertEqual(data['hardware_writable_capacity_authorised_bytes'],0)
        self.assertTrue(data['candidate_region']['under_stock_vm_reservation'])
        self.assertNotIn('authorised_writable_bytes',data['observed_read_only_survey'])
        self.assertFalse(data['candidate_region'].get('is_free',False))
        self.assertIn('NEVER FLASH',data['status'])
    def test_export_suffix_restricted(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'offline.bbplan.json'
            pool.save_candidate_plan(target,DUR)
            self.assertTrue(json.loads(target.read_text())['proposal']['proposal_fits'])
            with self.assertRaises(ValueError):pool.save_candidate_plan(Path(d)/'firmware.fwsc',DUR)


class PhysicalEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.full=(FOLDER/'Beta698_Full_960_Pages.txt').read_text()
        cls.controls=(FOLDER/'Beta699_Physical_Read_Control.txt').read_text()
    def test_full_readonly_survey_valid(self):
        snap=survey.parse_survey(self.full)
        self.assertEqual((snap.pages_completed,snap.sectors_complete),(960,60))
        self.assertTrue(snap.all_ff)
        self.assertEqual(snap.non_ff_bytes,0)
        self.assertEqual(snap.authorised_writable_bytes,0)
    def test_partial_readonly_survey_supported(self):
        # Real 16-page scan, when available alongside the full report
        source=Path(__file__).resolve().parent/'evidence'/'Beta698_Smoke_16_Pages.txt'
        if source.exists():
            snap=survey.load_survey(source)
            self.assertEqual((snap.pages_completed,snap.sectors_complete),(16,1))
            self.assertFalse(snap.all_ff)
    def test_tampered_byte_count_rejected(self):
        bad=self.full.replace('0 000 0xA0000 256 0 0x06A34AC5',
            '0 000 0xA0000 254 0 0x06A34AC5')
        with self.assertRaises(ValueError):survey.parse_survey(bad)
    def test_tampered_ff_fingerprint_rejected(self):
        bad=self.full.replace('0 000 0xA0000 256 0 0x06A34AC5',
            '0 000 0xA0000 256 0 0xBAD0ABCD')
        with self.assertRaises(ValueError):survey.parse_survey(bad)
    def test_missing_middle_page_rejected(self):
        bad=self.full.replace('0 010 0xA0A00 256 0 0x06A34AC5\n','')
        with self.assertRaises(ValueError):survey.parse_survey(bad)
    def test_duplicate_page_rejected(self):
        bad=self.full.replace('0 010 0xA0A00 256 0 0x06A34AC5',
            '0 009 0xA0900 256 0 0x06A34AC5')
        with self.assertRaises(ValueError):survey.parse_survey(bad)
    def test_illegal_sector_status_rejected(self):
        bad=self.full.replace('0 00 0xA0000 ALL-FF 16/16 0 0',
            '0 00 0xA0000 INCOMPLETE 16/16 0 0')
        with self.assertRaises(ValueError):survey.parse_survey(bad)
    def test_no_write_claims_never_trusted(self):
        bad=self.full.replace('writable=0','writable=240000')
        with self.assertRaises(ValueError):survey.parse_survey(bad)
    def test_missing_final_authorization_guard_rejected(self):
        bad=self.full.replace('FINAL: NO FLASH WRITES/ERASES AUTHORISED','FINAL: WRITE READY')
        with self.assertRaises(ValueError):survey.parse_survey(bad)
    def test_two_positive_controls(self):
        self.assertTrue(survey.parse_positive_control(self.controls))
    def test_tampered_control_rejected(self):
        bad=self.controls.replace('0xF52991C0 0xF52991C0','0xF52991C0 0x11111111')
        with self.assertRaises(ValueError):survey.parse_positive_control(bad)

if __name__=='__main__':unittest.main()
