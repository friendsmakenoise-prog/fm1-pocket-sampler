"""Beta1.2.8A DUSTY CRATE: clean landing and reversible legacy access.

The old FM791/803/804 Crate is kept in bboy_crate.py and loaded only
on explicit Advanced/Legacy request. It is never auto-selected.
No transfer, firmware, USB, storage or project implementation is edited.
"""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk
import bboy_crate as legacy
import bboy_beta128_theme as theme

ROUTES={
    "samples":("sample",None),
    "drums":("Bank Transfer","Drum Samples"),
    "synth":("Bank Transfer","DX7 bank"),
    "projects":("projects",None),
    "record":("record",None),
    "device":("device",None),
    "abc-send":("Bank Transfer","Sample A / B / C"),
}
CARDS=(
    ("01","SAMPLES A/B/C","DIG / TRIM / FLIP","Sculpt your loops and send them.",theme.TEAL,"samples"),
    ("02","DRUMS","HIT / CHOP / SWAP","16 sounds. Your own one-shots.",theme.ORANGE,"drums"),
    ("03","SYNTH + BANKS","PATCH / BASS / BANK","DX7 voices and bass patches.",theme.PLUM,"synth"),
    ("04","PROJECTS","SAVE / RECALL","Hold onto the whole beat.",theme.MOSS,"projects"),
    ("05","RECORD","CAPTURE / LOOP","Catch an idea while it's fresh.",theme.TEAL,"record"),
    ("06","DEVICE","CONNECT / CHECK","Felucca, storage and maintenance.",theme.ORANGE,"device"),
)

def _subnotebook(widget):
    """The proven BankTransferTab owns its own 3-page Notebook."""
    for child in widget.winfo_children():
        if isinstance(child,ttk.Notebook):
            labels=[child.tab(item,"text").strip() for item in child.tabs()]
            if "Drum Samples" in labels and "DX7 bank" in labels:
                return child
        found=_subnotebook(child)
        if found:return found
    return None

def _bank_tab(notebook):
    for item in notebook.tabs():
        if "Bank Transfer" in notebook.tab(item,"text"):
            return notebook.nametowidget(item)
    return None

def _route(book,tabs,key):
    """Return (top-level target, optional nested page) without side effects."""
    target,inner=ROUTES[key]
    if target=="Bank Transfer":
        holder=_bank_tab(book)
        if holder is None:
            fallback=tabs.get("drums" if key=="drums" else "sample")
            if fallback is None:raise ValueError("Bank Transfer page is missing")
            return fallback,None
        nest=_subnotebook(holder)
        if nest is None:raise ValueError("Full Bank Transfer notebook is missing")
        pages={nest.tab(item,"text").strip():item for item in nest.tabs()}
        if inner not in pages:raise ValueError("Missing proven bank transfer panel: "+inner)
        return holder,(nest,pages[inner])
    frame=tabs.get(target)
    if frame is None:raise ValueError("Missing complete Companion section: "+target)
    return frame,None

class CrateHome:
    def __init__(self,notebook,root,tabs,destination,sample_slot,status):
        self.book=notebook
        self.root=root
        self.tabs=tabs
        self.destination=destination
        self.sample_slot=sample_slot
        self.status=status
        self._ports=None
        self._legacy=None
        self.frame=ttk.Frame(notebook)
        theme.apply(root)
        root.title("B-BOY // THE CRATE · Companion 1.2.8A · FM-1_816")

        shell=tk.Canvas(self.frame,bg=theme.INK,highlightthickness=0)
        scroll=ttk.Scrollbar(self.frame,orient="vertical",command=shell.yview)
        shell.configure(yscrollcommand=scroll.set)
        shell.pack(side="left",fill="both",expand=True)
        scroll.pack(side="right",fill="y")
        content=tk.Frame(shell,bg=theme.INK)
        win=shell.create_window((0,0),window=content,anchor="nw")
        content.bind("<Configure>",
                     lambda e:shell.configure(scrollregion=shell.bbox("all")))
        shell.bind("<Configure>",lambda e:shell.itemconfigure(win,width=e.width))

        top=tk.Frame(content,bg=theme.INK,padx=26,pady=22)
        top.pack(fill="x")
        tag=tk.Frame(top,bg=theme.INK)
        tag.pack(fill="x")
        tk.Label(tag,text="B-BOY  /  FM-1_816",bg=theme.INK,
                 fg=theme.MOSS,font=("Menlo",11,"bold")).pack(anchor="w")
        art=tk.Frame(top,bg=theme.INK)
        art.pack(fill="x",pady=(7,1))
        words=tk.Frame(art,bg=theme.INK)
        words.pack(side="left",fill="x",expand=True)
        tk.Label(words,text="THE CRATE.",bg=theme.INK,fg=theme.PAPER,
                 font=("Helvetica",36,"bold")).pack(anchor="w")
        tk.Label(words,text="DIG  /  CHOP  /  FLIP  /  REPEAT",
                 bg=theme.INK,fg=theme.ORANGE,
                 font=("Menlo",11,"bold")).pack(anchor="w",pady=(4,8))
        disc=tk.Canvas(art,bg=theme.INK,width=124,height=112,
                       highlightthickness=0)
        disc.pack(side="right",padx=(10,1))
        disc.create_oval(5,3,108,106,fill=theme.SLATE,outline=theme.ORANGE,width=2)
        for edge in (15,24,33,42):
            disc.create_oval(5+edge,3+edge,108-edge,106-edge,
                            outline=theme.STROKE,width=1)
        disc.create_oval(44,42,69,67,fill=theme.ORANGE,
                         outline=theme.PAPER,width=1)
        disc.create_oval(54,52,59,57,fill=theme.INK,outline="")
        tk.Frame(top,bg=theme.ORANGE,height=3).pack(fill="x",pady=(11,12))
        tk.Label(top,text="Your beats. Your sound. Pick a side and get to work.",
                 bg=theme.INK,fg=theme.DUST,font=("Helvetica",11)).pack(anchor="w")

        grid=tk.Frame(content,bg=theme.INK,padx=20,pady=6)
        grid.pack(fill="x")
        self._tiles=[]
        for number,title,tagline,description,accent,key in CARDS:
            card=tk.Frame(grid,bg=theme.SLATE,highlightthickness=1,
                          highlightbackground=theme.STROKE,padx=15,pady=12)
            tk.Label(card,text=f"#{number}  /  {tagline}",
                     bg=theme.SLATE,fg=accent,
                     font=("Menlo",10,"bold")).pack(anchor="w")
            tk.Label(card,text=title,bg=theme.SLATE,fg=theme.PAPER,
                     font=("Helvetica",17,"bold")).pack(anchor="w",pady=(7,3))
            tk.Label(card,text=description,bg=theme.SLATE,fg=theme.DUST,
                     font=("Helvetica",10),anchor="w",wraplength=290).pack(
                     anchor="w",pady=(0,12))
            ttk.Button(card,text="OPEN  "+title+"  →",style="CrateAccent.TButton"
                       if key=="drums" else "TButton",
                       command=lambda k=key:self.navigate(k)).pack(anchor="w")
            self._tiles.append(card)
        self._columns=None
        grid.bind("<Configure>",self._relayout)
        self._grid=grid

        foot=tk.Frame(content,bg=theme.INK,padx=26,pady=14)
        foot.pack(fill="x")
        tk.Frame(foot,bg=theme.STROKE,height=1).pack(fill="x",pady=(6,15))
        tk.Label(foot,text="UNDER THE HOOD  /  ALL ORIGINAL TOOLS KEPT",
                 bg=theme.INK,fg=theme.MOSS,
                 font=("Menlo",10,"bold")).pack(anchor="w")
        tk.Label(foot,text="The full A/B/C, DX7/Bass, project, recording and "
                 "recovery tools are still here. Legacy labs are tucked away.",
                 bg=theme.INK,fg=theme.DUST,justify="left",
                 wraplength=760,font=("Helvetica",10)).pack(anchor="w",pady=(5,10))
        ttk.Button(foot,text="ADVANCED / LEGACY TOOLS  →",
                   command=self.open_legacy).pack(anchor="w",pady=(0,12))
        tk.Label(foot,text="DUSTY CRATE  /  ORIGINAL SOUNDS, NEW TRICKS",
                 bg=theme.INK,fg=theme.ORANGE,
                 font=("Menlo",9,"bold")).pack(anchor="w",pady=(4,8))

    def _relayout(self,event):
        cols=2 if event.width>=690 else 1
        if cols==self._columns:return
        self._columns=cols
        for tile in self._tiles:tile.grid_forget()
        for col in range(2):
            self._grid.grid_columnconfigure(col,weight=1 if col<cols else 0,
                                            uniform="crate" if col<cols else "")
        for i,tile in enumerate(self._tiles):
            tile.grid(row=i//cols,column=i%cols,padx=6,pady=7,sticky="nsew")

    def navigate(self,key):
        try:
            selected,nested=_route(self.book,self.tabs,key)
            self.book.select(selected)
            if nested:
                nested[0].select(nested[1])
            self.status.set("B-BOY / "+key.upper()+" ready.")
        except (ValueError,tk.TclError) as exc:
            self.status.set("Navigation stopped: "+str(exc))

    def edit_slot(self,ch):
        if ch not in "ABC":return
        self.sample_slot.set(ch)
        self.navigate("samples")

    def attach_ports(self,midi_input_var,midi_output_var):
        self._ports=(midi_input_var,midi_output_var)
        if self._legacy is not None:
            self._legacy.attach_ports(midi_input_var,midi_output_var)

    def open_legacy(self):
        """Build original developer UI only on request, never at startup."""
        if self._legacy is None:
            self._legacy=legacy.CrateHome(self.book,self.root,self.tabs,
                           self.destination,self.sample_slot,self.status)
            if self._ports is not None:
                self._legacy.attach_ports(*self._ports)
            self.book.add(self._legacy.frame,text="  Legacy / Labs  ")
        else:
            self.book.add(self._legacy.frame,text="  Legacy / Labs  ")
        self.book.select(self._legacy.frame)
        self.status.set("Advanced/legacy: old FM-era experiments. "
                        "Use modern Bank Transfer for FM816 writes.")
