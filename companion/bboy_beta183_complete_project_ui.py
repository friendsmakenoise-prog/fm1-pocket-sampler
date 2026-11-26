"""Complete Companion Projects page extension, capture and preview only."""
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import bboy_beta183_complete_project as full
import bboy_beta183_complete_capture as capture
import bboy_usb as usb

LABELS={"song":"Song, patterns, mixer and FX","sample_A":"Sample A",
        "sample_B":"Sample B","sample_C":"Sample C","drums":"All 16 drum sounds",
        "dx7_bass":"DX7 + Bass preset banks"}

def busy(companion,recovery):
    # Existing workers expose these flags. Check before opening any port.
    objects=[companion,recovery,*vars(companion).values(),*vars(recovery).values()]
    return any(getattr(obj,key,False) is True for obj in objects
               for key in ("running","working","busy","backup_busy","restore_busy",
                           "fm821_busy","quick_busy","complete_project_busy"))

def install_project_controls(frame,crate):
    """Add one panel on existing Projects page; original callbacks retained."""
    if getattr(frame,"_bb183_complete_controls",False):raise ValueError("duplicate complete project panel")
    frame._bb183_complete_controls=True
    original=frame.winfo_children()
    pane=ttk.LabelFrame(frame,text="Complete project · song + current sounds",padding=10)
    if original:pane.pack(before=original[0],fill="x",pady=(0,8))
    else:pane.pack(fill="x",pady=(0,8))
    ttk.Label(pane,text="Save one self-contained .bboyproj; the original song-only tools remain below.",
              wraplength=700).pack(anchor="w")
    row=ttk.Frame(pane);row.pack(anchor="w",pady=5)
    ttk.Button(row,text="Save Complete Project…",command=lambda:save_dialog(crate)).pack(side="left",padx=(0,8))
    ttk.Button(row,text="Open Complete Project / Restore Preview…",
               command=lambda:preview_dialog(crate.root)).pack(side="left")
    ttk.Label(pane,text="FM821 read-only capture; selective restore is preview only.",
              wraplength=700).pack(anchor="w")

def save_dialog(crate):
    root=crate.root;comp=crate.companion;rec=crate.recovery
    try:
        full.need(not busy(comp,rec),"another Companion job is active")
        tab=comp.bank_transfer
        port=tab._selected_port()
        ports=usb.list_ports()
        full.need(port in ports.inputs and port in ports.outputs,"select the matching FM821 input/output in Transfers")
    except Exception as exc:messagebox.showerror("Complete project not ready",str(exc),parent=root);return
    target=filedialog.asksaveasfilename(parent=root,title="Save Complete Project",
                defaultextension=".bboyproj",filetypes=[("B-Boy project","*.bboyproj")])
    if not target:return
    if not messagebox.askokcancel("Capture current song and sounds",
            "Stop playback/recording, release keys, and create the current saved song snapshot (HOME, REC). "
            "Keep the FM-1 idle and connected, and close other MIDI applications. "
            "This reads the song before and after a full double-read sound capture. "
            "No hardware writes. Continue?",parent=root):return
    if busy(comp,rec):messagebox.showwarning("Transfer busy","Wait for the active job to finish.",parent=root);return
    # Modal grab prevents new local UI commands during this job. Existing
    # transfer running flag prevents inherited bank jobs. External MIDI
    # applications and physical edits are NOT locked by this mechanism.
    win=tk.Toplevel(root);win.title("Saving complete project");win.transient(root)
    win.protocol("WM_DELETE_WINDOW",lambda:None)
    label=tk.StringVar(master=win,value="Reading song…")
    ttk.Label(win,textvariable=label,wraplength=460,padding=15).pack(fill="x")
    bar=ttk.Progressbar(win,maximum=100,length=420);bar.pack(padx=15,pady=(0,15))
    events=queue.Queue()
    rec.complete_project_busy=True;tab.running=True
    win.grab_set()
    def progress(stage,done,total):events.put(("progress",(stage,done,total)))
    def worker():
        try:events.put(("saved",capture.capture(target,port,port,progress)))
        except Exception as exc:events.put(("failed",str(exc)))
    def poll():
        try:
            while True:
                kind,value=events.get_nowait()
                if kind=="progress":
                    phase,done,total=value;label.set(f"{phase}: {done}/{total}")
                    bar["value"]=100*done/total if total else 0
                    continue
                rec.complete_project_busy=False;tab.running=False
                win.grab_release();win.destroy()
                if kind=="saved":
                    messagebox.showinfo("Complete project saved",
                        "Verified song and all sound banks saved in:\n"+target+
                        "\n\nUse Open Complete Project / Restore Preview to inspect it.",parent=root)
                else:messagebox.showerror("Complete capture stopped",value,parent=root)
                return
        except queue.Empty:root.after(120,poll)
    try:
        threading.Thread(target=worker,daemon=True,name="B183-COMPLETE-CAPTURE").start()
        root.after(120,poll)
    except Exception:
        rec.complete_project_busy=False;tab.running=False
        win.grab_release();win.destroy()
        raise

def preview_dialog(root):
    target=filedialog.askopenfilename(parent=root,title="Open Complete Project",
                         filetypes=[("B-Boy project","*.bboyproj")])
    if not target:return
    try:doc=full.verify(target)
    except Exception as exc:
        messagebox.showerror("Complete project unavailable",
            str(exc)+"\nFor older song-only files, use the original Open desktop project button.",parent=root);return
    win=tk.Toplevel(root);win.title("Complete Project — Restore Preview");win.transient(root)
    ttk.Label(win,text=Path(target).name,padding=10).pack(anchor="w")
    ttk.Label(win,text="Choose what to restore. Unchecked groups stay on the instrument. Preview only; no device writes.",
              wraplength=460,padding=10).pack(anchor="w")
    choices={k:tk.BooleanVar(master=win,value=True) for k in full.COMPONENTS}
    for key,var in choices.items():ttk.Checkbutton(win,text=LABELS[key],variable=var).pack(anchor="w",padx=12,pady=3)
    summary=tk.StringVar(master=win)
    def update(*_):
        selected=[k for k,v in choices.items() if v.get()]
        keep=[LABELS[k] for k in choices if k not in selected]
        summary.set("Restore: "+(", ".join(LABELS[k] for k in selected) or "Nothing")+
                    "\nKeep: "+(", ".join(keep) or "Nothing")+
                    "\nSong includes drum patterns, mixer and FX even if drum sounds are kept.")
    for v in choices.values():v.trace_add("write",update)
    update()
    ttk.Label(win,textvariable=summary,wraplength=460,padding=10).pack(anchor="w")
    ttk.Label(win,text="Capture provenance: "+doc["pairing_provenance"],wraplength=460,padding=10).pack(anchor="w")
    ttk.Button(win,text="Close preview",command=win.destroy).pack(pady=10)
