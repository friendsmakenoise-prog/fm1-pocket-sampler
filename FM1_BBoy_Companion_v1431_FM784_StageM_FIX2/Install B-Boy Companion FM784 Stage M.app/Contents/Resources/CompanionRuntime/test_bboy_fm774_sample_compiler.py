"""Pinned 773->774 offline ROM sample compiler tests. Never operates USB/flash."""
from pathlib import Path
import unittest,hashlib,json,tempfile,zlib,struct
import bboy_firmware14 as build
import bboy_fw_audit14 as audit

SLOT=76800

def fake_bank():
    chunks=[bytes(((j+17*i+(i//113))&255 for i in range(SLOT))) for j in (1,3,7)]
    bank=b''.join(chunks)
    manifest={'format':'BBOY_PREP_BANK_V1','track_order':'ABC','rate_hz':14400,'bytes':len(bank),'flashable':False,'sha256':hashlib.sha256(bank).hexdigest(),'slots':{}}
    for ch,blob in zip('ABC',chunks):
        manifest['slots'][ch]={'format':'BBOY_SAMPLE_V1','slot':ch,'bytes':SLOT,'frame_count':SLOT,'sample_rate':14400,'crc32':f'{zlib.crc32(blob)&0xffffffff:08x}','sha256':hashlib.sha256(blob).hexdigest()}
    return bank,manifest

class Compiler774(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baseline=build.BASE_FILE.read_bytes()
        cls.bank,cls.manifest=fake_bank()
        cls.samples=dict(zip('ABC',(cls.bank[i*SLOT:(i+1)*SLOT] for i in range(3))))
    def test_pinned_reference(self):
        self.assertEqual(hashlib.sha256(self.baseline).hexdigest(),build.PINNED_BASE_SHA)
        self.assertEqual(build.BASE_ID,'FM-1_773')
    def test_version_774_only(self):
        with tempfile.TemporaryDirectory() as td:
            self.assertEqual(build.candidate_id('FM-1_773',td),'FM-1_774')
            for bad in ['FM-1_996','FM-1_774','FM-1_772','FM-1_999','FM-1_7735']:
                with self.subTest(bad=bad),self.assertRaises(ValueError):build.candidate_id(bad,td)
    def test_version_collision_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            (Path(td)/'FM1_BBoy_CustomROM_FM-1_774_ABC.fwsc').write_bytes(b'not even a FWSC')
            with self.assertRaises(ValueError):build.candidate_id('FM-1_773',td)
    def test_sample_compiler_matches_independent_auditor(self):
        output=build.build_candidate(self.baseline,self.samples,'FM-1_774')
        checks=audit.verify(self.baseline,output,self.bank,self.manifest)
        self.assertGreaterEqual(len(checks),140)
        self.assertEqual(len(output),len(self.baseline))
    def test_bad_base_rejected(self):
        other=bytearray(self.baseline);other[-1]^=1
        with self.assertRaises(ValueError):build.build_candidate(bytes(other),self.samples,'FM-1_774')
    def test_bad_version_rejected(self):
        with self.assertRaises(ValueError):build.build_candidate(self.baseline,self.samples,'FM-1_775')
    def test_bad_bank_manifest_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);(d/'ABC_3track_14400_ulaw.bank').write_bytes(self.bank)
            broken=json.loads(json.dumps(self.manifest));broken['slots']['C']['sha256']='0'*64
            (d/'bank_manifest.json').write_text(json.dumps(broken))
            with self.assertRaises(ValueError):build.get_bank(d)
    def test_no_overwrite_and_no_usb(self):
        with tempfile.TemporaryDirectory() as td:
            d=Path(td);source=d/'bank';source.mkdir()
            (source/'ABC_3track_14400_ulaw.bank').write_bytes(self.bank)
            (source/'bank_manifest.json').write_text(json.dumps(self.manifest))
            out=d/'out';response=build.prepare_update(source,out,'FM-1_773')
            self.assertEqual(response['identity'],'FM-1_774')
            self.assertEqual(response['checks'],149)
            with self.assertRaises(ValueError):build.prepare_update(source,out,'FM-1_773')
    def test_ui_is_modern_builder(self):
        src=(Path(__file__).parent/'bboy_fwui13.py').read_text()
        self.assertIn('import bboy_firmware14 as firmware',src)
        self.assertIn('773 -> 774',src)
    def test_no_flash_device_function(self):
        self.assertFalse(hasattr(build,'flash_device'))
        self.assertFalse(hasattr(build,'write_to_device'))

if __name__=='__main__':unittest.main()
