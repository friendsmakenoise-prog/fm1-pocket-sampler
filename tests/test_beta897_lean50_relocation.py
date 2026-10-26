"""Self-contained regression tests for the *scoped* Lean50-only relocation exception."""
import hashlib, importlib.util, types, unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
MODULE=ROOT/'hardware/ac791n/tools/beta897_lean50_relocation.py'
spec=importlib.util.spec_from_file_location('beta897_relocation_test',MODULE)
rel=importlib.util.module_from_spec(spec);spec.loader.exec_module(rel)
REF_OFF=0x48887

def need(ok,msg):
    if not ok:raise ValueError(msg)

def historical_carry():
    offset=0x460a7
    need(abs(offset-REF_OFF)<=4096,'ROM bank moved unexpectedly far relative to 773')
    return offset

class FakeCarry:
    REF_OFF=REF_OFF
    SIZE=230400
    OLD_BANK_SHA=''
    SOURCE_ID='FM-1_785'
    def __init__(self,bank):
        self.bank=bank
        self.OLD_BANK_SHA=hashlib.sha256(bank).hexdigest()
    def parse(self,data,source):
        if source!=self.SOURCE_ID:raise ValueError('bad identity')
        return ({},{},{},data)

class RelocationTests(unittest.TestCase):
    def test_provenance_and_geometry_pinned(self):
        self.assertEqual(rel.KNOWN_PREBANK_SHA,'384f3bd56378d48e522e8bf549f25b8aeaad5d8527be9504172f6c78ef0b67d2')
        self.assertEqual(rel.KNOWN_OFFSET,0x460a7)
        self.assertEqual(rel.PINNED_RELOCATION,10208)
        self.assertEqual(rel.EXPECTED_LEGACY_BANK_SHA,'d8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4')

    def test_original_still_rejects_but_scoped_clone_accepts(self):
        with self.assertRaisesRegex(ValueError,'ROM bank moved unexpectedly'):historical_carry()
        cloned=rel.relocated_carry_function(historical_carry)
        self.assertEqual(cloned(),rel.KNOWN_OFFSET)
        with self.assertRaisesRegex(ValueError,'ROM bank moved unexpectedly'):historical_carry()
        self.assertEqual(historical_carry.__code__.co_consts.count(4096),1)

    def test_scoped_wrapper_restored_in_finally(self):
        builder=(ROOT/'hardware/ac791n/tools/build_beta897_lean50.py').read_text()
        self.assertIn('original_move_bank=b871.move_bank',builder)
        self.assertIn('b871.move_bank=relocation.bound_move_bank(original_move_bank)',builder)
        self.assertIn('b871.move_bank=original_move_bank',builder)
        self.assertLess(builder.index('b871.move_bank=relocation.bound_move_bank('),builder.index('        base.build()'))
        self.assertGreater(builder.index('b871.move_bank=original_move_bank'),builder.index('    finally:'))

    def test_only_pinned_binary_allowed_and_full_bank_checked(self):
        bank=bytes(range(64))+b'Q'*(230400-64)
        buf=bytearray([0]* (rel.KNOWN_OFFSET+230400+64))
        buf[rel.KNOWN_OFFSET:rel.KNOWN_OFFSET+230400]=bank
        compiled=bytes(buf)
        signature=bank[:64]
        carry=FakeCarry(bank)
        with patch.object(rel,'KNOWN_PREBANK_SHA',rel.sha(compiled)),patch.object(rel,'EXPECTED_LEGACY_BANK_SHA',rel.sha(bank)):
            rel.validate_compiled(compiled,signature,carry)
            modified=bytearray(compiled);modified[0]^=1
            with self.assertRaisesRegex(RuntimeError,'unreviewed compiled'):rel.validate_compiled(bytes(modified),signature,carry)
            with self.assertRaisesRegex(RuntimeError,'fingerprint'):rel.validate_compiled(compiled,b'too short',carry)
            missing=bytearray(compiled);missing[rel.KNOWN_OFFSET]^=1
            with patch.object(rel,'KNOWN_PREBANK_SHA',rel.sha(bytes(missing))):
                with self.assertRaisesRegex(RuntimeError,'sample signature'):rel.validate_compiled(bytes(missing),signature,carry)
            damaged=bytearray(compiled);damaged[rel.KNOWN_OFFSET+800]^=1
            with patch.object(rel,'KNOWN_PREBANK_SHA',rel.sha(bytes(damaged))):
                with self.assertRaisesRegex(RuntimeError,'bank differs'):rel.validate_compiled(bytes(damaged),signature,carry)

    def test_no_edit_to_historical_carry_source(self):
        patch_files={str(x.relative_to(ROOT)) for x in ROOT.rglob('*') if x.is_file()}
        self.assertNotIn('hardware/ac791n/tools/beta871_sample_carry.py',patch_files)
        self.assertNotIn('hardware/ac791n/tools/build_beta871_comp_punch.py',patch_files)

if __name__=='__main__':unittest.main()
