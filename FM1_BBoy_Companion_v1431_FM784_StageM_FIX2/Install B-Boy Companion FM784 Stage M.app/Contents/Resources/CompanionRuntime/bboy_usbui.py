"""Safely query the existing FM-1 USB-MIDI identity; no transfer implemented."""
from __future__ import annotations
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox
import bboy_usb
import bboy_caps

class UsbIdentityTab:
    def __init__(self,parent:ttk.Notebook,root:tk.Tk,on_caps=None):
        self.frame=ttk.Frame(parent,padding=20)
        self.root=root
        self.on_caps=on_caps
        self.in_var=tk.StringVar()
        self.out_var=tk.StringVar()
        self.status=tk.StringVar(value='Identity + optional Beta694 read-only report · sample transfer disabled')
        self.result=tk.StringVar(value='Not connected / not tested')
        self.events=queue.Queue()
        ttk.Label(self.frame,text='B-BOY  /  USB CONNECTION',style='Title.TLabel').pack(anchor='w',pady=(0,8))
        ttk.Label(self.frame,text='Firmware identity, repeat checks, and Beta694 capability report. No sample or firmware transfer.',style='Muted.TLabel').pack(anchor='w',pady=(0,15))
        ttk.Label(self.frame,text='MIDI IN  ·  data returned by FM-1').pack(anchor='w',pady=(6,5))
        self.in_drop=ttk.Combobox(self.frame,textvariable=self.in_var,state='readonly',width=74)
        self.in_drop.pack(fill='x')
        ttk.Label(self.frame,text='MIDI OUT  ·  commands sent from Mac to FM-1').pack(anchor='w',pady=(12,5))
        self.out_drop=ttk.Combobox(self.frame,textvariable=self.out_var,state='readonly',width=74)
        self.out_drop.pack(fill='x')
        row=ttk.Frame(self.frame)
        row.pack(fill='x',pady=(18,15))
        self.refresh=ttk.Button(row,text='Refresh MIDI ports',command=self.reload)
        self.refresh.pack(side='left',padx=(0,10))
        self.probe=ttk.Button(row,text='Test FM-1 identity (read-only)',command=self.go)
        self.probe.pack(side='left',padx=(0,10))
        self.stability=ttk.Button(row,text='3× USB link stability check (read-only)',command=self.go_stability)
        self.stability.pack(side='left',padx=(0,10))
        caps_row=ttk.Frame(self.frame)
        caps_row.pack(fill='x',pady=(0,14))
        self.capabilities=ttk.Button(caps_row,text='Read-only storage report (Beta 6.9.4)',command=self.go_caps)
        self.capabilities.pack(side='left')
        ttk.Label(self.frame,textvariable=self.result,foreground='#72cebd',font=('Helvetica',14,'bold')).pack(anchor='w',pady=(5,8))
        ttk.Label(self.frame,textvariable=self.status,wraplength=860).pack(anchor='w',pady=(0,18))
        ttk.Label(self.frame,text='If no MIDI ports appear, install: python3.13 -m pip install --user mido python-rtmidi',style='Muted.TLabel').pack(anchor='w')
        ttk.Label(self.frame,text='Do not launch FM-1 firmware updates during this test. Sample upload remains unavailable.',style='Muted.TLabel').pack(anchor='w',pady=(7,0))
        self.root.after(150,self._poll)
        self.root.after(200,self.reload)

    def reload(self):
        try:
            ports=bboy_usb.list_ports()
            self.in_drop.configure(values=ports.inputs)
            self.out_drop.configure(values=ports.outputs)
            if self.in_var.get() not in ports.inputs:self.in_var.set('')
            if self.out_var.get() not in ports.outputs:self.out_var.set('')
            pair=bboy_usb.likely_pair(ports)
            if pair:
                if not self.in_var.get():self.in_var.set(pair[0])
                if not self.out_var.get():self.out_var.set(pair[1])
            self.status.set(f'Discovered {len(ports.inputs)} MIDI inputs / {len(ports.outputs)} outputs. Select both FM-1 endpoints.')
        except Exception as exc:self.status.set(str(exc))

    def go(self):
        if not self.in_var.get() or not self.out_var.get():
            messagebox.showinfo('Choose both MIDI ports','Select MIDI IN and MIDI OUT before testing.')
            return
        self.capabilities.configure(state='disabled')
        self.probe.configure(state='disabled')
        self.stability.configure(state='disabled')
        self.refresh.configure(state='disabled')
        self.status.set('Sending one identity-only query; waiting up to 3 seconds…')
        self.result.set('Testing…')
        in_port,out_port=self.in_var.get(),self.out_var.get()
        def worker():
            try:self.events.put(('identity',True,bboy_usb.probe_identity(in_port,out_port,timeout=3.0)))
            except Exception as e:self.events.put(('identity',False,str(e)))
        threading.Thread(target=worker,daemon=True).start()

    def go_stability(self):
        if not self.in_var.get() or not self.out_var.get():
            messagebox.showinfo('Choose both MIDI ports','Select MIDI IN and MIDI OUT before testing.')
            return
        self.capabilities.configure(state='disabled')
        self.probe.configure(state='disabled')
        self.stability.configure(state='disabled')
        self.refresh.configure(state='disabled')
        self.status.set('Checking 3 successive firmware-identity replies (read-only)…')
        self.result.set('Checking…')
        in_port,out_port=self.in_var.get(),self.out_var.get()
        def worker():
            try:self.events.put(('stability',True,bboy_usb.probe_identity_stability(in_port,out_port,rounds=3,timeout=3.0)))
            except Exception as e:self.events.put(('stability',False,str(e)))
        threading.Thread(target=worker,daemon=True).start()

    def go_caps(self):
        if not self.in_var.get() or not self.out_var.get():
            messagebox.showinfo('Choose both MIDI ports','Select MIDI IN and MIDI OUT before testing.')
            return
        self.capabilities.configure(state='disabled')
        self.probe.configure(state='disabled')
        self.stability.configure(state='disabled')
        self.refresh.configure(state='disabled')
        self.status.set('Sending one non-destructive GET_CAPS request; waiting up to 3 seconds…')
        self.result.set('Querying…')
        inp,out=self.in_var.get(),self.out_var.get()
        def worker():
            try:self.events.put(('caps',True,bboy_caps.probe_capabilities(inp,out)))
            except Exception as exc:self.events.put(('caps',False,str(exc)))
        threading.Thread(target=worker,daemon=True).start()

    def _poll(self):
        try:
            while True:
                kind,ok,answer=self.events.get_nowait()
                self.capabilities.configure(state='normal')
                self.probe.configure(state='normal')
                self.stability.configure(state='normal')
                self.refresh.configure(state='normal')
                if kind=='caps' and ok:
                    d=answer
                    self.result.set('Read-only capability report received')
                    self.status.set(f'ROM: {d.embedded_rom_sample_bytes:,} bytes / {d.embedded_audio_seconds:.0f}s. '
                                    f'JEDEC chip match: {"YES" if d.flash_chip_matches_at_boot else "NO"}. '
                                    f'Declared stock VM: 0x{d.reserved_vm_start:05X}–0x{d.reserved_vm_end:05X}. '
                                    'Verified writable sample space: UNKNOWN (0 bytes authorised). '
                                    'No flash was read or written.')
                    if self.on_caps:self.on_caps(d)
                elif kind=='stability' and ok:
                    d=answer
                    self.result.set(f'USB read-only: {d.passes}/{d.requested} identity replies'+
                                    (f' · {d.identity}' if d.identity else ''))
                    self.status.set(('Identity round trips: '+', '.join(f'{v:.0f}ms' for v in d.roundtrip_ms)+
                                     (f' · {len(d.errors)} errors: '+ '; '.join(d.errors) if d.errors else '')+
                                     '. This is NOT USB payload throughput or flash free-space telemetry.'))
                elif ok:
                    self.result.set('Connected · '+answer)
                    self.status.set('Read-only USB identity confirmed. No data was written to the FM-1.')
                else:
                    self.result.set('No confirmed identity')
                    self.status.set(answer)
        except queue.Empty:pass
        try:self.root.after(150,self._poll)
        except tk.TclError:pass

    def close(self):pass
