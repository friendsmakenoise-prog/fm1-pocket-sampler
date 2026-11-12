"""B-BOY 1.3.1 — portable source profiles in FULL Restore Sounds page.

This is a non-destructive add-on to the working 1.3.0 UI. Export
selected VALIDATED physical FM816 backup to a NEW firmware-agnostic
logical-sounds folder, without changing any original source profile.
Read-only portable preview uses independently pinned FM816 capability
reference. Firmware writes remain ONLY in the previous guarded
1.3.0 Restore Profile flow — no new unchecked transport.
"""
from __future__ import annotations
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog

import bboy_beta130_restore_ui as earlier
import bboy_beta131_portable_profile as portable
import bboy_beta124_drum_bank as drums
import bboy_beta126_drum_plan as pinned

class RecoveryPanel(earlier.RecoveryPanel):
    def __init__(self,book,companion,navigate):
        super().__init__(book,companion,navigate)
        self.portable_status=tk.StringVar(value="Select a verified saved profile first.")
        # Small, optional pane; regular user Backup / Restore unaffected.
        panel=ttk.LabelFrame(self.frame,text="Portable sounds (for future firmware)",padding=13)
        panel.pack(fill="x",pady=(2,12))
        ttk.Label(panel,text="Save the sound CONTENT separately from the FM-1 "
                  "firmware and flash layout. Your original backup remains unchanged.",
                  style="Muted.TLabel",wraplength=730).pack(anchor="w",pady=(0,10))
        actions=ttk.Frame(panel)
        actions.pack(anchor="w",pady=(0,8))
        ttk.Button(actions,text="Export selected profile…",
                  command=self.export_portable).pack(side="left",padx=(0,9))
        ttk.Button(actions,text="Verify a portable profile…",
                  command=self.check_portable).pack(side="left")
        ttk.Label(panel,textvariable=self.portable_status,
                  style="Muted.TLabel",wraplength=730).pack(anchor="w",pady=(5,3))
        ttk.Label(panel,text="16 drum pads: original G.711 sample bytes and "
                  "standard WAV audio. A/B/C and DX7+Bass originals included. "
                  "Restoring to later firmware requires a verified matching transfer "
                  "adapter; this export does not write to your FM-1.",
                  style="Muted.TLabel",wraplength=730).pack(anchor="w")

    def export_portable(self):
        if self.restore_busy or self.backup_busy or self.companion.bank_transfer.running:
            return
        try:
            folder=self.folder.get().strip()
            if not folder:
                raise portable.Stop("choose a verified snapshot using View Backups")
            source,report,kit=portable._files_for_snapshot(folder)
            parent=filedialog.askdirectory(
                title="Choose location for a NEW portable B-BOY sounds folder")
            if not parent:return
            default=report["profile"]+"_Portable_"+report["timestamp_utc"]
            name=simpledialog.askstring("Portable profile folder name",
                           "Choose a NEW folder name:",initialvalue=default,
                           parent=self.root)
            if name is None:return
            need=portable.need
            need(type(name) is str and name and name.strip()==name and
                 len(name)<=110 and name not in (".","..") and
                 all(c.isalnum() or c in " ._-" for c in name) and
                 "/" not in name and "\\" not in name,
                 "invalid portable folder name")
            destination=Path(parent)/name
            portable.export(source,destination)
            self.portable_status.set(
                "Saved portable sounds: "+str(destination)+
                ". Original profile unchanged. No firmware or USB activity.")
            messagebox.showinfo("Portable sounds exported",
                "Verified 16 drum WAV/uLaw files, A/B/C and DX7+Bass:\n"+
                str(destination)+
                "\n\nUse a firmware-specific compatibility check before restoring.")
        except Exception as exc:
            messagebox.showerror("Portable export stopped",str(exc))

    def check_portable(self):
        if self.restore_busy or self.backup_busy or self.companion.bank_transfer.running:
            return
        target=filedialog.askdirectory(title="Select a portable B-BOY sounds folder")
        if not target:return
        try:
            portable.verify(target)
            known=portable.TargetCapabilities(
                firmware_identity="FM-1_816",
                firmware_sha256=pinned.FWSC_SHA256,
                drum_codec="g711-ulaw",
                physical_key_to_voice=tuple(drums.KEY_TO_VOICE),
                rates_hz=tuple(drums.RATES),
                capacities_bytes=tuple(drums.CAPACITY),
                abcs_bytes=76800,synth_format="BK11+BBS1",
                transport_abi="BBOY-FM816-EXACT-PAD-0x05")
            report=portable.plan_portable_target(target,known)
            self.portable_status.set(
                "Portable file hashes, 16 WAVs and audio labels VERIFIED. "
                "FM816 content check: "+report["action"]+
                ". No firmware-specific physical restore was authorized.")
            messagebox.showinfo("Portable profile verified",
                "All portable files and 16 pads verified.\n\n"
                "Current registered target: FM-1_816.\n"
                "Content compatibility: "+report["action"]+
                "\n\nDifferent firmware requires a matching audited "
                "adapter and on-device capability check before writing.")
        except Exception as exc:
            messagebox.showerror("Portable profile rejected",str(exc))
