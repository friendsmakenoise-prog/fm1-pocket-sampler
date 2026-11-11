"""Beta1.2.9 user profiles: choose blank folder, backup actual FM816, repeat.

Adds one read-only first-backup panel to the proven Beta1.2.8B
Restore Sounds tab. Earlier four-bank restore, drum export, projects
and all physical writers are inherited untouched. No automatic flash.
"""
from __future__ import annotations
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import ttk,filedialog,messagebox

import bboy_beta128b_recovery as old
import bboy_beta129_profiles as profiles

def list_named_profiles(root):
    path,active=profiles.library(root)
    if not active:return []
    container=path/"profiles"
    result=[]
    for item in sorted(container.iterdir(),key=lambda p:p.name.casefold()):
        if item.is_dir() and not item.is_symlink():
            profiles.profile_name(item.name)
            result.append(item.name)
    return result

# Finder creates these harmless files when a snapshot directory is opened.
# Ignore *only* ordinary, bounded metadata files; unknown data or links fail.
MACOS_METADATA_NAMES=frozenset((".DS_Store",".localized"))
MAX_MACOS_METADATA_BYTES=65536

def _is_macos_metadata(item):
    if item.name not in MACOS_METADATA_NAMES and not (
        item.name.startswith("._") and len(item.name)>2
    ):
        return False
    if item.is_symlink() or not item.is_file() or (
        item.stat().st_size>MAX_MACOS_METADATA_BYTES
    ):
        raise profiles.Stop(
            "unsafe macOS metadata entry in backup folder: "+item.name)
    return True

def list_snapshots(root,profile):
    base,active=profiles.library(root)
    if not active:return []
    name=profiles.profile_name(profile)
    folder=base/"profiles"/name/"snapshots"
    if not folder.exists():return []
    if not folder.is_dir() or folder.is_symlink():
        raise profiles.Stop("unsafe profile snapshot folder")
    snapshots=[]
    for item in sorted(folder.iterdir(),key=lambda p:p.name,reverse=True):
        if _is_macos_metadata(item):
            continue
        if not item.is_dir() or item.is_symlink():
            raise profiles.Stop(
                "unrecognised entry in "+name+" backup snapshots: "+
                item.name+". No backups were modified.")
        report=profiles.verify_snapshot(item)
        if report["profile"]!=name:
            raise profiles.Stop("snapshot assigned to a different profile")
        snapshots.append((item,report))
    return snapshots

class RecoveryPanel(old.RecoveryPanel):
    def __init__(self,book,companion,navigate):
        super().__init__(book,companion,navigate)
        self.root=book.winfo_toplevel()  # BankTransferTab may be created AFTER CrateHome
        self.backup_root=tk.StringVar(value="")
        self.profile=tk.StringVar(value="Main")
        self.backup_status=tk.StringVar(value="Choose a folder for your backups.")
        self.backup_events=queue.Queue()
        self.backup_busy=False
        self.controls=[]
        # Place the new first-time workflow above the older restore tools,
        # rather than adding another top-level tab or a new transfer client.
        original=self.frame.winfo_children()[0]
        panel=ttk.LabelFrame(self.frame,text="Back up connected FM-1",padding=13)
        panel.pack(before=original,fill="x",pady=(0,16))
        ttk.Label(panel,text="Choose a folder, select or name a profile, then back up. "
                  "Existing backup folders and files are kept.",
                  style="Muted.TLabel",wraplength=730).pack(anchor="w",pady=(0,9))
        row=ttk.Frame(panel);row.pack(fill="x",pady=(0,7))
        pick=ttk.Button(row,text="Choose backup folder…",command=self.choose_folder)
        pick.pack(side="left",padx=(0,9));self.controls.append(pick)
        ttk.Label(row,textvariable=self.backup_root,wraplength=520).pack(
            side="left",fill="x",expand=True)
        names=ttk.Frame(panel);names.pack(anchor="w",pady=(2,7))
        ttk.Label(names,text="Profile:").pack(side="left",padx=(0,8))
        self.profile_picker=ttk.Combobox(names,textvariable=self.profile,
                        values=("Main",),width=29)
        self.profile_picker.pack(side="left",padx=(0,8))
        ttk.Label(names,text="Name a new profile or choose an existing one.",
                  style="Muted.TLabel").pack(side="left")
        buttons=ttk.Frame(panel);buttons.pack(anchor="w",pady=(6,6))
        backup=ttk.Button(buttons,text="Back Up Connected FM-1",
                          style="CrateAccent.TButton",
                          command=self.back_up)
        backup.pack(side="left",padx=(0,10));self.controls.append(backup)
        explore=ttk.Button(buttons,text="View Backups",command=self.view_backups)
        explore.pack(side="left");self.controls.append(explore)
        ttk.Label(panel,textvariable=self.backup_status,
                  wraplength=730).pack(anchor="w",pady=(8,5))
        ttk.Label(panel,text="READ ONLY: stop playback first. Reads A/B/C, DX7+Bass and all 16 drums "
                  "directly from FM-1_816. Empty A/B/C slots are recorded as empty. "
                  "Backup does not install firmware or change sounds.",
                  style="Muted.TLabel",wraplength=730).pack(anchor="w",pady=(5,1))
        self.root.after(130,self._poll_backup)

    def choose_folder(self):
        if self.backup_busy:return
        path=filedialog.askdirectory(title="Choose backup folder, existing profile or folder with files",
                 mustexist=True)
        if not path:return
        try:
            root,existing,selected_profile,create=profiles.resolve_backup_selection(path)
            if create:
                if not messagebox.askyesno(
                    "Keep existing files?",
                    "The selected folder already has files. To leave them untouched, "
                    "create a separate B-BOY Profiles folder here?\n\n"+
                    str(root)+"\n\nNo existing files will be changed."):
                    return
                root.mkdir(exist_ok=False)
            root,existing=profiles.library(root)
            self.backup_root.set(str(root))
            names=list_named_profiles(root)
            self.profile_picker["values"]=names or ("Main",)
            if selected_profile:
                self.profile.set(selected_profile)
            elif existing and names:
                self.profile.set(names[0])
            else:
                self.profile.set("Main")
            self.backup_status.set(
                "Existing backups ready. Choose View Backups or create another snapshot."
                if existing else
                "Backup folder ready. Choose a profile and press Back Up Connected FM-1.")
        except Exception as exc:
            messagebox.showerror("Backup folder not accepted",str(exc))

    def back_up(self):
        if self.backup_busy:return
        try:
            if not self.backup_root.get().strip():
                raise profiles.Stop("Choose an empty backup folder first")
            root,_=profiles.library(self.backup_root.get())
            name=profiles.profile_name(self.profile.get())
            tab=self.companion.bank_transfer
            if tab.running:raise profiles.Stop("another physical transfer is running")
            port=tab._selected_port()
        except Exception as exc:
            messagebox.showerror("Backup not ready",str(exc));return
        if not messagebox.askokcancel("Read sounds from FM-1?",
             "Stop playback on the FM-1, release keys, and open HOME.\n\n" 
             "Read all installed A/B/C, DX7+Bass and drum sounds from "
             "the connected FM816 into a new dated backup in:\n\n"+
             str(root)+"\n\nProfile: "+name+
             "\n\nNo sound or firmware will be written to the device. "
             "This can take time. Keep the USB connection powered."):
            return
        self.backup_busy=True
        tab.running=True  # prevent a second live transfer from this Companion
        for btn in self.controls:btn.configure(state="disabled")
        if hasattr(tab,"_busy_buttons"):
            for btn in tab._busy_buttons:btn.configure(state="disabled")
        self.backup_status.set("Reading from FM-1... no changes to device.")
        def progress(phase,done,total):
            self.backup_events.put(("progress",(phase,done,total)))
        def worker():
            try:
                actual=profiles.read_connected(port,progress)
                saved=profiles.save_snapshot(root,name,actual)
                report=profiles.verify_snapshot(saved)
                self.backup_events.put(("done",(saved,report)))
            except Exception as exc:
                self.backup_events.put(("error",str(exc)))
        threading.Thread(target=worker,daemon=True).start()

    def _poll_backup(self):
        try:
            while True:
                kind,payload=self.backup_events.get_nowait()
                if kind=="progress":
                    phase,done,total=payload
                    self.backup_status.set(
                        f"{phase}: {done}/{total}   (read-only)")
                else:
                    self.backup_busy=False
                    self.companion.bank_transfer.running=False
                    for btn in self.controls:btn.configure(state="normal")
                    for btn in getattr(self.companion.bank_transfer,"_busy_buttons",[]):
                        btn.configure(state="normal")
                    if kind=="done":
                        path,report=payload
                        missing=report["missing_banks"]
                        summary=("Backup verified: "+str(path)+
                                 (". Empty or unavailable: "+", ".join(missing)
                                  if missing else ". All sound banks present."))
                        self.backup_status.set(summary)
                        self.profile_picker["values"]=list_named_profiles(
                            self.backup_root.get()) or ("Main",)
                        messagebox.showinfo("B-BOY backup saved",summary)
                    else:
                        self.backup_status.set("Backup stopped: "+payload)
                        messagebox.showerror("B-BOY backup stopped",payload)
        except queue.Empty:pass
        try:self.root.after(130,self._poll_backup)
        except tk.TclError:pass

    def view_backups(self):
        if self.backup_busy:return
        try:
            folder=self.backup_root.get()
            name=profiles.profile_name(self.profile.get())
            snapshots=list_snapshots(folder,name)
        except Exception as exc:
            messagebox.showerror("Backup list unavailable",str(exc));return
        if not snapshots:
            messagebox.showinfo("No backups yet",
                "No saved snapshots for this profile. Choose Back Up Connected FM-1.")
            return
        win=tk.Toplevel(self.root)
        win.title("B-BOY • "+name+" backups")
        win.geometry("680x360")
        ttk.Label(win,text="Verified backups for "+name,
                  style="Title.TLabel").pack(anchor="w",padx=15,pady=(16,9))
        listing=tk.Listbox(win,font=("Menlo",11),height=11)
        listing.pack(fill="both",expand=True,padx=15,pady=(0,8))
        for folder,report in snapshots:
            complete="A/B/C + DX7/Bass + DRUMS" if report["full_four_bank_archive_ready"] else "PARTIAL + DRUMS"
            listing.insert("end",folder.name+"    "+complete)
        status=tk.StringVar(value="Choose a snapshot for its exact folder path.")
        ttk.Label(win,textvariable=status,wraplength=650).pack(
             anchor="w",padx=15,pady=(0,6))
        def select():
            sel=listing.curselection()
            if not sel:return
            path,report=snapshots[sel[0]]
            profiles.verify_snapshot(path)
            status.set(str(path))
            if report["full_four_bank_archive_ready"]:
                self.folder.set(str(path))
                self.status.set("Verified live profile snapshot: "+str(path))
        ttk.Button(win,text="Use selected backup for Restore Sounds",
                   command=select).pack(anchor="w",padx=15,pady=(0,14))
