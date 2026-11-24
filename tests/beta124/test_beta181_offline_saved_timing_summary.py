"""B181: lost success popup recovery never needs a second FM821 backup.

Tests use synthetic local FM821 library with patched strict validator;
the real archive verifier is exercised by the existing B181 bank tests.
"""
from __future__ import annotations
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta179_fm821_readonly_backup as b179
import beta181_fm821_readonly_saved_timing_summary as summary

class B181OfflineTimingTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/"B181 timed Backup"
        self.root.mkdir()
        (self.root/b179.MARKER).write_text(json.dumps({
            "schema":b179.LIBRARY_SCHEMA,"device_identity":b179.IDENTITY}))
        self.folder=self.root/"profiles/Main/snapshots/20261124T150000000000Z"
        self.folder.mkdir(parents=True)

    def verified(self):
        names=("sample_A","sample_B","sample_C","dx7_bass",
               "drums_BBD1","capture_total_including_double_reads")
        durations=(22.1,22.2,22.3,4.,82.5,153.4)
        return {"performance":{
            "sections":{n:{"elapsed_seconds":s}
                        for n,s in zip(names,durations)},
            "drum_0x05_ack_stats":{
                "mean_reply_wait_ms":5.651,"empty_polls":31710,"retries":0},
            "b181_sample_0x03":{
                "overall":{"mean_read_reply_wait_ms":4.4,
                           "read_replies":14400,
                           "empty_polls":30000,"retries":0}},
        }}

    def test_picks_latest_snapshot_and_delegates_to_strict_B181_verifier(self):
        previous=self.folder.parent/"20261124T140000000000Z"
        previous.mkdir()
        with patch.object(summary.b181,"verify_snapshot",
                          return_value=self.verified()) as checker:
            selected,report=summary.verify_latest(self.root,"Main")
        self.assertEqual(selected,self.folder)
        checker.assert_called_once_with(self.folder)
        self.assertEqual(report,self.verified())

    def test_cli_prints_mean_replies_and_7_sound_file_verification(self):
        with patch.object(summary.b181,"verify_snapshot",
                          return_value=self.verified()),\
             patch("builtins.print") as output:
            rc=summary.main(["--root",str(self.root),"--profile","Main"])
        self.assertEqual(rc,0)
        lines="\n".join(" ".join(map(str,c.args)) for c in output.call_args_list)
        self.assertIn("PASS VERIFIED B181",lines)
        self.assertIn("Sample A: 22.1s",lines)
        self.assertIn("Drum BBD1: 82.5s",lines)
        self.assertIn("31710",lines)
        self.assertIn("14400",lines)
        self.assertIn("b180_read_performance.json",lines)

    def test_verification_failure_never_claims_pass_or_edits_data(self):
        before=(self.root/b179.MARKER).read_bytes()
        with patch.object(summary.b181,"verify_snapshot",
                          side_effect=b179.Stop("bad drum CRC")):
            with patch("builtins.print") as output:
                rc=summary.main(["--root",str(self.root)])
        self.assertEqual(rc,1)
        self.assertEqual(before,(self.root/b179.MARKER).read_bytes())
        self.assertFalse(any("PASS VERIFIED" in str(x)
                             for x in output.call_args_list))

    def test_rejects_wrong_backup_library_and_no_snapshots(self):
        (self.root/b179.MARKER).write_text(json.dumps({
            "schema":b179.LIBRARY_SCHEMA,"device_identity":"FM-1_817"}))
        with self.assertRaises(b179.Stop):
            summary.verify_latest(self.root,"Main")

if __name__=="__main__":
    unittest.main()
