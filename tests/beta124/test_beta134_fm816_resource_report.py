"""Offline FM816 resource budget: source of truth and NO ownership guess."""
from __future__ import annotations
import sys
from pathlib import Path
import tempfile
import json
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import beta134_fm816_resource_report as report

class FM816Resources(unittest.TestCase):
    def test_last_known_link_is_exact_and_no_new_storage_granted(self):
        result=report.audit()
        self.assertEqual(result["native_linked_app_bytes"],345424)
        self.assertEqual(result["app_to_BBD1_gap_bytes"],6544)
        self.assertEqual(result["incremental_linked_code_above_required_gap_bytes"],2448)
        self.assertEqual(result["static_ram_remaining_bytes"],3504)
        self.assertEqual(result["ram_margin_above_minimum_bytes"],432)
        self.assertAlmostEqual(result["ABC_per_slot_seconds"],5.333333333333)
        self.assertEqual(result["BB_Drum_bank_bytes"],229376)
        self.assertEqual(result["new_verified_general_audio_storage_bytes"],0)
        self.assertEqual(result["new_verified_multi_project_storage_bytes"],0)
        self.assertFalse(result["device_access"])
        self.assertFalse(result["physical_writes"])
        regions=result["regions"]
        self.assertEqual(sum(x["bytes"] for x in regions),1048576)
        self.assertEqual(sum(x["sectors"] for x in regions),256)
        self.assertTrue(all(x["new_arbitrary_writes_approved"] is False
                            for x in regions))
        self.assertEqual(regions[-1]["bytes"],151552)

    def test_report_only_accepts_consistent_linked_fm816_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            dest=Path(d)/"Beta126_FM816_Experimental_Drum_Writer_Review.json"
            meta={"firmware_identity":"FM-1_816",
                  "flash_approved":False,
                  "device_access":False,
                  "native_app_bytes":345424,
                  "ram_remaining":3504,
                  "firmware_app_gap_bytes":6544}
            dest.write_text(json.dumps(meta))
            result=report.audit_local_report(dest)
            self.assertEqual(result["app_to_BBD1_gap_bytes"],6544)
            self.assertEqual(result["ram_margin_above_minimum_bytes"],432)
            altered=dict(meta,firmware_app_gap_bytes=999)
            dest.write_text(json.dumps(altered))
            with self.assertRaisesRegex(report.Stop,"gap"):
                report.audit_local_report(dest)
            altered=dict(meta,firmware_identity="FM-1_814")
            dest.write_text(json.dumps(altered))
            with self.assertRaisesRegex(report.Stop,"unrecognised"):
                report.audit_local_report(dest)
            altered=dict(meta,flash_approved=True)
            dest.write_text(json.dumps(altered))
            with self.assertRaisesRegex(report.Stop,"unrecognised"):
                report.audit_local_report(dest)

    def test_growth_beyond_guard_not_marked_safe(self):
        output=report.audit(linked=349000,ram_free=3000)
        self.assertFalse(output["has_required_code_gap"])
        self.assertFalse(output["has_required_ram_margin"])
        self.assertEqual(output["incremental_linked_code_above_required_gap_bytes"],0)
        self.assertEqual(output["ram_margin_above_minimum_bytes"],0)

if __name__=="__main__":
    unittest.main()
