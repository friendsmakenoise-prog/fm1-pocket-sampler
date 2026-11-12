"""Safety gates for Beta124 1MiB layout classification. Pure host logic."""
from __future__ import annotations
import importlib.util
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[2]
P=ROOT/"scripts/beta124_drum_storage_audit.py"
spec=importlib.util.spec_from_file_location("beta124_storage",P)
storage=importlib.util.module_from_spec(spec)
import sys
sys.modules[spec.name]=storage
spec.loader.exec_module(storage)

class StorageSafety(unittest.TestCase):
    def test_no_approved_56_sectors(self):
        self.assertEqual(storage.ALLOWED_DRUM_RANGES,())
        report=storage.audit()
        self.assertFalse(report["approved_writable_drum_allocation"])
        self.assertEqual(report["proposed_bank_sectors"],56)
        self.assertFalse(report["flash_permission"])

    def test_every_candidate_inside_flash_collides_with_existing_role(self):
        # Scan every possible 4K-aligned start, without reading or writing flash.
        size=storage.TOTAL_BYTES
        for base in range(0,storage.TOTAL_NOR-size+1,storage.SECTOR):
            report=storage.audit(base)
            self.assertTrue(report["candidate"]["overlaps"],hex(base))
            self.assertFalse(report["candidate"]["write_approved"])

    def test_reject_unaligned_and_outside(self):
        for base in (-4096,100,storage.TOTAL_NOR):
            report=storage.audit(base)
            self.assertFalse(report["candidate"]["valid_geometry"])

if __name__=="__main__":unittest.main()
