"""B182 REVIEW ONLY: optional speed-profiled, READ-only backup in COMPLETE Companion.

Inherits the full working B179 -> Quick Compare -> Portable -> Restore UI.
Does not touch the old FM821 backend, writers, project editor or archives.
No firmware install; physical speed benefit must be measured with the owner.
"""
from __future__ import annotations
import queue
import threading
import time
import tkinter as tk
from tkinter import messagebox

import bboy_beta181_fm821_backup_ui as previous
import bboy_beta182_fm821_drum_readonly as profile

class RecoveryPanel(previous.RecoveryPanel):
    def __init__(self,book,companion,navigate):
        super().__init__(book,companion,navigate)
        self.fm821_started=None
        self.fm821_buttons[1].configure(
            text="B182 timed 1ms DRUM backup — READ ONLY")
        self.fm821_status.set(
            "B182 review: 0x05 drums: 1 ms READ-only idle polling; B181 A/B/C 2 ms kept. Still 2 complete passes. "
            "No extra firmware opcodes, no write authorisation.")

    def fm821_back_up(self):
        """Override only FM821 READ button; every inherited workflow remains."""
        if self.fm821_busy or getattr(self,"backup_busy",False) or \
           getattr(self,"restore_busy",False):
            return
        try:
            root,_=previous.previous.previous.fm821._folder(self.fm821_root.get())
            name=self.fm821_name.get()
            previous.previous.previous.fm821.need(
                type(name) is str and previous.previous.previous.fm821.NAME.fullmatch(name) is not None,
                "choose a safe FM821 backup name")
            tab=self.companion.bank_transfer
            previous.previous.previous.fm821.need(not tab.running,
                                "another hardware transfer is already active")
            port=tab._selected_port()
            previous.previous.previous.fm821.need(type(port) is str and bool(port),
                                "select the connected FM821")
        except Exception as exc:
            messagebox.showerror("B182 timed backup not ready",str(exc))
            return
        if not messagebox.askokcancel(
            "B182 experimental read-only timing test",
            "B182 will read ALL physical Sample A/B/C, DX7+Bass and "
            "56 encrypted drum sectors TWICE, exactly as B179 did.\n\n"
            "It uses the same USB 0x05 drum read format, with host-side idle "
            "polling every 1 ms instead of 2 ms for DRUMS only. The 32-byte A/B/C reader remains B181. This is an EXPERIMENTAL "
            "timing improvement, NOT proven faster yet. No pipelining, "
            "no larger requests and NO physical write commands.\n\n"
            "Stop playback/recording, keep FM821 powered and USB connected. "
            "Save to a NEW time-stamped profile in:\n"+str(root)+
            "\nProfile: "+name+
            "\n\nThis does NOT back up projects, flash, or the bootloader. "
            "B177 firmware is NOT approved."):
            return
        self.fm821_busy=True
        self.fm821_started=time.monotonic()
        tab.running=True
        for button in self.fm821_buttons:button.configure(state="disabled")
        for button in getattr(tab,"_busy_buttons",()):
            button.configure(state="disabled")
        self.fm821_status.set(
            "B182 read-only 32-byte protocol backup in progress — timed.")
        def progress(phase,done,total):
            self.fm821_events.put(("progress",(phase,done,total)))
        def worker():
            try:
                data=profile.read_connected(port,port,progress)
                folder=profile.save_snapshot(root,name,data)
                verified=profile.verify_snapshot(folder)
                self.fm821_events.put(("saved",(folder,verified)))
            except Exception as exc:
                self.fm821_events.put(("failed",str(exc)))
        threading.Thread(
            target=worker,daemon=True,name="B182-FM821-READONLY-PROFILE").start()

    def fm821_poll(self):
        """Same B179 event protocol, with elapsed-time feedback and metrics."""
        try:
            while True:
                kind,payload=self.fm821_events.get_nowait()
                if kind=="progress":
                    stage,done,total=payload
                    elapsed=max(0,time.monotonic()-
                                (self.fm821_started or time.monotonic()))
                    self.fm821_status.set(
                        f"{stage}: {done}/{total} | elapsed {elapsed:.0f}s | "
                        "B182 READ ONLY")
                    continue
                self.fm821_busy=False
                tab=self.companion.bank_transfer
                tab.running=False
                for button in self.fm821_buttons:button.configure(state="normal")
                for button in getattr(tab,"_busy_buttons",()):
                    button.configure(state="normal")
                if kind=="saved":
                    folder,verified=payload
                    perf=verified["performance"]
                    sections=perf["sections"]
                    spent=lambda key:sections[key]["elapsed_seconds"]
                    msg=(
                        "VERIFIED FM821 sound banks (all double-read)\n"
                        "Sample A: {:.1f}s | B: {:.1f}s | C: {:.1f}s\n"
                        "DX7+Bass: {:.1f}s | Drum BBD1: {:.1f}s\n"
                        "Capture total: {:.1f}s\n"
                        "B182 drum polling: 1 ms (B181 A/B/C: 2 ms unchanged)\n"
                        "Mean drum reply wait: {} ms\nMean A/B/C reply wait: {} ms\nDrum empty polls: {} | retries: {}\n\n"
                        "Read-only capture and full bank/archive CRCs verified.\n"
                        "Projects, boot flash and VM NOT included.\n\n"
                        "Saved: {}\nTiming: {}").format(
                          spent("sample_A"),spent("sample_B"),spent("sample_C"),
                          spent("dx7_bass"),spent("drums_BBD1"),
                          spent("capture_total_including_double_reads"),
                          perf["drum_0x05_ack_stats"]["mean_reply_wait_ms"],
                          perf["b181_sample_0x03"]["overall"]["mean_read_reply_wait_ms"],
                          perf["drum_0x05_ack_stats"]["empty_polls"],
                          perf["drum_0x05_ack_stats"]["retries"],
                          folder,folder/profile.REPORT_FILE)
                    self.fm821_status.set(
                        "VERIFIED B182 timed FM821 sound backup: "+str(folder))
                    messagebox.showinfo("B182 verified read-only backup",msg)
                else:
                    self.fm821_status.set("STOP B182 backup: "+payload)
                    messagebox.showerror("B182 read-only backup stopped",payload)
        except queue.Empty:
            pass
        except Exception as exc:
            # An unexpected GUI/summary failure happens AFTER the worker has
            # already verified/saved its banks. Do not silently strand the UI
            # on the final progress line or claim the archive is unverified.
            self.fm821_status.set(
                "B182 completion display failed; verify saved snapshot offline: "
                +str(exc))
            try:
                messagebox.showerror(
                    "B182 completion display issue",
                    "The final timing dialog could not be shown. The backup "
                    "may already be saved; verify it using the read-only "
                    "snapshot-summary command.\n\n"+str(exc))
            except tk.TclError:
                pass
        finally:
            try:self.root.after(150,self.fm821_poll)
            except tk.TclError:pass
