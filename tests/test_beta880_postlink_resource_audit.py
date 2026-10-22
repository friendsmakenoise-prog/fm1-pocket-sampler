"""FM-1_779 caption/ROM exception regression tests; no device or hardware SDK."""
from __future__ import annotations
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/report-beta880-linked-resources.py'
ns = runpy.run_path(str(SCRIPT), run_name='audit_test')
normalize = ns['apply_historical_caption_fixes']
compare = ns['compare_prebank_to_packed_app']
BANK_OFF = ns['BANK_OFF']
BANK_SIZE = ns['BANK_SIZE']
SLOT = ns['APP_SLOT']
OLD = ns['OLD_CAPTION']
NEW = ns['NEW_CAPTION']
MARKER = ns['SIX_NOTE_MARKER']


def fixture(old=True):
    # Deliberately put display caption after the ROM bank to reproduce the
    # exact prior false stop on the physical Mac firmware.
    image = bytearray(b'\x33' * (SLOT - 16384))
    pos = BANK_OFF + BANK_SIZE + 2048
    image[pos:pos + len(OLD)] = OLD if old else NEW
    image[pos + 256:pos + 256 + len(MARKER)] = MARKER
    for off, prefix in ns['IDENTITY_SITES']:
        image[off-len(prefix):off] = prefix
        image[off:off+8] = ns['SOURCE_ID']
    packed = bytearray(normalize(bytes(image))[0])
    for off, _ in ns['IDENTITY_SITES']:
        packed[off:off+8] = ns['TARGET_ID']
    packed[BANK_OFF:BANK_OFF+BANK_SIZE] = b'\x5A' * BANK_SIZE
    packed += b'\xff' * (SLOT - len(packed))
    return bytes(image), bytes(packed), pos


class PostlinkTests(unittest.TestCase):
    def test_reproduce_old_false_stop_and_fix_it(self):
        image, app, pos = fixture()
        self.assertNotEqual(image[BANK_OFF+BANK_SIZE:], app[BANK_OFF+BANK_SIZE:len(image)])
        self.assertEqual(compare(image, app)['caption_offset'], pos)

    def test_new_caption_variant_supported(self):
        image, app, pos = fixture(old=False)
        self.assertEqual(compare(image, app)['caption_offset'], pos)

    def test_exact_allowlist_only_13_caption_bytes(self):
        image, app, pos = fixture()
        amended, details = normalize(image)
        self.assertEqual([i for i,(a,b) in enumerate(zip(image,amended)) if a!=b],
                         [pos+i for i in range(len(OLD)) if image[pos+i]!=0])
        self.assertEqual(details['caption_bytes_zeroed'], 13)

    def test_other_postbank_change_rejected_with_location(self):
        image, app, pos = fixture()
        corrupt = bytearray(app)
        corrupt[pos+100] ^= 1
        with self.assertRaisesRegex(SystemExit, 'unexpected difference after allowed caption fixes'):
            compare(image, bytes(corrupt))

    def test_other_prebank_change_rejected(self):
        image, app, pos = fixture()
        corrupt = bytearray(app)
        corrupt[1024] ^= 1
        with self.assertRaisesRegex(SystemExit, 'compiled app mismatch before sample bank'):
            compare(image, bytes(corrupt))

    def test_second_caption_or_bad_marker_rejected(self):
        image, app, pos = fixture()
        duplicate = bytearray(image)
        duplicate[100:100+len(OLD)] = OLD
        with self.assertRaisesRegex(SystemExit, 'unexpected linked FM poly caption layout'):
            compare(bytes(duplicate), app)
        bad = bytearray(image)
        q = bad.index(MARKER)
        bad[q:q+len(MARKER)] = b'!'*len(MARKER)
        with self.assertRaisesRegex(SystemExit, 'six-note FM marker'):
            compare(bytes(bad), app)

    def test_nonff_tail_rejected(self):
        image, app, pos = fixture()
        bad = bytearray(app)
        bad[-1] = 0
        with self.assertRaisesRegex(SystemExit, 'non-FF bytes'):
            compare(image, bytes(bad))

    def test_historical_rules_present_and_exact_binary_pins(self):
        src = SCRIPT.read_text()
        self.assertIn("ELF = BUILD / 'bboy_beta43.elf'", src)
        self.assertIn('b04e530342a95fe989c84296a2c472bc84d04b26e3874ec5086a56c34e0b299a',src)
        self.assertIn('98ca2c82ba5af4e4e2d2367a649a52fb511fc61951990087baea1b05448bba62',src)
        self.assertIn('if old_count == 1:',src)
        self.assertIn('out[pos:pos + len(NEW_CAPTION)]',src)
        for banned in ('ota_fwrite', 'fl_erase', 'fl_prog', 'open_midi', 'subprocess.run('):
            self.assertNotIn(banned, src)


if __name__ == '__main__':
    unittest.main()
