"""Beta 1.2.7: normal-facing B-BOY Drum Samples page in full Companion.

One pad + WAV + Send. Reuses the proven FM816 USB05 writer, its physical
HOME+SELECT chord and every CRC/backup/readback safeguard. Old lab-only
kit preparation, manual FWSC/receipt selection, typed warnings and
duplicated OFFLINE/NO HARDWARE captions are removed from the main flow.

Advanced options are folded away; original v1.2.6 remains installed.
"""
from __future__ import annotations
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox

import bboy_beta124_drum_bank as drums
import bboy_beta126_drum_wire as wire
import bboy_beta127_workflow as workflow
import beta126_drum_swap as live

# The device validates HOME+SELECT during BEGIN. This string is an
# internal handoff to the EXISTING writer, not a new typed user prompt.
WRITER_CONSENT="I ACCEPT FM816 APP FLASH RISK"

def attach(tab,frame):
    ttk.Label(frame,text="B-BOY / DRUM SAMPLES",
              style="Title.TLabel").pack(anchor="w",pady=(0,8))
    ttk.Label(frame,text="Change any one of the 16 sounds without reinstalling "
              "firmware. The current kit and previous transfer are found automatically.",
              style="Muted.TLabel",wraplength=790).pack(anchor="w",pady=(0,14))
    pad=ttk.LabelFrame(frame,text="1  Choose the drum",padding=12)
    pad.pack(fill="x",pady=(0,12))
    choices=drums.pad_menu_labels() # labels describe source sounds, not fixed types
    tab.b124_key=tk.StringVar(value=choices[0])
    tab.b127_pad_menu=ttk.Combobox(pad,textvariable=tab.b124_key,values=choices,
                 state="readonly",width=32)
    tab.b127_pad_menu.pack(anchor="w")
    ttk.Label(pad,text="Each pad is a numbered sound slot. Load any WAV on any pad, "
              "including multiple snares or hi-hats; sequencer lanes never move.",
              style="Muted.TLabel",wraplength=770).pack(anchor="w",pady=(5,0))

    sample=ttk.LabelFrame(frame,text="2  Choose your sample",padding=12)
    sample.pack(fill="x",pady=(0,12))
    tab.b127_wav=tk.StringVar(value="")
    ttk.Button(sample,text="Choose WAV…",
               command=lambda:_choose_wav(tab)).pack(anchor="w")
    ttk.Label(sample,textvariable=tab.b127_wav,wraplength=770).pack(
        anchor="w",pady=(5,8))
    label_row=ttk.Frame(sample);label_row.pack(anchor="w",pady=(0,8))
    ttk.Label(label_row,text="Sound name").pack(side="left")
    tab.b127_label=tk.StringVar(value="")
    ttk.Entry(label_row,textvariable=tab.b127_label,width=24).pack(
        side="left",padx=(9,9))
    ttk.Label(label_row,text="Defaults to WAV filename; editable. "
              "16-character device label; duplicate names are fine.",
              style="Muted.TLabel",wraplength=440).pack(side="left")
    trim=ttk.Frame(sample);trim.pack(anchor="w",pady=(0,3))
    ttk.Label(trim,text="Start (s)").pack(side="left")
    tab.b127_start=tk.StringVar(value="0")
    ttk.Entry(trim,textvariable=tab.b127_start,width=8).pack(side="left",padx=(6,18))
    ttk.Label(trim,text="Length (s), blank = full sample").pack(side="left")
    tab.b127_duration=tk.StringVar(value="")
    ttk.Entry(trim,textvariable=tab.b127_duration,width=8).pack(side="left",padx=(6,0))
    ttk.Label(sample,text="The FM-1 automatically uses this pad's original "
              "12/16/24 kHz rate and available memory.",
              style="Muted.TLabel",wraplength=770).pack(anchor="w",pady=(6,0))

    send=ttk.LabelFrame(frame,text="3  Send to FM-1",padding=12)
    send.pack(fill="x",pady=(0,12))
    tab.b127_status=tk.StringVar(value="Ready to prepare a drum. "
        "Select a WAV and press Send to FM-1.")
    ttk.Label(send,textvariable=tab.b127_status,wraplength=770).pack(
        anchor="w",pady=(0,10))
    buttons=ttk.Frame(send);buttons.pack(anchor="w")
    send_btn=ttk.Button(buttons,text="Send to FM-1",
                       command=lambda:send_one(tab))
    send_btn.pack(side="left",padx=(0,10))
    tab._busy_buttons.append(send_btn)
    ttk.Button(buttons,text="Preview change",command=lambda:preview(tab)).pack(side="left")
    ttk.Label(send,text="Before writing, stop playback and confirm HOME + SELECT "
              "on the FM-1. Keep power and USB connected throughout. "
              "An interrupted transfer can prevent the unit from booting.",
              style="Muted.TLabel",wraplength=770).pack(anchor="w",pady=(12,0))

    advanced=ttk.Frame(frame)
    tab.b127_advanced=advanced
    tab.b127_show_advanced=False
    tab.b127_full_verify=tk.BooleanVar(value=False)  # faster verified source read
    tab.b127_fwsc=tk.StringVar(value="")
    tab.b127_receipt=tk.StringVar(value="")
    ttk.Button(frame,text="Advanced options ▸",
               command=lambda:_toggle_advanced(tab)).pack(anchor="w",pady=(3,5))
    ttk.Checkbutton(advanced,text="Extra verification (read source sectors twice)",
                    variable=tab.b127_full_verify).pack(anchor="w",pady=(0,5))
    ttk.Label(advanced,text="Standard mode verifies the old sector once, "
        "saves its backup, and independently reads it back after writing. "
        "The FM-1 also validates each sector CRC and final firmware CRC.",
        style="Muted.TLabel",wraplength=770).pack(anchor="w",pady=(0,8))
    ttk.Button(advanced,text="Choose a different reviewed FM816 firmware…",
               command=lambda:_fwsc(tab)).pack(anchor="w")
    ttk.Label(advanced,textvariable=tab.b127_fwsc,wraplength=770).pack(anchor="w")
    ttk.Button(advanced,text="Choose a previous transfer receipt…",
               command=lambda:_receipt(tab)).pack(anchor="w",pady=(8,0))
    ttk.Label(advanced,textvariable=tab.b127_receipt,wraplength=770).pack(anchor="w")
    ttk.Button(advanced,text="Return to automatic latest receipt",
               command=lambda:tab.b127_receipt.set("")).pack(anchor="w",pady=(5,5))
    ttk.Button(advanced,text="Export current 16-drum kit (.bbdk)…",
               command=lambda:export_current(tab)).pack(anchor="w",pady=(7,4))

def _toggle_advanced(tab):
    if tab.b127_show_advanced:
        tab.b127_advanced.pack_forget()
    else:
        tab.b127_advanced.pack(fill="x",pady=(3,12))
    tab.b127_show_advanced=not tab.b127_show_advanced

def _choose_wav(tab):
    if tab.running:return
    path=filedialog.askopenfilename(title="Choose PCM drum WAV",
        filetypes=[("PCM WAV","*.wav"),("All files","*.*")])
    if path:
        tab.b127_wav.set(path)
        tab.b127_label.set(drums.filename_pad_label(path))

def _fwsc(tab):
    if tab.running:return
    path=filedialog.askopenfilename(title="Select previously audited FM816 FWSC",
        filetypes=[("FM-1 firmware","*.fwsc"),("All files","*.*")])
    if path:
        try:
            workflow.discover_firmware(path) # SHA-pinned; no unknown FWSC
            tab.b127_fwsc.set(path)
        except Exception as exc:
            messagebox.showerror("FM816 firmware refused",str(exc))

def _receipt(tab):
    if tab.running:return
    path=filedialog.askdirectory(title="Choose latest verified FM816 transfer receipt")
    if path:
        try:
            workflow.plan._verified_prior_bank(path)
            tab.b127_receipt.set(path)
        except Exception as exc:
            messagebox.showerror("Drum receipt refused",str(exc))

def _inputs(tab):
    key=int(tab.b124_key.get().split()[0])
    wav=tab.b127_wav.get()
    start=float(tab.b127_start.get())
    duration=None if not tab.b127_duration.get().strip() else float(
        tab.b127_duration.get())
    label=tab.b127_label.get().strip() if hasattr(tab,"b127_label") else ""
    return key,wav,start,duration,tab.b127_fwsc.get() or None,tab.b127_receipt.get() or None,label or None

def _prepare(tab):
    k,wav,start,duration,firmware,receipt,label=_inputs(tab)
    return workflow.prepare_wav(k,wav,start,duration,firmware=firmware,
                                receipt=receipt,name=label)

def _describe(tab,base,edited,transition):
    old=base.receipt.name if base.receipt else "factory + custom kick bank"
    voice=drums.KEY_TO_VOICE[transition.key-1]
    tab.b127_status.set(
        f"Pad {transition.key:02d} → {edited.names[voice]} ready: "
        f"{len(transition.modified)} flash sectors. "
        f"Current kit from {old}. All other 15 pads are preserved.")

def preview(tab):
    if tab.running:return
    try:
        base,edited,transition=_prepare(tab)
        _describe(tab,base,edited,transition)
    except Exception as exc:
        messagebox.showerror("Drum preview stopped",str(exc))

def export_current(tab):
    if tab.running:return
    try:
        base=workflow.current(tab.b127_fwsc.get() or None,
                              tab.b127_receipt.get() or None)
        dest=filedialog.asksaveasfilename(title="Export current 16-drum kit",
            defaultextension=".bbdk",initialfile="FM816_Current_Drums.bbdk",
            filetypes=[("B-BOY 16-drum kit","*.bbdk")])
        if not dest:return
        base.kit.save(dest) # refuses overwrites
        tab.b127_status.set("Current 16-drum kit exported: "+str(dest))
    except Exception as exc:
        messagebox.showerror("Drum kit export stopped",str(exc))

def send_one(tab):
    if tab.running:return
    try:
        # Freeze plan and inputs on UI thread; the background sender never
        # reads Tk StringVars. The current bank is validated again on-device.
        base,edited,transition=_prepare(tab)
        port=tab._selected_port()
        source_reads=2 if tab.b127_full_verify.get() else 1
        _describe(tab,base,edited,transition)
    except Exception as exc:
        messagebox.showerror("Drum transfer not ready",str(exc))
        return

    def work():
        return live.send(transition,port,WRITER_CONSENT,
              source_reads=source_reads,
              confirm=tab._confirm_at_device,progress=tab._progress)
    tab._run_job(f"Sending drum {transition.key:02d}",work)
