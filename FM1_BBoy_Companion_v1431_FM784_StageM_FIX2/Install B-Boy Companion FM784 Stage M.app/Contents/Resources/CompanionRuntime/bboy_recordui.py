#!/usr/bin/env python3
"""Optional 60-second input/loopback recorder page. No USB firmware transfer."""
from __future__ import annotations
from pathlib import Path
import queue
import tempfile
import threading
import sys
import tkinter as tk
from tkinter import ttk,messagebox
import bboy_record as r

class Recorder:
    def __init__(self,parent,root,on_recording,status):
        self.root=root;self.on_recording=on_recording;self.status=status
        self.frame=ttk.Frame(parent,padding=22)
        self.devices=[];self.channel_modes=[];self.stop=threading.Event();self.queue=queue.Queue()
        self.thread=None;self.setup_thread=None;self.scan_thread=None;self.last_scan_report=None;self.scan_stop=threading.Event()
        self.device_var=tk.StringVar()
        self.channel_var=tk.StringVar(value='Input 1 (mono)')
        self.duration_var=tk.DoubleVar(value=60.0)
        self.progress=tk.StringVar(value='Ready to discover audio inputs')
        self.meter_status=tk.StringVar(value='INPUT LEVEL  —')
        self._build();self.refresh_devices()
        self.root.after(130,self._poll)

    def _build(self):
        f=self.frame
        ttk.Label(f,text='RECORD / 60-SECOND CAPTURE',style='Title.TLabel').pack(anchor='w')
        ttk.Label(f,text='Audio-interface input or virtual loopback (e.g. BlackHole) · recorded to WAV first',style='Muted.TLabel').pack(anchor='w',pady=(1,24))
        form=ttk.Frame(f);form.pack(fill='x',pady=(0,15))
        ttk.Label(form,text='Input device').pack(anchor='w')
        line=ttk.Frame(form);line.pack(fill='x',pady=(5,14))
        self.combo=ttk.Combobox(line,textvariable=self.device_var,state='readonly',width=56)
        self.combo.pack(side='left',fill='x',expand=True,padx=(0,12))
        self.combo.bind('<<ComboboxSelected>>',self.set_channels)
        ttk.Button(line,text='Refresh inputs',command=self.refresh_devices).pack(side='left',padx=(0,6))
        ttk.Button(line,text='Audio Diagnostics',command=self.show_diagnostics).pack(side='left')
        fix=ttk.Frame(f);fix.pack(fill='x',pady=(0,13))
        ttk.Button(fix,text='Set Up Audio Support',command=self.setup_audio).pack(side='left',padx=(0,10))
        ttk.Button(fix,text='Copy Diagnostics',command=self.copy_diagnostics).pack(side='left',padx=(0,10))
        ttk.Label(fix,text='Repair the recording backend if inputs are missing',style='Muted.TLabel').pack(side='left')
        scanline=ttk.Frame(f);scanline.pack(fill='x',pady=(0,12))
        self.scan_btn=ttk.Button(scanline,text='Test All Input Channels (5s)',command=self.start_channel_scan)
        self.scan_btn.pack(side='left',padx=(0,10))
        ttk.Button(scanline,text='Copy Channel Report',command=self.copy_channel_scan).pack(side='left',padx=(0,10))
        ttk.Label(scanline,text='Measures each raw EVO input without saving audio',style='Muted.TLabel').pack(side='left')
        opts=ttk.Frame(f);opts.pack(fill='x',pady=(0,20))
        ttk.Label(opts,text='Capture source').pack(side='left',padx=(0,12))
        self.ch=ttk.Combobox(opts,textvariable=self.channel_var,state='readonly',width=29)
        self.ch.pack(side='left',padx=(0,18))
        ttk.Label(opts,text='Max duration (s)').pack(side='left',padx=(0,12))
        tk.Scale(opts,orient='horizontal',from_=5,to=60,resolution=5,variable=self.duration_var,
                 bg='#17212b',fg='#e7e8ec',activebackground='#ff9c43',
                 highlightthickness=0,troughcolor='#24313d',length=250).pack(side='left')
        btns=ttk.Frame(f);btns.pack(fill='x')
        self.start_btn=ttk.Button(btns,text='● Record input',command=self.start_record)
        self.start_btn.pack(side='left',padx=(0,10))
        self.stop_btn=ttk.Button(btns,text='■ Stop & open in Sampler',command=self.stop_record,state='disabled')
        self.stop_btn.pack(side='left')
        ttk.Label(f,textvariable=self.progress,foreground='#72cebd',font=('Helvetica',13)).pack(anchor='w',pady=(25,6))
        ttk.Label(f,textvariable=self.meter_status,foreground='#ff9c43',font=('Helvetica',12)).pack(anchor='w',pady=(4,5))
        explain=('Audient EVO 4: Set Audio Loop-back Source > Main Output 1 & 2 in EVO Control, and use EVO 4 as macOS output. '
                 'Choose Channels 3 + 4 (stereo to mono), if your interface exposes at least four inputs. '
                 'If loopback appears as a separate 2-input device, choose Channels 1 + 2 instead. '
                 'Both sides are averaged (L+R)/2 to mono; no +6dB gain. '
                 'Loopback capture needs an input exposed by macOS: an interface loopback channel, '
                 'BlackHole, or another virtual audio device. The app cannot record general macOS output '
                 'unless that output is routed to a recording input. Grant microphone permission when asked. '
                 'Recording stays on your Mac; it does not write anything to the FM-1.')
        ttk.Label(f,text=explain,style='Muted.TLabel',wraplength=650,justify='left').pack(anchor='w',pady=(15,0))

    def refresh_devices(self):
        try:
            self.devices=r.list_inputs()
            self.combo['values']=[f'{x["id"]}: {x["name"]} ({x["channels"]} in)' for x in self.devices]
            if self.devices:
                self.combo.current(r.recommended_device_index(self.devices));self.set_channels()
                self.progress.set('Select the interface / loopback input, then record to see live levels.')
            else:
                self.progress.set('No CoreAudio recording inputs returned. Select Audio Diagnostics for details.')
        except Exception as e:
            self.progress.set('Audio unavailable: '+str(e));self.devices=[]
            self.combo['values']=[];self.device_var.set('');self.ch['values']=[];self.channel_var.set('')

    def show_diagnostics(self):
        messagebox.showinfo('B-Boy Audio Diagnostics',r.capture_diagnostics(),parent=self.root)

    def copy_diagnostics(self):
        self.root.clipboard_clear()
        self.root.clipboard_append(r.capture_diagnostics())
        self.root.update_idletasks()
        self.progress.set('Audio diagnostics copied to clipboard. Paste them into the chat.')

    def start_channel_scan(self):
        if self.thread and self.thread.is_alive():
            messagebox.showwarning('Recording active','Stop your recording before running a channel scan.',parent=self.root)
            return
        if self.scan_thread and self.scan_thread.is_alive():return
        pos=self.combo.current()
        if pos<0 or pos>=len(self.devices):
            messagebox.showwarning('No input','Choose EVO 4 or another input device first.',parent=self.root)
            return
        device=self.devices[pos]
        self.last_scan_report=None
        self.scan_stop.clear()
        self.scan_btn.configure(state='disabled')
        self.progress.set(f'Scanning all {device["channels"]} inputs for five seconds. Play test audio now…')
        def worker():
            try:
                result=r.scan_input_channels(device['id'],5.0,stop=self.scan_stop)
                self.queue.put(('scan_done',r.format_channel_scan(result)))
            except Exception as exc:
                self.queue.put(('scan_error',f'{type(exc).__name__}: {exc}'))
        self.scan_thread=threading.Thread(target=worker,daemon=True)
        self.scan_thread.start()

    def copy_channel_scan(self):
        if not self.last_scan_report:
            messagebox.showinfo('No scan yet','Select EVO 4 and use Test All Input Channels (5s) first.',parent=self.root)
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(self.last_scan_report)
        self.root.update_idletasks()
        self.progress.set('Full channel report copied. Paste it into the chat.')

    def setup_audio(self):
        if self.setup_thread and self.setup_thread.is_alive():return
        if not messagebox.askyesno('Install Audio Support',
           'Repair the recording backend in Companion\'s own user folder?\n\n'
           f'{sys.executable}\n\n'
           'This downloads architecture-matched NumPy, sounddevice and cffi into Companion-only storage, requires internet access, and never changes the FM-1 or system Python. '
           'Continue?',parent=self.root):return
        self.progress.set('Installing and validating audio support for the selected Python…')
        def worker():
            try:
                details=r.install_audio_support()
                self.queue.put(('setup_done',details))
            except Exception as exc:
                self.queue.put(('setup_error',str(exc)))
        self.setup_thread=threading.Thread(target=worker,daemon=True)
        self.setup_thread.start()

    def set_channels(self,event=None):
        pos=self.combo.current()
        if pos<0 or pos>=len(self.devices):return
        n=self.devices[pos]['channels']
        self.channel_modes=[(f'Input {i+1} (mono)',i) for i in range(n)]
        # Interfaces may present loopback on inputs 3/4, or as a separate
        # two-channel CoreAudio input device. Include both stereo pairs.
        if n>=2:self.channel_modes.append(('Channels 1 + 2 (stereo -> mono)',(0,1)))
        if n>=4:self.channel_modes.append(('Channels 3 + 4 (stereo -> mono)',(2,3)))
        self.ch['values']=[name for name,_ in self.channel_modes]
        pref=r.preferred_capture(n,self.devices[pos]['name'])
        choices=[label for label,value in self.channel_modes if value==pref]
        self.channel_var.set(choices[0] if choices else (self.channel_modes[0][0] if self.channel_modes else ''))

    def start_record(self):
        if self.thread and self.thread.is_alive():return
        if self.scan_thread and self.scan_thread.is_alive():
            messagebox.showwarning('Signal scan active','Wait for the five-second channel scan to finish.',parent=self.root)
            return
        pos=self.combo.current()
        if pos<0 or pos>=len(self.devices):
            messagebox.showwarning('No input','Choose an available input first');return
        device=self.devices[pos]['id']
        matches=[value for label,value in self.channel_modes if label==self.channel_var.get()]
        if not matches:
            messagebox.showwarning('No capture source','Choose a valid input or stereo pair first');return
        channel=matches[0]
        seconds=float(self.duration_var.get())
        tmp=Path(tempfile.gettempdir())/f'B_Boy_Recording_{__import__("datetime").datetime.now():%Y%m%d_%H%M%S}.wav'
        self.stop.clear()
        def run():
            try:
                result=r.record(tmp,device,channel,seconds,self.stop,
                       lambda elapsed,overflow,peak:self.queue.put(('progress',elapsed,overflow,peak)))
                self.queue.put(('done',result))
            except Exception as e:self.queue.put(('error',str(e)))
        self.thread=threading.Thread(target=run,daemon=True);self.thread.start()
        self.start_btn.configure(state='disabled');self.stop_btn.configure(state='normal')
        self.progress.set('Recording…')
        self.meter_status.set('INPUT LEVEL — waiting for audio')

    def stop_record(self):self.stop.set();self.progress.set('Stopping and finishing WAV…')

    def _poll(self):
        try:
            while True:
                msg=self.queue.get_nowait()
                if msg[0]=='scan_done':
                    self.scan_btn.configure(state='normal')
                    self.last_scan_report=msg[1]
                    self.progress.set('Input scan complete. Select Copy Channel Report to share the results.')
                    messagebox.showinfo('B-Boy Input Signal Scan',msg[1],parent=self.root)
                elif msg[0]=='scan_error':
                    self.scan_btn.configure(state='normal')
                    self.last_scan_report=('B-BOY INPUT CHANNEL SCAN FAILED\n'+msg[1]+'\n'+r.capture_diagnostics())
                    self.progress.set('Input scan failed. Copy Channel Report to share the error.')
                    messagebox.showerror('B-Boy Input Scan Failed',self.last_scan_report,parent=self.root)
                elif msg[0]=='setup_done':
                    self.progress.set('Audio support verified. Close and reopen Companion to activate it.')
                    messagebox.showinfo('Audio Support Verified',
                        msg[1]+'\n\nPlease close and reopen Companion, then click Refresh inputs.',
                        parent=self.root)
                elif msg[0]=='setup_error':
                    self.progress.set('Audio setup failed: '+msg[1])
                    messagebox.showerror('Audio Setup Failed',
                        msg[1]+'\n\nSee Audio Diagnostics; you can continue using the sampler.',parent=self.root)
                elif msg[0]=='progress':
                    self.progress.set(f'Recording {msg[1]:05.1f} / {int(self.duration_var.get())} sec' + (' · INPUT OVERFLOW!' if msg[2] else ''))
                    peak=msg[3]
                    if peak < 0.0002:
                        self.meter_status.set('INPUT LEVEL  — SILENCE / NO SIGNAL: check EVO Control loopback source')
                    else:
                        import math
                        db=20*math.log10(max(peak,1e-9))
                        bars=min(24,max(1,int((db+60)/2.5)))
                        self.meter_status.set(f'INPUT LEVEL  {"■"*bars}{"·"*(24-bars)}   {db:+.0f} dBFS')
                elif msg[0]=='done':
                    self.start_btn.configure(state='normal');self.stop_btn.configure(state='disabled')
                    self.progress.set(f'Saved {msg[1]["seconds"]:.1f}s · opened in Sampler tab')
                    if msg[1].get('peak',0)<0.0002:
                        self.meter_status.set('WARNING: RECORDING IS SILENT — check source routing and permissions')
                    self.status.set('Captured mono WAV from the selected input(s). Use the Sampler window to choose the 5.33-second excerpt.')
                    self.on_recording(Path(msg[1]['path']))
                elif msg[0]=='error':
                    self.start_btn.configure(state='normal');self.stop_btn.configure(state='disabled')
                    self.progress.set(msg[1])
                    self.meter_status.set('INPUT ERROR — check macOS microphone permission for B-Boy Companion / Python')
                    messagebox.showerror('Audio recording failed',msg[1]+'\n\nIf permission was denied, enable B-Boy Companion (or Python) under System Settings → Privacy & Security → Microphone. If recording never starts, try Audio MIDI Setup with EVO 4 at 44.1/48 kHz.')
        except queue.Empty:pass
        if self.root.winfo_exists():self.root.after(130,self._poll)

    def close(self):self.stop.set();self.scan_stop.set()
