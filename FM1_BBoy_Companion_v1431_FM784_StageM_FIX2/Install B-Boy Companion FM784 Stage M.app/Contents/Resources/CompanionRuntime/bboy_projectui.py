"""Companion v0.14 project sync tab. No firmware update or flash access."""
from __future__ import annotations
import queue,threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import bboy_usb
import bboy_projectsync as sync
import bboy_projectfile as projects
import bboy_fxproject_783 as fx783  # FM783_FX_SYNC_PREVIEW

class ProjectSyncTab:
    def __init__(self,tabs,root,bank_path):
        self.root=root
        self.bank_path=bank_path
        self.frame=ttk.Frame(tabs,padding=20)
        self.in_var=tk.StringVar();self.out_var=tk.StringVar()
        self.selected=tk.StringVar(value='No desktop project selected')
        self.status=tk.StringVar(value='Project Sync Stage M: FM-1_751..778 support retained; FM-1_783/784 FX recall (exact bank required).')
        self.queue=queue.Queue();self.working=False
        self.current_path=None
        ttk.Label(self.frame,text='B-BOY / PROJECT SYNC',style='Title.TLabel').pack(anchor='w',pady=(0,8))
        ttk.Label(self.frame,text='FM-1 musical-state snapshots. Saves to Mac without writing hardware flash.',
                  style='Muted.TLabel').pack(anchor='w',pady=(0,16))
        ttk.Label(self.frame,text='MIDI IN (from FM-1)').pack(anchor='w')
        self.inbox=ttk.Combobox(self.frame,textvariable=self.in_var,state='readonly')
        self.inbox.pack(fill='x',pady=(4,12))
        ttk.Label(self.frame,text='MIDI OUT (to FM-1)').pack(anchor='w')
        self.outbox=ttk.Combobox(self.frame,textvariable=self.out_var,state='readonly')
        self.outbox.pack(fill='x',pady=(4,12))
        self.buttons=[]
        def btn(parent,text,func):
            b=ttk.Button(parent,text=text,command=func);b.pack(side='left',padx=(0,8));self.buttons.append(b)
        bar=ttk.Frame(self.frame);bar.pack(fill='x',pady=10)
        btn(bar,'Refresh USB ports',self.refresh)
        btn(bar,'Save FM-1 song to Mac',self.download)
        bar2=ttk.Frame(self.frame);bar2.pack(fill='x',pady=8)
        btn(bar2,'Open desktop project',self.open_project)
        btn(bar2,'Send project to FM-1',self.upload)
        ttk.Label(self.frame,textvariable=self.selected,wraplength=790,foreground='#72cebd').pack(anchor='w',pady=(15,6))
        self.progress=ttk.Progressbar(self.frame,maximum=100,mode='determinate')
        self.progress.pack(fill='x',pady=(7,15))
        ttk.Label(self.frame,textvariable=self.status,wraplength=780).pack(anchor='w',pady=(5,12))
        ttk.Label(self.frame,text='On FM-1_783/784: STOP transport, release keys, HOME → tap SAVE to capture a RAM snapshot.\n'
                             'On older FM-1 firmware, HOME → tap REC. FX-complete projects load only on FM-1_783 or FM-1_784.\n'
                             'After Send, the project is immediately recalled into RAM. Power-off still loses on-device changes.\n'
                             'This is project transfer, not onboard flash saving or a finished WAV renderer.',
                  style='Muted.TLabel',wraplength=780).pack(anchor='w',pady=(8,0))
        self.root.after(120,self._poll)
        self.root.after(180,self.refresh)

    def refresh(self):
        if self.working:return
        try:
            ports=bboy_usb.list_ports();self.inbox['values']=ports.inputs;self.outbox['values']=ports.outputs
            pair=bboy_usb.likely_pair(ports)
            if self.in_var.get() not in ports.inputs:self.in_var.set(pair[0] if pair else '')
            if self.out_var.get() not in ports.outputs:self.out_var.set(pair[1] if pair else '')
            self.status.set('Ports refreshed; use FM-1_783/784 for FX projects or a compatible legacy FM-1_751..778.')
        except Exception as e:self.status.set(str(e))

    def _begin(self,action,worker):
        if self.working:return
        self.working=True
        for b in self.buttons:b.configure(state='disabled')
        self.progress['value']=0
        self.status.set(action+'…')
        threading.Thread(target=worker,daemon=True).start()

    def _poll(self):
        try:
            while True:
                kind,payload=self.queue.get_nowait()
                if kind=='progress':
                    done,total=payload
                    if total:self.progress['value']=100*done/total
                else:
                    self.working=False
                    for b in self.buttons:b.configure(state='normal')
                    if kind=='error':
                        self.status.set(str(payload));messagebox.showerror('B-Boy Project Sync',str(payload))
                    else:self.status.set(str(payload))
        except queue.Empty:pass
        self.root.after(120,self._poll)

    def _ports(self):
        if not self.in_var.get() or not self.out_var.get():
            raise ValueError('Select both FM-1 MIDI ports first')
        return self.in_var.get(),self.out_var.get()

    def download(self):
        try:inp,out=self._ports()
        except ValueError as e:messagebox.showwarning('USB ports',str(e));return
        path=filedialog.asksaveasfilename(title='Save B-Boy project',defaultextension='.bboyproj',
                filetypes=[('B-Boy project','*.bboyproj')],initialfile='My Beat.bboyproj')
        if not path:return
        dst=Path(path)
        if dst.exists():messagebox.showerror('Already exists','Choose a new filename; existing projects are never overwritten.');return
        bank=Path(self.bank_path()).expanduser()
        def work():
            try:
                rec,_=sync.get_from_device(inp,out,lambda a,b:self.queue.put(('progress',(a,b))))
                manifest=projects.save_file(dst,rec,bank)
                meta=sync.parse_bbp1(rec)
                details=' (verified prepared bank embedded)' if manifest['embedded_bank'] else ' (song only; bank not located)'
                self.queue.put(('success','Saved: '+str(dst)+details+' · '+fx783.summary(meta)))
            except Exception as e:self.queue.put(('error',str(e)))
        self._begin('Reading song from FM-1',work)

    def open_project(self):
        if self.working:return
        filename=filedialog.askopenfilename(title='Open B-Boy project',filetypes=[('B-Boy project','*.bboyproj')])
        if not filename:return
        try:
            record,meta=projects.open_file(filename)
            self.current_path=Path(filename)
            details=sync.parse_bbp1(record)
            self.selected.set(f'{self.current_path.name} · {len(record)} B · bank {meta["bank_sha256"][:12]}… · {fx783.summary(details)}')
            self.status.set('Project integrity passed; you can now send it to a compatible FM-1.')
        except Exception as e:
            self.current_path=None;messagebox.showerror('Project damaged/unsupported',str(e))

    def upload(self):
        if self.working:return
        if self.current_path is None:
            messagebox.showwarning('Open a project first','Choose a .bboyproj file before sending.');return
        try:inp,out=self._ports()
        except ValueError as e:messagebox.showwarning('USB ports',str(e));return
        try:record,_=projects.open_file(self.current_path)
        except Exception as e:messagebox.showerror('Invalid project',str(e));return
        if not messagebox.askyesno('Replace FM-1 RAM song?',
                'Sending replaces the current RAM snapshot and recalls the uploaded song.\n\n'
                'Any unsaved changes on the FM-1 will be lost.\nThis does NOT write flash. Continue?'):
            return
        def work():
            try:
                sync.send_to_device(inp,out,record,lambda a,b:self.queue.put(('progress',(a,b))))
                self.queue.put(('success','Song validated and recalled on FM-1 RAM.'))
            except Exception as e:self.queue.put(('error',str(e)))
        self._begin('Sending and validating song',work)
