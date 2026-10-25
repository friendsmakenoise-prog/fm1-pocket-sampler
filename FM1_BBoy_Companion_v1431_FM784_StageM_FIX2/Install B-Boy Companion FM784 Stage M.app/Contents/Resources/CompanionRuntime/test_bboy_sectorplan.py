"""All tests offline: never open MIDI, never touch device flash."""
import json
from pathlib import Path
import tempfile
import unittest
import bboy_sectorplan as sec
import bboy_survey as survey

D={'A':10.0,'B':2.0,'C':4.0}
E=Path(__file__).resolve().parent/'evidence'

class SectorPlanTests(unittest.TestCase):
    def test_under_stock_vm_unauthorised(self):
        self.assertEqual((sec.START,sec.END,sec.AUTHORIZED_WRITABLE_BYTES),(0xA0000,0xDC000,0))
    def test_4k_sectors_total(self):
        p=sec.compute(D)
        self.assertEqual((p.total_sectors,p.reserved_sectors,p.available_sectors),(60,2,58))
    def test_10_2_4_exceeds_one_sector(self):
        p=sec.compute(D)
        self.assertEqual([(c.slot,c.sectors) for c in p.clips],[('A',36),('B',8),('C',15)])
        self.assertEqual((p.payload_sectors,p.over_sectors,p.remaining_sectors),(59,1,0))
        self.assertFalse(p.fits_initial_bank)
    def test_legacy_three_5_333_slots_fit_but_not_replaceable(self):
        p=sec.compute({c:76800/14400 for c in 'ABC'})
        self.assertTrue(p.fits_initial_bank)
        self.assertEqual((p.payload_sectors,p.remaining_sectors),(57,1))
        self.assertFalse(p.all_single_clip_replacements_fit)
    def test_smaller_clip_replacement_might_fit(self):
        p=sec.compute({'A':6,'B':2,'C':2})
        self.assertEqual((p.payload_sectors,p.remaining_sectors),(38,20))
        self.assertEqual([c.hypothetical_atomic_replacement_possible for c in p.clips],[False,True,True])
    def test_zero_length_clip(self):
        p=sec.compute({'A':0,'B':0,'C':0})
        self.assertEqual(p.payload_sectors,0)
        self.assertEqual(p.remaining_sectors,58)
        self.assertTrue(p.all_single_clip_replacements_fit)
    def test_invalid_input(self):
        for d in ({'A':1,'B':1},{'A':-1,'B':2,'C':3},{'A':float('nan'),'B':2,'C':3}):
            with self.subTest(d=d),self.assertRaises(ValueError):sec.compute(d)
        with self.assertRaises(ValueError):sec.sectors_for_bytes(-1)
    def test_no_write_authority_imported_into_plan(self):
        d=sec.record(D,{'firmware':'FM-1_994','pages_completed':960,'authorised_writable_bytes':245760,'is_free':True})
        self.assertEqual(d['authorised_persistent_sample_bytes'],0)
        self.assertNotIn('authorised_writable_bytes',d['survey_read_only_observation'])
        self.assertIn('NOT',d['status'])
    def test_aligned_clip_start(self):
        p=sec.compute({'A':2,'B':2,'C':2})
        self.assertEqual([(c.start_sector,c.end_sector_exclusive) for c in p.clips],[(2,10),(10,18),(18,26)])
    def test_export_only_nonflashable(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/'pool.bbplan.json'
            sec.save(target,D)
            j=json.loads(target.read_text())
            self.assertFalse(j['proposed']['initial_bank_fits'])
            self.assertEqual(j['authorised_persistent_sample_bytes'],0)
            self.assertIn('NEVER FLASH',j['status'])
            with self.assertRaises(ValueError):sec.save(Path(folder)/'unsafe.fwsc',D)
    def test_metadata_sector_granularity(self):
        self.assertEqual([sec.sectors_for_bytes(i) for i in (0,1,4096,4097)], [0,1,1,2])

class RetentionTests(unittest.TestCase):
    def test_two_valid_all_ff_surveys(self):
        old=survey.load_survey(E/'Beta698_Full_960_Pages.txt')
        new=survey.load_survey(E/'Beta700_After_Upgrade_960_Pages.txt')
        self.assertTrue(old.all_ff and new.all_ff)
        self.assertEqual(old.bytes_read,new.bytes_read)
        self.assertNotEqual(old.utc,new.utc)
    def test_all_page_rows_equal_not_only_header(self):
        before=(E/'Beta698_Full_960_Pages.txt').read_text()
        after=(E/'Beta700_After_Upgrade_960_Pages.txt').read_text()
        def parsed_rows(text):
            section=text.split('PAGE DETAILS (counts/fingerprints only, not raw data)',1)[1].split('FINAL:',1)[0]
            return [x for x in section.splitlines() if survey.PAGE_RE.fullmatch(x)]
        self.assertEqual(len(parsed_rows(before)),960)
        self.assertEqual(parsed_rows(before),parsed_rows(after))
    def test_safety_assessment_rejects_write_permission(self):
        t=(E/'Beta700_Storage_Safety_Assessment.txt').read_text()
        self.assertIn('AUTHORISATION: 0 persistent sample bytes. DO NOT ENABLE flash programming.',t)
        self.assertIn('RESULT: READ-ONLY RETENTION CHECK PASS',t)
    def test_current_baseline_control_hash(self):
        self.assertTrue(survey.parse_positive_control((E/'Beta699_Physical_Read_Control.txt').read_text()))

if __name__=='__main__':unittest.main()
