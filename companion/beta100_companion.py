"""B-Boy Companion Beta 1.0.0 — A/B/C first, DX7 preparation second.
Separate Tk tool to preserve the user's known-good installed Companion app.
Real sample transfer button is FM-1_811-identity locked; no auto-sends.
"""
from __future__ import annotations
import json
import queue
import threading
from pathlib import Path
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk, simpledialog
import beta100_sample_swap as samples

class Beta100Panel:
    def __init__(self,root):
        self.root=root
        self.events=queue.Queue()
        self.running=False
        root.after(100,self._poll)
        root.title('B-BOY COMPANION · Beta 1.0.0 · Sample Swapping')
        root.geometry('830x560');root.minsize(700,460)
        tabs=ttk.Notebook(root);tabs.pack(fill='both',expand=True,padx=14,pady=12)
        abc=ttk.Frame(tabs,padding=20);dx7=ttk.Frame(tabs,padding=20)
        tabs.add(abc,text='Sample A / B / C');tabs.add(dx7,text='DX7 Banks')
        self.slot=tk.StringVar(value='A');self.path=tk.StringVar();self.port=tk.StringVar(value='Felucca')
        self.mode=tk.StringVar(value='backup-replace');self.msg=tk.StringVar(value='Choose a WAV or .ulaw sample.')
        ttk.Label(abc,text='Replace one sample at a time',font=('Helvetica',16,'bold')).pack(anchor='w',pady=(0,8))
        ttk.Label(abc,text='14,400 Hz µ-law · 76,800 bytes · 5.333 seconds max. Playback after power-cycle.').pack(anchor='w',pady=(0,13))
        options=ttk.Frame(abc);options.pack(anchor='w',pady=(0,10))
        for s in 'ABC':ttk.Radiobutton(options,text='Sample '+s,variable=self.slot,value=s).pack(side='left',padx=(0,22))
        ttk.Button(abc,text='Choose WAV / .ulaw...',command=self.choose).pack(anchor='w',pady=4)
        ttk.Label(abc,textvariable=self.path,wraplength=740).pack(anchor='w',pady=5)
        ttk.Button(abc,text='Validate and prepare',command=self.preview).pack(anchor='w',pady=7)
        ttk.Separator(abc).pack(fill='x',pady=12)
        ttk.Label(abc,text='When FM-1_811 is installed, choose your replacement policy:').pack(anchor='w',pady=4)
        ttk.Radiobutton(abc,text='Back Up & Replace (recommended)',variable=self.mode,value='backup-replace').pack(anchor='w')
        ttk.Radiobutton(abc,text='Replace Anyway (discard occupied sample)',variable=self.mode,value='replace-anyway').pack(anchor='w')
        inp=ttk.Frame(abc);inp.pack(anchor='w',pady=(10,5))
        ttk.Label(inp,text='USB MIDI port:').pack(side='left');ttk.Entry(inp,textvariable=self.port,width=23).pack(side='left',padx=9)
        self.send_button=ttk.Button(abc,text='Send sample to FM-1 (firmware-gated)',command=self.send)
        self.send_button.pack(anchor='w',pady=8)
        ttk.Label(abc,textvariable=self.msg,wraplength=740,foreground='#167d77').pack(anchor='w',pady=6)
        ttk.Label(abc,text='FM808 and FM810 refuse this transfer. Leave existing Companion installed.').pack(anchor='w',pady=5)
        ttk.Label(dx7,text='DX7 Bank preparation',font=('Helvetica',16,'bold')).pack(anchor='w',pady=(0,10))
        ttk.Label(dx7,text='The current 50-voice / 8 KiB bank format and .syx importer are preserved.').pack(anchor='w',pady=7)
        ttk.Button(dx7,text='Validate prepared DX7 bank (.bin)...',command=self.dx7_open).pack(anchor='w',pady=8)
        self.dxmsg=tk.StringVar(value='No DX7 bank selected. This panel never flashes a bank.')
        ttk.Label(dx7,textvariable=self.dxmsg,wraplength=700).pack(anchor='w',pady=6)
        ttk.Label(dx7,text='DX7 live upload comes next, using the already linked 0x04 transfer path.').pack(anchor='w',pady=8)
    def choose(self):
        v=filedialog.askopenfilename(title='Choose source sample',filetypes=[('Samples','*.wav *.ulaw'),('All','*.*')])
        if v:self.path.set(v)
    def preview(self):
        try:self.msg.set(json.dumps(samples.preview(self.slot.get(),self.path.get()),indent=2))
        except Exception as e:messagebox.showerror('Sample preparation',str(e))
    def _poll(self):
        try:
            while True:
                kind,payload=self.events.get_nowait()
                if kind=='progress':
                    label,done,total=payload
                    self.msg.set(f'{label}: {done}/{total} packets')
                elif kind=='confirm':
                    event,result=payload
                    result.append(messagebox.askokcancel('FM-1 physical confirmation',
                         'Stop the transport. On FM-1 open HOME.\n'
                         'Hold HOME + SELECT, then click OK while holding them.\n'
                         'Release after BEGIN is accepted.'))
                    event.set()
                else:
                    self.running=False;self.send_button.configure(state='normal')
                    if kind=='done':self.msg.set(json.dumps(payload,indent=2))
                    else:messagebox.showerror('FM-1 transfer stopped',str(payload))
        except queue.Empty:pass
        self.root.after(100,self._poll)
    def _confirm_on_device(self):
        event=threading.Event();result=[]
        self.events.put(('confirm',(event,result)))
        event.wait()
        if not result or not result[0]:raise samples.Stop('physical confirmation cancelled')
    def send(self):
        if self.running:return
        slot=self.slot.get();choice=self.mode.get()
        phrase=('BACK UP AND REPLACE ' if choice=='backup-replace' else 'REPLACE ANYWAY ')+slot
        if not messagebox.askyesno('Physical NOR replacement',
             'This is a DESTRUCTIVE on-device sample replacement.\n'
             'One-copy uploads are not power-cut atomic.\n'
             'Requires FM-1_811, stopped audio, HOME+SELECT, and a full readback. Continue?'):return
        typed=simpledialog.askstring('Confirm slot '+slot,'Type exactly:\n'+phrase)
        if typed!=phrase:return
        self.running=True;self.send_button.configure(state='disabled')
        source=Path(self.path.get());port=self.port.get()
        def run():
            try:
                result=samples.send(slot,source,port,choice,typed,
                    progress=lambda label,a,b:self.events.put(('progress',(label,a,b))),
                    begin_confirm=self._confirm_on_device)
                self.events.put(('done',result))
            except Exception as e:self.events.put(('error',str(e)))
        threading.Thread(target=run,daemon=True).start()
    def dx7_open(self):
        v=filedialog.askopenfilename(title='Choose built 8KiB DX7 bank',filetypes=[('DX7 bank image','*.bin')])
        if not v:return
        try:
            import bboy_dx7_wire
            info=bboy_dx7_wire.inspect_bank(Path(v).read_bytes())
            self.dxmsg.set(json.dumps(info,indent=2))
        except Exception as e:messagebox.showerror('DX7 bank validation',str(e))

if __name__=='__main__':
    window=tk.Tk();Beta100Panel(window);window.mainloop()
