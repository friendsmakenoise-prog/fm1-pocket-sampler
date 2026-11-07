"""Regression: independent FM813 preflight must accept legitimate C asserts.

BB_DRUM_KICK[ appears twice in genuine source: once in its declaration
and once in _Static_assert(sizeof(BB_DRUM_KICK[0])). A substring-count
gate incorrectly refused a valid, fully-packaged FM813 candidate.
Tests use canonical repository drum arrays; no FWSC/device access.
"""
from __future__ import annotations
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import bboy_beta124_drum_bank as drums

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=mod
    spec.loader.exec_module(mod)
    return mod

review=load("b124_independent_guard",ROOT/"scripts/beta124_fm813_independent_preflight.py")
builder=load("b124_owner_link_source",ROOT/"scripts/beta124_fm813_readonly_drum_bridge.py")
EXPECTED=tuple(zip(drums.SOURCE_SYMBOLS,drums.ORIGINAL_LENGTHS))

def authentic_transformed_source():
    ref=(ROOT/"hardware/ac791n/reference/FM793_verified_source.c").read_text()
    recovery="    if (boot_recovery_requested())\n        recovery_loop();"
    guard="    if (flash_ok) { fl_plain_window_init(); bk9_check_slots_before_audio(); }"
    if ref.count(recovery)!=1:
        raise RuntimeError("pinned ROM reference startup drift")
    ref=ref.replace(recovery,recovery+"\n\n"+guard,1)
    ref+=(
       '\nvoid test_services(void){\n'
       '    bk11k_boot_mount();\n'
       '    b123_sync_bass_labels();\n'
       '    bk11j_usb_service();\n'
       '}\n'
       '#include "beta101_abc_swap_service.c"\n'
       '#include "stagebe_bbu_flash_adapter.c"\n')
    return builder.transform(ref).encode("utf-8")

class FM813IndependentSourceContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=authentic_transformed_source()

    def test_real_drums_have_declaration_and_static_assert(self):
        # This failed preflight before fix: a legitimate C array reference
        # in sizeof() was accidentally counted as a second declaration.
        self.assertEqual(self.source.count(b"BB_DRUM_KICK["),2)
        self.assertTrue(review.verify_original_drum_declarations(self.source,EXPECTED))

    def test_all_sixteen_are_required_not_just_kick(self):
        for symbol,length in EXPECTED:
            needle=("static const uint8_t "+symbol+"["+str(length)+"]").encode()
            self.assertEqual(self.source.count(needle),1,symbol)
            altered=self.source.replace(needle,b"static const uint8_t BROKEN_DRUM["+str(length).encode()+b"]",1)
            with self.assertRaisesRegex(RuntimeError,"declaration absent/duplicated"):
                review.verify_original_drum_declarations(altered,EXPECTED)

    def test_reject_duplicate_and_wrong_declared_lengths(self):
        needle=b"static const uint8_t BB_DRUM_KICK[5122]"
        self.assertEqual(self.source.count(needle),1)
        duplicate=b"static const uint8_t BB_DRUM_KICK[5122] = {\n    0,\n};\n"
        altered=self.source.replace(needle,duplicate+needle,1)
        with self.assertRaisesRegex(RuntimeError,"declaration absent/duplicated"):
            review.verify_original_drum_declarations(altered,EXPECTED)
        altered=self.source.replace(needle,b"static const uint8_t BB_DRUM_KICK[5123]",1)
        with self.assertRaisesRegex(RuntimeError,"declared length changed"):
            review.verify_original_drum_declarations(altered,EXPECTED)

    def test_reject_missing_or_duplicate_bridge_include_and_mount(self):
        include=b'#include "beta124_app_drum_bridge.c"'
        mount=b"b124_drum_boot_mount();"
        for marker in (include,mount):
            self.assertEqual(self.source.count(marker),1)
            with self.assertRaises(RuntimeError):
                review.verify_original_drum_declarations(
                    self.source.replace(marker,b"",1),EXPECTED)
            with self.assertRaises(RuntimeError):
                review.verify_original_drum_declarations(
                    self.source.replace(marker,marker+b"\n"+marker,1),EXPECTED)

    def test_reject_unmodified_rom_only_playback_tables(self):
        self.assertTrue(review.verify_original_drum_declarations(self.source,EXPECTED))
        altered=self.source.replace(
            b"static const uint8_t *BB_SAMPLE_DATA[",
            b"static const uint8_t *const BB_SAMPLE_DATA[",1)
        with self.assertRaisesRegex(RuntimeError,"pointer/length"):
            review.verify_original_drum_declarations(altered,EXPECTED)
        altered=self.source.replace(
            b"static uint32_t BB_SAMPLE_LENGTH[",
            b"static const uint32_t BB_SAMPLE_LENGTH[",1)
        with self.assertRaisesRegex(RuntimeError,"pointer/length"):
            review.verify_original_drum_declarations(altered,EXPECTED)

if __name__=="__main__":
    unittest.main()
