"""B181 offline B180 drum timing diagnostics; never contact any device."""
from __future__ import annotations
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"scripts")]
import beta181_b180_drum_timing_offline as diagnose

class DrumTimingTests(unittest.TestCase):
    def make(self):
        return {
            "schema":"BBOY-FM821-B180-READONLY-PERFORMANCE-V1",
            "firmware_identity":"FM-1_821","read_only":True,
            "device_modified":False,"physical_double_read_required":True,
            "ROM_light_B177_approved":False,"poll_interval_seconds":.002,
            "sections":{"drums_BBD1":{"elapsed_seconds":82.5}},
            "drum_0x05_ack_stats":{
                "replies":14336,"requested_bytes":458752,
                "empty_polls":16000,"retries":0,
                "observed_reply_wait_seconds":81.007}
        }

    def test_two_pass_56_sector_timing_and_scenarios(self):
        o=diagnose.inspect(self.make())
        self.assertEqual(o["accepted_32byte_read_replies"],14336)
        self.assertEqual(o["original_B180_drum_phase_seconds"],82.5)
        self.assertEqual(o["requested_2ms_idle_sleep_seconds"],32.)
        self.assertEqual(
            o["hypothetical_1ms_poll_reduction_if_poll_count_unchanged_seconds"],
            16.)
        self.assertFalse(o["is_speedup_guarantee"])
        self.assertFalse(o["device_access"])

    def test_rejects_wrong_identity_missing_pass_false_readonly_or_wrong_poll(self):
        for field,value in [
            ("firmware_identity","FM-1_820"),
            ("read_only",False),("device_modified",True),
            ("physical_double_read_required",False),
            ("poll_interval_seconds",.006),
            ("ROM_light_B177_approved",True)]:
            with self.subTest(field=field):
                r=self.make()
                r[field]=value
                with self.assertRaises(diagnose.Stop):
                    diagnose.inspect(r)

    def test_rejects_incomplete_sector_count_and_invented_timing(self):
        for field,value in [("replies",14335),("requested_bytes",229376),
                            ("empty_polls",-1),("retries",20000),
                            ("observed_reply_wait_seconds",-1)]:
            with self.subTest(field=field):
                r=self.make()
                r["drum_0x05_ack_stats"][field]=value
                with self.assertRaises(diagnose.Stop):
                    diagnose.inspect(r)

    def test_read_only_cli_does_not_modify_existing_report(self):
        with TemporaryDirectory() as td:
            path=Path(td)/"b180_read_performance.json"
            path.write_text(json.dumps(self.make()),encoding="utf-8")
            orig=path.read_bytes()
            rc=diagnose.run(["--timing-json",str(path)])
            self.assertEqual(rc,0)
            self.assertEqual(orig,path.read_bytes())

    def test_source_never_connects_to_USB_or_flashes(self):
        code=(ROOT/"scripts/beta181_b180_drum_timing_offline.py").read_text()
        self.assertNotIn("mido.open_output(",code)
        self.assertNotIn("fw.rewrap(",code)
        self.assertNotIn("ota_fwrite(",code)
        self.assertNotIn("mflasher.",code)
        self.assertNotIn("unlink(",code)

if __name__=="__main__":
    unittest.main()
