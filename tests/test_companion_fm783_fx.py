"""Offline FM-1_783 Companion FX project compatibility regression checks."""
import hashlib
import importlib.util
from pathlib import Path
import struct
import sys
import unittest
import zlib

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'companion'))
import bboy_fxproject_783 as fx


def record(fx_bytes=78,section_count=8,feedback=70):
    # Canonical tag order with a minimal valid ARP section. Not a playable song;
    # tests only the BBP1 container and FX inspector, NEVER USB or hardware.
    mix=bytearray(36 if fx_bytes==36 else 78)
    if fx_bytes==78:
        extra=bytearray(42)
        extra[30]=2  # delay mode index
        extra[31]=feedback
        extra[34]=0  # duck source
        extra[35]=120 # release
        extra[36]=40 # compressor/shape min guarded in hardware
        extra[37]=1
        mix[36:]=extra
    payloads=[(1,b'\0'),(2,b'\0'),(3,b'\0'),(4,b'\0'),(5,bytes(mix)),(6,b'\0'),(7,b'\0')]
    if section_count==8:
        # valid ARP empty footer: v1 + fm=0 bass=0 + count + 6 interval zeros
        payloads.append((8,bytes([1])+struct.pack('<HH',0,0)+bytes([0])+bytes(6)))
    body=b''.join(struct.pack('<HH',tag,len(chunk))+chunk for tag,chunk in payloads)
    header=bytearray(56)
    header[:4]=b'BBP1'
    struct.pack_into('<HHIII',header,4,1,56,56+len(body),1,0)
    header[20:52]=b'Q'*32
    struct.pack_into('<H',header,52,len(payloads))
    raw=header+body
    struct.pack_into('<I',raw,16,zlib.crc32(raw)&0xffffffff)
    return bytes(raw),[x[0] for x in payloads]


class FXCompatibilityTests(unittest.TestCase):
    def test_fx_tag_full_is_detected_without_rewriting_record(self):
        song,tags=record()
        original=hashlib.sha256(song).hexdigest()
        info=fx.inspect_record(song,tags)
        self.assertTrue(info['fx_included'])
        self.assertEqual(info['fx_section_bytes'],78)
        self.assertEqual(info['delay_feedback_percent'],70)
        self.assertEqual(hashlib.sha256(song).hexdigest(),original)

    def test_legacy_tag_is_distinct_and_accepted_on_783(self):
        song,tags=record(36,7)
        parsed={'sections':tags,**fx.inspect_record(song,tags)}
        self.assertFalse(parsed['fx_included'])
        self.assertEqual(parsed['fx_section_bytes'],36)
        fx.validate_target('FM-1_783',parsed)
        fx.validate_target('FM-1_751',parsed)

    def test_fx_complete_rejected_on_old_firmware_before_begin(self):
        song,tags=record()
        parsed={'sections':tags,**fx.inspect_record(song,tags)}
        for version in ('FM-1_751','FM-1_752','FM-1_781','FM-1_782','FM-1_784'):
            with self.subTest(version=version),self.assertRaises(ValueError):
                fx.validate_target(version,parsed)
        fx.validate_target('FM-1_783',parsed)

    def test_old_751_rejects_eight_section_song_even_without_fx(self):
        song,tags=record(36,8)
        parsed={'sections':tags,**fx.inspect_record(song,tags)}
        with self.assertRaisesRegex(ValueError,'8-section'):
            fx.validate_target('FM-1_751',parsed)
        fx.validate_target('FM-1_752',parsed)

    def test_reject_unsupported_section_lengths(self):
        for n in (0,35,37,77,79):
            with self.subTest(n=n),self.assertRaises(ValueError):
                fx.validate_mix(bytes(n))

    def test_reject_out_of_range_delay_feedback(self):
        song,tags=record(feedback=79)
        with self.assertRaisesRegex(ValueError,'delay/compressor'):
            fx.inspect_record(song,tags)

    def test_reject_out_of_range_signed_filter(self):
        song,tags=record()
        data=bytearray(song)
        pos=data.index(bytes(78)) if False else None
        # Modify 1st FX byte of tag5 by using strict tag offsets.
        at=56
        for tag in tags:
            tag2,n=struct.unpack_from('<HH',data,at);at+=4
            if tag2==5:break
            at+=n
        data[at+36]=0x80 # -128 invalid
        with self.assertRaisesRegex(ValueError,'filter'):
            fx.inspect_record(bytes(data),tags)

    def test_bad_section_order_is_rejected(self):
        song,tags=record()
        tags[4]=99
        with self.assertRaises(ValueError):fx.inspect_record(song,tags)

    def test_cap_and_firmware_allowlist(self):
        self.assertEqual(fx.SUPPORTED_FIRMWARE,('FM-1_751','FM-1_752','FM-1_783'))
        self.assertEqual(fx.LEGACY_MIX_BYTES+fx.NEW_FX_BYTES,fx.FULL_MIX_BYTES)

    def test_summary_is_truthful(self):
        song,tags=record()
        self.assertIn('FX captured',fx.summary(fx.inspect_record(song,tags)))
        legacy,legacy_tags=record(36,8)
        self.assertIn('not captured',fx.summary(fx.inspect_record(legacy,legacy_tags)))

if __name__=='__main__':unittest.main()
