"""B-BOY Beta1.2.8B: concise musical tasks and fewer visible tabs.

The proven FM816 transport widgets still own their existing callbacks.
Only one BankTransferTab exists. Old Crate, 16-drum, firmware, storage
and diagnostic modules remain accessible from Advanced; hidden != deleted.
"""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk, messagebox

import bboy_beta128_theme as theme
import bboy_crate as original_crate
import bboy_beta128b_recovery as recovery
from bboy_beta128_crate import _subnotebook

# A title, one useful description and two explicit actions (no taglines).
TASKS=(
 ("SAMPLES A/B/C","Edit or load a sample, then send it to a slot.",
  theme.TEAL,(("Edit samples","samples"),("Send / replace","abc-send"))),
 ("DRUMS","Select a pad and WAV, or save the current kit.",
  theme.ORANGE,(("Replace a drum","drums"),("Save current kit","save-drums"))),
 ("DX7 + BASS","Load, edit or transfer a verified preset bank.",
  theme.PLUM,(("Open banks","synth"),("Restore bank","restore"))),
 ("PROJECTS","Save a project to Mac or load one for the FM-1.",
  theme.MOSS,(("Open projects","projects"),)),
 ("RECORD","Record, trim and prepare audio for your samples.",
  theme.TEAL,(("Open recorder","record"),)),
 ("RESTORE SOUNDS","Restore verified A/B/C and DX7+Bass backups after an update.",
  theme.ORANGE,(("Open restore tools","restore"),)),
)
MAIN_LABELS=("THE CRATE","SAMPLES A/B/C","BANK TRANSFER",
             "PROJECTS","RESTORE SOUNDS")

def _current_text(book,frame):
    return book.tab(frame,"text").strip()

def _find_label(book,fragment):
    for item in book.tabs():
        widget=book.nametowidget(item)
        if fragment.lower() in book.tab(item,"text").strip().lower():
            return widget
    raise ValueError("Full Companion section missing: "+fragment)

def _route(book,tabs,companion,key,recovery_frame):
    """Pure route resolution with existing widget instances only."""
    if key=="restore":return recovery_frame,None,"Restore Sounds"
    if key in ("drums","synth","abc-send"):
        bank=getattr(companion,"bank_transfer",None)
        if bank is None:raise ValueError("Full Bank Transfer is not ready")
        panel=_subnotebook(bank.frame)
        if panel is None:raise ValueError("Full bank transfer controls missing")
        names={panel.tab(item,"text").strip():item for item in panel.tabs()}
        requested={"drums":"Drum Samples",
                   "synth":"DX7 bank",
                   "abc-send":"Sample A / B / C"}[key]
        if requested not in names:raise ValueError("Missing existing "+requested+" controls")
        return bank.frame,(panel,names[requested]),{
             "drums":"Drums","synth":"DX7 + Bass",
             "abc-send":"Sample Transfer"}[key]
    if key in ("samples","projects","record","device"):
        mapped={"samples":"sample","projects":"projects",
                "record":"record","device":"device"}[key]
        if mapped not in tabs:raise ValueError("Full Companion page missing: "+mapped)
        return tabs[mapped],None,{
            "samples":"Samples A/B/C","projects":"Projects",
            "record":"Record","device":"Device"}[key]
    if key=="storage":return _find_label(book,"Sample Stora"),None,"Storage"
    if key=="firmware":return _find_label(book,"Build & Inst"),None,"Firmware Tools"
    raise ValueError("Unknown Companion section: "+key)

class CrateHome:
    def __init__(self,notebook,root,tabs,destination,sample_slot,status,*,companion):
        self.book=notebook
        self.root=root
        self.tabs=tabs
        self.companion=companion
        self.destination=destination
        self.sample_slot=sample_slot
        self.status=status
        self._ports=None
        self._legacy=None
        self._active=None
        self.frame=ttk.Frame(notebook)
        theme.apply(root)
        root.title("B-BOY // THE CRATE · Companion 1.2.8B · FM-1_816")
        self.recovery=recovery.RecoveryPanel(notebook,companion,self.navigate)
        # Construct Recovery but don't add as a visible tab until routing.
        # Notebooks own all other pages already; access remains reversible.

        canvas=tk.Canvas(self.frame,bg=theme.INK,highlightthickness=0)
        scroll=ttk.Scrollbar(self.frame,orient="vertical",command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left",fill="both",expand=True)
        scroll.pack(side="right",fill="y")
        inner=tk.Frame(canvas,bg=theme.INK)
        win=canvas.create_window((0,0),window=inner,anchor="nw")
        inner.bind("<Configure>",lambda e:canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",lambda e:canvas.itemconfigure(win,width=e.width))

        header=tk.Frame(inner,bg=theme.INK,padx=24,pady=18)
        header.pack(fill="x")
        tk.Label(header,text="B-BOY  /  FM-1_816",bg=theme.INK,fg=theme.MOSS,
                 font=("Menlo",10,"bold")).pack(anchor="w")
        tk.Label(header,text="THE CRATE",bg=theme.INK,fg=theme.PAPER,
                 font=("Helvetica",31,"bold")).pack(anchor="w",pady=(4,2))
        tk.Label(header,text="Choose what you want to work on.",
                 bg=theme.INK,fg=theme.DUST,
                 font=("Helvetica",11)).pack(anchor="w",pady=(0,12))
        tk.Frame(header,bg=theme.ORANGE,height=2).pack(fill="x")

        self.cards=[]
        grid=tk.Frame(inner,bg=theme.INK,padx=19,pady=9)
        grid.pack(fill="x")
        for title,description,accent,buttons in TASKS:
            panel=tk.Frame(grid,bg=theme.SLATE,padx=16,pady=13,
                           highlightbackground=theme.STROKE,highlightthickness=1)
            tk.Label(panel,text=title,bg=theme.SLATE,fg=accent,
                     font=("Helvetica",15,"bold")).pack(anchor="w")
            tk.Label(panel,text=description,bg=theme.SLATE,fg=theme.PAPER,
                     justify="left",wraplength=320,
                     font=("Helvetica",10)).pack(anchor="w",pady=(6,13))
            bar=ttk.Frame(panel)
            bar.pack(anchor="w")
            for label,key in buttons:
                ttk.Button(bar,text=label,
                    style="CrateAccent.TButton" if key=="drums" else "TButton",
                    command=lambda k=key:self.navigate(k)).pack(
                      side="left",padx=(0,8))
            self.cards.append(panel)
        self._layout=None
        self._grid=grid
        grid.bind("<Configure>",self._relayout)

        footer=tk.Frame(inner,bg=theme.INK,padx=24,pady=16)
        footer.pack(fill="x")
        tk.Frame(footer,bg=theme.STROKE,height=1).pack(fill="x",pady=(0,12))
        bar=ttk.Frame(footer);bar.pack(anchor="w")
        for label,key in (("Device / USB","device"),
                          ("Storage","storage"),
                          ("Firmware tools","firmware")):
            ttk.Button(bar,text=label,command=lambda k=key:self.navigate(k)).pack(
                side="left",padx=(0,9))
        ttk.Button(footer,text="Advanced / Legacy tools",
                   command=self.open_legacy).pack(anchor="w",pady=(12,0))
        # Delay hiding until the main program has added Bank Transfer.
        root.after_idle(self._compact_tabs)

    def _relayout(self,event):
        cols=2 if event.width>=720 else 1
        if cols==self._layout:return
        self._layout=cols
        for item in self.cards:item.grid_forget()
        for col in range(2):
            self._grid.grid_columnconfigure(col,weight=1 if col<cols else 0)
        for n,item in enumerate(self.cards):
            item.grid(row=n//cols,column=n%cols,sticky="nsew",padx=6,pady=6)

    def _compact_tabs(self):
        """Keep Home + the core editor tabs, not nine old lab tabs."""
        try:
            keep={self.frame,self.tabs.get("sample"),self.tabs.get("projects")}
            if getattr(self.companion,"bank_transfer",None) is not None:
                keep.add(self.companion.bank_transfer.frame)
            for name in self.book.tabs():
                widget=self.book.nametowidget(name)
                if widget not in keep:self.book.hide(widget)
            self.book.tab(self.frame,text="Home")
            if self.tabs.get("sample") in keep:
                self.book.tab(self.tabs["sample"],text="Samples")
            if self.tabs.get("projects") in keep:
                self.book.tab(self.tabs["projects"],text="Projects")
            if getattr(self.companion,"bank_transfer",None) is not None:
                self.book.tab(self.companion.bank_transfer.frame,text="Transfers")
            self.book.select(self.frame)
        except (tk.TclError,ValueError) as exc:
            self.status.set("Navigation could not be condensed: "+str(exc))

    def navigate(self,key):
        if key=="save-drums":
            try:
                self.recovery.save_kit()
            except Exception as exc:messagebox.showerror("Drum kit",str(exc))
            return
        try:
            frame,nested,label=_route(self.book,self.tabs,self.companion,
                                      key,self.recovery.frame)
            if frame not in tuple(self.book.nametowidget(t) for t in self.book.tabs()):
                self.book.add(frame,text=label)
            else:
                # add() unhides a previously hidden tab, without new widgets
                self.book.add(frame,text=label)
                self.book.tab(frame,text=label)
            self.book.select(frame)
            if nested:nested[0].select(nested[1])
            # Hide only previous transient section; essential editor
            # pages remain visible and original shortcut buttons still work.
            keep={self.frame,self.tabs.get("sample"),self.tabs.get("projects")}
            bank=getattr(self.companion,"bank_transfer",None)
            if bank is not None:keep.add(bank.frame)
            previous=self._active
            if previous is not None and previous!=frame and previous not in keep:
                self.book.hide(previous)
            self._active=frame
            self.status.set(label+" ready.")
        except (ValueError,tk.TclError) as exc:
            messagebox.showerror("Page unavailable",str(exc))

    def edit_slot(self,slot):
        if slot in "ABC":
            self.sample_slot.set(slot)
            self.navigate("samples")

    def attach_ports(self,input_var,output_var):
        self._ports=(input_var,output_var)
        if self._legacy is not None:
            self._legacy.attach_ports(input_var,output_var)

    def open_legacy(self):
        # Preserve complete obsolete FM791/803/804 lab in an opt-in tab,
        # never launch its MIDI/read/write flows merely by opening it.
        if self._legacy is None:
            self._legacy=original_crate.CrateHome(
                 self.book,self.root,self.tabs,self.destination,
                 self.sample_slot,self.status)
            if self._ports:self._legacy.attach_ports(*self._ports)
        self.book.add(self._legacy.frame,text="Legacy tools")
        self.book.select(self._legacy.frame)
        self._active=self._legacy.frame
