"""Beta692 no-toolchain asset and binary-patch regression suite."""
import hashlib
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'hardware'/'ac791n'/'tools'))
import beta692_bank_replace as p


class CustomBank(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest,cls.samples=p.read_prepared(ROOT/'sample_banks'/'experiment_001')
        cls.baseline={ch:hashlib.shake_256(('baseline:'+ch).encode()).digest(p.SLOT) for ch in 'ABC'}
        cls.app=(b'STOCK CODE '+p.OLD_ID+b' RO A '+cls.baseline['A']+
                 b' RO B '+cls.baseline['B']+b' RO C '+cls.baseline['C']+
                 b' BUILT '+p.OLD_ID+b' END')

    def test_01_three_exact_payloads(self):
        self.assertEqual({k:len(v) for k,v in self.samples.items()},dict.fromkeys('ABC',76800))

    def test_02_total_payload(self):
        self.assertEqual(sum(map(len,self.samples.values())),230400)
        self.assertEqual(p.sha(b''.join(self.samples[c] for c in 'ABC')),p.EXPECTED_BANK_SHA256)

    def test_03_silence_padding_bass_and_vocal(self):
        self.assertEqual(self.samples['B'][-100:],b'\xff'*100)
        self.assertEqual(self.samples['C'][-100:],b'\xff'*100)

    def test_04_full_break_not_silence_padded(self):
        self.assertEqual(self.manifest['tracks']['A']['padded_seconds'],0)
        self.assertEqual(self.manifest['tracks']['A']['used_seconds'],5.333333)

    def test_05_segment_length(self):
        self.assertEqual(self.manifest['tracks']['C']['used_seconds'],4.4)
        self.assertTrue(4.36<self.manifest['tracks']['B']['used_seconds']<4.37)

    def test_06_validated_replacement(self):
        patched,offsets=p.replace(self.app,self.baseline,self.samples)
        self.assertEqual(len(patched),len(self.app))
        self.assertEqual(patched.count(p.NEW_ID),2)
        self.assertEqual(patched.count(p.OLD_ID),0)
        for ch in 'ABC':
            self.assertEqual(patched[offsets[ch]:offsets[ch]+p.SLOT],self.samples[ch])
            self.assertEqual(patched.count(self.baseline[ch]),0)
        restored=patched.replace(p.NEW_ID,p.OLD_ID)
        for ch in 'ABC':
            off=offsets[ch];restored=restored[:off]+self.baseline[ch]+restored[off+p.SLOT:]
        self.assertEqual(restored,self.app)

    def test_07_old_and_new_same_size(self):
        patched,_=p.replace(self.app,self.baseline,self.samples)
        self.assertEqual(len(patched),len(self.app))

    def test_08_duplicate_rejected(self):
        with self.assertRaisesRegex(ValueError,'duplicated'):
            p.replace(self.app+self.baseline['A'],self.baseline,self.samples)

    def test_09_wrong_legacy_identity_rejected(self):
        with self.assertRaisesRegex(ValueError,'product identity'):
            p.replace(self.app.replace(p.OLD_ID,p.NEW_ID,1),self.baseline,self.samples)

    def test_10_unchanged_payload_rejected(self):
        new=dict(self.samples);new['B']=self.baseline['B']
        with self.assertRaisesRegex(ValueError,'invalid'):
            p.replace(self.app,self.baseline,new)

    def test_11_wrong_payload_length_rejected(self):
        new=dict(self.samples);new['C']=new['C'][:-1]
        with self.assertRaisesRegex(ValueError,'invalid'):
            p.replace(self.app,self.baseline,new)

    def test_12_second_application_rejected(self):
        edited,_=p.replace(self.app,self.baseline,self.samples)
        with self.assertRaisesRegex(ValueError,'product identity'):
            p.replace(edited,self.baseline,self.samples)

    def test_13_payloads_are_distinct(self):
        self.assertEqual(len(set(self.samples.values())),3)

    def test_14_manifest_source_not_real_user_home(self):
        self.assertTrue(all(not self.manifest['tracks'][ch]['source'].startswith('/') for ch in 'ABC'))

    def test_15_recovery_reference_unmodified(self):
        self.assertEqual(p.OLD_ID,b'FM-1_988')
        self.assertEqual(p.NEW_ID,b'FM-1_989')

if __name__=='__main__':unittest.main()
