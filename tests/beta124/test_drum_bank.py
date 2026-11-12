"""Beta124 offline tests. No hardware access or NOR writes."""
from __future__ import annotations
from pathlib import Path
import sys
import tempfile
import unittest
import wave

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"companion"))
import bboy_beta124_drum_bank as drums

class DrumKitTests(unittest.TestCase):
    @staticmethod
    def synthetic():
        return drums.Kit([bytes((i+1,))*n for i,n in enumerate(drums.ORIGINAL_LENGTHS)])

    def test_historical_layout(self):
        self.assertEqual(sum(drums.ORIGINAL_LENGTHS),188498)
        self.assertEqual(sum(drums.CAPACITY),221184)
        self.assertEqual(drums.TOTAL_BYTES,229376)
        self.assertEqual(drums.KEY_TO_VOICE[0],7)
        self.assertEqual(drums.KEY_TO_VOICE[7],0)
        self.assertEqual(sorted(drums.KEY_TO_VOICE),list(range(16)))
        self.assertEqual(drums.RATES[12],12000)

    def test_authentic_rom_arrays(self):
        ref=ROOT/"hardware/ac791n/reference/FM793_verified_source.c"
        if not ref.is_file():self.skipTest("canonical reference source absent")
        kit=drums.canonical_samples(ref)
        self.assertEqual(tuple(map(len,kit.samples)),drums.ORIGINAL_LENGTHS)
        self.assertEqual(kit.names,drums.SAMPLE_NAMES)

    def test_archive_round_trip_and_no_overwrite(self):
        kit=self.synthetic()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"factory.bbdk"
            kit.save(p)
            same=drums.Kit.load(p)
            self.assertEqual(kit.samples,same.samples)
            self.assertEqual(same.manifest()["physical_key_to_internal_voice"],list(drums.KEY_TO_VOICE))
            with self.assertRaises(drums.DrumError):kit.save(p)

    def test_each_key_replaces_exactly_one_internal_voice(self):
        kit=self.synthetic()
        for key in range(1,17):
            voice=drums.KEY_TO_VOICE[key-1]
            updated=kit.replace_key(key,b"\xfe"*20,"EDIT")
            self.assertEqual(updated.samples[voice],b"\xfe"*20)
            self.assertEqual(sum(a!=b for a,b in zip(updated.samples,kit.samples)),1)
            self.assertEqual(updated.names[voice],"EDIT")
            self.assertTrue(all(updated.samples[i]==kit.samples[i] for i in range(16) if i!=voice))

    def test_reject_capacity_overflow(self):
        k=self.synthetic()
        cap=drums.CAPACITY[drums.KEY_TO_VOICE[4]]
        with self.assertRaisesRegex(drums.DrumError,"fixed sector capacity"):
            k.replace_key(5,b"\x44"*(cap+1))

    def test_image_integrity(self):
        img=drums.image_from_kit(self.synthetic())
        self.assertEqual(len(img),229376)
        self.assertEqual(len(drums.inspect_image(img)["pads"]),16)
        for offset in (0,4096,8192,229375):
            damaged=bytearray(img);damaged[offset]^=1
            with self.assertRaises(drums.DrumError):
                drums.inspect_image(bytes(damaged))

    def test_wav_one_pad_only(self):
        k=self.synthetic()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"sample.wav"
            with wave.open(str(p),"wb") as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000)
                w.writeframes(b"\x00\x20"*2400)
            new=k.replace_wav(8,p)  # key 8 -> RIM, voice 0
            self.assertEqual(len(new.samples[0]),2400)
            self.assertEqual(new.samples[1:],k.samples[1:])
            with self.assertRaisesRegex(drums.DrumError,"sample requires"):
                drums.wav_to_ulaw(p,24000,1000)

    def test_no_live_transfer_code(self):
        text=(ROOT/"companion/bboy_beta124_drum_bank.py").read_text()
        self.assertNotIn("import mido",text)
        self.assertNotIn("fl_erase",text)
        self.assertNotIn("subprocess.run",text)

if __name__=="__main__":unittest.main()
