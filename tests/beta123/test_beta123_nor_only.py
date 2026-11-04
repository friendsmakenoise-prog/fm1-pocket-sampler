"""Beta 1.2.3 DX7 NOR-only ROM-removal source tests. No compiler or FM-1 needed."""
from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'scripts/beta123_dx7_nor_only.py'
spec = importlib.util.spec_from_file_location('bboy_beta123', SRC)
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


def fake_source():
    # Mimics the exact Lean50 block structure but is deliberately NOT FM811.
    rows = '\n'.join('    {' + ','.join(str(x) for x in range(128)) + '},'
                     for _ in range(50))
    a = (
        '#define BB54_COMPACT_COUNT 50u\n'
        '#include "beta101_abc_swap_service.c"\n'
        'void start(void){bk9_check_slots_before_audio();bk11k_boot_mount();}\n'
        'void service(void){(void)bk11j_usb_service(); '
        '(void)(stagebi_usb_service() && !bbx_receipt_service());}\n'
        + b.ROM_BEGIN + rows + b.ROM_END + '\n'
        'static const uint8_t *bb54_voice_data(void) {\n'
        '    unsigned i=0,op=0;\n'
        '    uint8_t v[155]; const uint8_t *b;\n'
        + b.FALLBACK_BEGIN
        + '    /* Bank selection was validated before audio init. */\n'
        '    if(!bk11h_decode_voice((unsigned)idx+1u,v)){\n'
        '    for(op=0u;op<6u;op++){\n'
        '       v[op]=b[op];\n'
        '    }\n'
        '    for(i=0u;i<10u;i++)v[145u+i]=b[118u+i];\n'
        '    }\n'
        + b.FALLBACK_END + '\n'
        '    return v;\n'
        '}\n'
    )
    return a


class DX7NorOnlyTests(unittest.TestCase):
    def test_pins_match_actual_proven_fm811_package(self):
        self.assertEqual(b.BASE_APP_BYTES, 346992)
        self.assertEqual(b.BASE_SOURCE_SHA,
                         '65266c4c7d6848cc74ddd466b459a75d687ebd9da593fda6f13985565df1d917')
        self.assertEqual(b.BASE_APP_SHA,
                         '2e2a2e640163d476ce96179182ba095a39f4b0b7f5468989e131eb2bf0a140d3')

    def test_fail_closed_if_wrong_source(self):
        with self.assertRaisesRegex(b.Stop, 'NOT the pinned'):
            b.transform(fake_source())

    def test_authenticated_bank_and_selected_decode_replacement(self):
        source = fake_source()
        raw = bytes(range(128))*50
        with patch.object(b, 'BASE_SOURCE_SHA', b.sha(source)), \
             patch.object(b, 'COMPACT_BANK_SHA', b.sha(raw)):
            updated, removed = b.transform(source)
        self.assertEqual(removed, raw)
        self.assertNotIn('BB54_PACKED', updated)
        self.assertNotIn('v[145u+i]=b[118u+i]', updated)
        self.assertIn('if(!bk11h_decode_voice((unsigned)idx+1u,v))', updated)
        self.assertIn('for(i=0u;i<155u;i++)v[i]=0u;', updated)
        self.assertIn('NO DX7 NOR', updated)
        self.assertIn('#include "beta101_abc_swap_service.c"', updated)
        self.assertIn('stagebi_usb_service() && !bbx_receipt_service()', updated)
        self.assertIn('bk11k_boot_mount();', updated)
        self.assertEqual(updated.count(b.MARK), 1)

    def test_reject_reordered_or_corrupted_bank(self):
        src = fake_source()
        with patch.object(b, 'BASE_SOURCE_SHA', b.sha(src)):
            with self.assertRaisesRegex(b.Stop, 'fingerprint'):
                b.transform(src)
        src2 = src.replace('0,1,2,3', '0,1,2,4', 1)
        with patch.object(b, 'BASE_SOURCE_SHA', b.sha(src2)), \
             patch.object(b, 'COMPACT_BANK_SHA', b.sha(bytes(range(128))*50)):
            with self.assertRaisesRegex(b.Stop, 'fingerprint'):
                b.transform(src2)

    def test_reject_missing_fallback_anchor(self):
        src = fake_source().replace('v[145u+i]=b[118u+i];','v[145u+i]=b[119u+i];')
        with patch.object(b, 'BASE_SOURCE_SHA', b.sha(src)), \
             patch.object(b, 'COMPACT_BANK_SHA', b.sha(bytes(range(128))*50)):
            with self.assertRaisesRegex(b.Stop, 'old ROM voice decoder'):
                b.transform(src)

    def test_no_automatic_flash_or_port_access(self):
        source = SRC.read_text()
        for forbidden in ('subprocess.run(', 'mido.open', 'open_output(', 'M-UPGRADE',):
            if forbidden == 'M-UPGRADE':
                self.assertIn('Never connects to MIDI', source)
            else:
                self.assertNotIn(forbidden, source)
        self.assertIn('flash_approved',source)
        self.assertIn('FM-1_812',source)

    def test_repository_baseline_unchanged(self):
        parent = (ROOT/'scripts/beta110_fm811_candidate.py').read_text()
        self.assertIn("NEW = 'FM-1_811'",parent)
        self.assertIn('need(sha(parent)==PIN_FM808',parent)
        self.assertIn('changed[be.CFG:]==plain[be.CFG:]',parent)


if __name__ == '__main__': unittest.main()
