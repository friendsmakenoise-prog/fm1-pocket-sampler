"""Companion 0.14.41 / FM803 three-slot USB rehearsal and offline sound vault.

Preserves the Stage AD FM791 test. No sample activation, device backup or
on-device project/sample writes.
"""
from __future__ import annotations
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox,filedialog,simpledialog
import bboy_assetproto as proto
import bboy_devicelink as devlink
import bboy_transferlab as transferlab
import bboy_live_rehearsal as live
import bboy_live_803 as live803
import bboy_ram_backup_803 as ram803
import bboy_swap_staging as vaultstage
import bboy_swap_manager as vaultmanager
import threading

INK='#10191D'
PAPER='#F4EBD9'
MUTED='#ACC0BE'
ORANGE='#F39C54'
TEAL='#72C6BA'
PLUM='#B294C7'


class CrateHome:
    def __init__(self, notebook, root, tabs:dict, destination, sample_slot, status):
        self.tabs=tabs
        self.root=root
        self._ports=None
        self._link_running=False
        self._live_running=False
        self._live803_running=False
        self._backup_busy=False
        self._backup_armed_generation=None
        self.destination=destination
        self.sample_slot=sample_slot
        self.status=status
        self.frame=ttk.Frame(notebook)
        scroll=tk.Canvas(self.frame,bg=INK,highlightthickness=0)
        sb=ttk.Scrollbar(self.frame,orient='vertical',command=scroll.yview)
        scroll.configure(yscrollcommand=sb.set)
        scroll.pack(side='left',fill='both',expand=True)
        sb.pack(side='right',fill='y')
        panel=tk.Frame(scroll,bg=INK)
        wid=scroll.create_window((0,0),window=panel,anchor='nw')
        panel.bind('<Configure>',lambda e:scroll.configure(scrollregion=scroll.bbox('all')))
        scroll.bind('<Configure>',lambda e:scroll.itemconfigure(wid,width=e.width))
        header=tk.Frame(panel,bg=INK,padx=28,pady=20)
        header.pack(fill='x')
        tk.Label(header,text='B-BOY  /  FM-1',bg=INK,fg=TEAL,font=('Helvetica',12,'bold'),anchor='w').pack(anchor='w')
        tk.Label(header,text='THE CRATE.',bg=INK,fg=PAPER,font=('Helvetica',35,'bold'),anchor='w').pack(anchor='w')
        tk.Label(header,text='DIG. CHOP. FLIP.  //  Companion 0.14.41',bg=INK,fg=ORANGE,
                 font=('Helvetica',12,'bold')).pack(anchor='w',pady=(3,14))
        tk.Frame(header,bg=TEAL,height=3).pack(fill='x')
        tk.Label(header,text='Your samples, kits, sounds and projects. Pick a job, then follow the steps.',
                 bg=INK,fg=MUTED,font=('Helvetica',11)).pack(anchor='w',pady=(14,2))
        warn=tk.Frame(panel,bg='#28312E',padx=18,pady=12)
        warn.pack(fill='x',padx=28,pady=(0,12))
        tk.Label(warn,text='FM803 VERIFIED BACKUP + RAM RESTORE IN PROJECTS / SYNC  ✓     SAMPLE USB RECEIPT  ✓',
                 bg='#28312E',fg=PAPER,font=('Helvetica',11,'bold')).pack(anchor='w')
        tk.Label(warn,text='FM-1_803 boots and plays; FM-1_804 adds project SAVE for hardware validation.\n'
                'On-device SAVE and hot-swap writes remain LOCKED. Mac sound-vault preparation is offline only.',
                 bg='#28312E',fg=MUTED,font=('Helvetica',10),justify='left').pack(anchor='w',pady=(5,0))
        tiles=tk.Frame(panel,bg=INK,padx=22,pady=8)
        tiles.pack(fill='x')
        for row in range(3):tiles.grid_rowconfigure(row,weight=1)
        for col in range(2):tiles.grid_columnconfigure(col,weight=1,uniform='card')
        cards=(('01','SAMPLES  A/B/C','Trim · audition · prepare each slot',TEAL,'sample'),
               ('02','DRUM KIT','16 pads · local kit editor',ORANGE,'drums'),
               ('03','PROJECTS','Backup / restore · works on 790/791',PLUM,'projects'),
               ('04','RECORD','Capture longer audio on your Mac',TEAL,'record'),
               ('05','FM + BASS','Librarian / .syx transfer next',PLUM,'fm'),
               ('06','DEVICE','Identity · storage · diagnostics',ORANGE,'device'))
        for i,(number,name,sub,accent,key) in enumerate(cards):
            tile=tk.Frame(tiles,bg='#223036',padx=16,pady=13,
                          highlightbackground='#3C4E4D',highlightthickness=1)
            tile.grid(row=i//2,column=i%2,padx=5,pady=6,sticky='nsew')
            tk.Label(tile,text=number+' / '+name,bg='#223036',fg=accent,
                     font=('Helvetica',13,'bold'),anchor='w').pack(fill='x')
            tk.Label(tile,text=sub,bg='#223036',fg=PAPER,font=('Helvetica',10),
                     anchor='w').pack(fill='x',pady=(4,9))
            label='OPEN '+name if key != 'fm' else 'VIEW SOUND WORKFLOW'
            tk.Button(tile,text=label,command=lambda k=key:self.navigate(k),
                      bg=accent,fg=INK,activebackground=PAPER,relief='flat',borderwidth=0,
                      padx=12,pady=6,font=('Helvetica',10,'bold')).pack(anchor='w')
        section=tk.Frame(panel,bg=INK,padx=28,pady=12)
        section.pack(fill='x')
        # Hardware-verified READ-ONLY capability check. Reuse the selected
        # Projects / Sync MIDI ports and never send any BBX1 asset command.
        link=tk.Frame(panel,bg='#223036',padx=18,pady=13,
                      highlightbackground='#3C4E4D',highlightthickness=1)
        link.pack(fill='x',padx=28,pady=(0,8))
        tk.Label(link,text='DEVICE LINK  /  FM-1_790 / 791 / 803',bg='#223036',fg=TEAL,
                 font=('Helvetica',13,'bold')).pack(anchor='w')
        tk.Label(link,text='Use the USB MIDI ports selected in Projects / Sync. A read-only handshake checks the live device.',
                 bg='#223036',fg=PAPER,font=('Helvetica',10)).pack(anchor='w',pady=(5,9))
        self.link_button=tk.Button(link,text='CHECK LIVE USB LINK',command=self.check_live_link,
                    bg=ORANGE,fg=INK,activebackground=PAPER,relief='flat',
                    font=('Helvetica',10,'bold'),padx=13,pady=7)
        self.link_button.pack(anchor='w')
        self.link_status=tk.StringVar(value='NOT CHECKED  •  FM-1_803/804 supports A/B/C receipt only; sound activation locked.')
        tk.Label(link,textvariable=self.link_status,bg='#223036',fg=PAPER,
                 font=('Helvetica',10),justify='left',wraplength=750).pack(anchor='w',pady=(9,3))
        tk.Label(section,text='SAMPLE DECK  /  PICK A SLOT',bg=INK,fg=PAPER,
                 font=('Helvetica',14,'bold')).pack(anchor='w')
        tk.Label(section,text='Currently fixed at 5.33 seconds per slot. Flexible lengths come after the transfer protocol.',
                 bg=INK,fg=MUTED,font=('Helvetica',10)).pack(anchor='w',pady=(2,12))
        row=tk.Frame(section,bg=INK);row.pack(fill='x')
        for ch in 'ABC':
            tk.Button(row,text='SAMPLE  '+ch+'   →',command=lambda s=ch:self.edit_slot(s),
                      bg='#344951',fg=PAPER,activebackground=TEAL,relief='flat',
                      borderwidth=0,pady=10,font=('Helvetica',12,'bold')).pack(side='left',fill='x',expand=True,padx=(0,9))
        tk.Label(section,text='PREPARED AUDIO  /  LOCAL SAFETY CHECK',bg=INK,fg=PAPER,
                 font=('Helvetica',14,'bold')).pack(anchor='w',pady=(24,5))
        tk.Button(section,text='CHECK A/B/C FILES + EXPORT STAGING MANIFEST',
                  command=self.export,fg=INK,bg=ORANGE,activebackground=PAPER,
                  relief='flat',font=('Helvetica',10,'bold'),padx=12,pady=10).pack(anchor='w')
        self.deck_status=tk.StringVar(value='No transfer attempted. Sample files stay on this Mac.')
        tk.Label(section,textvariable=self.deck_status,bg=INK,fg=MUTED,justify='left',
                 wraplength=760,font=('Helvetica',10)).pack(anchor='w',pady=(10,20))
        lab=tk.Frame(panel,bg='#28312E',padx=18,pady=13)
        lab.pack(fill='x',padx=28,pady=(3,24))
        tk.Label(lab,text='HOT-SWAP LAB  /  RECEIPT ONLY',bg='#28312E',fg=ORANGE,
                 font=('Helvetica',13,'bold')).pack(anchor='w')
        tk.Label(lab,text='Test a complete 2,400-chunk upload against the offline receiver. '
                 'Nothing is transmitted by this OFFLINE button.',bg='#28312E',fg=MUTED,
                 font=('Helvetica',10),wraplength=730,justify='left').pack(anchor='w',pady=(4,8))
        tk.Button(lab,text='REHEARSE SAMPLE A  ·  NO USB SEND',command=self.rehearse_a,
                  bg=ORANGE,fg=INK,activebackground=PAPER,relief='flat',
                  font=('Helvetica',10,'bold'),padx=12,pady=8).pack(anchor='w')
        self.live_button=tk.Button(lab,text='LIVE RECEIPT TEST  ·  FM-1_791 ONLY  ·  NO SOUND CHANGE',
                  command=self.rehearse_live_a,bg=TEAL,fg=INK,activebackground=PAPER,
                  relief='flat',font=('Helvetica',10,'bold'),padx=12,pady=8)
        self.live_button.pack(anchor='w',pady=(16,0))
        self.live_status=tk.StringVar(value='Requires FM-1_791 and prepared Sample A. Stops playback first; no flash writes.')
        tk.Label(lab,textvariable=self.live_status,bg='#28312E',fg=PAPER,
                 font=('Helvetica',10),wraplength=740,justify='left').pack(anchor='w',pady=(8,4))
        # FM-1_803: three real USB receipt lanes. A separate opt-in from 791.
        tk.Label(lab,text='FM-1_803 / 804 · USB RECEIPT · A / B / C',bg='#28312E',fg=TEAL,
                 font=('Helvetica',13,'bold')).pack(anchor='w',pady=(17,3))
        tk.Label(lab,text='Transfers 76,800 bytes to the firmware CRC counter only. Does NOT install a sound, '
                 'write flash or back up your song.',bg='#28312E',fg=PAPER,
                 font=('Helvetica',10),justify='left',wraplength=730).pack(anchor='w')
        choose=tk.Frame(lab,bg='#28312E');choose.pack(anchor='w',pady=(9,6))
        self.live803_slot=tk.StringVar(value='A')
        for ch in 'ABC':
            tk.Radiobutton(choose,text='SAMPLE '+ch,variable=self.live803_slot,value=ch,
                           bg='#28312E',fg=PAPER,selectcolor='#344951',activebackground='#28312E',
                           activeforeground=PAPER).pack(side='left',padx=(0,14))
        self.live803_button=tk.Button(lab,text='REHEARSE USB TO FM-1_803/804 · NO SOUND CHANGE',
                    command=self.rehearse_live_803,bg=TEAL,fg=INK,activebackground=PAPER,
                    relief='flat',font=('Helvetica',10,'bold'),padx=12,pady=8)
        self.live803_button.pack(anchor='w')
        self.live803_status=tk.StringVar(value='Requires FM-1_803/804, prepared A/B/C audio and idle transport.')
        tk.Label(lab,textvariable=self.live803_status,bg='#28312E',fg=PAPER,
                 font=('Helvetica',10),justify='left',wraplength=740).pack(anchor='w',pady=(6,12))
        self.lab_status=tk.StringVar(value='FM-1_791 uses separate A-only receipt; FM-1_803/804 supports A/B/C. Activation locked.')
        tk.Label(lab,textvariable=self.lab_status,bg='#28312E',fg=PAPER,
                 font=('Helvetica',10),wraplength=740,justify='left').pack(anchor='w',pady=(8,0))
        # FM-1_803 RAM backup is a DISTINCT read-only BB72 service. No project
        # BEGIN/WRITE/COMMIT and no device/NOR flash writes are sent here.
        backup=tk.Frame(panel,bg='#25353B',padx=18,pady=14)
        backup.pack(fill='x',padx=28,pady=(0,18))
        tk.Label(backup,text='FM-1_803 / 804 · VERIFIED PROJECT + SOUND BACKUP',bg='#25353B',fg=TEAL,
                 font=('Helvetica',13,'bold')).pack(anchor='w')
        tk.Label(backup,text='Includes musical state, original A/B/C audio and authenticated FM803 factory firmware reference.\n'
                'Two-step capture prevents accidentally backing up an older RAM snapshot. No hardware flash writes.',
                 bg='#25353B',fg=PAPER,font=('Helvetica',10),justify='left',wraplength=750).pack(anchor='w',pady=(5,9))
        tk.Button(backup,text='1  ARM PROJECT BACKUP',command=self.arm_project_backup,
                  bg=ORANGE,fg=INK,font=('Helvetica',10,'bold'),padx=12,pady=7,relief='flat').pack(anchor='w')
        self.backup_finish_button=tk.Button(backup,text='2  VERIFY & SAVE COMPLETE BACKUP TO MAC',
                  command=self.finish_project_backup,state='disabled',
                  bg=TEAL,fg=INK,font=('Helvetica',10,'bold'),padx=12,pady=7,relief='flat')
        self.backup_finish_button.pack(anchor='w',pady=(9,0))
        self.backup_status=tk.StringVar(value='Not armed. Stop transport before capturing a RAM snapshot.')
        tk.Label(backup,textvariable=self.backup_status,bg='#25353B',fg=PAPER,
                 font=('Helvetica',10),justify='left',wraplength=750).pack(anchor='w',pady=(7,0))
        vault=tk.Frame(panel,bg='#223036',padx=18,pady=14)
        vault.pack(fill='x',padx=28,pady=(0,22))
        tk.Label(vault,text='OFFLINE SOUND VAULT / FUTURE SWAPS',bg='#223036',fg=TEAL,
                 font=('Helvetica',13,'bold')).pack(anchor='w')
        tk.Label(vault,text='Prepare one-shots and preset banks on this Mac now. '
                 'Existing FM-1 pad notes, steps and presets are NOT modified.',
                 bg='#223036',fg=PAPER,font=('Helvetica',10),wraplength=730,
                 justify='left').pack(anchor='w',pady=(4,9))
        actions=tk.Frame(vault,bg='#223036');actions.pack(anchor='w')
        for label,kind in (('PREPARE DRUM PAD','drum'),('ADD DX7 .SYX','syx'),
                           ('ADD BASS BANK','bass'),('BUILD 50 DX7 VOICES','dx7')):
            tk.Button(actions,text=label,command=lambda k=kind:self.stage_sound(k),
                 bg='#344951',fg=PAPER,activebackground=TEAL,relief='flat',
                 padx=9,pady=7,font=('Helvetica',9,'bold')).pack(side='left',padx=(0,5))
        self.vault_status=tk.StringVar(value='Mac-only preparation; hardware install not implemented.')
        tk.Label(vault,textvariable=self.vault_status,bg='#223036',fg=PAPER,
                 wraplength=740,justify='left',font=('Helvetica',10)).pack(anchor='w',pady=(9,0))

    def _backup_ports(self):
        if self._ports is None:raise ValueError('Choose FM-1 MIDI IN/OUT in Projects / Sync')
        inp,out=(v.get().strip() for v in self._ports)
        if not inp or not out:raise ValueError('Choose both FM-1 MIDI ports')
        return inp,out

    def arm_project_backup(self):
        if self._backup_busy:return
        try:inp,out=self._backup_ports()
        except Exception as e:
            self.backup_status.set('NOT READY: '+str(e));return
        self._backup_busy=True;self._backup_armed_generation=None
        self.backup_finish_button.configure(state='disabled')
        self.backup_status.set('Checking current RAM snapshot generation (USB read-only)…')
        def worker():
            try:
                _,meta=ram803.read_live(inp,out)
                gen=meta['generation'] if meta else 0
                def good():
                    self._backup_armed_generation=gen
                    self._backup_busy=False
                    self.backup_finish_button.configure(state='normal')
                    self.backup_status.set(
                        f'ARMED (previous generation {gen}). NOW: stop transport, release keys,\n'
                        'go HOME and tap SAVE once. FM803 displays FLASH FAILED; FM804 aims to SAVE,\n'
                        'and both capture the RAM snapshot. Then click step 2.')
                self.root.after(0,good)
            except Exception as e:
                def bad(err=str(e)):
                    self._backup_busy=False
                    self.backup_status.set('ARM FAILED: '+err)
                self.root.after(0,bad)
        threading.Thread(target=worker,daemon=True,name='bboy-fm803-backup-arm').start()

    def finish_project_backup(self):
        if self._backup_busy or self._backup_armed_generation is None:return
        try:inp,out=self._backup_ports()
        except Exception as e:
            self.backup_status.set('NOT READY: '+str(e));return
        if not messagebox.askyesno('Confirm RAM snapshot captured',
             'After arming, did you STOP transport, release all keys, go HOME and tap SAVE ONCE?\n\n'
             'FM803 may display FLASH FAILED; FM804 standalone SAVE must be checked on hardware.\n'
             'This operation only reads the RAM project; it will refuse a stale snapshot.'):
            return
        chosen=filedialog.asksaveasfilename(title='Save verified FM-1_803/804 complete backup',
                 defaultextension='.bboybackup',filetypes=[('B-Boy complete backup','*.bboybackup')])
        if not chosen:return
        dst=Path(chosen).expanduser()
        if dst.exists():
            self.backup_status.set('STOP: backup filename exists; choose a new filename.');return
        previous=self._backup_armed_generation
        self._backup_busy=True;self.backup_finish_button.configure(state='disabled')
        self.backup_status.set('Reading exact eight-section RAM song from FM-1_803/804…')
        def worker():
            try:
                record,meta=ram803.read_live(inp,out)
                if meta is None or meta['generation']<=previous:
                    raise ValueError('No NEW RAM snapshot: tap HOME SAVE after arming, then retry')
                reference=Path(ram803.__file__).with_name('FM803_authenticated_playable.fwsc')
                result=ram803.archive_backup(dst,record,firmware_path=reference,device_identity=meta['device_identity'])
                msg=(f'VERIFIED BACKUP SAVED · generation {result["generation"]} · '
                     f'{result["project_bytes"]:,} project bytes + '
                     f'{result["audio_bytes"]:,} phrase audio bytes + authenticated factory-audio reference\n'
                     f'{result["file"]}\nNo FM-1 flash writes or project changes.')
                self.root.after(0,lambda message=msg:self._backup_done(message,True))
            except Exception as e:
                msg='BACKUP NOT SAVED: '+str(e)
                self.root.after(0,lambda message=msg:self._backup_done(message,False))
        threading.Thread(target=worker,daemon=True,name='bboy-fm803-backup-copy').start()

    def _backup_done(self,message,success):
        self._backup_busy=False
        self.backup_status.set(message)
        self.status.set(message.split('\n',1)[0])
        if success:self._backup_armed_generation=None
        else:self.backup_finish_button.configure(state='normal')

    def stage_sound(self,kind):
        # Offline processing only; no USB port opened and no device write.
        try:
            root=Path(self.destination.get()).expanduser()
            if not root.is_dir():raise ValueError('Select an existing Companion sample folder first')
            if kind=='drum':
                pad=simpledialog.askinteger('Drum pad','Stage replacement for pad 1–16:',
                                            parent=self.root,minvalue=1,maxvalue=16)
                if pad is None:return
                src=filedialog.askopenfilename(title='Choose PCM WAV one-shot',
                      filetypes=[('WAV audio','*.wav')])
                if not src:return
                path,meta=vaultstage.stage_drum(root,pad,Path(src))
                text=f'Pad {pad:02} staged locally · SHA {meta["sha256"][:16]}… · no note/step changes'
            elif kind=='syx':
                src=filedialog.askopenfilename(title='Choose DX7 32-voice bulk .syx',
                     filetypes=[('DX7 SysEx','*.syx')])
                if not src:return
                meta=vaultstage.stage_syx(root,Path(src))
                text=f'{meta["voices"]} authentic DX7 voices staged locally · no upload'
            elif kind=='bass':
                src=filedialog.askopenfilename(title='Choose bass preset-bank JSON',
                     filetypes=[('JSON bank','*.json')])
                if not src:return
                meta=vaultstage.stage_bass(root,Path(src))
                text=f'{meta["count"]} bass presets staged · conversion/device loading pending'
            elif kind=='dx7':
                result=vaultmanager.build_50_voice_bank(root)
                text=f'50 DX7 voices built · SHA {result["sha256"][:16]}… · no device upload'
            else:raise ValueError('Unrecognised sound type')
            self.vault_status.set(text)
            self.status.set(text)
        except Exception as exc:
            self.vault_status.set('OFFLINE STAGING STOP: '+str(exc))
            messagebox.showerror('Sound vault',str(exc))

    def rehearse_a(self):
        try:
            result=transferlab.rehearse(Path(self.destination.get()).expanduser())
            self.lab_status.set(
                f'OFFLINE PASS  ✓  A: {result.size:,} bytes / {result.frames:,} packets\n'
                f'CRC32: {result.crc32}  ·  SHA256: {result.sha256[:20]}…\n'
                f'{result.wire_bytes:,} framed USB bytes simulated. '
                'NO AUDIO WAS SENT TO THE DEVICE.')
        except Exception as exc:
            self.lab_status.set('NOT READY: '+str(exc)+'\nNo transfer attempted.')

    def rehearse_live_a(self):
        if self._live_running:
            return
        if self._ports is None:
            self.live_status.set('Select the FM-1 MIDI IN and OUT under Projects / Sync first.')
            return
        input_name=self._ports[0].get().strip()
        output_name=self._ports[1].get().strip()
        if not input_name or not output_name:
            self.live_status.set('Select both MIDI ports in Projects / Sync first.')
            return
        if not messagebox.askokcancel('FM-1_791 RAM receipt test',
            'FM-1 must be running FM-1_791 and playback must be stopped.\n\n'
            'This sends 2,400 Sample A packets over USB, with one acknowledgement per packet.\n'
            'It NEVER sends ACTIVATE, never changes any sound and never writes sample flash.\n\n'
            'Start the RAM-only transfer rehearsal?'):
            return
        self._live_running=True
        self.live_button.configure(state='disabled')
        self.live_status.set('Checking firmware identity… No sample data sent yet.')
        folder=Path(self.destination.get()).expanduser()
        def progress(done,total):
            try:
                self.root.after(0,lambda a=done,b=total:
                    self.live_status.set(f'FM-1_791 RAM receipt: {a:,}/{b:,} packets acknowledged; no sound changed.'))
            except (RuntimeError,tk.TclError):pass
        def worker():
            try:
                result=live.rehearse_live(folder,input_name,output_name,progress)
                message=(f'REAL USB RAM RECEIPT PASS  ✓  {result.packets:,} packets, '
                         f'{result.size:,} bytes, CRC32 {result.crc32}\n'
                         'Audio NOT installed. Original Sample A and project saves untouched.')
            except Exception as error:
                message='REHEARSAL STOPPED: '+str(error)+'\nAudio NOT installed. Check connection / MIDI ports.'
            try:self.root.after(0,lambda msg=message:self._live_done(msg))
            except (RuntimeError,tk.TclError):pass
        threading.Thread(target=worker,daemon=True,name='bboy-bbx1-ram-receipt').start()

    def rehearse_live_803(self):
        if self._live803_running or self._live_running:return
        if self._ports is None:
            self.live803_status.set('Select the actual FM-1 MIDI ports in Projects / Sync first.')
            return
        inp,out=(x.get().strip() for x in self._ports)
        if not inp or not out:
            self.live803_status.set('Select both MIDI ports under Projects / Sync.')
            return
        slot=self.live803_slot.get()
        if slot not in 'ABC':return
        if not messagebox.askokcancel('FM-1_803 A/B/C receipt-only test',
             'Stop the FM-1 transport, release all keys and stop previews.\n\n'
             f'Send 2,400 acknowledged USB packets for Sample {slot}?\n'
             'This does NOT change, install or back up any sound or project. '
             'It cannot write sample flash.\n\nProceed?'):
            return
        self._live803_running=True
        self.live803_button.configure(state='disabled')
        self.live803_status.set('Probing FM-1_803 identity before transmitting sample data…')
        root=Path(self.destination.get()).expanduser()
        def progress(done,total):
            try:self.root.after(0,lambda a=done,b=total:
                self.live803_status.set(f'Sample {slot}: {a:,}/{b:,} USB packets acknowledged; no audio installed.'))
            except (RuntimeError,tk.TclError):pass
        def work():
            try:
                result=live803.rehearse_live(root,slot,inp,out,progress)
                msg=(f'FM-1_803 USB RECEIPT PASS · {result.slot}: {result.packets:,} packets '
                     f'/ {result.audio_bytes:,} bytes · CRC32 {result.crc32}\n'
                     'NO sound installed or changed. NO project backup made.')
            except Exception as e:
                msg='FM-1_803 RECEIPT STOPPED: '+str(e)+'\nNo sound installed.'
            try:self.root.after(0,lambda message=msg:self._live803_done(message))
            except (RuntimeError,tk.TclError):pass
        threading.Thread(target=work,daemon=True,name='bboy-fm803-bbx-abc').start()

    def _live803_done(self,msg):
        self._live803_running=False
        self.live803_button.configure(state='normal')
        self.live803_status.set(msg)
        self.status.set(msg.split('\n',1)[0])

    def _live_done(self,msg):
        self._live_running=False
        self.live_button.configure(state='normal')
        self.live_status.set(msg)
        self.status.set(msg.split('\n',1)[0])

    def attach_ports(self, midi_input_var, midi_output_var):
        # Existing Project Sync owns and refreshes the exact CoreMIDI ports.
        self._ports=(midi_input_var,midi_output_var)

    def check_live_link(self):
        if self._link_running:
            return
        if self._ports is None:
            self.link_status.set('NOT CONNECTED: MIDI controls are not available. Open Projects / Sync.')
            return
        input_name=self._ports[0].get().strip()
        output_name=self._ports[1].get().strip()
        if not input_name or not output_name:
            self.link_status.set('SELECT PORTS: Open Projects / Sync, refresh MIDI ports, select FM-1 IN and OUT.')
            return
        self._link_running=True
        self.link_button.configure(state='disabled')
        self.link_status.set('CHECKING: live read-only identity + capability replies…')
        def worker():
            try:
                # FM-1_803 uses the verified Stage AZ receipt-only contract.
                # Do NOT treat the obsolete BB694 write-capability layout as
                # proof of a new storage pool or of project-save permissions.
                import bboy_usb
                identity=bboy_usb.probe_identity(input_name,output_name,timeout=3.0)
                if identity in ('FM-1_803','FM-1_804'):
                    msg=(f'CONNECTED  ✓ {identity} identified over USB MIDI\n'
                         'A/B/C receipt rehearsals supported in The Crate. '
                         'ACTIVATE and sound replacement remain locked.\n'
                         'Onboard SAVE is enabled only in FM804 and still requires physical validation. '
                         'Companion RAM backups require verified fresh snapshots.')
                    result=None
                else:
                    result=devlink.probe_live(input_name,output_name)
                if result is not None:msg='CONNECTED  ✓\n'+result.report()
            except Exception as e:
                msg='NOT VERIFIED: '+str(e)+'\nNo asset transfer attempted.'
            try:
                self.root.after(0,lambda:self._link_done(msg))
            except (RuntimeError,tk.TclError):
                pass  # app closed while the short USB handshake was running
        threading.Thread(target=worker,daemon=True,name='bboy-caps-readonly').start()

    def _link_done(self,message):
        self._link_running=False
        self.link_button.configure(state='normal')
        self.link_status.set(message)
        self.status.set(message.split('\n',1)[0])

    def navigate(self,key):
        selected=self.tabs.get('sample' if key=='fm' else key)
        if selected is None:
            self.status.set('Feature is being prepared; no unsupported device command will be sent.')
        else:
            # FM & Bass: sample editor is not a .syx editor; don't imply otherwise.
            if key=='fm':
                messagebox.showinfo('FM & bass librarian',
                    'Use the OFFLINE SOUND VAULT below to stage authentic DX7 .syx banks\n'
                    'and bass presets. FM-1_803 does not yet support their installation.')
                return
            selected.master.select(selected)

    def edit_slot(self,ch):
        self.sample_slot.set(ch)
        sample=self.tabs['sample']
        sample.master.select(sample)
        self.status.set('Sample '+ch+' selected. Trim + audition, then Prepare selected slot. Hardware transfer is not enabled yet.')

    def export(self):
        try:
            folder=Path(self.destination.get()).expanduser()
            info=proto.staged_manifest(folder)
            if not info['staged_slots']:
                raise ValueError('No prepared sample files yet. Open Samples, choose A/B/C, and Prepare selected slot.')
            path=proto.export_manifest(folder)
            n=len(info['staged_slots'])
            msg=f'{n}/3 validated: '+', '.join(info['staged_slots'])+'  ·  '+str(path)
            self.deck_status.set(msg+'\nOFFLINE ONLY — no USB transfer or flash write.')
            self.status.set(msg)
        except Exception as exc:
            self.deck_status.set('NOT READY: '+str(exc))
            messagebox.showerror('Sample staging',str(exc))
