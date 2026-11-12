"""Beta 1.2.4 16-drum OFFLINE editor inside the full FM812 Companion.

This adds a third section to the existing BANK TRANSFER tab, not an app.
There is intentionally NO Send/Replace Hardware control: no physical BBD1
allocation has been established. All saved .bbdk/.bbd1 files are Mac-only.
"""
from __future__ import annotations
from pathlib import Path
import tkinter as tk
from tkinter import filedialog,messagebox,ttk
import bboy_beta124_drum_bank as drums

def attach(tab, frame):
    ttk.Label(frame,text="B-BOY  /  DRUM KIT — BETA 1.2.4 (OFFLINE)",
              style="Title.TLabel").pack(anchor="w",pady=(0,7))
    ttk.Label(frame,
       text="This is the COMPLETE FM812 Companion. Drum samples are still "
            "embedded in FM812 firmware. This editor prepares safe kit files "
            "and individual pad replacements OFFLINE only; no NOR upload is enabled.",
       wraplength=810).pack(anchor="w",pady=(0,12))
    kit_frame=ttk.LabelFrame(frame,text="Source 16-pad kit",padding=10)
    kit_frame.pack(fill="x",pady=(0,10))
    tab.b124_kit_path=tk.StringVar(value="")
    tab.b124_status=tk.StringVar(value="Choose an exported .bbdk kit or extract the factory ROM kit on your Mac.")
    ttk.Button(kit_frame,text="Open saved drum kit (.bbdk)…",
               command=lambda:_choose_kit(tab)).pack(anchor="w")
    ttk.Label(kit_frame,textvariable=tab.b124_kit_path,wraplength=790).pack(anchor="w",pady=(5,3))
    ttk.Button(kit_frame,text="Validate all 16 sounds (offline)",
               command=lambda:_inspect(tab)).pack(anchor="w",pady=(5,0))
    choices=[f"{key:02d}  {drums.SAMPLE_NAMES[drums.KEY_TO_VOICE[key-1]]}"
             for key in range(1,17)]
    replacement=ttk.LabelFrame(frame,text="Replace one drum sound (offline)",padding=10)
    replacement.pack(fill="x",pady=(0,10))
    ttk.Label(replacement,text="Physical drum key (sequencer lane is never moved):").pack(anchor="w")
    tab.b124_key=tk.StringVar(value=choices[0])
    combo=ttk.Combobox(replacement,values=choices,textvariable=tab.b124_key,
                       state="readonly",width=35)
    combo.pack(anchor="w",pady=(3,7))
    ttk.Label(replacement,text="Each key retains its original 12, 16 or 24 kHz playback rate. "
              "Current per-pad size limits are fixed to sector-aligned "
              "original ROM capacities.",wraplength=790).pack(anchor="w",pady=(0,9))
    tab.b124_wav=tk.StringVar(value="")
    ttk.Button(replacement,text="Choose replacement PCM WAV…",
               command=lambda:_choose_wav(tab)).pack(anchor="w")
    ttk.Label(replacement,textvariable=tab.b124_wav,wraplength=790).pack(anchor="w",pady=(5,10))
    range_row=ttk.Frame(replacement)
    range_row.pack(anchor="w",pady=(0,8))
    ttk.Label(range_row,text="Start (seconds):").pack(side="left")
    tab.b124_start=tk.StringVar(value="0")
    ttk.Entry(range_row,textvariable=tab.b124_start,width=9).pack(side="left",padx=(6,15))
    ttk.Label(range_row,text="Duration (seconds; blank = remainder):").pack(side="left")
    tab.b124_duration=tk.StringVar(value="")
    ttk.Entry(range_row,textvariable=tab.b124_duration,width=9).pack(side="left",padx=(6,0))
    ttk.Button(replacement,text="Prepare one-pad replacement kit (.bbdk)…",
               command=lambda:_save_replacement(tab)).pack(anchor="w",pady=(7,5))
    ttk.Label(replacement,text="The other 15 encoded samples, physical-key mapping "
             "and voice rates are verified unchanged. "
             "The output is a new Mac kit file; it is NOT sent to FM-1.",
             style="Muted.TLabel",wraplength=790).pack(anchor="w")
    ttk.Label(frame,textvariable=tab.b124_status,wraplength=790).pack(anchor="w",pady=(9,9))
    ttk.Label(frame,text="NO HARDWARE TRANSFER: BBD1 storage allocation and "
              "firmware-side writer are not yet approved.",
              style="Muted.TLabel",wraplength=790).pack(anchor="w")

def _choose_kit(tab):
    if tab.running:return
    name=filedialog.askopenfilename(title="Open B-BOY 16-pad kit",
                                    filetypes=[("B-BOY Drum Kit","*.bbdk"),("All files","*.*")])
    if not name:return
    try:
        kit=drums.Kit.load(Path(name))
        tab.b124_kit_path.set(name)
        tab.b124_status.set(f"VALIDATED OFFLINE: 16 drum voices, "
                            f"{sum(len(x) for x in kit.samples):,} audio bytes")
    except Exception as e:messagebox.showerror("Drum kit refused",str(e))

def _inspect(tab):
    if tab.running:return
    try:
        kit=drums.Kit.load(Path(tab.b124_kit_path.get()))
        key=int(tab.b124_key.get().split()[0])
        voice=drums.KEY_TO_VOICE[key-1]
        tab.b124_status.set(
            f"PASS 16 voices · physical key {key:02d} -> voice {voice} "
            f"({kit.names[voice]}); {len(kit.samples[voice]):,} "
            f"of {drums.CAPACITY[voice]:,} bytes at {drums.RATES[voice]:,} Hz. "
            "No hardware accessed.")
    except Exception as e:messagebox.showerror("Drum kit validation",str(e))

def _choose_wav(tab):
    if tab.running:return
    filename=filedialog.askopenfilename(title="Select PCM drum WAV",
               filetypes=[("PCM WAV","*.wav"),("All files","*.*")])
    if filename:tab.b124_wav.set(filename)

def _save_replacement(tab):
    if tab.running:return
    try:
        source=Path(tab.b124_kit_path.get())
        wav=Path(tab.b124_wav.get())
        old=drums.Kit.load(source)
        key=int(tab.b124_key.get().split()[0])
        start=float(tab.b124_start.get())
        duration=None if not tab.b124_duration.get().strip() else float(tab.b124_duration.get())
        new=old.replace_wav(key,wav,start=start,duration=duration)
        voice=drums.KEY_TO_VOICE[key-1]
        if sum(a!=b for a,b in zip(old.samples,new.samples))!=1:
            raise drums.DrumError("exactly one drum voice must be replaced")
        output=filedialog.asksaveasfilename(title="Save NEW offline drum kit",
                 defaultextension=".bbdk",filetypes=[("B-BOY Drum Kit","*.bbdk")],
                 initialfile=f"FM812_Drums_Pad{key:02d}_Edited.bbdk")
        if not output:return
        dest=Path(output)
        if dest.exists() or dest.is_symlink():
            raise drums.DrumError("Refusing to overwrite existing kit. Choose a new filename.")
        new.save(dest)
        tab.b124_status.set(f"PASS: prepared new offline kit with key {key:02d} "
            f"-> voice {voice} ({new.names[voice]}). Other 15 voices preserved. "
            f"{dest}")
    except Exception as e:messagebox.showerror("Drum replacement stopped",str(e))
