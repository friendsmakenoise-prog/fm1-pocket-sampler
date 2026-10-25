"""End-to-end offline firmware builder + independent audit regression tests."""
import unittest, pathlib, tempfile, json, zlib, hashlib, shutil
import bboy_firmware13 as fw
import bboy_fw_audit13 as audit
import bboy_rom_format13 as fmt
P=pathlib.Path(__file__).parent
sha=lambda b:hashlib.sha256(b).hexdigest()

def create_bank(base,folder,change=True):
    fmt.BASELINE_ID='FM-1_996'
    e,r,j,app=fmt.parse(fmt.unwrap(base))
    orig=[app[fmt.OFFSETS[k]:fmt.OFFSETS[k]+76800] for k in 'ABC']
    data=b''.join((orig[1:]+orig[:1]) if change else orig)
    md={'format':'BBOY_PREP_BANK_V1','track_order':'ABC','rate_hz':14400,'bytes':len(data),'sha256':sha(data),'flashable':False,'slots':{}}
    for i,k in enumerate('ABC'):
        clip=data[i*76800:(i+1)*76800]
        md['slots'][k]={'format':'BBOY_SAMPLE_V1','slot':k,'bytes':76800,'frame_count':76800,'sample_rate':14400,'sha256':sha(clip),'crc32':f'{zlib.crc32(clip)&0xffffffff:08x}'}
        (folder/(k+'.ulaw')).write_bytes(clip)
        (folder/(k+'.json')).write_text(json.dumps(md['slots'][k]))
    (folder/'ABC_3track_14400_ulaw.bank').write_bytes(data)
    (folder/'bank_manifest.json').write_text(json.dumps(md))
    return data,md

class Firmware130(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=fw.BASE_FILE.read_bytes()
    def test_pinned_confirmed_hardware_image(self):
        self.assertEqual(sha(self.base),fw.PINNED_BASE_SHA)
        self.assertEqual(len(self.base),699956)
    def test_version_sequence_guard(self):
        with tempfile.TemporaryDirectory() as d:
            d=pathlib.Path(d)
            self.assertEqual(fw.candidate_id('FM-1_996',d),'FM-1_997')
            (d/'FM1_BBoy_CustomROM_FM-1_997_ABC.fwsc').touch()
            self.assertEqual(fw.candidate_id('FM-1_996',d),'FM-1_998')
            (d/'FM1_BBoy_CustomROM_FM-1_999_ABC.fwsc').touch()
            with self.assertRaisesRegex(ValueError,'last validated'):fw.candidate_id('FM-1_997',d)
            with self.assertRaisesRegex(ValueError,'exactly'):fw.candidate_id('FM-1_99X',d)
    def test_bank_manifest_corruption_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d);create_bank(self.base,p)
            data,meta,slots=fw.get_bank(p)
            self.assertEqual(len(data),230400)
            (p/'bank_manifest.json').write_text('{}')
            with self.assertRaises(ValueError):fw.get_bank(p)
    def test_reject_no_change_and_wrong_base(self):
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)
            raw,meta=create_bank(self.base,p,False)
            parsed=fw.get_bank(p)
            with self.assertRaisesRegex(ValueError,'identical'):fw.build_candidate(self.base,parsed[2],'FM-1_997')
            create_bank(self.base,p,True)
            s=fw.get_bank(p)[2]
            damaged=bytearray(self.base);damaged[150]^=1
            with self.assertRaisesRegex(ValueError,'baseline'):fw.build_candidate(bytes(damaged),s,'FM-1_997')
            with self.assertRaisesRegex(ValueError,'target identity'):fw.build_candidate(self.base,s,'FM-1_1000')
    def test_build_and_independent_audit_two_versions(self):
        with tempfile.TemporaryDirectory() as d:
            d=pathlib.Path(d);bank=d/'bank';out=d/'updates';bank.mkdir()
            data,meta=create_bank(self.base,bank)
            first=fw.prepare_update(bank,out,'FM-1_996')
            self.assertEqual(first['identity'],'FM-1_997')
            self.assertTrue(first['fwsc'].is_file())
            self.assertGreater(first['checks'],120)
            self.assertIn('VERIFICATION:',first['report'].read_text())
            check=audit.verify(self.base,first['fwsc'].read_bytes(),data,meta,'FM-1_996','FM-1_997',fw.PINNED_BASE_SHA)
            self.assertEqual(len(check),first['checks'])
            second=fw.prepare_update(bank,out,'FM-1_996')
            self.assertEqual(second['identity'],'FM-1_998')
            self.assertNotEqual(first['sha256'],second['sha256'])
            # A broken candidate must fail the independent audit.
            broken=bytearray(first['fwsc'].read_bytes());broken[-25]^=1
            with self.assertRaises(ValueError):audit.verify(self.base,bytes(broken),data,meta,'FM-1_996','FM-1_997',fw.PINNED_BASE_SHA)
    def test_gui_exists_and_no_device_write_in_builder(self):
        ui=(P/'bboy_fwui13.py').read_text()
        self.assertIn('Build A/B/C + Verify Firmware',ui)
        self.assertIn('M-UPGRADE',ui)
        s=(P/'bboy_firmware13.py').read_text()
        self.assertNotIn('send_midi',s)
        self.assertNotIn('write_flash',s)
        self.assertNotIn('erase_flash',s)
        self.assertTrue((P/'firmware/FM1_BBoy_Confirmed_FM-1_996.fwsc').is_file())
if __name__=='__main__':unittest.main()
