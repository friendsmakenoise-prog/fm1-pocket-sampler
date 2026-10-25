"""Explicit source START/END trim and time-fit regression tests."""
import hashlib
import math
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bboy_markers as marks
import bboy_audio as audio
from test_bboy_audio import wav

class MarkerTests(unittest.TestCase):
    def test_valid_short_exact_and_long_marks(self):
        for a,b in [(0,1.8),(1.25,6.0),(0,audio.WINDOW_SECONDS),(0.3,10.1)]:
            with self.subTest(a=a,b=b):self.assertEqual(marks.ensure_region(a,b,12.0),(a,b))
    def test_invalid_marks(self):
        for a,b,total in [(3,2,10),(2,2.01,10),(-1,3,10),(3,11,10),(0,16.01,30),
                          (math.nan,2,10),(0,math.inf,10),(0,1,0)]:
            with self.subTest(a=a,b=b):
                with self.assertRaises(ValueError):marks.ensure_region(a,b,total)
    def test_move_keeps_length_at_edges(self):
        self.assertEqual(marks.clamp_moved(30,2,10),(8,10))
        self.assertEqual(marks.clamp_moved(-2,2,10),(0,2))
    def test_short_selection_is_silence_padded_not_stretched(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'source.wav'
            wav(p,seconds=8,rate=24000,channels=2)
            info=audio.inspect(p)
            sample,md=audio.encode_selection(info,1.75,normalise=False,fades_ms=0,source_seconds=2.5)
            self.assertEqual(len(sample),audio.FRAMES)
            self.assertEqual(md['selected_end_seconds'],4.25)
            self.assertEqual(md['source_selection_seconds'],2.5)
            self.assertFalse(md['pitch_preserving_time_fit'])
            self.assertEqual(md['tempo_factor'],1.0)
            self.assertAlmostEqual(md['captured_seconds'],2.5,places=3)
            self.assertAlmostEqual(md['silence_padding_seconds'],audio.WINDOW_SECONDS-2.5,places=3)
            self.assertEqual(sample[-1000:],bytes([audio.SILENCE])*1000)
            self.assertEqual(hashlib.sha256(sample).hexdigest(),md['sha256'])
    def test_default_selection_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'test.wav';wav(p,seconds=8,rate=24000,channels=2)
            info=audio.inspect(p)
            old,md1=audio.encode_selection(info,0.5,True,8)
            explicit,md2=audio.encode_selection(info,0.5,True,8,audio.WINDOW_SECONDS)
            self.assertEqual(old,explicit)
            self.assertEqual(md1['sha256'],md2['sha256'])

if __name__=='__main__':unittest.main()
