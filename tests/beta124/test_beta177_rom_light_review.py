"""B177 ROM-light source/kit/provenance guards — HOST ONLY, NO DEVICE.

The actual 1.12MB B176 native source is owner-supplied on Mac, NOT bundled
with GitHub. Synthetic sources test the same strictly reversible transform.
"""
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch
import hashlib
import re
import sys
import tempfile
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion"),str(ROOT/"hardware/ac791n/tools")]
import beta177_fm821_rom_light_core as rom
import beta177_fm821_rom_light_native_review as b177
import beta177_fm821_export_factory_drum_archive as exporter
import beta170_fm821_restore_lease_native_review as b170

def fake_src():
    arrays=[]
    for i,symbol in enumerate(rom.SYMBOLS):
        arrays.append(
            'static const uint8_t '+symbol+'[2] = {\n'+
            f'    {i}, {i+1},\n'+
            '};\n'+
            '_Static_assert(sizeof('+symbol+') / sizeof('+symbol+
            '[0]) == 2u, "'+symbol+' frame count");\n')
    prefix=('#define BB_SAMPLE_PAD_COUNT 16u\n'+''.join(arrays)+
            'static const uint8_t *BB_SAMPLE_DATA[BB_SAMPLE_PAD_COUNT] = {\n'+
            ''.join('    '+symbol+',\n' for symbol in rom.SYMBOLS)+'};\n'+
            'static const uint32_t BB53_DRUM_RATE[BB_SAMPLE_PAD_COUNT] = {\n'+
            ''.join('    '+str(x)+'u,\n' for x in rom.RATES)+'};\n'+
            'static uint32_t BB_SAMPLE_LENGTH[BB_SAMPLE_PAD_COUNT] = {\n'+
            ''.join('    2u,\n' for _ in rom.SYMBOLS)+'};\n'+
            'static const int16_t BB420_ULAW_DECODE[256] = {\n'+
            ''.join('    '+str(0 if i==127 else i+1)+',\n'
                    for i in range(256))+'};\n'+
            'void start(void){b126_capture_rom();b124_drum_boot_mount();}\n')
    return prefix

@contextmanager
def synthetic():
    original=fake_src()
    hashes=tuple(hashlib.sha256(bytes((i,i+1))).hexdigest()
                 for i in range(16))
    with patch.object(rom,"PARENT_B176_SHA",hashlib.sha256(original.encode()).hexdigest()),\
         patch.object(rom,"LENGTHS",(2,)*16),\
         patch.object(rom,"SAMPLE_SHA",hashes):
        yield original

class B177RomLightTests(unittest.TestCase):
    def test_authentic_owner_B176_source_pins_and_geometry(self):
        self.assertEqual(sum(rom.LENGTHS),188498)
        self.assertEqual(len(rom.SAMPLE_SHA),16)
        self.assertEqual(len(set(rom.SAMPLE_SHA)),16)
        self.assertEqual(rom.PARENT_B176_SHA,
                         'b3203dd6533f37059a6b08455bc0a308867ce9346312125c568c6abdc3d2e8e5')
        self.assertEqual(tuple(sorted(rom.KEY_TO_VOICE)),tuple(range(16)))
        self.assertEqual(rom.KEY_TO_VOICE[0],7)

    def test_reversible_transform_removes_all_rom_bytes_and_safe_fallback(self):
        with synthetic() as original:
            self.assertEqual(rom.scan(original).pad_count,16)
            changed=rom.transform(original)
            self.assertEqual(rom.restore(changed,original),original)
            self.assertEqual(changed.count(rom.MARK),1)
            self.assertEqual(changed.count('bb177_silent_sample[2]'),1)
            self.assertEqual(changed.count('#define BB_DRUM_'),16)
            self.assertNotIn('static const uint8_t BB_DRUM_RIM[2]',changed)
            self.assertEqual(rom.nums(rom.LENGTH_TABLE.search(changed).group('body')),(2,)*16)
            with self.assertRaisesRegex(rom.Stop,'not exactly'):
                rom.restore(changed+'/* unauthorised edit */',original)

    def test_corrupt_drums_or_pointer_map_stop_before_any_output(self):
        with synthetic() as original:
            for bad in (
                original.replace('    2, 3,\n','    2, 9,\n',1),
                original.replace('    BB_DRUM_KICK,\n','    BB_DRUM_RIM,\n',1),
                original.replace('b124_drum_boot_mount();','',1),
                original.replace('    2u,\n','    3u,\n',1),
            ):
                with self.subTest(which=hashlib.sha256(bad.encode()).hexdigest()[:8]):
                    with self.assertRaises(rom.Stop):
                        rom.transform(bad,native_pin=False)

    def test_silent_ulaw_zero_and_bad_nonzero_lookup_fail(self):
        with synthetic() as original:
            self.assertEqual(rom.scan(original).pad_count,16)
            bad=original.replace('    0,\n    129,\n','    5,\n    129,\n',1)
            self.assertNotEqual(original,bad)
            with self.assertRaisesRegex(rom.Stop,'neutral u-law'):
                rom.scan(bad,native_pin=False)

    def test_builder_reviews_only_and_existing_memory_limits(self):
        self.assertEqual((b170.MIN_BANK_GAP,b170.MIN_STATIC_RAM),(4096,3072))
        s=(ROOT/"scripts/beta177_fm821_rom_light_native_review.py").read_text()
        executable=s.split("def configure():",1)[1]
        self.assertIn("b170.build(link=a.link_review)",executable)
        self.assertIn('"flash_approved":False',executable)
        self.assertIn('"fwsc_generated":False',executable)
        self.assertIn('"original_BBD1_bootloader_app_CRC_powerloss_safe":False',
                      executable)
        for forbidden in ("mido.open_output(","fl_erase(","flash_device(",
                          "fw.rewrap(","M-UPGRADE("):
            self.assertNotIn(forbidden,executable)

    def test_owner_factory_export_requires_original_b176_four_file_archive(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.zip"
            out=Path(d)/"factory.bbdk"
            with zipfile.ZipFile(p,'w') as z:
                z.writestr(exporter.EXACT_SOURCE_NAME,b'bad data')
            with self.assertRaises((rom.Stop,ValueError)):
                exporter.export(p,out)
            self.assertFalse(out.exists())
        self.assertIn("factory_kit_from_source",
            (ROOT/"scripts/beta177_fm821_export_factory_drum_archive.py").read_text())

if __name__=="__main__":
    unittest.main()
