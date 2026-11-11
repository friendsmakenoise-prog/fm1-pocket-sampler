"""FM816 Beta1.3.0 — Restore Profile, inside the COMPLETE Companion.

Choose a saved verified profile, check changes against the actual
connected FM816 (read only), then explicitly approve a selective
restore. A NEW physical "Before Restore" snapshot is verified before
the first erase. Each changed A/B/C slot, DX7+Bass bank and drum pad
gets its own firmware physical HOME+SELECT gating and byte-exact readback.

This is a subclass of the EXISTING full Beta1.2.9.2 Backup/Restore UI:
all editor, backup, profile, projects and legacy transport modules stay.
"""
from __future__ import annotations
import queue
import threading
import tkinter as tk
from tkinter import ttk,messagebox

import bboy_beta129_backup_ui as earlier
import bboy_beta130_restore_profile as restore

class RecoveryPanel(earlier.RecoveryPanel):
    def __init__(self,book,companion,navigate):
        super().__init__(book,companion,navigate)
        self.restore_events=queue.Queue()
        self.restore_busy=False
        self.restore_status=tk.StringVar(value="Choose a saved snapshot using View Backups or Open verified backup.")
        self.restore_phase=None
        self.restore_path=None
        # Insert below the existing "Back up connected FM-1" pane.
        # The older three independent restore actions remain available.
        older=self.frame.winfo_children()[1]
        section=ttk.LabelFrame(self.frame,text="Restore a saved profile",padding=13)
        section.pack(before=older,fill="x",pady=(0,14))
        ttk.Label(section,text="Choose a verified backup, then compare it with the "
                  "connected FM-1. Only changed sounds will be sent.",
                  style="Muted.TLabel",wraplength=730).pack(anchor="w",pady=(0,8))
        ttk.Label(section,textvariable=self.folder,wraplength=730).pack(
            anchor="w",pady=(0,8))
        options=ttk.Frame(section)
        options.pack(anchor="w",pady=(0,6))
        self.restore_preview_button=ttk.Button(options,text="Check profile differences (read-only)",
                   command=self.check_profile)
        self.restore_preview_button.pack(side="left",padx=(0,10))
        self.restore_send_button=ttk.Button(options,text="Restore Profile",
                 style="CrateAccent.TButton",command=self.restore_profile)
        self.restore_send_button.pack(side="left")
        ttk.Label(section,textvariable=self.restore_status,
                  wraplength=730).pack(anchor="w",pady=(6,8))
        ttk.Label(section,text="Restore Profile first checks firmware and backups, then "
                  "asks for approval. It saves the current sounds BEFORE any write. "
                  "Hold HOME + SELECT for each changed sound/bank. "
                  "Interrupted drum writes may prevent booting.",
                  style="Muted.TLabel",wraplength=730).pack(anchor="w")
        self.root.after(110,self._poll_restore)

    def _begin(self,commit):
        if self.restore_busy or self.backup_busy:return
        bank=self.companion.bank_transfer
        if bank.running:return
        try:
            folder=self.folder.get().strip()
            if not folder:raise restore.Stop("Use View Backups or Open verified backup first")
            folder,report=restore._verified_snapshot(folder)
            port=bank._selected_port()
        except Exception as exc:
            messagebox.showerror("Profile not ready",str(exc))
            return
        self.restore_busy=True
        bank.running=True
        self.restore_phase="preflight"
        self.restore_path=folder
        self.restore_send_button.configure(state="disabled")
        self.restore_preview_button.configure(state="disabled")
        for button in getattr(self,"controls",[]):
            button.configure(state="disabled")
        for button in getattr(bank,"_busy_buttons",[]):
            button.configure(state="disabled")
        if hasattr(bank,"probe_button"):
            bank.probe_button.configure(state="disabled")
        self.restore_status.set("Reading physical FM816 sound banks twice. "
                                "No writes or firmware changes.")
        def progress(stage,done,total):
            self.restore_events.put(("progress",(stage,done,total)))
        def work():
            try:
                plan=restore.preview_connected(folder,port,progress=progress)
                self.restore_events.put(
                    ("offer" if commit else "preview",(plan,port)))
            except Exception as exc:
                self.restore_events.put(("error",str(exc)))
        threading.Thread(target=work,daemon=True).start()

    def check_profile(self):
        self._begin(False)

    def restore_profile(self):
        self._begin(True)

    def _summary(self,plan):
        changes=[]
        if plan.changed_abc:
            changes.append("Samples "+", ".join(plan.changed_abc))
        if plan.change_dx7:
            changes.append("DX7 + Bass")
        if plan.drum_keys:
            changes.append("Drum pad(s): "+", ".join(
                "%02d"%x for x in plan.drum_keys))
        if not changes:return "All saved sounds already match this FM-1. No writes needed."
        return "Changes: "+"; ".join(changes)+"."

    def _release(self):
        self.restore_phase=None
        self.restore_busy=False
        bank=self.companion.bank_transfer
        bank.running=False
        self.restore_send_button.configure(state="normal")
        self.restore_preview_button.configure(state="normal")
        for button in getattr(self,"controls",[]):
            button.configure(state="normal")
        for button in getattr(bank,"_busy_buttons",[]):
            button.configure(state="normal")
        if hasattr(bank,"probe_button"):
            bank.probe_button.configure(state="normal")

    def _run_physical(self,plan,port):
        self.restore_phase="writing"
        self.restore_status.set("Saving current FM-1 sound backup before restoration. "
                                "Do not disconnect USB or power.")
        def progress(stage,done,total):
            self.restore_events.put(("progress",(stage,done,total)))
        def work():
            try:
                report=restore.execute(
                    plan,restore.PHRASE,progress=progress,
                    confirm=self.companion.bank_transfer._confirm_at_device)
                self.restore_events.put(("done",report))
            except Exception as exc:
                self.restore_events.put(("error",str(exc)))
        threading.Thread(target=work,daemon=True).start()

    def _poll_restore(self):
        try:
            while True:
                kind,value=self.restore_events.get_nowait()
                if kind=="progress":
                    stage,done,total=value
                    self.restore_status.set(f"{stage}: {done}/{total}")
                elif kind=="preview":
                    plan,port=value
                    self.restore_status.set("READ ONLY VERIFIED: "+self._summary(plan))
                    self._release()
                elif kind=="offer":
                    plan,port=value
                    if not plan.has_changes:
                        self.restore_status.set("Already matches saved profile; no transfer needed.")
                        self._release()
                        continue
                    warning=(
                      "Restore the saved sounds onto the FM-1?\n\n"+
                      self._summary(plan)+
                      "\n\nFirmware: FM-1_816, checked against live readback."+
                      "\nA NEW backup of every current bank will be saved first."+
                      "\nEach changed bank/pad still requires physical HOME + SELECT."+
                      "\n\nIMPORTANT: Drum writing is not power-loss atomic. "
                      "An interrupted drum update may stop the unit from booting. "
                      "Do not disconnect USB or power until completion.\n\n"
                      "Proceed with these physical writes?"
                    )
                    if messagebox.askyesno("Confirm Restore Profile",warning):
                        self._run_physical(plan,port)
                    else:
                        self.restore_status.set("Restore cancelled. Device unchanged.")
                        self._release()
                elif kind=="done":
                    result=value
                    self._release()
                    self.restore_status.set(
                        "RESTORE VERIFIED: "+
                        ", ".join(result.get("completed",[]))+
                        ". Before-restore backup: "+
                        str(result.get("before_restore_backup"))+
                        ". Reboot FM-1 before playback.")
                    messagebox.showinfo("Restore Profile complete",
                        "All changed components passed physical readback.\n\n"
                        "Backed-up previous sounds:\n"+
                        str(result.get("before_restore_backup"))+
                        "\n\nReboot FM-1 before playback.")
                elif kind=="error":
                    self._release()
                    self.restore_status.set("STOP: "+value)
                    messagebox.showerror("Profile restore stopped",value)
        except queue.Empty:
            pass
        try:self.root.after(110,self._poll_restore)
        except tk.TclError:pass
