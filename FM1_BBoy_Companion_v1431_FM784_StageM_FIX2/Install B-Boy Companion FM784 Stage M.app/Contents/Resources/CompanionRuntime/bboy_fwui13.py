"""Guided, offline firmware preparation UI. No USB write support."""
from __future__ import annotations
from pathlib import Path
import json, queue, subprocess, sys, threading
import tkinter as tk
from tkinter import ttk, messagebox
import bboy_audio
import bboy_firmware14 as firmware

class FirmwareTab:
    def __init__(self, notebook, root, destination_provider, status):
        self.root=root;self.destination_provider=destination_provider;self.shared_status=status
        self.frame=ttk.Frame(notebook,padding=18)
        self.output=Path.home()/'Documents'/'FM1 B-Boy'/'Firmware Updates'
        self.config=Path.home()/'Documents'/'FM1 B-Boy'/'firmware_state.json'
        self.current=tk.StringVar(value=self._load_identity())
        self.version=tk.StringVar(value='Click Check Next Version')
        self.note=tk.StringVar(value='No firmware update prepared. The current firmware is not modified by this offline tool.')
        self.latest=None
        self.running=False
        self._draw()
        self.refresh()
    def _load_identity(self):
        try:
            info=json.loads(self.config.read_text())
            val=info.get('device_confirmed_id','')
            return val if val in ('FM-1_773','FM-1_774','FM-1_775','FM-1_776','FM-1_777','FM-1_778') else ''
        except (OSError,ValueError,TypeError):return ''
    def _draw(self):
        panel=self.frame
        ttk.Label(panel,text='BUILD & INSTALL — GUIDED',style='Title.TLabel').pack(anchor='w',pady=(0,7))
        ttk.Label(panel,text='Sample-only refresh of the exact audited FM-1_773 dual-compressor firmware to FM-1_774. Music DSP, drums and Project Sync remain unchanged. No Terminal required.',wraplength=800).pack(anchor='w',pady=(0,13))
        ttk.Label(panel,text='Step 1 — Prepare A/B/C in the Sampler tab, or restore a saved bank.',style='Muted.TLabel').pack(anchor='w',pady=(0,9))
        f=ttk.LabelFrame(panel,text=' STEP 2 — BUILD NEXT FIRMWARE ',padding=15)
        f.pack(fill='x',pady=(0,12))
        row=ttk.Frame(f);row.pack(fill='x',pady=(0,10))
        ttk.Label(row,text='Version installed on FM-1:').pack(side='left',padx=(0,10))
        ttk.Entry(row,textvariable=self.current,width=14).pack(side='left',padx=(0,12))
        ttk.Button(row,text='Check next version',command=self.refresh).pack(side='left')
        ttk.Label(f,textvariable=self.version,foreground='#ff9c43',font=('Helvetica',14,'bold')).pack(anchor='w',pady=(0,9))
        ttk.Label(f,text='Companion cannot yet read the installed version automatically. Check the FM-1 display and correct the field before building. The app refuses identity reuse and will not overwrite an existing firmware output.',wraplength=790).pack(anchor='w')
        self.build_btn=ttk.Button(f,text='Build A/B/C + Verify Firmware',command=self.build)
        self.build_btn.pack(anchor='w',pady=(15,5))
        ttk.Label(f,text='Built only in ~/Documents/FM1 B-Boy/Firmware Updates. No USB flashing. No manufacturer VM writes.',style='Muted.TLabel',wraplength=790).pack(anchor='w')
        f2=ttk.LabelFrame(panel,text=' STEP 3 — INSTALL USING M-UPGRADE ',padding=15)
        f2.pack(fill='x',pady=(0,12))
        ttk.Label(f2,text='1. Use Reveal in Finder to locate the verified .fwsc update.\n2. Open M-UPGRADE and select that exact file.\n3. Follow the normal FM-1 update steps, then audition A/B/C.\n4. Only after confirming the unit shows the new identity, mark it installed here.',wraplength=780,justify='left').pack(anchor='w')
        rr=ttk.Frame(f2);rr.pack(anchor='w',pady=(10,0))
        self.reveal_btn=ttk.Button(rr,text='Reveal verified firmware in Finder',command=self.reveal,state='disabled')
        self.reveal_btn.pack(side='left',padx=(0,10))
        self.mark_btn=ttk.Button(rr,text='Mark tested firmware installed',command=self.mark_installed,state='disabled')
        self.mark_btn.pack(side='left')
        ttk.Label(panel,textvariable=self.note,wraplength=850,foreground='#72cebd',font=('Helvetica',12)).pack(anchor='w',pady=(10,4))
        ttk.Label(panel,text='Important: this safe pinned builder supports ONLY 773 -> 774. After new DSP firmware is released, the baseline and bank offsets must be re-audited before the next sample update. No direct USB flashing. Keep FM-1_773 for recovery.',style='Muted.TLabel',wraplength=825).pack(anchor='w',pady=(10,0))
    def refresh(self):
        try:
            target=firmware.candidate_id(self.current.get(),self.output)
            self.version.set('Next safe candidate: '+target)
            if not self.running:self.build_btn.configure(state='normal')
        except Exception as e:
            self.version.set(str(e))
            self.build_btn.configure(state='disabled')
    def build(self):
        if self.running:return
        try: target=firmware.candidate_id(self.current.get(),self.output)
        except Exception as e:messagebox.showerror('Version blocked',str(e));return
        if not messagebox.askyesno('Prepare offline firmware?',
            'Prepare a '+target+' firmware candidate from the A/B/C slots?\n\n'
            'Companion will independently verify the output, but will NOT install it.\n'
            'You must use M-UPGRADE and keep your working firmware as recovery.'):
            return
        self.running=True;self.build_btn.configure(state='disabled')
        self.note.set('Building and checking firmware… do not close Companion until this finishes.')
        origin=Path(self.destination_provider()).expanduser()
        current=self.current.get()
        def worker():
            try:
                # Rebuild the bank from current A/B/C prepared slots if present.
                # Also checks their per-slot hashes/metadata; no raw recordings discarded.
                bboy_audio.build_bank(origin)
                result=firmware.prepare_update(origin,self.output,current)
                self.root.after(0,lambda r=result:self._finished(r,None))
            except Exception as ex:
                err=str(ex)
                self.root.after(0,lambda m=err:self._finished(None,m))
        threading.Thread(target=worker,daemon=True).start()
    def _finished(self,result,error):
        self.running=False
        if error:
            self.note.set('Build stopped safely: '+error)
            messagebox.showerror('Firmware NOT prepared',error)
        else:
            self.latest=result
            self.note.set(f'{result["identity"]} verified: {result["checks"]} checks PASS • SHA256 {result["sha256"]} • No hardware changes.')
            self.shared_status.set(f'Firmware candidate {result["identity"]} verified. Install using M-UPGRADE only.')
            self.reveal_btn.configure(state='normal');self.mark_btn.configure(state='normal')
            messagebox.showinfo('Verified update ready',f'{result["identity"]}\n\n{result["checks"]} independent checks passed.\n\nFirmware:\n{result["fwsc"]}\n\nThis file has NOT been installed on the FM-1. Use Reveal in Finder and M-UPGRADE.')
        self.refresh()
    def reveal(self):
        if not self.latest or not Path(self.latest['fwsc']).is_file():return
        try:
            if sys.platform=='darwin':subprocess.Popen(['/usr/bin/open','-R',str(self.latest['fwsc'])])
            else:messagebox.showinfo('Firmware location',str(self.latest['fwsc']))
        except OSError as e:messagebox.showerror('Finder unavailable',str(e))
    def mark_installed(self):
        if not self.latest:return
        version=self.latest['identity']
        if not messagebox.askyesno('Confirm actual hardware test',
            f'Has M-UPGRADE successfully installed {version}, the FM-1 displayed {version}, and have you auditioned A/B/C?\n\nOnly confirm after a real hardware test.'):
            return
        self.config.parent.mkdir(parents=True,exist_ok=True)
        temp=self.config.with_suffix('.tmp')
        temp.write_text(json.dumps({'device_confirmed_id':version},indent=2),encoding='utf-8')
        temp.replace(self.config)
        self.current.set(version)
        self.note.set(version+' recorded as physically installed. Keep previous working firmware as fallback.')
        self.mark_btn.configure(state='disabled')
        self.refresh()
