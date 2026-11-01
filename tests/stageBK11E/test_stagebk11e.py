"""BK11E Sysex import, checksum, all 50 VCED native parity (host only)."""
from __future__ import annotations
import importlib.util, pathlib, tempfile, unittest, struct, zlib
HERE=pathlib.Path(__file__).resolve()
ROOT=HERE.parents[2]
SRC=ROOT/'scripts/stagebk11e_dx7_sysex_import.py'
SPEC=importlib.util.spec_from_file_location('bk11e',SRC)
m=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(m)

class BK11E(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ids=bytes(list(range(50))+[255]*78)
        cls.voices=[]
        for i in range(50):
            v=bytearray(128)
            v[118:128]=f'VOICE {i:03d}'.encode().ljust(10,b' ')
            cls.voices.append(bytes(v))
        cls.base=m.image_for(cls.ids,b''.join(cls.voices))
    def test_frame_roundtrip(self):
        f=m.make_frame(self.voices[:32]);self.assertEqual(len(f),4104)
        self.assertEqual(m.parse_stream(f),self.voices[:32])
    def test_two_frames_roundtrip(self):
        x=self.voices+[self.voices[i] for i in range(14)]
        stream=m.make_frame(x[:32])+m.make_frame(x[32:64]);self.assertEqual(len(stream),8208)
        self.assertEqual(m.parse_stream(stream),x)
    def test_header_rejected(self):
        f=bytearray(m.make_frame(self.voices[:32]));f[3]=0x04
        with self.assertRaises(m.Stop):m.parse_stream(bytes(f))
    def test_checksum_rejected(self):
        f=bytearray(m.make_frame(self.voices[:32]));f[-2]^=1
        with self.assertRaises(m.Stop):m.parse_stream(bytes(f))
    def test_non_7bit_rejected(self):
        f=bytearray(m.make_frame(self.voices[:32]));f[200]=0x80
        with self.assertRaises(m.Stop):m.parse_stream(bytes(f))
    def test_odd_stream_rejected(self):
        with self.assertRaises(m.Stop):m.parse_stream(m.make_frame(self.voices[:32])+b'\n')
    def test_three_frames_rejected(self):
        f=m.make_frame(self.voices[:32])
        with self.assertRaises(m.Stop):m.parse_stream(f*3)
    def test_invalid_voice_parameter_rejected(self):
        v=bytearray(self.voices[0]);v[0]=110
        with self.assertRaises(m.Stop):m.validate_dx7_ranges(bytes(v))
    def test_invalid_global_parameter_rejected(self):
        v=bytearray(self.voices[0]);v[110]=255 # packed global eg: b110 > 99
        with self.assertRaises(m.Stop):m.validate_dx7_ranges(bytes(v))
    def test_image_map_and_padding(self):
        ids,packed=m.validate_image(self.base)
        self.assertEqual(ids,self.ids);self.assertEqual(len(packed),6400)
        invalid=bytearray(self.base);invalid[-1]=0
        with self.assertRaises(m.Stop):m.validate_image(bytes(invalid))
    def test_native_parser_parity_synthetic_bank(self):
        # Temporarily replace only module pins for synthetic fixture independent from real user's repo.
        # On actual Mac, require the pinned reader from BK11D FIX2.
        import shutil
        if not (m.READER.is_file() and m.HEADER.is_file() and m.CLI.is_file()): self.skipTest('BK11B source not installed')
        expected=b''.join(m.decode(v) for v in self.voices)
        self.assertEqual(m.native_compare(self.base,expected),m.sha(expected))
    def test_demo_stable(self):
        x=self.voices+[self.voices[i] for i in range(14)]
        f=m.make_frame(x[:32])+m.make_frame(x[32:64])
        self.assertEqual(m.parse_stream(f)[:50],self.voices)
    def test_custom_first_32_while_18_stock_retained(self):
        old=m.PIN_BASE
        try:
            m.PIN_BASE=m.sha(self.base)
            custom=list(self.voices[:32])
            changed=bytearray(custom[0]);changed[118:128]=b'USER PATCH'
            custom[0]=bytes(changed)
            build=m.build(self.base,custom)
            self.assertEqual(build['changes'],[0])
            self.assertEqual(build['imported_count'],32)
            self.assertEqual(build['preserved_stock'],18)
            self.assertEqual(build['image'][192:320],custom[0])
            self.assertEqual(build['image'][192+32*128:6592],self.base[192+32*128:6592])
        finally:
            m.PIN_BASE=old
    def test_demo_keeps_legacy_noncanonical_stock_bytes(self):
        old=m.PIN_BASE
        try:
            noncanonical=list(self.voices)
            item=bytearray(noncanonical[45]);item[0]=127
            noncanonical[45]=bytes(item)
            base=m.image_for(self.ids,b''.join(noncanonical))
            m.PIN_BASE=m.sha(base)
            build=m.build(base,noncanonical+noncanonical[:14],demo=True)
            self.assertEqual(build['image'],base)
        finally:
            m.PIN_BASE=old
    def test_header_collision_detection(self):
        bad=bytearray(self.base);bad[8]^=1
        with self.assertRaises(m.Stop):m.validate_image(bytes(bad))

if __name__=='__main__':unittest.main()
