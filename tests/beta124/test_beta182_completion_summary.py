"""B182 final saved popup regression against owner's original signed B181.

B182 must show the already VERIFIED archive's timings even when the
inherited B181 1.3.14 has no REPORT_FILE attribute. No Tk window/device.
"""
from __future__ import annotations
from pathlib import Path
import queue
from types import SimpleNamespace
from unittest.mock import patch
import sys
import time
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/"companion"),str(ROOT/"scripts")]
import bboy_beta182_fm821_drum_readonly as backend
import bboy_beta181_fm821_abc_readonly as signed_parent
import bboy_beta180_fm821_speed_profile as b180
import bboy_beta182_fm821_backup_ui as gui

class Status:
    def __init__(self):self.value=""
    def set(self,value):self.value=value

class Button:
    def __init__(self):self.state=None
    def configure(self,**props):self.state=props.get("state")

class Root:
    def __init__(self):self.calls=[]
    def after(self,ms,callback):self.calls.append((ms,callback))

class B182CompletionTests(unittest.TestCase):
    def panel(self):
        obj=gui.RecoveryPanel.__new__(gui.RecoveryPanel)
        obj.fm821_events=queue.Queue()
        obj.fm821_busy=True
        obj.fm821_started=time.monotonic()-130
        obj.fm821_status=Status()
        obj.fm821_buttons=[Button(),Button(),Button()]
        obj.root=Root()
        obj.companion=SimpleNamespace(bank_transfer=SimpleNamespace(
            running=True,_busy_buttons=[Button()]))
        return obj

    def perf(self):
        names=("sample_A","sample_B","sample_C","dx7_bass",
               "drums_BBD1","capture_total_including_double_reads")
        nums=(26.1,26.2,26.,3.9,54.6,136.9)
        return {"sections":{
                    name:{"elapsed_seconds":n}
                    for name,n in zip(names,nums)},
                "drum_0x05_ack_stats":{
                    "mean_reply_wait_ms":3.6,"empty_polls":35000,
                    "retries":0},
                "b181_sample_0x03":{
                    "overall":{"mean_read_reply_wait_ms":5.336}}
                }

    def test_timing_filename_stable_from_B180_not_old_signed_B181(self):
        self.assertEqual(backend.REPORT_FILE,b180.REPORT_FILE)
        self.assertEqual(backend.REPORT_FILE,"b180_read_performance.json")
        with patch.dict(signed_parent.__dict__,{},clear=False):
            del signed_parent.__dict__["REPORT_FILE"]
            try:
                self.assertEqual(backend.REPORT_FILE,
                                 "b180_read_performance.json")
            finally:
                signed_parent.REPORT_FILE=b180.REPORT_FILE

    def test_61_of_61_then_saved_shows_final_1ms_drum_summary(self):
        obj=self.panel()
        obj.fm821_events.put(("progress",("Readback verified",61,61)))
        dest=Path("/tmp/MAIN-B182/snapshots/20261124T205000000000Z")
        obj.fm821_events.put(("saved",(dest,{"performance":self.perf()})))
        with patch.object(gui.messagebox,"showinfo") as success,\
             patch.object(gui.messagebox,"showerror") as failure:
            obj.fm821_poll()
        success.assert_called_once()
        failure.assert_not_called()
        subject,content=success.call_args.args
        self.assertIn("B182 verified",subject)
        for s in ("Sample A: 26.1s","B: 26.2s","C: 26.0s",
                  "Drum BBD1: 54.6s","Capture total: 136.9s",
                  "Drum empty polls: 35000 | retries: 0",
                  "Mean A/B/C reply wait: 5.336 ms",
                  "b180_read_performance.json"):
            self.assertIn(s,content)
        self.assertIn("VERIFIED B182",obj.fm821_status.value)
        self.assertFalse(obj.fm821_busy)
        self.assertFalse(obj.companion.bank_transfer.running)
        self.assertEqual(len(obj.root.calls),1)
        self.assertTrue(all(b.state=="normal" for b in obj.fm821_buttons))

    def test_invalid_popup_does_not_silently_stop_event_loop(self):
        obj=self.panel()
        obj.fm821_events.put(("saved",(
            Path("/tmp/B182-example"),{"performance":{"sections":{}}})))
        with patch.object(gui.messagebox,"showinfo") as good,\
             patch.object(gui.messagebox,"showerror") as error:
            obj.fm821_poll()
        good.assert_not_called()
        error.assert_called_once()
        self.assertIn("completion display failed",obj.fm821_status.value)
        self.assertEqual(len(obj.root.calls),1)

if __name__=="__main__":
    unittest.main()
