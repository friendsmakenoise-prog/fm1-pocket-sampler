"""FM816 Beta1.2.8B recovery hub: one verified folder, proven restore clients.

No new transfer implementation. A/B/C batch restore and DX7+Bass
send remain in the complete original BankTransferTab with their own
physical confirmation, CRC, local backups and postwrite readback.
The hub verifies a four-bank archive once, then delegates to those
exact existing controls. It never reflashes firmware or writes NOR
itself. Drum bank replay after *different* firmware is NOT promised.
"""
from __future__ import annotations
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import bboy_beta124_abc_batch_restore as archives
import beta110_dx7_swap as dx7
import bboy_beta127_workflow as workflow

class Stop(ValueError):pass

def check_archive(folder):
    folder=Path(folder).expanduser()
    details=archives.verify_archive(folder)   # strict physical snapshot/4 SHA hashes
    bank=folder/"dx7_bass_bank.bin"
    dx7.inspect_file(bank)                    # proven shared 50-DX7 + 10-Bass BK11/BBS1
    if details.get("all_source_hashes_verified") is not True:
        raise Stop("All four sound-bank checksums must pass")
    if details.get("dx7_bass_preserved") is not True:
        raise Stop("Archive has no intact DX7+Bass bank")
    return details,bank

class RecoveryPanel:
    def __init__(self,book,companion,navigate):
        self.companion=companion
        self.navigate=navigate
        self.frame=ttk.Frame(book,padding=22)
        self.folder=tk.StringVar(value="")
        self.status=tk.StringVar(value="Choose a verified four-bank backup folder.")
        ttk.Label(self.frame,text="RESTORE SOUNDS",style="Title.TLabel").pack(
            anchor="w",pady=(2,8))
        ttk.Label(self.frame,text="After a firmware update, check the installed "
                  "FM-1 firmware and reconnect USB before restoring sounds.",
                  style="Muted.TLabel",wraplength=760).pack(anchor="w",pady=(0,17))

        archive=ttk.LabelFrame(self.frame,text="1  Choose a backup",padding=12)
        archive.pack(fill="x",pady=(0,12))
        ttk.Button(archive,text="Open verified four-bank backup folder…",
                   command=self.choose_archive).pack(anchor="w",pady=(0,8))
        ttk.Label(archive,textvariable=self.folder,wraplength=730).pack(anchor="w")
        ttk.Label(archive,textvariable=self.status,style="Muted.TLabel",
                  wraplength=730).pack(anchor="w",pady=(8,0))

        restore=ttk.LabelFrame(self.frame,text="2  Restore saved sounds",padding=12)
        restore.pack(fill="x",pady=(0,12))
        row=ttk.Frame(restore);row.pack(fill="x",pady=(0,8))
        ttk.Button(row,text="Restore Samples A + B + C",
                   command=self.restore_abc).pack(side="left",padx=(0,10))
        ttk.Button(row,text="Restore DX7 + Bass bank",
                   command=self.restore_dx7).pack(side="left")
        ttk.Label(restore,text="Each restore uses the existing protected "
                  "sender, physical HOME + SELECT and full readback. "
                  "No automatic writes start when a folder is selected.",
                  style="Muted.TLabel",wraplength=730).pack(anchor="w",pady=(7,0))

        drums=ttk.LabelFrame(self.frame,text="3  Custom drums",padding=12)
        drums.pack(fill="x",pady=(0,12))
        ttk.Button(drums,text="Export last verified drum kit (.bbdk)…",
                   command=self.save_kit).pack(anchor="w",pady=(0,8))
        ttk.Button(drums,text="Open Drum Samples",
                   command=lambda:self.navigate("drums")).pack(anchor="w",pady=(0,8))
        ttk.Label(drums,text="Export the latest saved kit before updating firmware. "
                  "Reapplying custom drums after a firmware change requires "
                  "compatible flash layout and a verified baseline; it is "
                  "not part of the four-bank A/B/C + DX7 restore.",
                  style="Muted.TLabel",wraplength=730).pack(anchor="w")

        ttk.Label(self.frame,text="Projects: use Projects → Save to Mac "
                  "before updating. Project transfer and physical sound "
                  "restoration are separate.",
                  style="Muted.TLabel",wraplength=760).pack(anchor="w",pady=(6,10))
        ttk.Button(self.frame,text="Open Projects",
                   command=lambda:self.navigate("projects")).pack(anchor="w")

    def choose_archive(self):
        if getattr(self.companion.bank_transfer,"running",False):return
        folder=filedialog.askdirectory(title="Select verified A/B/C and DX7+Bass backup")
        if not folder:return
        try:
            details,_=check_archive(folder)
        except Exception as exc:
            messagebox.showerror("Backup could not be opened",str(exc));return
        self.folder.set(str(Path(folder).expanduser()))
        self.status.set("Verified: Samples A, B, C and DX7+Bass. "
                        "Source firmware: "+details["backup_firmware"])

    def _checked(self):
        folder=self.folder.get()
        if not folder:raise Stop("Open a verified four-bank backup first")
        return check_archive(folder)

    def restore_abc(self):
        if self.companion.bank_transfer.running:return
        try:
            details,_=self._checked()
            tab=self.companion.bank_transfer
            tab.abc_batch_folder.set(details["snapshot"])
        except Exception as exc:
            messagebox.showerror("A/B/C restore not ready",str(exc));return
        self.navigate("abc-send")
        tab.restore_abc_batch_archive()  # existing guarded per-slot sender

    def restore_dx7(self):
        if self.companion.bank_transfer.running:return
        try:
            _,bank=self._checked()
            tab=self.companion.bank_transfer
            tab.dx7_path.set(str(bank))
            tab.dx7_status.set("Validated backup: "+bank.name)
        except Exception as exc:
            messagebox.showerror("DX7+Bass restore not ready",str(exc));return
        self.navigate("synth")
        tab.send_dx7() # existing guarded BK11+BBS1 sender

    def save_kit(self):
        if self.companion.bank_transfer.running:return
        try:
            current=workflow.current()
            path=filedialog.asksaveasfilename(title="Export last verified drum kit",
                 initialfile="BBOY_Current_Drums.bbdk",
                 defaultextension=".bbdk",
                 filetypes=[("B-BOY kit","*.bbdk")])
            if not path:return
            target=Path(path).expanduser()
            if target.exists() or target.is_symlink():
                raise Stop("Choose a NEW filename; existing drum kits are preserved")
            current.kit.save(target)
            reread=type(current.kit).load(target)
            if reread.samples!=current.kit.samples or reread.names!=current.kit.names:
                raise Stop("Saved kit differs on readback")
            self.status.set("Exported last verified drum kit (local receipt): "+str(target))
        except Exception as exc:
            messagebox.showerror("Could not save current drum kit",str(exc))
