#!/usr/bin/env python3
"""B-Boy Companion 0.13.0 — offline verified firmware preparation, M-UPGRADE handoff.
No automatic USB flashing, no manufacturer VM writes.
"""
from __future__ import annotations
import math
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import bboy_audio as audio
from bboy_markers import ensure_region, clamp_moved, click_start, click_end
from bboy_drumui import DrumEditor
from bboy_recordui import Recorder
from bboy_usbui import UsbIdentityTab
from bboy_storageui import StoragePlanner
from bboy_fwui13 import FirmwareTab
from bboy_projectui import ProjectSyncTab
import bboy_variablebank as variablebank
import bboy_banklibrary as banklibrary
import bboy_drop as drop
from datetime import datetime

BG='#17212b'
PANEL='#24313d'
FG='#e7e8ec'
ORANGE='#ff9c43'
MINT='#72cebd'
DIM='#9cadb9'
WAVECOL='#71c5bd'

class Companion:
    def __init__(self,root:tk.Tk):
        self.root=root
        root.title('B-Boy FM-1 · Companion 0.14.31 FM784 Stage M')
        root.minsize(890,780)
        root.geometry('1060x850')
        root.configure(bg=BG)
        self.info:audio.AudioInfo|None=None
        self.decode_info:audio.AudioInfo|None=None
        self.peaks=[]
        self.detail_peaks=[]
        self._detail_delay=None
        self._detail_generation=0
        self.start=0.0
        self.end=audio.WINDOW_SECONDS
        self.cursor=0.0
        self._drag_mode=None
        self._drag_offset=None
        self._drag_view=None
        self._work=queue.Queue()
        self._working=False
        self._generation=0
        self._preview=None
        self.zoom=tk.StringVar(value='1x')
        self._temp=tempfile.TemporaryDirectory(prefix='bboy_companion_')
        self.wav_path=tk.StringVar(value='Open an audio file to begin')
        self.status=tk.StringVar(value='Sample preparation ready · verified offline firmware builds available in Build & Install')
        self.start_var=tk.DoubleVar(value=0.0)
        self.start_entry=tk.StringVar(value='0.000')
        self.end_entry=tk.StringVar(value=f'{audio.WINDOW_SECONDS:.3f}')
        self.selection_var=tk.StringVar(value='0.000 – 5.333 s')
        self.duration_var=tk.StringVar(value='Duration: —')
        self.slot=tk.StringVar(value='A')
        self.normalise=tk.BooleanVar(value=True)
        self.fade=tk.StringVar(value='8 ms')
        self.fit_caption=tk.StringVar(value='Set START and END · normal trim up to 5.33 sec · longer phrases auto Time-Fit')
        self.destination=tk.StringVar(value=str(Path.home()/'Documents'/'FM1 B-Boy'/'Prepared Samples'))
        self.library_root=Path.home()/'Documents'/'FM1 B-Boy'/'Bank Library'
        self.recording_root=Path.home()/'Documents'/'FM1 B-Boy'/'Recordings'
        self.recording_choice=tk.StringVar(value='')
        self.recording_entries=[]
        self.library_name=tk.StringVar(value='New beat bank')
        self.library_choice=tk.StringVar(value='')
        self.library_entries=[]
        self.tabs=ttk.Notebook(root)
        self.tabs.pack(fill='both',expand=True)
        self.sample_frame=ttk.Frame(self.tabs)
        self.tabs.add(self.sample_frame,text='  A / B / C Sampler  ')
        self._build_ui()
        self._refresh_library()
        self._refresh_recordings()
        self.drag_drop_enabled=drop.setup(root,(self.over,self.sample_scroll),self.open_audio)
        self.drums=DrumEditor(self.tabs,root,self.status)
        self.tabs.add(self.drums.frame,text='  16-Drum Kit  ')
        self.recorder=Recorder(self.tabs,root,self._recording_ready,self.status)
        self.tabs.add(self.recorder.frame,text='  Record Input / Loopback  ')
        self.storage=StoragePlanner(self.tabs,root,self._current_selection_for_planner,
                                    lambda:Path(self.destination.get()).expanduser())
        self.tabs.add(self.storage.frame,text='  Sample Storage  ')
        self.usb=UsbIdentityTab(self.tabs,root,on_caps=self.storage.set_device_report)
        self.tabs.add(self.usb.frame,text='  USB Connection  ')
        self.projects=ProjectSyncTab(self.tabs,root,lambda:self.destination.get())
        self.tabs.add(self.projects.frame,text='  Projects / Sync  ')
        self.firmware_tab=FirmwareTab(self.tabs,root,lambda:self.destination.get(),self.status)
        self.tabs.add(self.firmware_tab.frame,text='  Build & Install  ')
        self.root.after(90,self._poll_work)
        self.root.protocol('WM_DELETE_WINDOW',self.close)

    def _build_ui(self):
        style=ttk.Style(self.root)
        style.configure('TFrame',background=BG)
        style.configure('TLabel',background=BG,foreground=FG)
        style.configure('TCheckbutton',background=BG,foreground=FG)
        style.configure('TRadiobutton',background=BG,foreground=FG)
        style.configure('Title.TLabel',font=('Helvetica',22,'bold'),foreground=ORANGE)
        style.configure('Muted.TLabel',foreground=DIM)
        # The sampler tab is scrollable: smaller laptop displays must not hide
        # Prepare / Bank / Export beneath the waveform and time-fit controls.
        holder=ttk.Frame(self.sample_frame)
        holder.pack(fill='both',expand=True)
        self.sample_scroll=tk.Canvas(holder,background=BG,highlightthickness=0)
        scrollbar=ttk.Scrollbar(holder,orient='vertical',command=self.sample_scroll.yview)
        self.sample_scroll.configure(yscrollcommand=scrollbar.set)
        self.sample_scroll.pack(side='left',fill='both',expand=True)
        scrollbar.pack(side='right',fill='y')
        frame=ttk.Frame(self.sample_scroll,padding=18)
        window_id=self.sample_scroll.create_window((0,0),window=frame,anchor='nw')
        frame.bind('<Configure>',lambda e:self.sample_scroll.configure(scrollregion=self.sample_scroll.bbox('all')))
        self.sample_scroll.bind('<Configure>',lambda e:self.sample_scroll.itemconfigure(window_id,width=e.width))
        ttk.Label(frame,text='B-BOY  /  SAMPLE COMPANION',style='Title.TLabel').pack(anchor='w')
        ttk.Label(frame,text='Drop audio onto the app icon in Dock (or waveform if TkDND is installed) · trim · audition · prepare',style='Muted.TLabel').pack(anchor='w',pady=(0,10))
        top=ttk.Frame(frame)
        top.pack(fill='x',pady=(0,8))
        self.open_button=ttk.Button(top,text='Open audio…',command=self.choose_file)
        self.open_button.pack(side='left',padx=(0,12))
        ttk.Button(top,text='● Record / Loopback',command=lambda:self.tabs.select(self.recorder.frame)).pack(side='left',padx=(0,12))
        ttk.Label(top,textvariable=self.wav_path).pack(side='left',fill='x',expand=True)
        recent=ttk.Frame(frame);recent.pack(fill='x',pady=(0,8))
        ttk.Label(recent,text='Recent recording:').pack(side='left',padx=(0,8))
        self.recording_combo=ttk.Combobox(recent,textvariable=self.recording_choice,state='readonly',width=40)
        self.recording_combo.pack(side='left',padx=(0,8))
        ttk.Button(recent,text='Open',command=self.open_recent_recording).pack(side='left',padx=(0,8))
        ttk.Button(recent,text='Refresh',command=self._refresh_recordings).pack(side='left')
        ttk.Label(frame,text='FULL TRACK — LEFT CLICK sets START · RIGHT CLICK sets END · drag either mouse button to fine-trim',foreground=DIM).pack(anchor='w',pady=(8,5))
        self.over=tk.Canvas(frame,height=170,background=PANEL,highlightthickness=0,cursor='hand2')
        self.over.pack(fill='x')
        # Aqua Tk can deliver a secondary click as Button-2 or Button-3,
        # depending on mouse/trackpad configuration. Ctrl-click is a Mac fallback.
        # Plain primary click ALWAYS marks START; secondary click ALWAYS marks END.
        self.over.bind('<Button-1>',lambda e:self._mouse_down(e,'start'))
        self.over.bind('<Button-2>',lambda e:self._mouse_down(e,'end'))
        self.over.bind('<Button-3>',lambda e:self._mouse_down(e,'end'))
        self.over.bind('<Control-Button-1>',lambda e:self._mouse_down(e,'end'))
        self.over.bind('<Option-Button-1>',lambda e:self._mouse_down(e,'end'))
        self.over.bind('<Alt-Button-1>',lambda e:self._mouse_down(e,'end'))
        self.over.bind('<B1-Motion>',self._drag)
        self.over.bind('<B2-Motion>',self._drag)
        self.over.bind('<B3-Motion>',self._drag)
        self.over.bind('<ButtonRelease-1>',self._end_drag)
        self.over.bind('<ButtonRelease-2>',self._end_drag)
        self.over.bind('<ButtonRelease-3>',self._end_drag)
        self.over.bind('<Configure>',lambda e:self._draw())
        row=ttk.Frame(frame)
        row.pack(fill='x',pady=(10,8))
        ttk.Label(row,textvariable=self.duration_var).pack(side='left')
        ttk.Label(row,textvariable=self.selection_var,foreground=ORANGE).pack(side='right')
        self.scale=tk.Scale(frame,orient='horizontal',variable=self.start_var,from_=0,to=0,resolution=0.01,
             showvalue=False,sliderlength=26,command=self._slider,background=BG,foreground=FG,
             activebackground=ORANGE,highlightthickness=0,troughcolor=PANEL)
        self.scale.pack(fill='x')
        zoomrow=ttk.Frame(frame)
        zoomrow.pack(fill='x',pady=(3,1))
        ttk.Label(zoomrow,text='Overview zoom:').pack(side='left',padx=(0,8))
        z=ttk.Combobox(zoomrow,textvariable=self.zoom,values=['1x','2x','4x','8x','16x'],width=6,state='readonly')
        z.pack(side='left')
        z.bind('<<ComboboxSelected>>',lambda e:self._draw())
        ttk.Label(zoomrow,text='Zoom follows selection · markers remain adjustable',style='Muted.TLabel').pack(side='left',padx=(14,0))
        # Independent numeric markers are available for precise timing;
        # direct primary/secondary clicks are the default mouse operation.
        markrow=ttk.Frame(frame)
        markrow.pack(fill='x',pady=(8,2))
        ttk.Label(markrow,text='START (sec):').pack(side='left',padx=(0,4))
        entry_start=ttk.Entry(markrow,width=9,textvariable=self.start_entry)
        entry_start.pack(side='left',padx=(0,9))
        ttk.Label(markrow,text='END (sec):').pack(side='left',padx=(0,4))
        entry_end=ttk.Entry(markrow,width=9,textvariable=self.end_entry)
        entry_end.pack(side='left',padx=(0,9))
        for entry in (entry_start,entry_end):
            entry.bind('<Return>',lambda e:self.apply_markers())
            entry.bind('<FocusOut>',lambda e:self.apply_markers())
        ttk.Button(markrow,text='Apply marks',command=self.apply_markers).pack(side='left')
        markbuttons=ttk.Frame(frame)
        markbuttons.pack(fill='x',pady=(2,5))
        ttk.Button(markbuttons,text='Mark START at cursor',command=lambda:self._mark_cursor('start')).pack(side='left',padx=(0,6))
        ttk.Button(markbuttons,text='Mark END at cursor',command=lambda:self._mark_cursor('end')).pack(side='left',padx=(0,6))
        ttk.Button(markbuttons,text='Reset to 5.33s',command=self._reset_range).pack(side='left')
        ttk.Label(frame,textvariable=self.fit_caption,foreground=ORANGE).pack(anchor='w',pady=(2,0))
        ttk.Label(frame,text='SOURCE EXCERPT — audition plays the processed 5.33-second result',foreground=DIM).pack(anchor='w',pady=(7,5))
        self.detail=tk.Canvas(frame,height=125,background=PANEL,highlightthickness=0)
        self.detail.pack(fill='x')
        self.detail.bind('<Configure>',lambda e:self._draw())
        row=ttk.Frame(frame)
        row.pack(fill='x',pady=(14,12))
        self.play_button=ttk.Button(row,text='▶  Audition selection',command=self.audition,state='disabled')
        self.play_button.pack(side='left',padx=(0,7))
        ttk.Button(row,text='■  Stop',command=self.stop_preview).pack(side='left')
        ttk.Label(row,text='  ← / → move selection 0.1 sec (Shift = 1 sec)',style='Muted.TLabel').pack(side='left',padx=(14,0))
        self.root.bind('<Left>',lambda e:self._key_nudge(e,-1))
        self.root.bind('<Right>',lambda e:self._key_nudge(e,1))

        opts=ttk.Frame(frame)
        opts.pack(fill='x',pady=(8,9))
        ttk.Label(opts,text='Destination slot:').pack(side='left',padx=(0,12))
        for slot in 'ABC':
            ttk.Radiobutton(opts,text='Sample '+slot,variable=self.slot,value=slot).pack(side='left',padx=(0,15))
        ttk.Label(opts,text='Reserve bank (not verified yet)',style='Muted.TLabel').pack(side='left')
        quality=ttk.Frame(frame)
        quality.pack(fill='x',pady=(1,12))
        ttk.Checkbutton(quality,text='Normalise audio',variable=self.normalise).pack(side='left',padx=(0,18))
        ttk.Label(quality,text='Anti-click fade:').pack(side='left',padx=(0,6))
        fades=ttk.Combobox(quality,textvariable=self.fade,values=['0 ms','4 ms','8 ms','16 ms','32 ms'],width=6,state='readonly')
        fades.pack(side='left')
        folder=ttk.Frame(frame)
        folder.pack(fill='x',pady=(2,10))
        ttk.Label(folder,text='Output folder:').pack(side='left',padx=(0,9))
        ttk.Entry(folder,textvariable=self.destination).pack(side='left',fill='x',expand=True,padx=(0,6))
        ttk.Button(folder,text='Choose…',command=self.choose_folder).pack(side='left')
        buttons=ttk.Frame(frame)
        buttons.pack(fill='x',pady=(4,14))
        self.prepare_button=ttk.Button(buttons,text='Prepare selected slot',command=self.prepare,state='disabled')
        self.prepare_button.pack(side='left',padx=(0,9))
        ttk.Button(buttons,text='Build A/B/C bank',command=self.build_bank).pack(side='left',padx=(0,9))
        ttk.Button(buttons,text='Stage FLEX excerpt (future)',command=self.prepare_flexible).pack(side='left',padx=(0,9))
        self.transfer_button=ttk.Button(buttons,text='Build & Install…',command=lambda:self.tabs.select(self.firmware_tab.frame))
        self.transfer_button.pack(side='right')
        library=ttk.LabelFrame(frame,text=' QUICK BANK LIBRARY — STORE & RECALL A/B/C ',padding=12)
        library.pack(fill='x',pady=(4,15))
        library_top=ttk.Frame(library);library_top.pack(fill='x')
        ttk.Label(library_top,text='Bank name').pack(side='left',padx=(0,8))
        ttk.Entry(library_top,textvariable=self.library_name,width=27).pack(side='left',padx=(0,8))
        ttk.Button(library_top,text='Save completed A/B/C bank',command=self.save_library).pack(side='left')
        library_bottom=ttk.Frame(library);library_bottom.pack(fill='x',pady=(10,0))
        self.library_combo=ttk.Combobox(library_bottom,textvariable=self.library_choice,state='readonly',width=47)
        self.library_combo.pack(side='left',fill='x',expand=True,padx=(0,8))
        ttk.Button(library_bottom,text='Restore selected bank',command=self.restore_library).pack(side='left',padx=(0,8))
        ttk.Button(library_bottom,text='Refresh',command=self._refresh_library).pack(side='left')
        ttk.Label(library,text='Library recalls prepared samples; firmware installation remains a separate audited step.',style='Muted.TLabel').pack(anchor='w',pady=(8,0))
        foot=tk.Label(frame,textvariable=self.status,anchor='w',justify='left',wraplength=960,
                      background=PANEL,foreground=MINT,padx=12,pady=12)
        foot.pack(fill='x',side='bottom')

    def _refresh_recordings(self):
        self.recording_entries=sorted(self.recording_root.glob('B-Boy_*.wav'),reverse=True)[:100] if self.recording_root.is_dir() else []
        self.recording_combo['values']=[file.name for file in self.recording_entries]
        if self.recording_entries:self.recording_combo.current(0)
        else:self.recording_choice.set('')

    def open_recent_recording(self):
        idx=self.recording_combo.current()
        if idx>=0 and idx<len(self.recording_entries):self.open_audio(self.recording_entries[idx])

    def _refresh_library(self):
        self.library_entries=banklibrary.entries(self.library_root)
        values=[f'{meta["name"]} · {meta["created_utc"][:16]}' for _path,meta in self.library_entries]
        self.library_combo['values']=values
        if values:self.library_combo.current(0)
        else:self.library_choice.set('')

    def save_library(self):
        try:
            dest=Path(self.destination.get()).expanduser()
            # Prepare the bank from the current A/B/C slots before snapshotting.
            audio.build_bank(dest)
            folder=banklibrary.snapshot(dest,self.library_root,self.library_name.get())
            self._refresh_library()
            self.status.set(f'Saved A/B/C snapshot in Library: {folder.name}. Select it later to restore.')
        except Exception as e:messagebox.showerror('Library save failed',str(e))

    def restore_library(self):
        idx=self.library_combo.current()
        if idx<0 or idx>=len(self.library_entries):
            messagebox.showwarning('Choose a bank','Select a saved library bank first.');return
        folder,meta=self.library_entries[idx]
        dest=Path(self.destination.get()).expanduser()
        if not messagebox.askyesno('Restore bank?',f'Replace the prepared A/B/C slots with \"{meta["name"]}\"?\n\nThe saved library snapshot will remain intact.'):
            return
        try:
            digest=banklibrary.restore(folder,dest)
            self.status.set(f'Restored bank {meta["name"]} · {digest[:14]}... Ready for firmware candidate preparation.')
        except Exception as e:messagebox.showerror('Restore failed',str(e))

    def choose_file(self):
        s=filedialog.askopenfilename(title='Choose a sample',filetypes=[('Audio files','*.wav *.wave *.mp3 *.aif *.aiff *.flac *.m4a *.ogg'),('All files','*')])
        if s:self.open_audio(Path(s))

    def open_audio(self,path:Path):
        if self._working:return
        self.stop_preview()
        self._generation+=1
        generation=self._generation
        self._working=True
        self.open_button.config(state='disabled')
        self.play_button.config(state='disabled')
        self.prepare_button.config(state='disabled')
        self.status.set('Reading waveform and sample information…')
        def worker():
            try:
                info=audio.inspect(path)
                decoded=audio.convert_to_native_cache(info,Path(self._temp.name))
                peaks=audio.waveform_peaks(decoded,columns=1200)
                self._work.put(('open',generation,True,(info,decoded,peaks)))
            except Exception as e:
                self._work.put(('open',generation,False,str(e)))
        threading.Thread(target=worker,daemon=True).start()

    def _poll_work(self):
        try:
            while True:
                kind,gen,success,result=self._work.get_nowait()
                if kind=='detail':
                    if gen==self._detail_generation and success:
                        self.detail_peaks=result
                        self._draw()
                    continue
                if gen!=self._generation:continue
                self._working=False
                self.open_button.config(state='normal')
                if success:
                    self.info,self.decode_info,self.peaks=result
                    self.detail_peaks=[]
                    self.wav_path.set(self.info.path.name)
                    self.duration_var.set(f'Duration: {self.info.duration:.2f} seconds  •  {self.info.sample_rate:,} Hz  •  {self.info.channels} ch')
                    self.start=0.0
                    self.end=min(self.info.duration,audio.WINDOW_SECONDS)
                    self.cursor=0.0
                    self._set_range(self.start,self.end)
                    self.play_button.config(state='normal')
                    self.prepare_button.config(state='normal')
                    self.status.set('Select exact START / END times. Short loops are padded; longer loops automatically Time-Fit.')
                    self._draw()
                    self._queue_detail()
                else:
                    self.status.set('Could not open audio: '+result)
                    messagebox.showerror('Audio open failed',result)
        except queue.Empty:
            pass
        self.root.after(90,self._poll_work)

    def _selection_seconds(self):
        return max(0.0,self.end-self.start)

    def _max_start(self):
        return max(0.0,(self.info.duration if self.info else 0)-self._selection_seconds())

    def _set_range(self,start:float,end:float,*,warn:bool=False):
        if self.info is None:return False
        try:
            start,end=ensure_region(start,end,self.info.duration)
        except ValueError as exc:
            if warn:messagebox.showerror('Invalid loop markers',str(exc))
            return False
        self.start,self.end=start,end
        self.start_entry.set(f'{start:.3f}')
        self.end_entry.set(f'{end:.3f}')
        self.start_var.set(start)
        self.scale.configure(to=self._max_start())
        seconds=end-start
        tempo=seconds/audio.WINDOW_SECONDS
        self.selection_var.set(f'START {start:.3f}s  •  END {end:.3f}s  •  LENGTH {seconds:.3f}s')
        if seconds<=audio.WINDOW_SECONDS+0.000001:
            self.fit_caption.set(f'{seconds:.3f}s of audio  →  5.333s slot · {max(0,audio.WINDOW_SECONDS-seconds):.3f}s silence padding')
        else:
            note=' · noticeable artefacts possible' if tempo>1.75 else ''
            if not audio.ffmpeg_binary('ffmpeg'):note+=' · requires FFmpeg (brew install ffmpeg)'
            self.fit_caption.set(f'Auto Time-Fit: {seconds:.3f}s  →  5.333s · tempo {tempo:.2f}× · pitch preserved'+note)
        self.detail_peaks=[]
        self._draw()
        self._queue_detail()
        return True

    def apply_markers(self):
        if self.info is None:return
        try:
            start=float(self.start_entry.get().strip())
            end=float(self.end_entry.get().strip())
        except ValueError:
            messagebox.showerror('Invalid loop markers','Enter numeric START and END times in seconds.')
            return
        if not self._set_range(start,end,warn=True):
            self.start_entry.set(f'{self.start:.3f}')
            self.end_entry.set(f'{self.end:.3f}')

    def _set_start(self,value:float):
        if self.info is None:return
        if not math.isfinite(value):return
        a,b=clamp_moved(value,self._selection_seconds(),self.info.duration)
        self._set_range(a,b)

    def _slider(self,value):
        try:self._set_start(float(value))
        except ValueError:pass

    def _key_nudge(self,event,direction:int):
        # Let text/number fields use arrow keys for native cursor movement.
        if event.widget.winfo_class() in ('Entry','TEntry','Spinbox','TSpinbox','TCombobox','Text'):
            return
        self.nudge(direction*(1.0 if event.state&1 else 0.1))

    def nudge(self,delta):
        if self.info is not None:self._set_start(self.start+delta)

    def _cursor_time(self,event):
        if not self.info:return 0.0
        a,b=10,max(11,self.over.winfo_width()-10)
        lo,span=self._viewport()
        x=max(a,min(b,event.x))
        return max(0.0,min(self.info.duration,lo+(x-a)/(b-a)*span))

    def _mark_cursor(self,which:str):
        if not self.info:return
        self._apply_mouse_mark(which,self.cursor)

    def _apply_mouse_mark(self,which:str,value:float):
        if self.info is None:return False
        try:
            if which=='start':
                a,b=click_start(self.start,self.end,value,self.info.duration)
            else:
                a,b=click_end(self.start,value,self.info.duration)
            return self._set_range(a,b)
        except ValueError as e:
            # Invalid mouse clicks should not interrupt the music workflow with
            # modal alerts; explain the range limitation in the status bar.
            self.status.set(str(e))
            return False

    def _mouse_down(self,e,which:str):
        if not self.info:return 'break'
        # Freeze the viewport for this mouse gesture. Otherwise changing START
        # may zoom/recentre mid-drag and make the marker jump erratically.
        self._drag_view=self._viewport()
        self._drag_mode=which
        self.cursor=self._cursor_time(e)
        self._apply_mouse_mark(which,self.cursor)
        self.over.focus_set()
        return 'break'

    def _reset_range(self):
        if not self.info:return
        end=min(self.info.duration,self.start+audio.WINDOW_SECONDS)
        if end-self.start<0.02:
            start=max(0,self.info.duration-audio.WINDOW_SECONDS)
            end=self.info.duration
        else:start=self.start
        self._set_range(start,end)

    def _drag(self,e):
        if not self.info or self._drag_mode not in ('start','end'):return 'break'
        # Left drag adjusts START, right drag adjusts END, consistently with clicks.
        self.cursor=self._cursor_time(e)
        self._apply_mouse_mark(self._drag_mode,self.cursor)
        return 'break'

    def _end_drag(self,e):
        self._drag_mode=None
        self._drag_offset=None
        self._drag_view=None
        self._draw()
        return 'break'

    def _queue_detail(self):
        if not self.decode_info:return
        if self._detail_delay is not None:
            try:self.root.after_cancel(self._detail_delay)
            except tk.TclError:pass
        self._detail_generation+=1
        gen=self._detail_generation
        self._detail_delay=self.root.after(180,lambda:self._start_detail_decode(gen,self.start,self._selection_seconds(),self.decode_info))

    def _start_detail_decode(self,gen,start,seconds,info):
        self._detail_delay=None
        def worker():
            try:
                pcm=audio.extract_region_pcm(info,start,seconds)
                columns=600
                pk=[0.0]*columns
                if pcm:
                    for i,v in enumerate(pcm):
                        j=min(columns-1,i*columns//max(1,len(pcm)))
                        pk[j]=max(pk[j],abs(v)/32768.0)
                self._work.put(('detail',gen,True,pk))
            except Exception as e:
                self._work.put(('detail',gen,False,str(e)))
        threading.Thread(target=worker,daemon=True).start()

    def _viewport(self):
        if not self.info:return (0.0,audio.WINDOW_SECONDS)
        if self._drag_view is not None:return self._drag_view
        zoom=max(1,int(self.zoom.get().rstrip('x')))
        span=min(self.info.duration,max(self._selection_seconds(),self.info.duration/zoom))
        lo=max(0,min(self.start-(span-self._selection_seconds())/2,
                     self.info.duration-span))
        return (lo,max(span,0.01))

    def _draw(self):
        self.over.delete('all')
        self.detail.delete('all')
        if not self.info or not self.peaks:return
        width=self.over.winfo_width();height=self.over.winfo_height()
        if width<5 or height<5:return
        n=len(self.peaks)
        view_start,view_span=self._viewport()
        a=10;b=width-10
        wave_h=(height-22)/2
        center=height/2
        xmin=a+(self.start-view_start)/view_span*(b-a)
        xmax=a+(self.end-view_start)/view_span*(b-a)
        # Tk Canvas has no per-item alpha for rectangles. Stippled tint drawn
        # FIRST, then waveform drawn OVER it, achieves a transparent-looking
        # highlight without concealing quiet peaks or transient edges.
        self.over.create_rectangle(xmin,8,xmax,height-8,fill=ORANGE,
                                   outline='',stipple='gray25',tags=('selection_tint',))
        for x in range(a,b,2):
            t=view_start+(x-a)/(b-a)*view_span
            i=min(n-1,max(0,round(t/self.info.duration*n)))
            p=max(0.02,self.peaks[i])
            h=p*wave_h*0.89
            self.over.create_line(x,center-h,x,center+h,fill=WAVECOL,width=2,tags=('waveform_peak',))
        self.over.create_rectangle(xmin,8,xmax,height-8,fill='',outline='#ffe5ac',width=2,tags=('selection_outline',))
        self.over.create_line(xmin,5,xmin,height-5,fill=ORANGE,width=2)
        self.over.create_line(xmax,5,xmax,height-5,fill=ORANGE,width=2)
        cx=a+(self.cursor-view_start)/view_span*(b-a)
        if a<=cx<=b:self.over.create_line(cx,4,cx,height-4,fill='#eaf4f5',dash=(3,3))
        self.over.create_text(xmin+2,height-13,anchor='w',text='START',fill='#ffe5ac',font=('Helvetica',9,'bold'))
        self.over.create_text(xmax-2,height-13,anchor='e',text='END',fill='#ffe5ac',font=('Helvetica',9,'bold'))
        self.over.create_text(a+4,12,anchor='w',text=f'{view_start:.2f}s',fill=FG,font=('Helvetica',9))
        self.over.create_text(b-4,12,anchor='e',text=f'{view_start+view_span:.2f}s',fill=FG,font=('Helvetica',9))
        # Zoomed detail: use the full-track peaks if zooming into a very long clip;
        # extraction always uses the original source, not this visualization.
        dwidth=self.detail.winfo_width();dheight=self.detail.winfo_height()
        if dwidth<5:return
        da,db=10,dwidth-10
        dc=dheight/2
        dh=(dheight-16)/2
        for x in range(da,db,2):
            time=self.start+(x-da)/(db-da)*self._selection_seconds()
            if self.detail_peaks:
                idx=min(len(self.detail_peaks)-1,max(0,int((x-da)/(db-da)*len(self.detail_peaks))))
                p=max(0.012,self.detail_peaks[idx])
            else:
                idx=min(n-1,max(0,int(time/self.info.duration*n)))
                p=max(0.012,self.peaks[idx])
            hh=p*dh*0.9
            self.detail.create_line(x,dc-hh,x,dc+hh,fill=ORANGE,width=2)
        for i in range(9):
            x=da+(db-da)*i/8
            self.detail.create_line(x,3,x,dheight-3,fill='#354653',dash=(2,6))
        self.detail.create_text(da+3,12,anchor='w',text=f'{self.start:.2f}s',fill=FG,font=('Helvetica',9))
        self.detail.create_text(db-3,12,anchor='e',text=f'{self.end:.2f}s',fill=FG,font=('Helvetica',9))

    def _encode(self):
        if not self.decode_info:raise ValueError('Choose an audio file')
        fading=int(self.fade.get().split(' ')[0])
        return audio.encode_selection(self.decode_info,self.start,bool(self.normalise.get()),fading,
                                      source_seconds=self._selection_seconds())

    def audition(self):
        try:
            self.stop_preview()
            sample,meta=self._encode()
            target=Path(self._temp.name)/'current_preview.wav'
            target.write_bytes(audio.preview_wav_bytes(sample))
            player=shutil.which('afplay') if sys.platform=='darwin' else shutil.which('ffplay')
            if not player:
                self.status.set('Prepared audition file: '+str(target)+' (open manually)')
                return
            args=[player,str(target)] if 'afplay' in player else [player,'-autoexit','-nodisp','-loglevel','error',str(target)]
            self._preview=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            ratio=meta['tempo_factor']
            self.status.set(f'Auditioning exact FM-1 14.4 kHz µ-law output (tempo {ratio:.2f}×, original pitch preserved when time-fit enabled)…')
        except Exception as e:messagebox.showerror('Audition failed',str(e))

    def stop_preview(self):
        if self._preview and self._preview.poll() is None:
            self._preview.terminate()
        self._preview=None

    def choose_folder(self):
        selected=filedialog.askdirectory(title='Choose B-Boy bank output folder')
        if selected:self.destination.set(selected)

    def prepare(self):
        if self._working:return
        try:
            dest=Path(self.destination.get()).expanduser()
            slot=self.slot.get()
            if (dest/f'{slot}.ulaw').exists():
                if not messagebox.askyesno('Replace prepared slot?',f'Slot {slot} is already prepared in this folder. Overwrite it?'):
                    return
            payload,meta=self._encode()
            audio.save_slot(dest,slot,payload,meta)
            self.status.set(f'Slot {slot} prepared: {len(payload):,} bytes · {meta["source_selection_seconds"]:.2f}s source / {meta["tempo_factor"]:.2f}× · {meta["sha256"][:12]}… Saved to {dest}. Offline only.')
        except Exception as e:messagebox.showerror('Could not prepare slot',str(e))

    def prepare_flexible(self):
        """Stage the FULL selected length, unlike fixed 5.33s/time-fit output."""
        try:
            if self.decode_info is None:raise ValueError('Open audio and set START/END first')
            seconds=self._selection_seconds()
            dest=Path(self.destination.get()).expanduser()
            slot=self.slot.get()
            if (dest/f'flex_{slot}.ulaw').exists():
                if not messagebox.askyesno('Replace staged future sample?',
                      f'Slot {slot} already has a staged flexible-length sample. Overwrite?'):
                    return
            sample,meta=variablebank.encode_flexible_selection(self.decode_info,self.start,seconds,
                                     normalise=bool(self.normalise.get()),fades_ms=int(self.fade.get().split()[0]))
            result=variablebank.save_flexible_slot(dest,slot,sample,meta)
            self.storage.slot_values[slot].set(f'{len(sample)/audio.RATE:.6f}')
            self.status.set(f'Staged FLEX slot {slot}: {len(sample):,} bytes / {len(sample)/audio.RATE:.3f}s'
                            f' without time-fit. FUTURE format only, not playable by the current FM-1. {result}')
        except Exception as e:messagebox.showerror('Could not stage future sample',str(e))

    def build_bank(self):
        try:
            dest=Path(self.destination.get()).expanduser()
            if (dest/'ABC_3track_14400_ulaw.bank').exists():
                if not messagebox.askyesno('Replace A/B/C bank?', 'Overwrite the existing combined bank?'):
                    return
            result=audio.build_bank(dest)
            self.status.set(f'Complete A/B/C bank prepared: {result["bytes"]:,} bytes · {result["sha256"][:16]}…  Offline export only.')
            messagebox.showinfo('Bank prepared',f'Created {dest / "ABC_3track_14400_ulaw.bank"}\n\nNot a flashable firmware file.')
        except Exception as e:messagebox.showerror('Bank incomplete',str(e))

    def _current_selection_for_planner(self):
        if not self.info:
            raise ValueError('Open a file and set START and END in the sampler first.')
        return self.slot.get(), self._selection_seconds()

    def _recording_ready(self,path):
        # Preserve recordings beyond the temporary capture folder, including after quitting.
        recordings=Path.home()/'Documents'/'FM1 B-Boy'/'Recordings'
        try:
            recordings.mkdir(parents=True,exist_ok=True)
            outfile=recordings/('B-Boy_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.wav')
            shutil.copyfile(path,outfile)
            self._refresh_recordings()
            self.tabs.select(self.sample_frame)
            self.open_audio(outfile)
        except Exception as exc:
            self.status.set('Capture could not be archived: '+str(exc))
            self.tabs.select(self.sample_frame);self.open_audio(path)

    def close(self):
        self.recorder.close()
        self.drums.close()
        self.stop_preview()
        if self._detail_delay is not None:
            try:self.root.after_cancel(self._detail_delay)
            except tk.TclError:pass
        self._temp.cleanup()
        self.root.destroy()


def main():
    root=tk.Tk()
    app=Companion(root)
    # Finder passes dropped files as application documents on direct invocation.
    for supplied in sys.argv[1:]:
        if supplied.startswith('-psn_'):continue
        try:
            file=drop.candidate_path([supplied])
            root.after(100,lambda path=file:app.open_audio(path))
            break
        except ValueError:continue
    root.mainloop()

if __name__=='__main__':main()
