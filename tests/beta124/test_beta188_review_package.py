"""Synthetic layout and identity tests; not owner package or hardware proof."""
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta188_fm822_packed_review_package as b
import test_beta183_provisioning_rehearsal as fixture
class Candidate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):fixture.ProvisioningTests.setUpClass()
    def test_exact_identity_and_bank(self):
        plain=fixture.ProvisioningTests.plain;bank=fixture.ProvisioningTests.bank
        code=fixture.code()
        new=b.splice_candidate(plain,code,bank)
        old=b.p.splice(plain,code,bank)
        self.assertEqual(new[b.p.APP:b.p.APP+len(code)].count(b"FM-1_822"),2)
        self.assertEqual(new[b.p.BANK:],old[b.p.BANK:])
        self.assertEqual(new[:0x4000],old[:0x4000])
        self.assertEqual(new[b.p.BANK:b.p.END],bank)
        b.p.layout(new);b.p.layout(old)
    def test_new_identity_collision(self):
        code=fixture.code();code=code[:60]+b"FM-1_822"+code[68:]
        with self.assertRaises(RuntimeError):
            b.splice_candidate(fixture.ProvisioningTests.plain,code,fixture.ProvisioningTests.bank)
if __name__=="__main__":unittest.main()
