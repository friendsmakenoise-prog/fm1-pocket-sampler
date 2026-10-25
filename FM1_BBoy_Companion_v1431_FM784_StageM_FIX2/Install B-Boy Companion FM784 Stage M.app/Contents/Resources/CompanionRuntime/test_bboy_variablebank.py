import json
import struct
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import wave
import math
import bboy_variablebank as v
import bboy_audio as a

class FlexibleBankTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=TemporaryDirectory()
        p=Path(cls.tmp.name)/'test.wav'
        rate=14400
        with wave.open(str(p),'wb') as w:
            w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate)
            samples=[int(10000*math.sin(2*math.pi*220*t/rate)) for t in range(11*rate)]
            w.writeframes(struct.pack('<'+'h'*len(samples),*samples))
        cls.info=a.inspect(p)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def test_full_ten_second_excerpt_without_timefit(self):
        payload,md=v.encode_flexible_selection(self.info,0.1,10,normalise=False)
        self.assertEqual(len(payload),144000)
        self.assertEqual(md['actual_seconds'],10)
        self.assertFalse(md['firmware_compatible'])
    def test_variable_2s_length(self):
        pay,md=v.encode_flexible_selection(self.info,1,2)
        self.assertEqual(len(pay),28800)
        self.assertEqual(md['bytes'],28800)
    def test_reference_capacity_10_2_4(self):
        slots={'A':b'\xfe'*144000,'B':b'\xab'*28800,'C':b'\xcd'*57600}
        bank,manifest=v.make_bank(slots)
        self.assertEqual(len(bank),64+230400)
        self.assertEqual(manifest['unused_reference_bytes'],0)
        self.assertEqual(v.verify_bank(bank),slots)
    def test_capacity_violation(self):
        with self.assertRaisesRegex(ValueError,'exceeds'):
            v.make_bank({'A':b'A'*144000,'B':b'B'*28800,'C':b'C'*57601})
    def test_corrupt_header_and_sample(self):
        slots={'A':b'\xaa'*14400,'B':b'\xbb'*14400,'C':b'\xcc'*14400}
        bank,_=v.make_bank(slots)
        damaged=bytearray(bank);damaged[24]^=1
        with self.assertRaises(ValueError):v.verify_bank(damaged)
        damaged=bytearray(bank);damaged[100]^=1
        with self.assertRaises(ValueError):v.verify_bank(damaged)
    def test_save_read_export_consistent(self):
        slots={'A':b'\xaa'*14400,'B':b'\xbb'*28800,'C':b'\xcc'*57600}
        with TemporaryDirectory() as td:
            for key,pay in slots.items():
                v.save_flexible_slot(Path(td),key,pay,{
                    'format':'BBOY_FLEXIBLE_SAMPLE_V0_EXPERIMENTAL',
                    'sha256':__import__('hashlib').sha256(pay).hexdigest(),'bytes':len(pay)})
            path,man=v.export_bank(Path(td))
            self.assertEqual(v.verify_bank(path.read_bytes()),slots)
            self.assertTrue(path.name.endswith('.bbpool'))
            self.assertFalse(man['firmware_compatible'])
            self.assertEqual(v.stage_durations(Path(td))['C'],4)
    def test_refuses_invalid_source_range(self):
        with self.assertRaises(ValueError):v.encode_flexible_selection(self.info,0,16)
        with self.assertRaises(ValueError):v.encode_flexible_selection(self.info,10,2)
        with self.assertRaises(ValueError):v.encode_flexible_selection(self.info,0,0.001)

if __name__=='__main__':unittest.main()
