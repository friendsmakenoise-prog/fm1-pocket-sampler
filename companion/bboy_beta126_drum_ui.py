"""Beta126 drum-transfer controls in the COMPLETE Beta 1.2.5 Companion.

This extends the existing validated 16-drum editor, does not spawn a
second application and does not replace any of the waveform/DX7/ABC tabs.
A physical upload is only launched after explicit FM816-target checks,
a successful offline plan, user risk acceptance, and the existing
BankTransferTab's physical HOME+SELECT confirmation callback.

FM816 app-tail writes can leave app.bin unbootable when interrupted;
a full-chip backup/stock-bootloader rescue was not verified.
"""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog

import bboy_beta124_drum_ui as original
import bboy_beta124_drum_bank as drums
import bboy_beta126_drum_plan as plan
import beta126_drum_swap as live

PHRASE="I ACCEPT FM816 APP FLASH RISK"

def attach(tab,frame):
    """Maintain the complete original 16-drum editor and append one lab."""
    original.attach(tab,frame)
    section=ttk.LabelFrame(frame,
        text="FM816 · One-pad USB drum transfer (experimental)",padding=12)
    section.pack(fill="x",pady=(10,15))

    ttk.Label(section,text=(
        "Replaces ONE physical drum key within the existing 16-pad BBD1 "
        "bank. No firmware reflashing per pad, but a failed or interrupted "
        "NOR write inside app.bin MAY PREVENT THE FM-1 FROM BOOTING. "
        "Use only the independently audited FM-1_816 firmware."),
        wraplength=790).pack(anchor="w",pady=(0,10))
    tab.b126_fwsc=tk.StringVar(value="")
    tab.b126_target=tk.StringVar(value="")
    tab.b126_prior=tk.StringVar(value="")
    tab.b126_state=tk.StringVar(value="No FM816 transfer planned — offline validation only.")
    tab.b126_preview_fingerprint=None

    ttk.Button(section,text="Choose audited FM816 firmware (.fwsc)…",
        command=lambda:choose_firmware(tab)).pack(anchor="w")
    ttk.Label(section,textvariable=tab.b126_fwsc,wraplength=790).pack(anchor="w",pady=(3,8))
    ttk.Button(section,text="Choose prepared new one-pad kit (.bbdk)…",
        command=lambda:choose_target(tab)).pack(anchor="w")
    ttk.Label(section,textvariable=tab.b126_target,wraplength=790).pack(anchor="w",pady=(3,8))
    ttk.Button(section,text="Use last verified drum-transfer receipt (optional)…",
        command=lambda:choose_prior(tab)).pack(anchor="w")
    ttk.Label(section,text="For FIRST replacement leave receipt empty. After a "
       "verified physical transfer choose its receipt folder before replacing "
       "another pad.",wraplength=790).pack(anchor="w",pady=(3,2))
    ttk.Label(section,textvariable=tab.b126_prior,wraplength=790).pack(anchor="w",pady=(3,8))
    ttk.Button(section,text="Clear prior receipt (use original FM816 drum bank)",
        command=lambda:clear_prior(tab)).pack(anchor="w",pady=(0,12))
    ttk.Button(section,text="Preview ONE pad transfer (offline; no MIDI)",
        command=lambda:preview(tab)).pack(anchor="w",pady=(0,9))
    ttk.Label(section,textvariable=tab.b126_state,wraplength=790).pack(anchor="w",pady=(0,10))
    btn=ttk.Button(section,text="TRANSFER one drum to FM816 (physical NOR)",
        command=lambda:send_one(tab))
    btn.pack(anchor="w",pady=(1,8))
    tab.b126_send_button=btn
    tab._busy_buttons.append(btn)
    ttk.Label(section,text=(
        "The sender reads every affected sector TWICE, saves raw previous "
        "bytes on your Mac, requires HOME+SELECT, writes encrypted NOR with "
        "per-sector CRC and checks all changed sectors after VERIFY. "
        "Power loss and bootloader recovery are NOT solved."),
        wraplength=790,style="Muted.TLabel").pack(anchor="w")

def _reset(tab):
    tab.b126_preview_fingerprint=None
    tab.b126_state.set("Changed selection: preview the one-pad transfer again.")

def choose_firmware(tab):
    if tab.running:return
    path=filedialog.askopenfilename(title="Select exact reviewed FM816 FWSC",
         filetypes=[("FM-1 firmware","*.fwsc"),("All files","*.*")])
    if not path:return
    try:
        plan.firmware_plain(path) # exact SHA and both native JLFS CRCs
        tab.b126_fwsc.set(path);_reset(tab)
    except Exception as exc:messagebox.showerror("FM816 image refused",str(exc))

def choose_target(tab):
    if tab.running:return
    path=filedialog.askopenfilename(title="Select NEW one-pad edited .bbdk",
         filetypes=[("B-BOY 16 Drum Kit","*.bbdk"),("All files","*.*")])
    if not path:return
    try:
        drums.Kit.load(path)
        tab.b126_target.set(path);_reset(tab)
    except Exception as exc:messagebox.showerror("Drum kit refused",str(exc))

def choose_prior(tab):
    if tab.running:return
    path=filedialog.askdirectory(title="Choose last verified FM816 drum receipt folder")
    if not path:return
    try:
        plan._verified_prior_bank(path)
        tab.b126_prior.set(path);_reset(tab)
    except Exception as exc:messagebox.showerror("Previous drum receipt refused",str(exc))

def clear_prior(tab):
    if tab.running:return
    tab.b126_prior.set("");_reset(tab)

def _key(tab):
    return int(tab.b124_key.get().split()[0])

def _prepare(tab):
    return plan.prepare(tab.b126_fwsc.get(),tab.b126_target.get(),
                        _key(tab),tab.b126_prior.get() or None)

def _fingerprint(transition):
    return (transition.key,plan.sha(transition.old_bank),
            plan.sha(transition.new_bank),
            tuple((s.index,plan.sha(s.old),plan.sha(s.new))
                  for s in transition.modified))

def preview(tab):
    if tab.running:return
    try:
        transition=_prepare(tab)
        tab.b126_preview_fingerprint=_fingerprint(transition)
        note=plan.summary(transition)
        tab.b126_state.set(
            f"OFFLINE PASS: physical pad {transition.key:02d}, "
            f"{len(transition.modified)} guarded 4KiB sectors "
            f"({', '.join(note['changed_sector_addresses'])}). "
            "Previous bank CRC+15 other pads preserved; NO MIDI used. "
            "Risk: interrupted firmware-area write may prevent boot.")
    except Exception as exc:
        tab.b126_preview_fingerprint=None
        messagebox.showerror("FM816 transfer plan refused",str(exc))

def send_one(tab):
    if tab.running:return
    try:
        transition=_prepare(tab)
        if _fingerprint(transition)!=tab.b126_preview_fingerprint:
            raise ValueError("Preview the exact chosen kit, key, firmware and "
                             "previous receipt again before physical transfer.")
        port=tab._selected_port()
    except Exception as exc:
        messagebox.showerror("FM816 drum transfer not ready",str(exc))
        return
    if not messagebox.askyesno("Experimental app-flash drum transfer",
        f"FM816 will replace physical DRUM {transition.key:02d} using "
        f"{len(transition.modified)} physical 4KiB sector erases.\n\n"
        "A failed transfer or power interruption can invalidate app.bin "
        "and leave the unit unable to boot. An independent recovery "
        "bootloader and full-chip backup are NOT verified.\n\n"
        "Do you want to proceed with these risks?"):
        return
    typed=simpledialog.askstring("Confirm FM816 application-flash risk",
        "Type EXACTLY:\n"+PHRASE,parent=tab.root)
    if typed!=PHRASE:return

    # Copy Tk StringVar inputs on the GUI thread; worker threads must not
    # access Tk, even for read-only value lookups.
    fwsc_path=tab.b126_fwsc.get()
    kit_path=tab.b126_target.get()
    prior=tab.b126_prior.get() or None
    selected_key=_key(tab)
    fingerprint=_fingerprint(transition)
    def work():
        # Reread the exact disk files, but never call Tk from this thread.
        current=plan.prepare(fwsc_path,kit_path,selected_key,prior)
        if _fingerprint(current)!=fingerprint:
            raise ValueError("Selected FM816 kit/receipt changed; NO transfer.")
        return live.send(current,port,typed,
              confirm=tab._confirm_at_device,progress=tab._progress)
    tab._run_job(f"Experimental FM816 drum {transition.key:02d} transfer",work)
