"""B185 full Companion Projects pane; selected restore with explicit commit."""
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import bboy_beta183_complete_project_ui as previous
import bboy_beta183_complete_project as full
import bboy_beta185_selective_restore as restore
import bboy_usb as usb

LABELS=previous.LABELS

def install_project_controls(frame,crate):
    if getattr(frame,"_bb183_complete_controls",False):raise ValueError("duplicate project controls")
    frame._bb183_complete_controls=True
    original=frame.winfo_children()
    panel=ttk.LabelFrame(frame,text="Complete project · song + current sounds",padding=10)
    if original:panel.pack(before=original[0],fill="x",pady=(0,8))
    else:panel.pack(fill="x",pady=(0,8))
    ttk.Label(panel,text="Save one self-contained project, or restore only the parts you choose.",wraplength=700).pack(anchor="w")
    row=ttk.Frame(panel);row.pack(anchor="w",pady=5)
    ttk.Button(row,text="Save Complete Project…",command=lambda:previous.save_dialog(crate)).pack(side="left",padx=(0,8))
    ttk.Button(row,text="Open Complete Project / Restore…",command=lambda:open_dialog(crate)).pack(side="left")
    ttk.Label(panel,text="FM821: verified backup before writes; identical sounds skipped. Existing song-only controls below.",
              wraplength=700).pack(anchor="w")

def open_dialog(crate):
    root=crate.root
    if previous.busy(crate.companion,crate.recovery):return
    target=filedialog.askopenfilename(parent=root,title="Open Complete Project",
                         filetypes=[("B-Boy project","*.bboyproj")])
    if not target:return
    try:doc=full.verify(target)
    except Exception as exc:
        messagebox.showerror("Complete project unavailable",str(exc)+
            "\nUse the original project tools for older song-only files.",parent=root);return
    win=tk.Toplevel(root);win.title("Restore Complete Project");win.transient(root)
    ttk.Label(win,text=Path(target).name,padding=10).pack(anchor="w")
    ttk.Label(win,text="Choose the parts to restore. Unchecked sounds stay on the FM-1.",
              wraplength=480,padding=10).pack(anchor="w")
    choices={k:tk.BooleanVar(master=win,value=True) for k in restore.ORDER}
    for key,var in choices.items():ttk.Checkbutton(win,text=LABELS[key],variable=var).pack(anchor="w",padx=12,pady=3)
    row=ttk.Frame(win);row.pack(fill="x",padx=10,pady=5)
    ttk.Button(row,text="Select all",command=lambda:[v.set(True) for v in choices.values()]).pack(side="left",padx=4)
    ttk.Button(row,text="Song only",command=lambda:[v.set(k=="song") for k,v in choices.items()]).pack(side="left",padx=4)
    ttk.Button(row,text="Clear",command=lambda:[v.set(False) for v in choices.values()]).pack(side="left",padx=4)
    audit=tk.BooleanVar(master=win,value=False)
    ttk.Checkbutton(win,text="Full independent post-restore audit (slower)",variable=audit).pack(anchor="w",padx=12,pady=5)
    ttk.Label(win,text="Standard: verify changed banks; drum changes always use full audit.",wraplength=480,padding=5).pack(anchor="w")
    summary=tk.StringVar(master=win)
    def update(*_):
        selected=[k for k,v in choices.items() if v.get()]
        keep=[LABELS[k] for k in choices if k not in selected]
        summary.set("Restore: "+(", ".join(LABELS[k] for k in selected) or "Nothing")+
                    "\nKeep: "+(", ".join(keep) or "Nothing")+
                    "\nSong includes patterns, mixer and FX even when drum sounds are kept.")
        run.configure(state="normal" if selected else "disabled")
    ttk.Label(win,textvariable=summary,wraplength=480,padding=10).pack(anchor="w")
    provenance=("Same-session song and sound capture" if
        doc["pairing_provenance"]==full.CAPTURE_PROVENANCE else "Manually paired existing archives")
    ttk.Label(win,text=provenance,padding=10).pack(anchor="w")
    def begin():
        selected=tuple(k for k,v in choices.items() if v.get())
        try:
            restore.selection(selected);restore.runtime_gate()
            if previous.busy(crate.companion,crate.recovery):raise ValueError("another transfer is active")
            port=crate.companion.bank_transfer._selected_port()
            ports=usb.list_ports()
            if port not in ports.inputs or port not in ports.outputs:raise ValueError("select matching FM821 port in Transfers")
        except Exception as exc:messagebox.showerror("Restore not ready",str(exc),parent=win);return
        folder=filedialog.askdirectory(parent=win,title="Choose folder for Before Restore backup",mustexist=True)
        if not folder:return
        if not messagebox.askokcancel("Prepare restore (read only)",
            "Stop playback and recording; release keys and save the current song snapshot on HOME. "
            "Do not edit sounds or the song, disconnect USB or run other MIDI apps. "
            "A backup will be saved before any writes. Continue to read-only preflight?",parent=win):return
        if previous.busy(crate.companion,crate.recovery):return
        full_audit=bool(audit.get())
        win.destroy();run_job(crate,target,selected,port,folder,full_audit)
    run=ttk.Button(win,text="Restore Selected…",command=begin);run.pack(pady=8)
    ttk.Button(win,text="Cancel",command=win.destroy).pack(pady=(0,10))
    for v in choices.values():v.trace_add("write",update)
    update()

def run_job(crate,target,selected,port,folder,full_audit=False):
    root=crate.root;rec=crate.recovery;tab=crate.companion.bank_transfer
    if previous.busy(crate.companion,rec):return
    win=tk.Toplevel(root);win.title("Selective project restore");win.transient(root)
    win.protocol("WM_DELETE_WINDOW",lambda:None)
    label=tk.StringVar(master=win,value="Reading current state — no writes")
    ttk.Label(win,textvariable=label,wraplength=520,padding=15).pack(fill="x")
    bar=ttk.Progressbar(win,maximum=100,length=480);bar.pack(padx=15,pady=(0,15))
    events=queue.Queue()
    win.grab_set();rec.complete_project_busy=True;tab.running=True
    released=False
    def release():
        nonlocal released
        if released:return
        released=True
        rec.complete_project_busy=False;tab.running=False
        try:win.grab_release();win.destroy()
        except tk.TclError:pass
    def progress(stage,done,total):events.put(("progress",(stage,done,total)))
    def confirm():
        gate=threading.Event();answer=[]
        events.put(("confirm",(gate,answer)))
        if not gate.wait(120) or not answer or not answer[0]:
            raise RuntimeError("Physical confirmation cancelled/timed out; stop")
    def prepare():
        try:
            p=(restore.prepare_song_only(target,port,folder,progress)
               if selected==("song",) else restore.prepare(target,selected,port,folder,progress))
            events.put(("offer",p))
        except Exception as exc:events.put(("failed",str(exc)))
    def execute(p):
        try:
            result=(restore.execute_song_only(p,restore.CONSENT,progress)
                   if isinstance(p,restore.PreparedSong) else
                   restore.execute(p,restore.CONSENT,confirm=confirm,progress=progress,full_audit=full_audit))
            events.put(("done",result))
        except Exception as exc:events.put(("failed",str(exc)+"\nBefore Restore: "+str(p.backup_path)))
    def poll():
        try:
            while True:
                kind,value=events.get_nowait()
                if kind=="progress":
                    phase,done,total=value;label.set(f"{phase}: {done}/{total}")
                    bar["value"]=100*done/total if total else 0
                elif kind=="offer":
                    plan=value.summary()
                    text=("Write: "+(", ".join(LABELS[k] for k in plan["changes"]) or "Nothing")+
                         "\nSkip identical: "+(", ".join(LABELS[k] for k in plan["skip_identical"]) or "None")+
                         "\nPreserve: "+(", ".join(LABELS[k] for k in plan["preserve"]) or "None")+
                         "\n\nVerified Before Restore backup:\n"+plan["backup"])
                    if plan["reboot_between_sounds_and_song"]:
                        text+=("\nVerification: full independent audit." if full_audit or plan["drum_pads"]
                               else "\nVerification: changed banks only (writer readback).")
                        if plan["song_pending_after_reboot"]:
                            text+="\nThe selected song must be recalled after reboot, even if it currently matches."
                        text+="\n\nSound replacement requires a reboot before song recall. Each changed bank/pad requires HOME + SELECT."
                        if plan["drum_pads"]:
                            text+=("\nDrum pads: "+", ".join(map(str,plan["drum_pads"]))+
                                  "\nIMPORTANT: interrupted drum writes may prevent booting. Independent boot recovery is not proven.")
                    if not plan["changes"]:
                        release();messagebox.showinfo("Already matches",text,parent=root);return
                    if not messagebox.askyesno("Confirm selected restore",text+"\n\nProceed with only these changes?",parent=win):
                        release();return
                    label.set("Restoring selected content…")
                    threading.Thread(target=lambda p=value:execute(p),daemon=True).start()
                elif kind=="confirm":
                    gate,answer=value
                    try:answer.append(messagebox.askokcancel("Confirm on physical FM-1",
                        "Stop transport and release keys. Hold HOME + SELECT on the FM-1 while clicking OK. "
                        "Keep USB and power connected.",parent=win))
                    finally:gate.set()
                else:
                    release()
                    if kind=="failed":messagebox.showerror("Restore stopped",value,parent=root)
                    else:
                        message="Result: "+value["status"]+"\n\nBefore Restore: "+value["backup"]
                        if value["status"]=="SOUNDS_VERIFIED_REBOOT_REQUIRED":
                            message+=("\n\nAll sound banks independently reread." if value["all_sound_components_readback_verified"]
                                      else "\n\nChanged banks passed writer readback. Unchanged banks were not independently reread.")
                            message+=" Reboot the FM-1 before playback."
                            if value["song_pending"]:
                                message+="\nOpen the same project and choose Song only to finish recall after reboot."
                            elif value["previous_song_may_need_recall_after_reboot"]:
                                message+="\nThe unchecked song was not uploaded. If reboot loses RAM state, recall the previous song from the backup explicitly."
                        elif value["status"]=="SONG_RAM_RECALL_VERIFIED":
                            message+="\nSong readback matched. Save on the FM-1 if you want persistent storage."
                        messagebox.showinfo("Selective restore",message,parent=root)
                    return
        except queue.Empty:
            pass
        except Exception as exc:
            # Offer is emitted only after preflight worker has returned.
            # Never release job ownership while a physical worker may run.
            if kind=="offer":
                release()
                messagebox.showerror("Restore preflight display failed",str(exc),parent=root)
            elif not released:
                label.set("UI issue: "+str(exc)+"; keep USB/power connected.")
        finally:
            if not released:root.after(120,poll)
    try:
        threading.Thread(target=prepare,daemon=True).start()
        root.after(120,poll)
    except Exception:
        release();raise
