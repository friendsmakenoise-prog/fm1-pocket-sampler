"""Synthetic complete-project packaging and selective restore preview."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta183_complete_project as full
import bboy_beta179_fm821_readonly_backup as backup
import test_beta180_fm821_speed_profile as fixture
from test_beta137_future_project_backup import valid_record

class CompleteProjectTests(unittest.TestCase):
    def test_roundtrip_selection_and_no_overwrite(self):
        fixture.B180PerfReviewTests.setUpClass()
        old=fixture.B180PerfReviewTests()
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);library=root/"library";library.mkdir()
            project=root/"original.bboyproj";target=root/"complete.bboyproj"
            full.legacy.save_file(project,valid_record()[0])
            original=project.read_bytes()
            with patch.object(backup.bass,"inspect_bank",
                              return_value={"dx7_voices":50,"bass_voices":10}):
                saved=backup.save_snapshot(library,"Fixture",old.profiled())
                source=(saved/"drums.bbd1").read_bytes()
                meta=full.create_from_existing(project,saved,target)
                self.assertEqual(full.verify(target),meta)
                self.assertFalse(meta["joint_live_capture_verified"])
                plan=full.preview_selection(target,["song","sample_A","sample_B","sample_C","dx7_bass"])
                self.assertEqual(plan["preserve_on_device"],["drums"])
                self.assertNotIn("drums",plan["selected_content_hashes"])
                self.assertFalse(plan["physical_restore_authorized"])
                with self.assertRaises(ValueError):full.preview_selection(target,["firmware"])
                with self.assertRaises(ValueError):full.create_from_existing(project,saved,target)
                self.assertEqual(project.read_bytes(),original)
                self.assertEqual((saved/"drums.bbd1").read_bytes(),source)
                with zipfile.ZipFile(target,"a") as z:z.writestr("unexpected.bin",b"x")
                with self.assertRaises(ValueError):full.verify(target)
    def test_missing_archive_refused(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(ValueError):full.verify(Path(td)/"missing.bboyproj")

if __name__=="__main__":unittest.main()
