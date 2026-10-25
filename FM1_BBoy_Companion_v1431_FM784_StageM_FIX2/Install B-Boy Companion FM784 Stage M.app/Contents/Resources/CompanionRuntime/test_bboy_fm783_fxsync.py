"""Offline acceptance for the v0.14.29-based FM-1_783 Preview.
No USB, MIDI transport, device or flash operations are performed.
"""
import json
import hashlib
import tempfile
import unittest
import struct
import zlib
from pathlib import Path
from unittest.mock import patch

import bboy_projectsync as sync
import bboy_projectfile as project
import bboy_fxproject_783 as fx

def record(length=78, count=8, bad=None):
    mix = bytearray(36 if length == 36 else length)
    if length == 78:
        mix[36 + 30] = 1  # delay mode
        mix[36 + 31] = 72  # feedback
        mix[36 + 35] = 110
        mix[36 + 36] = 120
    if bad is not None:
        ix, val = bad
        mix[ix] = val
    sects = [(i,bytes([1,2,3])) for i in range(1,8)]
    sects[4] = (5,bytes(mix))
    if count == 8:
        sects.append((8,b'\x01'+b'\0'*11))
    buf = bytearray(56)
    buf[:4] = b'BBP1'
    struct.pack_into('<HH',buf,4,1,56)
    for t,b in sects:
        buf.extend(struct.pack('<HH',t,len(b)))
        buf.extend(b)
    struct.pack_into('<III',buf,8,len(buf),1,0)
    buf[20:52]=hashlib.sha256(b'bank').digest()
    struct.pack_into('<H',buf,52,len(sects))
    struct.pack_into('<I',buf,16,zlib.crc32(buf)&0xffffffff)
    return bytes(buf)

class FM783Compat(unittest.TestCase):
    def test_legacy_versions_preserved(self):
        self.assertEqual(sync.SUPPORTED,tuple(f'FM-1_{n}' for n in range(751,779))+('FM-1_783','FM-1_784'))
        self.assertEqual(sync.ID,'FM-1_783')
    def test_no_unapproved_versions(self):
        for n in (779,780,781,782,785):self.assertNotIn(f'FM-1_{n}',sync.SUPPORTED)
    def test_transport_unmodified(self):
        self.assertEqual((sync.PREFIX,sync.CHUNK,sync.LIMIT),(bytes((125,66,66,1)),32,7616))
    def test_legacy_and_fx_parse(self):
        a=sync.parse_bbp1(record(36));b=sync.parse_bbp1(record())
        self.assertFalse(a['fx_included']);self.assertEqual(a['fx_section_bytes'],36)
        self.assertTrue(b['fx_included']);self.assertEqual((b['fx_section_bytes'],b['delay_feedback_percent']),(78,72))
    def test_dont_rewrite_musical_bytes(self):
        data=record();parsed=sync.parse_bbp1(data)
        self.assertEqual(parsed['sha256'],hashlib.sha256(data).hexdigest())
    def test_fx_bounds_reject(self):
        for pair in [(36,101),(36+31,79),(36+30,6),(36+34,16),(36+36,20),(36+37,2),(36+38,128)]:
            with self.subTest(pair=pair),self.assertRaises(ValueError):sync.parse_bbp1(record(78,bad=pair))
        with self.assertRaises(ValueError):sync.parse_bbp1(record(77))
    def test_malformed_crc_rejected(self):
        a=bytearray(record());a[-1]^=8
        with self.assertRaisesRegex(ValueError,'CRC32'):sync.parse_bbp1(bytes(a))
    def test_legacy_targets_and_fx_guard(self):
        for fw in ('FM-1_751','FM-1_752','FM-1_778','FM-1_783'):
            fx.validate_target(fw,sync.parse_bbp1(record(36,7)))
        with self.assertRaises(ValueError):fx.validate_target('FM-1_751',sync.parse_bbp1(record(36,8)))
        with self.assertRaises(ValueError):fx.validate_target('FM-1_778',sync.parse_bbp1(record()))
        with self.assertRaises(ValueError):fx.validate_target('FM-1_782',sync.parse_bbp1(record()))
        fx.validate_target('FM-1_783',sync.parse_bbp1(record()))
    def test_guard_precedes_usb_begin(self):
        with patch.object(sync,'_open',return_value=(object(),'FM-1_778')):
            with self.assertRaisesRegex(ValueError,'FX-complete'):
                sync.send_to_device('IN','OUT',record())
    def test_zip_roundtrip_fx(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'demo.bboyproj';raw=record()
            meta=project.save_file(f,raw)
            self.assertEqual(meta['fx_snapshot'],{'in_bbp1':True,'section_bytes':78})
            recovered,manifest=project.open_file(f)
            self.assertEqual(recovered,raw)
            self.assertEqual(manifest['fx_snapshot']['in_bbp1'],True)
    def test_existing_legacy_archive_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'old.bboyproj';raw=record(36)
            project.save_file(f,raw)
            r,meta=project.open_file(f)
            self.assertEqual(r,raw)
    def test_archive_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'x.bboyproj';project.save_file(f,record())
            with self.assertRaises(FileExistsError):project.save_file(f,record())
    def test_app_title_and_old_compiler(self):
        import bboy_firmware14
        self.assertEqual(bboy_firmware14.BASE_ID,'FM-1_773')
        self.assertEqual((bboy_firmware14.NEXT_MIN,bboy_firmware14.NEXT_MAX),(774,774))
        self.assertIn('FM784 Stage M',(Path(__file__).parent/'bboy_companion.py').read_text())
    def test_old_module_compatibility(self):
        self.assertIn('FM-1_778',sync.SUPPORTED)
        self.assertEqual(fx.summary(sync.parse_bbp1(record(36))), 'Legacy song: FX not captured (36-byte mixer section)')

if __name__=='__main__':unittest.main()
