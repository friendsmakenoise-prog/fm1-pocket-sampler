#!/usr/bin/env python3
from pathlib import Path
import ast
import unittest

SRC=Path(__file__).resolve().parents[1]/'hardware/ac791n/tools/build_beta46.py'
S=SRC.read_text()

class TestBuilderStaticContract(unittest.TestCase):
    def test_beta45_is_frozen_dependency(self):
        self.assertIn("original_materialise=b45.materialise_beta45",S)
        self.assertIn("original_materialise() # Full frozen Beta 4.4",S)
        self.assertNotIn('b45.original_materialise=',S)
    def test_source_bank_payload_regression_is_kept(self):
        self.assertIn('validate_beta44_retained_payloads(old,after,drums)',S)
        self.assertIn('validate_beta45_source_bank',S)
        self.assertIn("base.DXBANK['validate_bank_source'](src)",S)
    def test_linked_voice_payload_checks_are_actual_bytes(self):
        self.assertIn('if image.count(vc)!=1:',S)
        self.assertIn('if image.count(item[\'encoded\'])!=1:',S)
    def test_safety_guards(self):
        self.assertIn("MIN_FREE_APP=8192",S)
        self.assertIn('base.base.patch_stock_fwsc(raw,image,PRODUCT)',S)
        self.assertIn("b'usb_update_mode'",S)
        self.assertIn("out.unlink(missing_ok=True)",S)
    def test_original_music_tools_not_rewritten(self):
        self.assertIn('bb_patch_index = (uint8_t)n;',S)
        self.assertIn('BB46_FACTORY_VCED[bb46_factory_index]',S)
        self.assertIn(': BB_DX7_VOICE_BANK[bb_patch_index]',S)
        self.assertIn("b'PITCH TEST'",S)
        self.assertIn('BB46_FACTORY_NAMES[bb46_factory_index]',S)
        self.assertIn('b45.validate_beta45_source_bank',S)
    def test_parsable(self):ast.parse(S)

if __name__=='__main__':unittest.main()
