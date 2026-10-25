"""B-Boy v0.3 time-fit quality/geometry regression tests.

Do not mistake offline export passing for a hardware USB transfer.
"""
import hashlib
import math
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bboy_audio as audio
from test_bboy_audio import wav

class TimeFitTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p=Path(self.tmp.name)
        wav(self.p/'tone.wav', seconds=10,rate=24000,channels=2)
        self.info=audio.inspect(self.p/'tone.wav')

    def test_normal_trim_backward_compatible(self):
        original,meta=audio.encode_selection(self.info,1.2,True,8)
        new,meta2=audio.encode_selection(self.info,1.2,True,8,audio.WINDOW_SECONDS)
        self.assertEqual(original,new)
        self.assertEqual(meta['sha256'],meta2['sha256'])
        self.assertEqual(meta['tempo_factor'],1.0)
        self.assertFalse(meta['pitch_preserving_time_fit'])

    @unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg needed for actual time-fit processing')
    def test_eight_second_phrase_compressed_without_pitch_shift(self):
        raw,meta=audio.encode_selection(self.info,0.0,True,0,8.0)
        self.assertEqual(len(raw),76800)
        self.assertEqual(hashlib.sha256(raw).hexdigest(),meta['sha256'])
        self.assertTrue(meta['pitch_preserving_time_fit'])
        self.assertAlmostEqual(meta['tempo_factor'],1.5)
        self.assertEqual(meta['source_selection_seconds'],8)
        self.assertLess(meta['silence_padding_seconds'],.2)
        decoded=[audio.ulaw_to_linear(i) for i in raw]
        # Count positive zero-crossings over a 1-second span. Source tone=330 Hz
        # with second stereo channel 0.5 volume; tempo must not increase pitch.
        portion=decoded[14400:28800]
        crossings=sum(1 for i in range(1,len(portion)) if portion[i-1] <= 0 < portion[i])
        self.assertTrue(315<=crossings<=345, f'{crossings} Hz pitch should stay ~330 Hz')

    @unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg needed for actual time-fit processing')
    def test_offset_and_trim_complete_source(self):
        raw,md=audio.encode_selection(self.info,2.0,False,8,8)
        self.assertEqual(len(raw),audio.FRAMES)
        self.assertEqual(md['selected_start_seconds'],2)
        self.assertGreater(md['captured_seconds'],5)

    def test_source_window_validation(self):
        for x in (0,0.001,-9,math.nan,math.inf,16.1):
            with self.subTest(x=x):
                with self.assertRaises(ValueError):
                    audio.encode_selection(self.info,0,source_seconds=x)
        with self.assertRaisesRegex(ValueError,'Entire time-fit region'):
            audio.encode_selection(self.info,3,source_seconds=8.0)

    def test_missing_ffmpeg_fails_closed_not_pitch_shifts(self):
        with patch.object(audio.shutil,'which',return_value=None):
            with self.assertRaisesRegex(ValueError,'requires FFmpeg'):
                audio.encode_selection(self.info,0,source_seconds=8.0)
            data,meta=audio.encode_selection(self.info,0,source_seconds=audio.WINDOW_SECONDS)
            self.assertEqual(len(data),audio.FRAMES)
            self.assertFalse(meta['pitch_preserving_time_fit'])

    def test_source_region_peaks_follow_actual_selection(self):
        pcm=audio.extract_region_pcm(self.info,1.0,8.0)
        self.assertGreater(len(pcm),110000)
        self.assertLessEqual(len(pcm),8*audio.RATE)
        self.assertGreater(max(pcm),6000)

    @unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg needed for actual time-fit processing')
    def test_save_bank_with_one_time_fitted_slot(self):
        for slot in 'ABC':
            data,meta=audio.encode_selection(self.info,0,source_seconds=8.0 if slot=='A' else None)
            audio.save_slot(self.p,slot,data,meta,with_preview=False)
        combined=audio.build_bank(self.p)
        self.assertEqual(combined['bytes'],3*76800)
        self.assertEqual(combined['slots']['A']['source_selection_seconds'],8.0)
        self.assertTrue(combined['slots']['A']['pitch_preserving_time_fit'])

if __name__=='__main__':unittest.main()
