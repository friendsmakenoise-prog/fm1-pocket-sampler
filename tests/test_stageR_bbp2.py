"""Tests native C codec via stdout, and read-only .bboyproj conversion path."""
import importlib.util
import os
import struct
import subprocess
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / 'hardware/ac791n/build/stageR/bbp2_filetool'
MODULE = ROOT / 'scripts/report-stageR-bbp2.py'


def record(style=0):
    bank = bytes(range(32))
    sections = []
    for tag, length in [(1, 3100), (2, 84), (3, 650), (4, 240),
                        (5, 78), (6, 2), (7, 400), (8, 12)]:
        if style == 0:
            value = bytes(9 if k % 211 == 0 else 0 for k in range(length))
        else:
            value = bytes(((k * 73 + tag * 41) % 256) for k in range(length))
        sections.append(struct.pack('<HH', tag, length) + value)
    whole = bytearray(struct.pack('<4sHHIII32sHH', b'BBP1', 1, 56,
                                  56 + sum(map(len, sections)), 57, 0, bank, 8, 0))
    whole += b''.join(sections)
    original = whole[:]
    whole[16:20] = b'\0' * 4
    original[16:20] = struct.pack('<I', zlib.crc32(whole))
    return bytes(original)


def call(op, data):
    p = subprocess.run([str(TOOL), op], input=data, capture_output=True)
    if p.returncode:
        raise AssertionError(p.stderr.decode('utf8', 'replace'))
    return p.stdout


@unittest.skipUnless(TOOL.is_file(), 'compile with run-stageR-bbp2-macos.sh first')
class CodecFileTests(unittest.TestCase):
    def test_record_lossless(self):
        src = record()
        self.assertEqual(call('unpack', call('pack', src)), src)
        self.assertLess(len(call('best', src)), len(src))

    def test_dense_exact(self):
        src = record(1)
        self.assertEqual(call('unpack', call('best', src)), src)

    def test_zip_project_not_modified(self):
        spec = importlib.util.spec_from_file_location('stageR_report', MODULE)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder) / 'test.bboyproj'
            audio = bytes(range(256)) * 200
            with zipfile.ZipFile(p, 'w') as z:
                z.writestr('song.bbp1', record())
                z.writestr('bank/A.ulaw', audio)
            before = p.read_bytes()
            text = module.inspect(p)
            self.assertIn('Result: PASS', text)
            self.assertEqual(p.read_bytes(), before)

    def test_no_audio_in_codec(self):
        src = record()
        out = call('best', src)
        self.assertLessEqual(len(out), len(src))
        self.assertNotIn(b'RIFF', out)

    def test_malformed_file_rejected(self):
        p = subprocess.run([str(TOOL), 'best'], input=b'BBP1broken', capture_output=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertFalse(p.stdout)


if __name__ == '__main__':
    unittest.main()
