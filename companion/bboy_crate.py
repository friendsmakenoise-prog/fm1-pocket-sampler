"""The Crate: practical retro B-Boy home screen for Companion 0.14.37.

Stage AD allows only an EXPLICIT, identity-gated Sample A RAM receipt rehearsal.
No flash writes, sample activation or sound changes. Functional tabs preserved.
"""
from __future__ import annotations
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox
import bboy_assetproto as proto
import bboy_devicelink as devlink
import bboy_transferlab as transferlab
import bboy_live_rehearsal as live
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
        tk.Label(header,text='DIG. CHOP. FLIP.  //  Companion 0.14.37',bg=INK,fg=ORANGE,
                 font=('Helvetica',12,'bold')).pack(anchor='w',pady=(3,14))
        tk.Frame(header,bg=TEAL,height=3).pack(fill='x')
        tk.Label(header,text='Your samples, kits, sounds and projects. Pick a job, then follow the steps.',
                 bg=INK,fg=MUTED,font=('Helvetica',11)).pack(anchor='w',pady=(14,2))
        warn=tk.Frame(panel,bg='#28312E',padx=18,pady=12)
        warn.pack(fill='x',padx=28,pady=(0,12))
        tk.Label(warn,text='LIVE PROJECTS  ✓     SAMPLE HOT-SWAP  •  COMING NEXT',
                 bg='#28312E',fg=PAPER,font=('Helvetica',11,'bold')).pack(anchor='w')
        tk.Label(warn,text='FM-1_790 saves projects; FM-1_791 can receive Sample A for RAM-only verification.\n'
                'No sample NOR writes, sample switching or activation are enabled.',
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
        tk.Label(link,text='DEVICE LINK  /  FM-1_790 / 791',bg='#223036',fg=TEAL,
                 font=('Helvetica',13,'bold')).pack(anchor='w')
        tk.Label(link,text='Use the USB MIDI ports selected in Projects / Sync. A read-only handshake checks the live device.',
                 bg='#223036',fg=PAPER,font=('Helvetica',10)).pack(anchor='w',pady=(5,9))
        self.link_button=tk.Button(link,text='CHECK LIVE USB LINK',command=self.check_live_link,
                    bg=ORANGE,fg=INK,activebackground=PAPER,relief='flat',
                    font=('Helvetica',10,'bold'),padx=13,pady=7)
        self.link_button.pack(anchor='w')
        self.link_status=tk.StringVar(value='NOT CHECKED  •  FM-1_791 supports RAM receipt only; no sound activation.')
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
        tk.Label(lab,text='HOT-SWAP LAB  /  SAMPLE A',bg='#28312E',fg=ORANGE,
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
        self.lab_status=tk.StringVar(value='Sample A must be prepared first; transfer remains locked.')
        tk.Label(lab,textvariable=self.lab_status,bg='#28312E',fg=PAPER,
                 font=('Helvetica',10),wraplength=740,justify='left').pack(anchor='w',pady=(8,0))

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
                result=devlink.probe_live(input_name,output_name)
                msg='CONNECTED  ✓\n'+result.report()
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
                    'DX7 .syx banks and bass-preset transfers are the next stages.\n'
                    'No FM bank is changed in FM-1_790 by this Companion version.')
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
