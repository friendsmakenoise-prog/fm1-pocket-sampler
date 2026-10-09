#!/usr/bin/env python3
from __future__ import annotations
import importlib.util
from pathlib import Path
import hashlib
import unittest

ROOT=Path(__file__).resolve().parents[1]
p=ROOT/'hardware/ac791n/tools/factory46_bank.py'
spec=importlib.util.spec_from_file_location('factory46',p)
assert spec and spec.loader
factory=importlib.util.module_from_spec(spec)
spec.loader.exec_module(factory)

class TestFactory(unittest.TestCase):
    def test_exact_8_voices(self):
        v=factory.validated_voices()
        self.assertEqual(len(v),8)
        self.assertTrue(all(len(x)==155 for x in v))
        self.assertEqual(v[0][145:155],b'PIANO 1   ')
        self.assertEqual(v[6][145:155],b'BASS 1    ')

    def test_packed_reference_snapshot(self):
        whole=b''.join(factory.packed_voices())
        self.assertEqual(len(whole),1024)
        self.assertEqual(hashlib.sha256(whole).hexdigest(),
                         '2509f6feee3397d65ebdcb7835155f31ee93815c1f271eb1389a86d647cadb4a')

    def test_all_8_exact_vmem_roundtrip(self):
        for packed in factory.packed_voices():
            vc=factory.unpack_vmem_voice(packed)
            self.assertEqual(factory.pack_vced_voice(vc),packed)

    def test_all_8_voice_names(self):
        for v,n in zip(factory.validated_voices(),factory.EXPECTED_NAMES):
            self.assertEqual(v[145:155].decode('ascii').strip(),n)

    def test_c_array_and_names(self):
        s=factory.c_bank()
        self.assertIn('BB46_FACTORY_VCED[8][155]',s)
        self.assertIn('BB46_FACTORY_NAMES[8]',s)
        self.assertEqual(s.count('/* 0'),8) # 0xx original slot, including 032-035

    def test_invalid_length_refused(self):
        with self.assertRaises(ValueError):factory.unpack_vmem_voice(b'0'*127)
        with self.assertRaises(ValueError):factory.pack_vced_voice(b'0'*154)

if __name__=='__main__':unittest.main()
