import json, tempfile, unittest, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bboy_banklibrary as lib, bboy_audio as audio, bboy_drop as drop

class LibraryTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.d=Path(self.t.name);self.source=self.d/'source';self.source.mkdir()
        for slot in 'ABC':
            blob=bytes([65+ord(slot)-65])*audio.FRAMES
            meta={'format':'BBOY_SAMPLE_V1','slot':slot,'sample_rate':audio.RATE,
                  'frame_count':audio.FRAMES,'bytes':len(blob),'sha256':lib.sha(blob)}
            (self.source/(slot+'.ulaw')).write_bytes(blob)
            (self.source/(slot+'.json')).write_text(json.dumps(meta))
        bank=b''.join((self.source/(s+'.ulaw')).read_bytes() for s in 'ABC')
        (self.source/'ABC_3track_14400_ulaw.bank').write_bytes(bank)
        man={'format':'BBOY_PREP_BANK_V1','track_order':'ABC','bytes':len(bank),
             'sha256':lib.sha(bank),'flashable':False,
             'slots':{s:{'sha256':lib.sha((self.source/(s+'.ulaw')).read_bytes())} for s in 'ABC'}}
        (self.source/'bank_manifest.json').write_text(json.dumps(man))
    def tearDown(self):self.t.cleanup()
    def test_bank_validity(self):self.assertEqual(lib.verified_bank(self.source)['track_order'],'ABC')
    def test_snapshot_restore(self):
        saved=lib.snapshot(self.source,self.d/'library','My breaks')
        self.assertEqual(len(lib.entries(self.d/'library')),1)
        target=self.d/'target';digest=lib.restore(saved,target)
        self.assertEqual(digest,lib.verified_bank(target)['sha256'])
        self.assertEqual((target/'C.ulaw').read_bytes(),(self.source/'C.ulaw').read_bytes())
    def test_corrupt_bank_rejected(self):
        (self.source/'C.ulaw').write_bytes(b'bad')
        with self.assertRaises(ValueError):lib.snapshot(self.source,self.d/'library','My breaks')
    def test_corrupt_snapshot_rejected(self):
        snap=lib.snapshot(self.source,self.d/'library','My breaks')
        (snap/'B.ulaw').write_bytes(b'bad')
        with self.assertRaises(ValueError):lib.restore(snap,self.d/'target')
    def test_snapshot_label_required(self):
        with self.assertRaises(ValueError):lib.snapshot(self.source,self.d/'library','  ')
    def test_app_bundle(self):
        root=Path(__file__).resolve().parent
        info=(root.parent/'NativeInfo.plist').read_bytes()
        self.assertIn(b'NSMicrophoneUsageDescription',info)
        self.assertIn('BBoyCompanion',info.decode(errors='ignore'))
        self.assertTrue((root.parent.parent/'MacOS'/'InstallBBoyCompanion').stat().st_mode & 0o111)
    def test_drop_audio_valid(self):
        p=self.d/'beat.wav';p.write_bytes(b'RIFF...')
        self.assertEqual(drop.candidate_path([str(p)]),p)
    def test_drop_audio_reject_invalid(self):
        p=self.d/'beat.fwsc';p.write_bytes(b'xyz')
        with self.assertRaises(ValueError):drop.candidate_path([str(p)])
if __name__=='__main__':unittest.main()
