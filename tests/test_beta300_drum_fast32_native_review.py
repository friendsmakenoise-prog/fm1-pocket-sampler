import importlib.util
import random
import sys
import unittest
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import beta300_fast_drum_arithmetic as fast
import beta300_drum_fast32_native_review as native

class FastDrumArithmeticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path=native.locate()
        with zipfile.ZipFile(cls.path) as z:
            cls.main=z.read('main_b288.c').decode()
            cls.host=z.read('b275_host.c').decode()

    def test_source_sha_and_pinned_same_base(self):
        self.assertEqual(fast.sha(self.main.encode()),fast.MAIN_SHA)
        self.assertEqual(fast.sha(self.host.encode()),fast.HOST_SHA)
        self.assertEqual(fast.sha(self.path.read_bytes()),native.B288_SHA)

    def test_both_source_drums_and_only_four_math_expressions(self):
        updated=fast.transform(self.main)
        self.assertEqual(fast.sha(updated.encode()),
           '87a9d81c7df1a3d89ae649ae05734170b3250459db2dae573aae40a45c8aad98')
        self.assertEqual(updated.count(fast.INTERP_NEW),2)
        self.assertEqual(updated.count(fast.FADE_NEW),2)
        self.assertEqual(updated.count(fast.SAMPLE_NEW),2)
        self.assertEqual(updated.count(fast.REMOTE_GAIN_NEW),1)
        self.assertEqual(updated.count(fast.SERIAL_GAIN_NEW),1)
        for name in ('bb212_flip++','bb212_late++','b275_snapshot();',
                     'b275_commit();','b250_audio_fault();'):
            self.assertIn(name,updated)

    def test_host_fixture_pinned_and_independent_reference(self):
        generated=fast.host_test(self.host)
        self.assertIn('static int64_t fast_one(void)',generated)
        self.assertIn('static int64_t ref_one(void)',generated)
        self.assertIn('assert(fast_one()==ref_one())',generated)
        self.assertIn('assert((int64_t)bus[i]==sample)',generated)
        self.assertIn('assert(!memcmp(&fast,&ref,sizeof ref))',generated)

    def test_uint32_ulaw_interpolation_extremes_and_random(self):
        rng=random.Random(300)
        for _ in range(50000):
            s0=rng.randint(-32124,32124)
            s1=rng.randint(-32124,32124)
            frac=rng.randint(0,65535)
            delta=s1-s0
            prod=abs(delta)*frac
            got=s0+((-((prod+65535)>>16)) if delta<0 else (prod>>16))
            expected=s0+((delta*frac)>>16)
            self.assertEqual(got,expected)
            self.assertLess(prod+65535,2**32)

    def test_bounded_drum_gain_bit_exact_and_no_signed_overflow(self):
        rng=random.Random(301)
        for _ in range(50000):
            x=rng.randint(-32124,32124)
            velocity=rng.randint(0,255)
            pad_q8=rng.randint(0,256)
            level=rng.randint(0,100)
            fade=rng.randint(0,32767)
            q15=32767*velocity//127 if fade==32767 else fade*velocity//127
            gain=(q15*pad_q8+128)>>8
            self.assertLess(abs(x*gain),2**31)
            sample24=(x*gain)>>9
            self.assertLess(abs(sample24*level),2**31)
            self.assertEqual((sample24*level)//100 if sample24*level>=0 else
               -((-sample24*level)//100),
               int((sample24*level)/100))

    def test_bad_firmware_source_fails_closed(self):
        with self.assertRaisesRegex(ValueError,'STOP B300'):
            fast.transform(self.main.replace('if(next>100)next=100;',
                'if(next>200)next=200;'))
        with self.assertRaisesRegex(ValueError,'STOP B300'):
            fast.transform(self.main+' ')

    def test_no_fwsc_from_native_review(self):
        self.assertTrue(native.OUT.endswith('_REVIEW_ONLY.zip'))
        self.assertNotIn('.fwsc',native.OUT)
        self.assertEqual(native.RESERVE,3072)

if __name__=='__main__':unittest.main()
