"""Injected reader tests, no hardware."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"companion")]
import bboy_beta183_complete_capture as cap
import test_beta180_fm821_speed_profile as fixture
from test_beta137_future_project_backup import valid_record

class CaptureTests(unittest.TestCase):
    def test_complete_session_and_changed_song_refusal(self):
        fixture.B180PerfReviewTests.setUpClass()
        old=fixture.B180PerfReviewTests()
        rec,bank=valid_record()
        calls=[]
        def identity(*args):calls.append("id");return "FM-1_821"
        def song(*args):calls.append("song");return rec,bank
        def sounds(*args):calls.append("sounds");return old.profiled()
        with TemporaryDirectory() as td, patch.object(cap.archive.bass,"inspect_bank",
                 return_value={"dx7_voices":50,"bass_voices":10}):
            dst=Path(td)/"new.bboyproj"
            result=cap.capture(dst,"in","out",read_song=song,read_sounds=sounds,identity=identity)
            self.assertEqual(calls,["id","song","sounds","song","id"])
            self.assertEqual(result["pairing_provenance"],cap.full.CAPTURE_PROVENANCE)
            self.assertFalse(result["joint_live_capture_verified"])
            self.assertEqual(cap.full.verify(dst),result)
            other=Path(td)/"bad.bboyproj"
            from unittest.mock import Mock
            reader=Mock(side_effect=[(rec,bank),(rec+b"x",bank)])
            with self.assertRaisesRegex(ValueError,"changed"):
                cap.capture(other,"in","out",read_song=reader,read_sounds=sounds,identity=identity)
            self.assertFalse(other.exists())
    def test_wrong_firmware_stops_before_any_reader(self):
        from unittest.mock import Mock
        read=Mock()
        with TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError,"FM821"):
                cap.capture(Path(td)/"new.bboyproj","i","o",read_song=read,
                            read_sounds=read,identity=lambda *a:"FM-1_820")
            read.assert_not_called()
if __name__=="__main__":unittest.main()
