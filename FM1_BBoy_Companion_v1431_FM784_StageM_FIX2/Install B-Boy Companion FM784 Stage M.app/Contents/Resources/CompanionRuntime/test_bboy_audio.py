import json
import math
import tempfile
import unittest
from pathlib import Path
import struct
import sys
import wave
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bboy_audio as bb


def wav(path, seconds=8, rate=44100, channels=2, bitdepth=16):
    length=int(seconds*rate)
    with wave.open(str(path),'wb') as w:
        w.setnchannels(channels);w.setsampwidth(bitdepth//8);w.setframerate(rate)
        raw=bytearray()
        for i in range(length):
            v=round(math.sin(2*math.pi*330*i/rate)*21000)
            for c in range(channels):
                if bitdepth==16:raw+=struct.pack('<h',v if c==0 else v//2)
                else:
                    n=v<<8
                    if c==1:n//=2
                    raw+=bytes((n&255,(n>>8)&255,(n>>16)&255))
        w.writeframes(raw)

class CompanionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.p=Path(self.temp.name)
        wav(self.p/'a.wav',seconds=8,rate=24000,channels=2)
    def tearDown(self):self.temp.cleanup()
    def test_geometry_and_mu_law_zero(self):
        self.assertEqual(bb.WINDOW_SECONDS,76800/14400)
        self.assertEqual(bb.linear_to_ulaw(0),255)
        self.assertEqual(bb.ulaw_to_linear(255),0)
        self.assertLess(abs(bb.ulaw_to_linear(bb.linear_to_ulaw(1567))-1567),60)
    def test_native_inspection(self):
        i=bb._native_info(self.p/'a.wav')
        self.assertEqual(i.channels,2);self.assertEqual(i.sample_rate,24000)
        self.assertEqual(i.decoder,'native WAV');self.assertAlmostEqual(i.duration,8)
    def test_start_offset_and_clip(self):
        i=bb._native_info(self.p/'a.wav')
        pcm=bb.extract_pcm(i,1.5)
        self.assertEqual(len(pcm),bb.FRAMES)
        raw,md=bb.encode_selection(i,1.5)
        self.assertEqual(len(raw),76800)
        self.assertAlmostEqual(md['captured_seconds'],bb.WINDOW_SECONDS,places=5)
        self.assertEqual(md['selected_start_seconds'],1.5)
    def test_end_padding_and_wave_preview(self):
        i=bb._native_info(self.p/'a.wav')
        data,md=bb.encode_selection(i,7.5,normalise=False,fades_ms=0)
        self.assertEqual(len(data),76800)
        self.assertGreater(md['silence_padding_seconds'],4.7)
        self.assertEqual(data[-12000:],bytes([255])*12000)
        preview=self.p/'preview.wav';preview.write_bytes(bb.preview_wav_bytes(data))
        with wave.open(str(preview),'rb') as w:
            self.assertEqual((w.getframerate(),w.getnframes(),w.getnchannels()),(14400,76800,1))
    def test_source_time_invalid(self):
        i=bb._native_info(self.p/'a.wav')
        for x in (-1,float('inf'),float('nan'),8,9):
            with self.assertRaises(ValueError):bb.encode_selection(i,x)
    def test_24bit_native(self):
        wav(self.p/'s24.wav',seconds=.8,rate=48000,channels=1,bitdepth=24)
        i=bb._native_info(self.p/'s24.wav')
        d,m=bb.encode_selection(i,0,normalise=True)
        self.assertEqual(len(d),76800)
        self.assertGreater(m['silence_padding_seconds'],4.5)
    def test_bad_slot_rejected(self):
        i=bb._native_info(self.p/'a.wav');raw,md=bb.encode_selection(i,0)
        with self.assertRaises(ValueError):bb.save_slot(self.p,'D',raw,md)
        with self.assertRaises(ValueError):bb.save_slot(self.p,'A',raw,{'sha256':'fake'})
    def test_all_three_slots_and_bank(self):
        i=bb._native_info(self.p/'a.wav')
        for slot,start in zip('ABC',[0,1,2]):
            raw,md=bb.encode_selection(i,start)
            bb.save_slot(self.p,slot,raw,md)
        bank=bb.build_bank(self.p)
        self.assertEqual(bank['bytes'],230400)
        binary=(self.p/'ABC_3track_14400_ulaw.bank').read_bytes()
        self.assertEqual(len(binary),230400)
        self.assertEqual(binary[:76800],(self.p/'A.ulaw').read_bytes())
        self.assertEqual(binary[76800:153600],(self.p/'B.ulaw').read_bytes())
        self.assertFalse(bank['flashable'])
    def test_checksum_rejects_corruption(self):
        i=bb._native_info(self.p/'a.wav')
        for slot in 'ABC':
            raw,md=bb.encode_selection(i,0)
            bb.save_slot(self.p,slot,raw,md,with_preview=False)
        b=bytearray((self.p/'B.ulaw').read_bytes());b[42]^=0x80
        (self.p/'B.ulaw').write_bytes(b)
        with self.assertRaisesRegex(ValueError,'corrupted'):bb.build_bank(self.p)
    def test_overview(self):
        info=bb._native_info(self.p/'a.wav')
        peaks=bb.waveform_peaks(info,1200)
        self.assertEqual(len(peaks),1200)
        self.assertGreater(max(peaks),.2)
    def test_reserved_out_of_bounds(self):
        with self.assertRaises(ValueError):bb.waveform_peaks(bb._native_info(self.p/'a.wav'),40)

if __name__=='__main__':unittest.main()
