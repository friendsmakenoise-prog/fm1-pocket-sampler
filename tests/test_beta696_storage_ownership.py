"""Offline-only tests; do not access physical devices or external networks."""
from __future__ import annotations
import importlib.util
from pathlib import Path
import unittest

P=Path(__file__).resolve().parents[1]/'hardware/ac791n/tools/beta696_storage_ownership.py'
spec=importlib.util.spec_from_file_location('beta696_storage_ownership',P)
import sys
module=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=module
spec.loader.exec_module(module)

class Beta696Tests(unittest.TestCase):
    def test_interval_overlap(self):
        a=module.Range('vm',0x97000,0xED000,'stock')
        b=module.Range('ota',0xE0000,0xE5000,'sloop')
        self.assertEqual(module.overlap(a,b),20480)

    def test_disjoint_sample_ota(self):
        _, parts=module.plan_ranges()
        s=next(x for x in parts if 'user samples' in x.name)
        o=next(x for x in parts if 'OTA staging' in x.name)
        self.assertEqual(s.size,245760)
        self.assertEqual(module.overlap(s,o),0)

    def test_settings_overlap_stock_usr(self):
        stock, parts=module.plan_ranges()
        usr=next(x for x in stock if x.name=='Stock USR reservation')
        settings=next(x for x in parts if x.name=='SLOOP settings A/B')
        self.assertEqual(module.overlap(usr,settings),8192)

    def test_half_open_adjacent(self):
        self.assertEqual(module.overlap(module.Range('a',0,3,'a'),module.Range('b',3,5,'b')),0)

    def test_overflow_rejected(self):
        with self.assertRaises(ValueError): module.Range('x',0,0x100001,'x')

    def test_empty_rejected(self):
        with self.assertRaises(ValueError): module.Range('x',4,4,'x')

    def test_parse_hex(self):
        self.assertEqual(module.parse_define('#define SMP_USER_BASE 0xA0000u\n','SMP_USER_BASE'),0xA0000)

    def test_parse_dec(self):
        self.assertEqual(module.parse_define('#define SMP_USER_SLOTS 3\n','SMP_USER_SLOTS'),3)

    def test_duplicate_declaration_rejected(self):
        with self.assertRaises(ValueError):module.parse_define('#define A 1\n#define A 2\n','A')

    def test_nonliteral_declaration_rejected(self):
        with self.assertRaises(ValueError):module.parse_define('#define A (1u<<2)\n','A')

    def test_owner_distinction(self):
        stock,sloop=module.plan_ranges()
        self.assertTrue(all(x.owner=='stock archive' for x in stock))
        self.assertTrue(all('SLOOP' in x.owner or 'B-Boy' in x.owner for x in sloop))

if __name__=='__main__':unittest.main()
