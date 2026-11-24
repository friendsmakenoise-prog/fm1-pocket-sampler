"""B181: prevent lost success dialog after successful FM821 sound bank backup.

This is the regression for the owner's real Mac screenshot: final progress
'Readback verified: 61/61' remained because B181 UI used the B180
REPORT_FILE filename from a backend that did not export it. Tests run
without a Tk window or physical device, exercising the actual poll method.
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
import bboy_beta181_fm821_abc_readonly as backend
import bboy_beta180_fm821_speed_profile as prior
import bboy_beta181_fm821_backup_ui as gui

class Status:
    def __init__(self):self.value=""
    def set(self,v):self.value=v

class Button:
    def __init__(self):self.state=None
    def configure(self,**kwargs):self.state=kwargs.get("state")

class Root:
    def __init__(self):self.callbacks=[]
    def after(self,milliseconds,callback):
        self.callbacks.append((milliseconds,callback))

class B181CompletionTests(unittest.TestCase):
    def panel(self):
        p=gui.RecoveryPanel.__new__(gui.RecoveryPanel)
        p.fm821_events=queue.Queue()
        p.fm821_busy=True
        p.fm821_started=time.monotonic()-165
        p.fm821_status=Status()
        p.fm821_buttons=[Button(),Button(),Button()]
        p.root=Root()
        p.companion=SimpleNamespace(bank_transfer=
            SimpleNamespace(running=True,_busy_buttons=[Button()]))
        return p

    def performance(self):
        names=("sample_A","sample_B","sample_C","dx7_bass",
               "drums_BBD1","capture_total_including_double_reads")
        durations=(24.1,24.2,24.3,4.0,82.5,159.1)
        return {
            "sections":{key:{"elapsed_seconds":d}
                        for key,d in zip(names,durations)},
            "drum_0x05_ack_stats":{"mean_reply_wait_ms":5.651},
            "b181_sample_0x03":{
                "overall":{"mean_read_reply_wait_ms":4.12}}
        }

    def test_exact_B180_timing_filename_reexported_for_B181_ui(self):
        self.assertEqual(backend.REPORT_FILE,prior.REPORT_FILE)
        self.assertEqual(backend.REPORT_FILE,"b180_read_performance.json")

    def test_saved_event_after_61_of_61_shows_complete_summary_dialog(self):
        p=self.panel()
        p.fm821_events.put(("progress",("Readback verified",61,61)))
        snapshot=Path("/tmp/B181 timed Backup/profiles/Main/snapshots/20261124T150000000000Z")
        p.fm821_events.put(("saved",(snapshot,{"performance":self.performance()})))
        with patch.object(gui.messagebox,"showinfo") as show,\
             patch.object(gui.messagebox,"showerror") as error:
            p.fm821_poll()
        show.assert_called_once()
        error.assert_not_called()
        subject,msg=show.call_args.args
        self.assertIn("verified read-only backup",subject)
        for text in ("Sample A: 24.1s","B: 24.2s","C: 24.3s",
                     "DX7+Bass: 4.0s","Drum BBD1: 82.5s",
                     "Capture total: 159.1s",
                     "Mean drum reply wait: 5.651 ms",
                     "Mean A/B/C reply wait: 4.12 ms",
                     "b180_read_performance.json"):
            self.assertIn(text,msg)
        self.assertIn("VERIFIED B181 timed FM821",p.fm821_status.value)
        self.assertFalse(p.fm821_busy)
        self.assertFalse(p.companion.bank_transfer.running)
        self.assertTrue(all(x.state=="normal" for x in p.fm821_buttons))
        self.assertEqual(len(p.root.callbacks),1)
        self.assertEqual(p.root.callbacks[0][0],150)

    def test_bad_ui_metrics_show_nonfatal_error_and_keep_polling(self):
        p=self.panel()
        p.fm821_events.put(("progress",("Readback verified",61,61)))
        p.fm821_events.put(("saved",(Path("/tmp/example"),
                                        {"performance":{"sections":{}}})))
        with patch.object(gui.messagebox,"showinfo") as good,\
             patch.object(gui.messagebox,"showerror") as error:
            p.fm821_poll()
        good.assert_not_called()
        error.assert_called_once()
        self.assertIn("completion display failed",p.fm821_status.value)
        self.assertEqual(len(p.root.callbacks),1)
        self.assertFalse(p.fm821_busy)

if __name__=="__main__":
    unittest.main()
