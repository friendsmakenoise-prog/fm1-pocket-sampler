"""Offline regression tests: no USB, device access, or firmware updates."""
from __future__ import annotations
import hashlib
import importlib.util
import json
from pathlib import Path
from unittest.mock import patch
import struct
import sys
import tempfile
import types
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[2]

# Contract-compatible in-memory wire fixture; no real MIDI module loaded.
wire = types.ModuleType('bboy_dx7_wire')
wire.sha = lambda b: hashlib.sha256(b).hexdigest()
wire.crc = lambda b: zlib.crc32(b) & 0xffffffff


def inspect_bank(image):
    if (len(image) != 8192 or image[:4] != b'BK11' or
            struct.unpack_from('<4I', image, 4) != (1, 50, 128, 6400) or
            struct.unpack_from('<I', image, 20)[0] != wire.crc(image[64:192]) or
            struct.unpack_from('<I', image, 24)[0] != wire.crc(image[192:6592]) or
            struct.unpack_from('<I', image, 60)[0] != wire.crc(image[:60]) or
            image[28:60] != hashlib.sha256(image[64:6592]).digest() or
            image[6592:] != b'\xff'*1600):
        raise ValueError('invalid BK11')
    ids = image[64:192]
    if sorted(x for x in ids if x != 255) != list(range(50)):
        raise ValueError('invalid mapping')
    return {}


wire.inspect_bank = inspect_bank
wire.read_bank = lambda p: read_bank(p)


def read_bank(path):
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        raise ValueError('bank not found')
    data = p.read_bytes()
    inspect_bank(data)
    return data


spec = importlib.util.spec_from_file_location('bboy_dx7_patch_prep', ROOT/'companion/bboy_dx7_patch_prep.py')
prep = importlib.util.module_from_spec(spec)
with patch.dict(sys.modules, {'bboy_dx7_wire': wire}):
    spec.loader.exec_module(prep)


def voice(n):
    a = bytearray(128)
    a[118:128] = f'PATCH{n:05d}'.encode('ascii')
    return bytes(a)


def syx(voices):
    block = b''.join(voices)
    assert len(block) == 4096
    return b'\xf0\x43\x00\x09\x20\x00' + block + bytes(((-sum(block)) & 127, 0xf7))


def base_image():
    ids = bytes(range(50)) + b'\xff'*78
    packed = b''.join(voice(i) for i in range(50))
    header = bytearray(64)
    header[:4] = b'BK11'
    struct.pack_into('<6I', header, 4, 1, 50, 128, 6400, wire.crc(ids), wire.crc(packed))
    header[28:60] = hashlib.sha256(ids+packed).digest()
    struct.pack_into('<I', header, 60, wire.crc(header[:60]))
    return bytes(header)+ids+packed+b'\xff'*1600


class TestPatchPrep(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.base = root/'stock.bin'
        self.base.write_bytes(base_image())
        self.source = root/'voices.syx'
        self.source.write_bytes(syx([voice(80+i) for i in range(32)]))
        self.out = root/'outputs'

    def test_parse_and_preview(self):
        self.assertEqual(len(prep.parse_syx(self.source)), 32)
        self.assertIn('PATCH00080', prep.source_options(self.source)[0])
        self.assertEqual(len(prep.base_options(self.base.read_bytes())), 50)

    def test_invalid_yamaha_checksum_and_range(self):
        invalid = bytearray(self.source.read_bytes())
        invalid[-2] ^= 1
        self.source.write_bytes(invalid)
        with self.assertRaisesRegex(prep.PatchError, 'checksum'):
            prep.parse_syx(self.source)
        bad_voice = bytearray(voice(80)); bad_voice[0] = 120
        self.source.write_bytes(syx([bytes(bad_voice)] + [voice(i) for i in range(31)]))
        with self.assertRaisesRegex(prep.PatchError, 'operator'):
            prep.parse_syx(self.source)

    def test_only_one_preset_changes_and_provenance(self):
        out, record = prep.prepare(self.base, self.source, 7, 16, self.out)
        self.assertTrue(out.is_file())
        self.assertEqual(record['compact_slot'], 15)
        before = self.base.read_bytes(); after = out.read_bytes()
        inspect_bank(after)
        self.assertEqual(after[64:192], before[64:192])
        self.assertEqual(after[192+15*128:192+16*128], voice(87))
        for i in range(50):
            if i != 15:
                self.assertEqual(after[192+i*128:192+(i+1)*128], before[192+i*128:192+(i+1)*128])
        self.assertEqual(prep.verify_prepared(out, after), wire.sha(before))
        with self.assertRaises(prep.PatchError):
            prep.prepare(self.base, self.source, 0, 128, self.out)

    def test_modification_of_previous_bank_fails(self):
        out, _ = prep.prepare(self.base, self.source, 0, 1, self.out)
        previous = out.parent/'source_bank.bin'
        previous.write_bytes(b'garbage')
        with self.assertRaises((ValueError, prep.PatchError)):
            prep.verify_prepared(out, out.read_bytes())

    def test_two_bulk_frames_and_no_midi(self):
        self.source.write_bytes(self.source.read_bytes() * 2)
        self.assertEqual(len(prep.parse_syx(self.source)), 64)
        self.assertNotIn('mido', sys.modules)


if __name__ == '__main__': unittest.main()
