"""Host-only factory pack integrity and no-upload regression tests."""
from __future__ import annotations
import hashlib
import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[2]
SRC=ROOT/'scripts/beta123_factory_soundpack.py'
spec=importlib.util.spec_from_file_location('beta123_soundpack',SRC)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def valid_dx7():
    import sys
    sys.path.insert(0,str(ROOT/'companion'))
    import bboy_dx7_wire as wire
    # Exact original 50 IDs from the Lean50 project, zero-based legacy positions.
    keep=list(range(16))+list(range(32,48))+list(range(64,72))+[98,100,105,106,109,110,113,114,115,117]
    mapped=[255]*128
    for slot,index in enumerate(keep):
        mapped[index]=slot
    ids=bytes(mapped)
    voices=b'\0'*6400
    head=bytearray(64)
    head[:4]=b'BK11'
    struct.pack_into('<6I',head,4,1,50,128,6400,wire.crc(ids),wire.crc(voices))
    head[28:60]=hashlib.sha256(ids+voices).digest()
    struct.pack_into('<I',head,60,wire.crc(head[:60]))
    bank=bytes(head)+ids+voices+b'\xff'*1600
    wire.inspect_bank(bank)
    import bboy_beta123_bass_bank as bass
    return bass.assemble_bass(bank,[bytes(155) for _ in range(10)])


class SoundPackTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir=Path(self.temp.name)
        self.abc={}
        for s in 'ABC':
            path=self.dir/(s+'.ulaw')
            path.write_bytes(bytes([ord(s)])*76800)
            self.abc[s]=path
        self.dx7=self.dir/'DX7.bin'
        self.dx7.write_bytes(valid_dx7())
        self.zip=self.dir/'Factory.zip'

    def test_build_and_verify_no_hardware(self):
        info=mod.assemble(self.abc,self.dx7,self.zip)
        self.assertEqual(info['schema'],'BBOY-FACTORY-SOUND-PACK-V2')
        self.assertTrue(info['not_flashable_firmware'])
        self.assertEqual(info['DX7']['bass_voices'],10)
        self.assertEqual(mod.verify(self.zip)['DX7']['bytes'],8192)
        with zipfile.ZipFile(self.zip) as z:
            self.assertEqual(z.read('samples/A.ulaw'),self.abc['A'].read_bytes())
            self.assertEqual(z.read('dx7/BK11_bank.bin'),self.dx7.read_bytes())

    def test_refuses_overwrite_and_corrupted_input(self):
        self.zip.write_bytes(b'existing')
        with self.assertRaisesRegex(ValueError,'overwrite'):
            mod.assemble(self.abc,self.dx7,self.zip)
        self.zip.unlink()
        self.abc['A'].write_bytes(b'wrong length')
        with self.assertRaisesRegex(ValueError,'unexpected input bytes'):
            mod.assemble(self.abc,self.dx7,self.zip)

    def test_corrupt_archive_rejected(self):
        mod.assemble(self.abc,self.dx7,self.zip)
        with zipfile.ZipFile(self.zip,'a') as z:
            z.writestr('unauthorised.bin',b'NO')
        with self.assertRaisesRegex(ValueError,'unexpected files'):
            mod.verify(self.zip)

    def test_no_midi_or_flashing_in_packager(self):
        src=SRC.read_text()
        self.assertNotIn('import mido',src)
        self.assertNotIn('open_output(',src)
        self.assertNotIn('subprocess',src)
        self.assertIn('not_flashable_firmware',src)


if __name__=='__main__':unittest.main()
