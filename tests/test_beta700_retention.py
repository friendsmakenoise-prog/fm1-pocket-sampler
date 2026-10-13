"""Beta 7.0.0 non-destructive retention + offline transaction model tests."""
import hashlib,importlib.util,tempfile,sys,unittest,contextlib,io
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/'hardware/ac791n/tools'
sys.path.insert(0,str(TOOLS))
import beta700_recovery_model as rec
import beta700_retention as ret
import beta700_survey as surv

class Recovery(unittest.TestCase):
    def test_no_hardware_calls(self):
        t=(TOOLS/'beta700_recovery_model.py').read_text()
        for banned in ('import mido','fl_erase(','fl_prog(','ota_erase(','ota_prog('):
            self.assertNotIn(banned,t)
        self.assertEqual(rec.REGION,245760)
    def test_conservative_sector_aligned_layout(self):
        p=rec.plan_lengths({'A':144000,'B':28800,'C':57600})
        self.assertEqual(p['clips'],{'A':36,'B':8,'C':15})
        self.assertEqual(p['over_sectors'],1)
        self.assertFalse(p['fits_empty'])
        self.assertEqual(p['write_authorised_bytes'],0)
    def test_exact_fit(self):
        p=rec.plan_lengths({'A':1,'B':0,'C':233472})
        self.assertEqual(p['data_sectors'],58)
        self.assertTrue(p['fits_empty'])
    def test_negative_lengths_blocked(self):
        for sizes in ({'A':-1,'B':0,'C':0},{'A':0,'B':1},{'A':0,'B':0,'C':0,'D':0}):
            with self.assertRaises(rec.StorageError):rec.plan_lengths(sizes)
    def test_manifest_crc_roundtrip(self):
        e=hashlib.sha256(b'').hexdigest()
        c={k:dict(sector=2,count=0,nbytes=0,sha256=e) for k in 'ABC'}
        b=rec.encode_manifest(42,c)
        self.assertEqual(len(b),4096)
        self.assertEqual(rec.decode_manifest(b)['generation'],42)
    def test_reject_torn_manifest(self):
        e=hashlib.sha256(b'').hexdigest()
        c={k:dict(sector=2,count=0,nbytes=0,sha256=e) for k in 'ABC'}
        b=rec.encode_manifest(1,c)
        self.assertIsNone(rec.decode_manifest(b[:45]+bytes([255])* (4096-45)))
    def test_reject_modified_manifest_crc(self):
        e=hashlib.sha256(b'').hexdigest()
        c={k:dict(sector=2,count=0,nbytes=0,sha256=e) for k in 'ABC'}
        b=bytearray(rec.encode_manifest(1,c)); b[30]^=1
        self.assertIsNone(rec.decode_manifest(bytes(b)))
    def test_unsafe_bounds_and_overlap_blocked(self):
        e=hashlib.sha256(b'').hexdigest()
        a={k:dict(sector=2,count=0,nbytes=0,sha256=e) for k in 'ABC'}
        a['A']=dict(sector=1,count=1,nbytes=100,sha256=e)
        with self.assertRaises(rec.StorageError):rec.encode_manifest(2,a)
        a['A']['sector']=2
        a['B']=dict(sector=2,count=1,nbytes=100,sha256=e)
        with self.assertRaises(rec.StorageError):rec.encode_manifest(2,a)
    def test_flash_programming_0_to_1_rejected(self):
        flash=bytearray([255]*rec.REGION)
        rec.program(flash,8192,bytes([0]))
        with self.assertRaises(rec.StorageError):rec.program(flash,8192,b'\xff')
    def test_recovery_with_power_interruptions(self):
        out=rec.safety_demo()
        self.assertEqual(len(out),5)
        self.assertTrue(all(x.startswith('PASS:') for x in out))
    def test_hash_failure_rolls_back(self):
        flash=bytearray([255]*rec.REGION)
        e=hashlib.sha256(b'').hexdigest()
        orig={k:dict(sector=2,count=0,nbytes=0,sha256=e) for k in 'ABC'}
        rec.program(flash,0,rec.encode_manifest(1,orig))
        data=b'abcde'
        rec.program(flash,2*rec.SECTOR,data)
        new={**orig,'B':dict(sector=2,count=1,nbytes=5,sha256=hashlib.sha256(data).hexdigest())}
        rec.program(flash,rec.SECTOR,rec.encode_manifest(2,new))
        self.assertEqual(rec.recover(flash)[1]['generation'],2)
        flash[2*rec.SECTOR]=0
        self.assertEqual(rec.recover(flash)[1]['generation'],1)

class Evidence(unittest.TestCase):
    def test_prior_pinned_firmware_hashes(self):
        self.assertEqual(len(ret.EXPECTED_698),64)
        self.assertEqual(len(ret.EXPECTED_699),64)
        self.assertNotEqual(ret.EXPECTED_698,ret.EXPECTED_699)
        self.assertEqual(len(ret.PINNED_SCANNER_SHA),64)
    def test_reserved_and_excluded_geometry(self):
        self.assertGreater(ret.CANDIDATE[0],ret.PHYSICAL[0])
        self.assertLess(ret.CANDIDATE[1],ret.PHYSICAL[1])
        self.assertTrue(all(not(max(a,ret.CANDIDATE[0])<min(b,ret.CANDIDATE[1])) for a,b in ret.EXCLUDED))
    def test_missing_reports_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            b=Path(d)/'hardware/ac791n/build';b.mkdir(parents=True)
            checks,ok=ret.preflight(b)
            self.assertFalse(ok)
            self.assertIn('STOP:', '\n'.join(checks))
            with contextlib.redirect_stdout(io.StringIO()):self.assertFalse(ret.assess(b))
            self.assertIn('AUTHORISATION: 0 persistent sample bytes', (b/'Beta700_Storage_Safety_Assessment.txt').read_text())
    def test_survey_parser_rejects_summary_only(self):
        with self.assertRaises(ValueError):surv.parse_survey('All checked bytes FF: YES')
    def test_survey_parser_rejects_changed_page_signature(self):
        # On Mac use the existing historical report produced by the user's Beta698 scanner.
        source=ROOT/'hardware/ac791n/build/Beta698_Full_960_Pages.txt'
        if not source.exists():self.skipTest('Historical report not stored in temporary checkout')
        s=source.read_text()
        prior=surv.parse_survey(s)
        self.assertTrue(prior.all_ff)
        with self.assertRaises(ValueError):surv.parse_survey(s.replace('0x06A34AC5','0x00000000',1))
        with self.assertRaises(ValueError):surv.parse_survey(s.replace('0 000 0xA0000','0 000 0xA0100',1))
    def test_previous_control_required(self):
        txt='FM-1 B-BOY BETA 6.9.9 / FM-1_994 — NOR READ POSITIVE CONTROL\n0 0x04000 1 1 0x2BA4315E 0x2BA4315E MATCH\n1 0x05000 0 0 0xF52991C0 0xF52991C0 MATCH\nRESULT: POSITIVE FLASH READ CONTROLS MATCH 2/2'
        self.assertTrue(surv.parse_positive_control(txt))
        with self.assertRaises(ValueError):surv.parse_positive_control(txt.replace('0xF52991C0 MATCH','0xAAAAAAAA MATCH'))
    def test_runner_never_enables_firmware_writes(self):
        s=(ROOT/'scripts/run-beta700-retention-macos.sh').read_text()
        self.assertIn('bboy_beta698_scan.py',s)
        self.assertNotIn('fl_prog(',s)
        self.assertNotIn('flash-erase',s)
        self.assertIn('beta700_retention.py preflight',s)
        self.assertIn('beta700_retention.py assess',s)

if __name__=='__main__':unittest.main()
