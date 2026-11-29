"""Verified export of complete project for guarded initial bank provisioning."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import beta190_export_provisioning_sources as e
import test_beta180_fm821_speed_profile as fixture
from test_beta137_future_project_backup import valid_record
import bboy_beta183_complete_capture as cap

class Export(unittest.TestCase):
    def test_export_exact_payloads(self):
        fixture.B180PerfReviewTests.setUpClass()
        f=fixture.B180PerfReviewTests()
        record,bank=valid_record()
        with TemporaryDirectory() as td, patch.object(cap.archive.bass,"inspect_bank",
                    return_value={"dx7_voices":50,"bass_voices":10}):
            root=Path(td);project=root/"Source.bboyproj"
            cap.capture(project,"in","out",read_song=lambda *a:(record,bank),
                        read_sounds=lambda *a:f.profiled(),identity=lambda *a:"FM-1_821")
            original=project.read_bytes()
            output=e.export(project,root)
            self.assertEqual(project.read_bytes(),original)
            self.assertEqual(e.full.legacy.open_file(output/"Song.bboyproj")[0],record)
            self.assertEqual(set(p.name for p in output.iterdir()),set(e.four.FILES)|{"manifest.json","Song.bboyproj"})
            self.assertTrue(e.four.verify_archive(output)["all_source_hashes_verified"])
            with self.assertRaises(Exception):e.export(root/"missing.bboyproj",root)
if __name__=="__main__":unittest.main()
