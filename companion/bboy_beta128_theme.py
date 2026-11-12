"""B-BOY Beta1.2.8A / DUSTY CRATE — shared desktop/hardware visual tokens.

No MIDI, NOR or firmware operations. Bold warm labels, record-groove and
crate motifs can reduce later to monochrome outlines on the FM-1 LCD.
Deliberately original visual identity; no copied artist art or logos.
"""
from __future__ import annotations
from tkinter import ttk

# Warm / dusty / utility. Black + cream + one accent works on low-colour LCD.
INK="#161C1A"
SLATE="#222A27"
LIFT="#2C3631"
STROKE="#47554B"
PAPER="#ECE4C9"
DUST="#B8B69F"
ORANGE="#D98A49"
MOSS="#829575"
TEAL="#83AB9B"
PLUM="#A999BC"
WARNING="#E1AF76"
PALETTE={
    "ink":INK,"panel":SLATE,"raised":LIFT,"stroke":STROKE,
    "paper":PAPER,"muted":DUST,"accent":ORANGE,
    "sample":TEAL,"drum":ORANGE,"synth":PLUM,
    "project":MOSS,"warning":WARNING,
}

# Compact visual grammar for later 128px-class or monochrome hardware UI.
HARDWARE_TOKENS={
    "black":"ink","white":"paper","accent":"accent",
    "line_weight":1,"minimum_label_px":7,"no_required_gradients":True,
    "portable_motifs":("vinyl-ring","crate-label","pad-outline","bar-meter"),
}

def apply(root):
    """Non-destructive ttk palette; native OS widgets need no custom fonts."""
    style=ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")
    style.configure(".",background=INK,foreground=PAPER,
                    font=("Helvetica",11))
    style.configure("TFrame",background=INK)
    style.configure("TLabel",background=INK,foreground=PAPER)
    style.configure("Muted.TLabel",background=INK,foreground=DUST)
    style.configure("Title.TLabel",background=INK,foreground=ORANGE,
                    font=("Helvetica",17,"bold"))
    style.configure("TLabelFrame",background=INK,foreground=ORANGE,
                    bordercolor=STROKE,relief="solid",borderwidth=1)
    style.configure("TLabelFrame.Label",background=INK,foreground=ORANGE,
                    font=("Helvetica",10,"bold"))
    style.configure("TButton",background=LIFT,foreground=PAPER,
                    borderwidth=1,bordercolor=STROKE,relief="flat",
                    focusthickness=1,focuscolor=ORANGE,
                    padding=(12,7),font=("Helvetica",10,"bold"))
    style.map("TButton",
              background=[("pressed",MOSS),("active",STROKE)],
              foreground=[("disabled",DUST),("active",PAPER)])
    style.configure("CrateAccent.TButton",background=ORANGE,
                    foreground=INK,borderwidth=0,padding=(13,9),
                    font=("Helvetica",10,"bold"))
    style.map("CrateAccent.TButton",
              background=[("active",WARNING),("pressed",MOSS)],
              foreground=[("active",INK)])
    style.configure("TNotebook",background=INK,borderwidth=0,
                    tabmargins=(4,4,4,0))
    style.configure("TNotebook.Tab",background=SLATE,foreground=DUST,
                    padding=(11,7),font=("Helvetica",10,"bold"))
    style.map("TNotebook.Tab",background=[("selected",LIFT),("active",STROKE)],
              foreground=[("selected",PAPER),("active",PAPER)])
    style.configure("TCombobox",fieldbackground=LIFT,background=LIFT,
                    foreground=PAPER,arrowcolor=ORANGE,padding=5)
    style.map("TCombobox",fieldbackground=[("readonly",LIFT)],
              foreground=[("readonly",PAPER)])
    style.configure("TEntry",fieldbackground=LIFT,foreground=PAPER,
                    insertcolor=PAPER,bordercolor=STROKE,padding=5)
    style.configure("TCheckbutton",background=INK,foreground=PAPER)
    style.configure("TRadiobutton",background=INK,foreground=PAPER)
    style.configure("TScrollbar",background=STROKE,troughcolor=INK,
                    arrowcolor=PAPER,borderwidth=0)
    return style

def text_contrast_pair():
    """Monochrome fallback for future tiny hardware screen."""
    return INK,PAPER
