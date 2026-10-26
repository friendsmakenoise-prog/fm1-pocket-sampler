"""Offline FM-1_785 exact-source project sync regression; no device access."""
from __future__ import annotations
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
import zlib
import struct

BASE=Path(__file__).resolve().parent
TOOL=BASE.parent/'scripts/install-companion-lean50-fm785.py'
spec=importlib.util.spec_from_file_location('fm785_companion_installer',TOOL)
installer=importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)
FIX=BASE/'fixtures'/'companion_v1431'

def record(original_id:int,mix_size:int=78):
    # Eight authenticated BBP1 sections; synth layout exactly Stage D _785.
    fx=bytearray(mix_size)
    if mix_size==78:fx[36+36]=120  # LFO rate index 36 relative to 42 new FX bytes
    synth=bytearray(342)
    synth[330]=original_id
    pieces=((1,bytes([1])),(2,bytes([1])),(3,bytes([1])),(4,bytes(synth)),
            (5,bytes(fx)),(6,bytes([120,0])),(7,bytes([1])),(8,bytes([1,0,0,0,0,0,0,0,0,0,0,0])))
    blob=bytearray(56)
    blob[:4]=b'BBP1'
    struct.pack_into('<HH',blob,4,1,56)
    struct.pack_into('<I',blob,12,7)
    struct.pack_into('<H',blob,52,8)
    for tag,payload in pieces:
        blob+=struct.pack('<HH',tag,len(payload))+payload
    struct.pack_into('<I',blob,8,len(blob))
    struct.pack_into('<I',blob,16,zlib.crc32(blob[:16]+b'\0\0\0\0'+blob[20:])&0xffffffff)
    return bytes(blob)

class CompanionLean50Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.changed={}
        for name,transform in installer.PATCHERS.items():
            raw=(FIX/name).read_bytes()
            assert installer.sha(raw)==installer.PINNED[name]
            cls.changed[name]=transform(raw.decode())
        cls.tmp=tempfile.TemporaryDirectory()
        cls.path=Path(cls.tmp.name)
        for name in ('bboy_fxproject_783.py','bboy_projectsync.py','bboy_projectui.py','bboy_projectfile.py','bboy_companion.py'):
            text=cls.changed.get(name)
            if text is None:text=(FIX/name).read_text()
            (cls.path/name).write_text(text)
        sys.path.insert(0,str(cls.path))
        cls.fx=__import__('bboy_fxproject_783')
        cls.sync=__import__('bboy_projectsync')
    @classmethod
    def tearDownClass(cls):
        sys.path.remove(str(cls.path))
        for name in ('bboy_fxproject_783','bboy_projectsync','bboy_projectui','bboy_projectfile'):
            sys.modules.pop(name,None)
        cls.tmp.cleanup()
    def test_exact_source_pins(self):
        for name,expected in installer.PINNED.items():
            self.assertEqual(installer.sha((FIX/name).read_bytes()),expected)
    def test_allowlist_strict(self):
        for n in ('FM-1_783','FM-1_784','FM-1_785'):
            self.assertIn(n,self.fx.FX_FIRMWARES)
        for n in ('FM-1_779','FM-1_780','FM-1_781','FM-1_782','FM-1_786','FM-1_999'):
            self.assertNotIn(n,self.fx.SUPPORTED_FIRMWARE)
    def test_kept_original_preset_117(self):
        rec=record(117)
        parsed=self.sync.parse_bbp1(rec)
        self.assertEqual(parsed['factory_preset_id'],117)
        self.fx.validate_target('FM-1_785',parsed)
        self.assertEqual(rec,record(117),'parser changed record bytes')
    def test_omitted_original_preset_rejected_before_upload(self):
        parsed=self.sync.parse_bbp1(record(50))
        with self.assertRaisesRegex(ValueError,'removed factory preset'):
            self.fx.validate_target('FM-1_785',parsed)
        self.fx.validate_target('FM-1_784',parsed)
    def test_all_50_ids_accepted_and_78_rejected(self):
        for n in range(128):
            parsed=self.sync.parse_bbp1(record(n))
            if n in installer.KEEP:self.fx.validate_target('FM-1_785',parsed)
            else:
                with self.assertRaises(ValueError):self.fx.validate_target('FM-1_785',parsed)
    def test_corrupt_fx_rejected(self):
        rec=bytearray(record(117))
        rec[-1]^=1
        with self.assertRaisesRegex(ValueError,'CRC32'):
            self.sync.parse_bbp1(bytes(rec))
    def test_incorrect_source_fail_closed(self):
        with self.assertRaises(ValueError):installer.patch_fx('unrecognised firmware helper')
        with self.assertRaises(ValueError):installer.patch_sync('unrecognised project sync')
    def test_program_never_calls_device_or_flash(self):
        source=TOOL.read_text()
        for text in ('flash_erase(', 'flash_write(', 'mido.open_input(', 'mido.open_output('):
            self.assertNotIn(text,source)
    def test_existing_destination_protected(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst=Path(tmp)/'keep.app';dst.mkdir()
            with self.assertRaisesRegex(ValueError,'already exists'):
                installer.install(Path(tmp)/'original.app',{},dst)

if __name__=='__main__':unittest.main()
