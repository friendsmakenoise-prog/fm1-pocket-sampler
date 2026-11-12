"""Companion 1.3.2: QUICK compare, verified BEFORE any real restore.

Only Check Profile (read-only) changes behavior; Restore Profile still
calls the identical original 1.3.0 double-read/backup/confirmed sender.
No actual write client or firmware bytes are modified.
"""
from __future__ import annotations
import queue
import threading
import tkinter as tk
from tkinter import ttk,messagebox

import bboy_beta131_portable_ui as earlier
import bboy_beta132_quick_compare as quick
import bboy_beta130_restore_profile as restore

class RecoveryPanel(earlier.RecoveryPanel):
    def __init__(self,book,companion,navigate):
        super().__init__(book,companion,navigate)
        self.quick_events=queue.Queue()
        self.restore_preview_button.configure(text="Quick Compare (read-only)")
        self.restore_status.set(
            "Quick Compare reads each sample once and the two drum headers. "
            "Restore Profile still double-reads every physical bank before writing.")
        self.root.after(110,self._poll_quick)

    def check_profile(self):
        """Independent preview; inherited Restore Profile is not altered."""
        if self.restore_busy or self.backup_busy:return
        bank=self.companion.bank_transfer
        if bank.running:return
        try:
            folder=self.folder.get().strip()
            if not folder:
                raise quick.Stop("choose a saved snapshot using View Backups first")
            folder,_=restore._verified_snapshot(folder)
            port=bank._selected_port()
        except Exception as exc:
            messagebox.showerror("Quick Compare not ready",str(exc))
            return
        self.restore_busy=True
        bank.running=True
        self.restore_phase="quick-compare"
        self.restore_path=folder
        self.restore_send_button.configure(state="disabled")
        self.restore_preview_button.configure(state="disabled")
        for button in getattr(self,"controls",[]):
            button.configure(state="disabled")
        for button in getattr(bank,"_busy_buttons",[]):
            button.configure(state="disabled")
        if hasattr(bank,"probe_button"):
            bank.probe_button.configure(state="disabled")
        self.restore_status.set(
            "Quick Compare: single-read A/B/C and DX7+Bass, "
            "then drum metadata. No writes; less verification than Restore Profile.")
        def progress(label,done,total):
            self.quick_events.put(("progress",(label,done,total)))
        def worker():
            try:
                result=quick.quick_compare_connected(
                    folder,port,progress=progress)
                self.quick_events.put(("done",result))
            except Exception as exc:
                self.quick_events.put(("error",str(exc)))
        threading.Thread(target=worker,daemon=True).start()

    def _poll_quick(self):
        try:
            while True:
                event,value=self.quick_events.get_nowait()
                if event=="progress":
                    stage,done,total=value
                    self.restore_status.set("Quick Compare: "+stage+
                                            f" ({done}/{total})")
                elif event=="done":
                    self._release()  # protected sender UI now available
                    self.restore_status.set("QUICK CHECK: "+value.summary())
                elif event=="error":
                    self._release()
                    self.restore_status.set("QUICK CHECK STOPPED: "+value)
                    messagebox.showerror("Quick Compare stopped",value)
        except queue.Empty:pass
        try:self.root.after(110,self._poll_quick)
        except tk.TclError:pass
