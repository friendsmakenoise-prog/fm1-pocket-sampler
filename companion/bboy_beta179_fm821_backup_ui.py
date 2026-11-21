"""B179 review-only UI slot INSIDE the COMPLETE B-Boy Companion.

Subclass keeps inherited editor, project, FM816 Backup/Restore and
sound-transfer UI untouched. New FM821 pane only calls the B179 read-only
backend. This panel is NOT installed into current 1.3.11 by this commit.
An audited owner-app integration/installer remains a separate step.
"""
from __future__ import annotations
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import ttk,filedialog,messagebox

import bboy_beta130_restore_ui as previous
import bboy_beta179_fm821_readonly_backup as fm821

def list_fm821_snapshots(root,profile):
    """Read-only listing of a single strict B179 profile's verified snapshots."""
    base,existing=fm821._folder(root)
    if not existing:return []
    fm821.need(type(profile) is str and
               fm821.NAME.fullmatch(profile) is not None and
               profile not in (".",".."),
               "unsafe FM821 profile name")
    folder=base/"profiles"/profile/"snapshots"
    if not folder.exists():return []
    fm821.need(folder.is_dir() and not folder.is_symlink(),
               "FM821 snapshots folder unsafe")
    found=[]
    for child in sorted(folder.iterdir(),key=lambda p:p.name,reverse=True):
        if child.name in (".DS_Store",".localized"):
            fm821.need(child.is_file() and not child.is_symlink() and
                       child.stat().st_size<=65536,
                       "unsafe Finder metadata in FM821 snapshot directory")
            continue
        fm821.need(child.is_dir() and not child.is_symlink() and
                   fm821.STAMP.fullmatch(child.name) is not None,
                   "unexpected FM821 snapshot entry")
        found.append((child,fm821.verify_snapshot(child)))
    return found

class RecoveryPanel(previous.RecoveryPanel):
    """Adds an FM821 backup section to the existing full Companion tab."""
    def __init__(self,book,companion,navigate):
        super().__init__(book,companion,navigate)
        self.fm821_busy=False
        self.fm821_events=queue.Queue()
        self.fm821_root=tk.StringVar(value="")
        self.fm821_name=tk.StringVar(value="Main")
        self.fm821_status=tk.StringVar(
            value="FM821 only: select an EMPTY backup folder; no firmware changes.")
        self.fm821_buttons=[]
        original=self.frame.winfo_children()[0]
        panel=ttk.LabelFrame(self.frame,
            text="FM821 • Back up current drum kit and sound banks (READ ONLY)",
            padding=13)
        panel.pack(before=original,fill="x",pady=(0,14))
        ttk.Label(panel,text=(
            "Use the existing B-Boy Companion USB link. Reads Sample A/B/C, "
            "DX7+Bass and 56 physical BBD1 drum sectors TWICE. Creates a "
            "verified local FM821 profile without overwriting old backups. "
            "Projects and full flash/bootloader are separate backups."),
            style="Muted.TLabel",wraplength=730).pack(anchor="w",pady=(0,9))
        choices=ttk.Frame(panel);choices.pack(fill="x",pady=(0,7))
        select=ttk.Button(choices,text="Choose EMPTY FM821 backup folder…",
                          command=self.fm821_choose)
        select.pack(side="left",padx=(0,7));self.fm821_buttons.append(select)
        ttk.Label(choices,textvariable=self.fm821_root,
                  wraplength=470).pack(side="left",fill="x",expand=True)
        row=ttk.Frame(panel);row.pack(anchor="w",pady=(0,8))
        ttk.Label(row,text="Profile").pack(side="left",padx=(0,7))
        ttk.Entry(row,textvariable=self.fm821_name,width=29).pack(side="left")
        run=ttk.Button(row,text="Back up connected FM821 — read only",
                       command=self.fm821_back_up)
        run.pack(side="left",padx=(12,6));self.fm821_buttons.append(run)
        check=ttk.Button(row,text="Verify saved FM821 backups",
                         command=self.fm821_verify_existing)
        check.pack(side="left");self.fm821_buttons.append(check)
        ttk.Label(panel,textvariable=self.fm821_status,
                  wraplength=730).pack(anchor="w",pady=(5,5))
        ttk.Label(panel,text=(
            "NO write/restore commands, NO bootloader modifications. "
            "Pause playback first; a backup may require many USB read replies. "
            "FM821 application must already be booting. This does NOT permit B177 flashing."),
            style="Muted.TLabel",wraplength=730).pack(anchor="w",pady=(0,2))
        self.root.after(150,self.fm821_poll)

    def fm821_choose(self):
        if self.fm821_busy:return
        chosen=filedialog.askdirectory(title="Choose EMPTY FM821 sound backup folder",
                                        mustexist=True)
        if not chosen:return
        try:
            root,old=fm821._folder(chosen)
            self.fm821_root.set(str(root))
            self.fm821_status.set(
                "Existing FM821 sound library ready." if old else
                "Empty FM821 backup folder ready.")
        except Exception as exc:messagebox.showerror("FM821 backup folder rejected",str(exc))

    def fm821_back_up(self):
        if self.fm821_busy or getattr(self,"backup_busy",False) or \
           getattr(self,"restore_busy",False):return
        try:
            root,_=fm821._folder(self.fm821_root.get())
            name=self.fm821_name.get()
            fm821.need(type(name) is str and fm821.NAME.fullmatch(name) is not None,
                       "choose a safe FM821 backup name")
            tab=self.companion.bank_transfer
            fm821.need(not tab.running,"another hardware transfer is already active")
            port=tab._selected_port()
            fm821.need(type(port) is str and bool(port),"select the connected FM821")
        except Exception as exc:
            messagebox.showerror("FM821 backup not ready",str(exc));return
        if not messagebox.askokcancel("Read only FM821 sound backup",
            "Stop transport and release keys. Keep the FM821 powered and USB connected.\n\n"
            "Read all A/B/C, DX7+Bass and the entire 16-pad BBD1 drum bank TWICE "
            "into a NEW verified local profile?\n\n"+str(root)+
            "\nProfile: "+name+
            "\n\nNo sound, NOR, firmware or bootloader data will be written. "
            "This backup does not include projects or full device flash."):
            return
        self.fm821_busy=True
        tab.running=True
        for button in self.fm821_buttons:button.configure(state="disabled")
        for button in getattr(tab,"_busy_buttons",()):
            button.configure(state="disabled")
        self.fm821_status.set("Reading FM821 only — no device changes.")
        def progress(phase,done,total):
            self.fm821_events.put(("progress",(phase,done,total)))
        def worker():
            try:
                data=fm821.read_connected(port,port,progress)
                result=fm821.save_snapshot(root,name,data)
                report=fm821.verify_snapshot(result)
                self.fm821_events.put(("saved",(result,report)))
            except Exception as exc:
                self.fm821_events.put(("failed",str(exc)))
        threading.Thread(target=worker,daemon=True,name="B179-FM821-READONLY").start()

    def fm821_verify_existing(self):
        if self.fm821_busy:return
        try:
            found=list_fm821_snapshots(self.fm821_root.get(),
                                       self.fm821_name.get())
            fm821.need(bool(found),"no verified FM821 backups for this profile")
            info="\n".join(str(p) for p,_ in found[:12])
            messagebox.showinfo("Verified FM821 sound backups",info)
        except Exception as exc:messagebox.showerror("FM821 verification stopped",str(exc))

    def fm821_poll(self):
        try:
            while True:
                kind,payload=self.fm821_events.get_nowait()
                if kind=="progress":
                    phase,done,total=payload
                    self.fm821_status.set(f"{phase}: {done}/{total} • READ ONLY")
                else:
                    self.fm821_busy=False
                    tab=self.companion.bank_transfer
                    tab.running=False
                    for button in self.fm821_buttons:button.configure(state="normal")
                    for button in getattr(tab,"_busy_buttons",()):
                        button.configure(state="normal")
                    if kind=="saved":
                        path,report=payload
                        self.fm821_status.set("VERIFIED FM821 sound profile: "+str(path))
                        messagebox.showinfo("FM821 sound backup verified",
                            "Saved: "+str(path)+
                            "\n\nFull current drum BBD1 and A/B/C, DX7+Bass saved. "
                            "Projects and boot flash NOT included.")
                    else:
                        self.fm821_status.set("STOP FM821 backup: "+payload)
                        messagebox.showerror("FM821 read-only backup stopped",payload)
        except queue.Empty:pass
        try:self.root.after(150,self.fm821_poll)
        except tk.TclError:pass
