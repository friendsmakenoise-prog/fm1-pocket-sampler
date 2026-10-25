#!/usr/bin/env python3
"""B-Boy Companion 0.2 offline drum mapping/editor UI."""
from __future__ import annotations
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import filedialog,ttk,messagebox
import bboy_audio as audio
from bboy_drumkit import DrumKit,MAX_BANK_BYTES,MAX_DRUM_SECONDS,as_wav,sample_preview_44k,extract_drum_pcm

BG='#17212b';PANEL='#24313d';FG='#e7e8ec';ORANGE='#ff9c43';MINT='#72cebd';DIM='#9cadb9'
AUDIO_TYPES=[('Audio files','*.wav *.wave *.mp3 *.aif *.aiff *.flac *.m4a *.ogg'),('All files','*')]

class ImportDrumDialog(tk.Toplevel):
    """Select source region for one drum. Does not mutate the kit before Apply."""
    def __init__(self,master,path,callback):
        super().__init__(master)
        self.title('Choose drum excerpt — B-Boy')
        self.geometry('710x400');self.minsize(560,365)
        self.configure(bg=BG)
        self.path=Path(path);self.callback=callback;self.info=None
        self.start=tk.DoubleVar(value=0.)
        self.length=tk.DoubleVar(value=1.)
        self.normalize=tk.BooleanVar(value=True)
        self.peaks=[]
        self.status=tk.StringVar(value='Inspecting source audio…')
        self.transient(master)
        row=ttk.Frame(self,padding=14);row.pack(fill='both',expand=True)
        ttk.Label(row,text=self.path.name,font=('Helvetica',14,'bold'),wraplength=680).pack(anchor='w')
        ttk.Label(row,text='Full source waveform · choose a region up to 8 seconds').pack(anchor='w',pady=(8,4))
        self.wave=tk.Canvas(row,height=130,bg=PANEL,highlightthickness=0)
        self.wave.pack(fill='x')
        self.wave.bind('<Configure>',lambda e:self.draw())
        self.wave.bind('<Button-1>',self._click)
        r=ttk.Frame(row);r.pack(fill='x',pady=(10,0))
        ttk.Label(r,text='Start (s)').pack(side='left')
        self.startspin=ttk.Entry(r,textvariable=self.start,width=12);self.startspin.pack(side='left',padx=(7,20))
        ttk.Label(r,text='Duration (s)').pack(side='left')
        self.lengthspin=ttk.Entry(r,textvariable=self.length,width=12);self.lengthspin.pack(side='left',padx=(7,18))
        self.startspin.bind('<KeyRelease>',lambda e:self.draw())
        self.lengthspin.bind('<KeyRelease>',lambda e:self.draw())
        ttk.Checkbutton(r,text='Normalise',variable=self.normalize).pack(side='left')
        buttons=ttk.Frame(row);buttons.pack(fill='x',pady=(14,6))
        self.add=ttk.Button(buttons,text='Import selected sound',command=self._apply,state='disabled')
        self.add.pack(side='left')
        ttk.Button(buttons,text='Cancel',command=self.destroy).pack(side='left',padx=(12,0))
        ttk.Label(row,textvariable=self.status,style='Muted.TLabel',wraplength=670).pack(anchor='w',pady=(5,0))
        self.protocol('WM_DELETE_WINDOW',self.destroy)
        self.after(60,self._begin)

    def _begin(self):
        def task():
            try:
                info=audio.inspect(self.path)
                decoded=audio.convert_to_native_cache(info,Path(tempfile.mkdtemp(prefix='bboy_drums_')))
                peaks=audio.waveform_peaks(decoded,600)
                self.after(0,lambda:self._loaded(info,peaks))
            except Exception as e:self.after(0,lambda err=str(e):self._failure(err))
        threading.Thread(target=task,daemon=True).start()

    def _loaded(self,info,peaks):
        if not self.winfo_exists():return
        self.info=info;self.peaks=peaks
        self.length.set(round(min(info.duration,MAX_DRUM_SECONDS),3))
        self.add.configure(state='normal')
        self.status.set(f'{info.duration:.2f}s source. Click waveform to position excerpt, adjust fields for fine trim.')
        self.draw()

    def _failure(self,error):
        if self.winfo_exists():self.status.set(error)

    def _click(self,event):
        if not self.info:return
        x=max(0,min(self.wave.winfo_width()-20,event.x-10))
        start=x/max(1,self.wave.winfo_width()-20)*self.info.duration
        self.start.set(round(max(0,min(start,self.info.duration-self.length.get())),3))
        self.draw()

    def draw(self):
        self.wave.delete('all')
        if not self.info or not self.peaks:return
        w=self.wave.winfo_width();h=self.wave.winfo_height()
        if w<30:return
        n=len(self.peaks);mid=h/2;radius=h/2-8
        for x in range(10,w-10,2):
            idx=min(n-1,int((x-10)/max(1,w-20)*n));height=self.peaks[idx]*radius
            self.wave.create_line(x,mid-height,x,mid+height,fill=MINT,width=2)
        try:
            start=float(self.start.get());duration=float(self.length.get())
            left=10+start/self.info.duration*(w-20)
            right=10+(start+duration)/self.info.duration*(w-20)
            self.wave.create_rectangle(left,4,right,h-4,fill=ORANGE,outline=ORANGE,stipple='gray25',width=2)
        except (ValueError,tk.TclError):pass

    def _apply(self):
        try:
            start=float(self.start.get());duration=float(self.length.get())
            if not self.info or not 0<=start<self.info.duration or not 0<duration<=MAX_DRUM_SECONDS or start+duration>self.info.duration+0.00001:
                raise ValueError('Selection must stay inside source and be <= 8 seconds')
            self.callback(self.path,start,duration,bool(self.normalize.get()))
            self.destroy()
        except Exception as e:messagebox.showerror('Invalid selection',str(e),parent=self)

class DrumEditor:
    def __init__(self,parent,root,status_var):
        self.root=root;self.status=status_var;self.kit=DrumKit();self.selected=0
        self.swap_from=None
        self._temp=tempfile.TemporaryDirectory(prefix='bboy_drum_preview_')
        self._preview=None
        self._results=queue.Queue()
        self._busy=False
        self.frame=ttk.Frame(parent,padding=15)
        self._build()
        self.refresh()
        self.root.after(100,self._poll)

    def _build(self):
        f=self.frame
        ttk.Label(f,text='DRUM KIT / 16 PHYSICAL KEYS',style='Title.TLabel').pack(anchor='w')
        ttk.Label(f,text='Replace and arrange sounds without rewriting sequenced drum notes · offline preparation only',style='Muted.TLabel').pack(anchor='w',pady=(0,12))
        name=ttk.Frame(f);name.pack(fill='x',pady=(0,12))
        ttk.Label(name,text='Kit name:').pack(side='left')
        self.kitname=tk.StringVar(value=self.kit.name)
        ttk.Entry(name,textvariable=self.kitname,width=32).pack(side='left',padx=(8,24))
        self.total=tk.StringVar()
        ttk.Label(name,textvariable=self.total).pack(side='left')
        grid=ttk.Frame(f);grid.pack(fill='both',expand=True)
        self.buttons=[]
        for i in range(16):
            btn=tk.Button(grid,text='',height=3,width=17,bg=PANEL,fg=FG,activebackground=ORANGE,
                          relief='flat',wraplength=145,justify='left',command=lambda n=i:self.select(n))
            btn.grid(row=i//4,column=i%4,padx=5,pady=5,sticky='nsew')
            self.buttons.append(btn)
        for i in range(4):grid.grid_columnconfigure(i,weight=1)
        select=ttk.Frame(f);select.pack(fill='x',pady=(8,7))
        self.selected_text=tk.StringVar()
        ttk.Label(select,textvariable=self.selected_text,foreground=ORANGE).pack(side='left')
        self.rate=tk.StringVar()
        ttk.Label(select,text='Rate:').pack(side='left',padx=(28,6))
        self.ratecombo=ttk.Combobox(select,textvariable=self.rate,values=['12000','16000','24000'],width=7,state='readonly')
        self.ratecombo.pack(side='left')
        self.ratecombo.bind('<<ComboboxSelected>>',self.set_rate)
        buttons=ttk.Frame(f);buttons.pack(fill='x',pady=(9,5))
        ttk.Button(buttons,text='Import/replace…',command=self.import_audio).pack(side='left',padx=(0,8))
        ttk.Button(buttons,text='▶ Audition',command=self.audition).pack(side='left',padx=(0,8))
        ttk.Button(buttons,text='Swap from selected…',command=self.begin_swap).pack(side='left',padx=(0,8))
        ttk.Button(buttons,text='Cancel swap',command=self.cancel_swap).pack(side='left',padx=(0,8))
        buttons=ttk.Frame(f);buttons.pack(fill='x',pady=(8,6))
        ttk.Button(buttons,text='Load original kit from GitHub checkout',command=self.load_repo).pack(side='left',padx=(0,8))
        ttk.Button(buttons,text='Open kit…',command=self.open_kit).pack(side='left',padx=(0,8))
        ttk.Button(buttons,text='Export complete kit…',command=self.export).pack(side='left',padx=(0,8))
        ttk.Button(buttons,text='Save mapping…',command=self.save_map).pack(side='left',padx=(0,8))
        ttk.Button(buttons,text='Open mapping…',command=self.open_map).pack(side='left')
        ttk.Label(f,text='Hardware transfer disabled until USB protocol and writable storage pass independent checks.',style='Muted.TLabel').pack(anchor='w',pady=(9,0))

    def refresh(self):
        for key,btn in enumerate(self.buttons):
            slot=self.kit.map[key];s=self.kit.sounds[slot]
            shown=s.name.upper()[:15]
            end='✓' if s.pcm else '·'
            btn.configure(text=f'{key+1:02d}  {shown}\n{end} {len(s.pcm)/88200:.2f}s  /  {s.rate//1000}k',
                          bg=ORANGE if key==self.selected else PANEL,
                          fg='#111f2a' if key==self.selected else FG)
        s=self.kit.sounds[self.kit.map[self.selected]]
        self.selected_text.set(f'KEY {self.selected+1:02d}  →  SOUND {self.kit.map[self.selected]+1:02d}: {s.name}')
        self.rate.set(str(s.rate))
        count=sum(bool(s.pcm) for s in self.kit.sounds)
        self.total.set(f'{count}/16 loaded · estimated {self.kit.estimated_bytes():,} / {MAX_BANK_BYTES:,} bytes')

    def select(self,n):
        if self.swap_from is not None:
            a=self.swap_from;self.swap_from=None
            self.kit.swap_keys(a,n)
            self.status.set(f'Swapped sounds on physical keys {a+1} and {n+1}. Drum sequencer lanes NOT changed.')
        self.selected=n;self.refresh()

    def begin_swap(self):
        self.swap_from=self.selected
        self.status.set(f'SWAP: click a second physical key to exchange its sound with key {self.selected+1}.')

    def cancel_swap(self):self.swap_from=None;self.status.set('Swap cancelled.')

    def set_rate(self,event=None):
        try:
            slot=self.kit.map[self.selected];self.kit.sounds[slot].rate=int(self.rate.get())
            self.refresh()
        except Exception as e:messagebox.showerror('Rate error',str(e))

    def import_audio(self):
        path=filedialog.askopenfilename(title='Replace drum sound',filetypes=AUDIO_TYPES)
        if not path:return
        key=self.selected
        def apply(path,start,length,normalise):
            if self._busy:raise ValueError('Still importing another sound')
            self._busy=True;self.status.set('Encoding drum source…')
            def task():
                try:
                    # PCM decode is performed separately, then committed on main
                    # thread to avoid races while another sound is auditioned.
                    from bboy_drumkit import extract_drum_pcm
                    info=audio.inspect(path)
                    info=audio.convert_to_native_cache(info,Path(self._temp.name))
                    pcm=extract_drum_pcm(info,start,length)
                    if not pcm:raise ValueError('Empty excerpt')
                    import array,sys
                    peak=max(abs(v) for v in pcm)
                    if peak<64:raise ValueError('Silent excerpt')
                    fade=min(len(pcm)//2,round(5*44.1))
                    scale=min(8.0,30000/peak) if normalise else 1.0
                    a=array.array('h')
                    for i,v in enumerate(pcm):
                        factor=min(1.0,i/fade,(len(pcm)-i-1)/fade) if fade else 1.0
                        a.append(max(-32768,min(32767,round(v*scale*factor))))
                    if sys.byteorder!='little':a.byteswap()
                    self._results.put(('import',key,Path(path).stem,a.tobytes()))
                except Exception as e:self._results.put(('error',str(e)))
            threading.Thread(target=task,daemon=True).start()
        ImportDrumDialog(self.root,path,apply)

    def load_repo(self):
        base=Path.home()/'Documents/GitHub/fm1-pocket-sampler'
        if not (base/'assets/drums/prototype/01_KICK_TIGHT.wav').is_file():
            choice=filedialog.askdirectory(title='Select fm1-pocket-sampler repository root')
            if not choice:return
            base=Path(choice)
        if not messagebox.askyesno('Load 16 prototype WAVs?',
            'Replace all currently loaded drum audio with the 16 prototype sounds from your local GitHub checkout?'):
            return
        if self._busy:return
        self._busy=True
        def task():
            try:
                new=DrumKit();new.map=list(self.kit.map);new.load_repo_prototype(base)
                self._results.put(('replace',new))
            except Exception as e:self._results.put(('error',str(e)))
        threading.Thread(target=task,daemon=True).start()
        self.status.set('Reading 16 prototype WAVs from local GitHub checkout…')

    def audition(self):
        try:
            self.stop()
            slot=self.kit.map[self.selected];s=self.kit.sounds[slot]
            preview=Path(self._temp.name)/'drum_preview.wav'
            preview.write_bytes(sample_preview_44k(s))
            player=shutil.which('afplay') if sys.platform=='darwin' else shutil.which('ffplay')
            if not player:raise RuntimeError('afplay / ffplay not found')
            args=[player,str(preview)] if 'afplay' in player else [player,'-autoexit','-nodisp','-loglevel','error',str(preview)]
            self._preview=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        except Exception as e:messagebox.showerror('Cannot preview drum',str(e))

    def stop(self):
        if self._preview and self._preview.poll() is None:self._preview.terminate()
        self._preview=None

    def export(self):
        path=filedialog.asksaveasfilename(title='Export 16-hit offline drum kit',defaultextension='.zip',
                 filetypes=[('B-Boy Drum Kit ZIP','*.zip')],initialfile='B-Boy_Custom_Kit_01.bbdrumkit.zip')
        if not path:return
        if self._busy:return
        self.kit.name=self.kitname.get()[:60]
        snapshot=self.kit
        self._busy=True;self.status.set('Encoding and validating 16 drum sounds…')
        def task():
            try:self._results.put(('export',Path(path),snapshot.export(Path(path))))
            except Exception as e:self._results.put(('error',str(e)))
        threading.Thread(target=task,daemon=True).start()

    def open_kit(self):
        path=filedialog.askopenfilename(title='Open B-Boy Drum Kit',filetypes=[('B-Boy drum ZIP','*.zip'),('All files','*')])
        if not path:return
        if self._busy:return
        self._busy=True;self.status.set('Checking project file and all sound hashes…')
        def task():
            try:
                fresh=DrumKit();fresh.open(Path(path));self._results.put(('replace',fresh))
            except Exception as e:self._results.put(('error',str(e)))
        threading.Thread(target=task,daemon=True).start()

    def save_map(self):
        path=filedialog.asksaveasfilename(title='Save standalone pad mapping',defaultextension='.json',
            initialfile='B-Boy_Drum_Pad_Mapping.json',filetypes=[('JSON files','*.json')])
        if not path:return
        try:self.kit.mapping_json(Path(path));self.status.set(f'Saved mapping to {path} (not sent to FM-1).')
        except Exception as e:messagebox.showerror('Mapping export error',str(e))

    def open_map(self):
        path=filedialog.askopenfilename(title='Open physical-key-to-sound mapping',filetypes=[('B-Boy mapping JSON','*.json')])
        if not path:return
        try:
            self.kit.load_mapping_json(Path(path))
            self.status.set(f'Loaded physical drum-key assignments from {path}. Audio and sequencer lanes unchanged.')
            self.refresh()
        except Exception as e:messagebox.showerror('Cannot load mapping',str(e))

    def _poll(self):
        try:
            while True:
                task=self._results.get_nowait()
                kind=task[0]
                if kind=='import':
                    _,key,name,pcm=task
                    s=self.kit.sounds[self.kit.map[key]]
                    s.name=name[:32];s.pcm=pcm
                    self.status.set(f'Loaded {s.name} to key {key+1:02d} / sound slot {self.kit.map[key]+1:02d}. Offline only.')
                elif kind=='replace':
                    self.kit=task[1];self.kitname.set(self.kit.name)
                    self.status.set('All 16 sounds loaded. Preview, rearrange or export the kit.')
                elif kind=='export':
                    _,p,m=task
                    self.status.set(f'Exported {p.name}: {m["payload_bytes"]:,} µ-law bytes; NOT a firmware file.')
                    messagebox.showinfo('Drum kit prepared',f'Created {p}\n\nOffline package only; transfer is not implemented.')
                elif kind=='error':
                    self.status.set('Drum edit failed: '+task[1]);messagebox.showerror('Drum edit failed',task[1])
                self._busy=False
                self.refresh()
        except queue.Empty:pass
        if self.root.winfo_exists():self.root.after(100,self._poll)

    def close(self):
        self.stop();self._temp.cleanup()
