"""Read-only reference usage and hypothetical shared bank allocation planner.

No device query and no actual sample transfer; never mislabel proposed
free-space as installed FM-1 storage telemetry.
"""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
import bboy_storage as st
import bboy_variablebank as variablebank
import bboy_sectorplan as sectorplan
import bboy_survey as survey

ORANGE='#ff9c43'
MINT='#72cebd'
BG='#17212b'
PANEL='#24313d'
DIM='#9cadb9'


class StoragePlanner:
    def __init__(self,parent:ttk.Notebook,root:tk.Tk,selection_callback,output_folder_callback):
        self.frame=ttk.Frame(parent,padding=20)
        self.root=root
        self.selection_callback=selection_callback
        self.output_folder_callback=output_folder_callback
        self.slot_values={ch:tk.StringVar(value=f'{st.ROM_SLOT_BYTES/st.SAMPLE_RATE:.6f}') for ch in 'ABC'}
        self.status=tk.StringVar(value='Planning only — the FM-1 cannot yet load variable-length samples.')
        self.device_status=tk.StringVar(value='No device capacity report yet: writable sample banks remain UNVERIFIED')
        self.summary=tk.StringVar()
        self.lines={ch:tk.StringVar() for ch in 'ABC'}
        self.capbar=None
        self.survey=None
        self.control_valid=False
        self.scan_status=tk.StringVar(value='No validated page survey loaded — physical storage ownership unknown.')
        self.control_status=tk.StringVar(value='No flash read positive-control report loaded.')
        self.retention_status=tk.StringVar(value='Retention across firmware upgrade: not independently evaluated.')
        self.candidate_summary=tk.StringVar(value='')
        self.candidate_lines={ch:tk.StringVar() for ch in 'ABC'}
        self._load_evidence()
        self._ui()
        for var in self.slot_values.values():var.trace_add('write',lambda *_:self.refresh())
        self.refresh()

    def _load_evidence(self):
        """Bundled reports are HISTORICAL observations, never live USB telemetry."""
        folder=Path(__file__).resolve().parent/'evidence'
        try:
            report=folder/'Beta698_Full_960_Pages.txt'
            if report.exists():self._use_survey(survey.load_survey(report))
        except (ValueError,OSError,UnicodeError) as exc:
            self.scan_status.set('Bundled survey rejected: '+str(exc))
        try:
            control=folder/'Beta699_Physical_Read_Control.txt'
            if control.exists():
                self.control_valid=survey.parse_positive_control(control.read_text(encoding='utf-8'))
                self.control_status.set('Historical programmed-data controls MATCHED 2/2 (FM-1_994, 13 Oct 2026).')
        except (ValueError,OSError,UnicodeError) as exc:
            self.control_status.set('Bundled positive control rejected: '+str(exc))
        try:
            before=(folder/'Beta698_Full_960_Pages.txt').read_text(encoding='utf8')
            after=(folder/'Beta700_After_Upgrade_960_Pages.txt').read_text(encoding='utf8')
            old=survey.parse_survey(before)
            new=survey.parse_survey(after)
            # Compare every page row, not just the aggregate ALL-FF headline.
            section=lambda txt: txt.split('PAGE DETAILS (counts/fingerprints only, not raw data)',1)[1].split('FINAL:',1)[0]
            old_rows=[x.strip() for x in section(before).splitlines() if survey.PAGE_RE.fullmatch(x.strip())]
            new_rows=[x.strip() for x in section(after).splitlines() if survey.PAGE_RE.fullmatch(x.strip())]
            if not (old.all_ff and new.all_ff and old.pages_completed==960 and new.pages_completed==960 and
                    old_rows==new_rows and old.utc!=new.utc):
                raise ValueError('Physical retention page rows do not match')
            self.retention_status.set('HISTORICAL RETENTION: 960/960 page reports identical before/after one firmware upgrade. '
                                      'Not a guarantee for future updates or VM ownership.')
        except (ValueError,OSError,UnicodeError,IndexError) as exc:
            self.retention_status.set('Retention comparison UNVERIFIED: '+str(exc))

    def _use_survey(self,rec):
        self.survey=rec
        headline=('ALL FF reported' if rec.all_ff else
                  (f'{rec.non_ff_bytes:,} non-FF bytes observed' if rec.non_ff_bytes else 'PARTIAL scan'))
        self.scan_status.set(f'HISTORICAL READ-ONLY SCAN {rec.utc} · firmware {rec.firmware}: '
                             f'{rec.pages_completed}/{rec.pages_total} pages, '
                             f'{rec.sectors_complete}/60 sectors · {headline}. '
                             'NOT live free-space telemetry.')

    def _ui(self):
        # Keep the longer planner usable on Mac laptop screens.
        holder=ttk.Frame(self.frame)
        holder.pack(fill='both',expand=True)
        scroll=tk.Canvas(holder,background=BG,highlightthickness=0)
        scrollbar=ttk.Scrollbar(holder,orient='vertical',command=scroll.yview)
        scroll.configure(yscrollcommand=scrollbar.set)
        scroll.pack(side='left',fill='both',expand=True)
        scrollbar.pack(side='right',fill='y')
        f=ttk.Frame(scroll,padding=18)
        window=scroll.create_window((0,0),window=f,anchor='nw')
        f.bind('<Configure>',lambda _e:scroll.configure(scrollregion=scroll.bbox('all')))
        scroll.bind('<Configure>',lambda e:scroll.itemconfigure(window,width=e.width))
        self.storage_scroll=scroll
        def is_over_storage(event):
            # Apply the wheel only when the pointer is actually over this tab.
            widget=self.root.winfo_containing(event.x_root,event.y_root)
            while widget is not None:
                if widget is self.frame:return True
                widget=getattr(widget,'master',None)
            return False
        def mousewheel(event):
            if not is_over_storage(event):return None
            if getattr(event,'delta',0):
                scroll.yview_scroll(-1 if event.delta>0 else 1,'units')
                return 'break'
        def mousewheel_linux(event):
            if not is_over_storage(event):return None
            scroll.yview_scroll(-1 if event.num==4 else 1,'units')
            return 'break'
        # The guard above prevents scrolling the sampler/waveform/USB tabs.
        self.root.bind_all('<MouseWheel>',mousewheel,add='+')
        self.root.bind_all('<Button-4>',mousewheel_linux,add='+')
        self.root.bind_all('<Button-5>',mousewheel_linux,add='+')
        ttk.Label(f,text='B-BOY  /  SAMPLE STORAGE',style='Title.TLabel').pack(anchor='w')
        ttk.Label(f,text='v0.10: fixed ROM bank + future shared pool + read-only 240 KiB survey (not writable capacity)',
                  style='Muted.TLabel').pack(anchor='w',pady=(3,6))
        ttk.Label(f,text='NEW: scroll down for the physically surveyed 240 KiB shared-pool preview. Actual safe writable capacity = 0 bytes.',
                  foreground=ORANGE,wraplength=840).pack(anchor='w',pady=(0,15))

        actual=ttk.LabelFrame(f,text='CURRENT FIRMWARE  ·  FIXED ROM SAMPLES',padding=14)
        actual.pack(fill='x',pady=(0,13))
        ttk.Label(actual,text='A  5.333s  ·  B  5.333s  ·  C  5.333s',
                  font=('Helvetica',14,'bold')).pack(anchor='w')
        ttk.Label(actual,text='230,400 / 230,400 bytes embedded in firmware (three fixed arrays).',
                  foreground=ORANGE).pack(anchor='w',pady=(7,0))
        ttk.Label(actual,text='This is not a measure of free writable flash. The current slots cannot borrow space from each other.',
                  wraplength=840,style='Muted.TLabel').pack(anchor='w',pady=(4,0))

        future=ttk.LabelFrame(f,text='FUTURE SHARED SAMPLE POOL  ·  DESIGN PREVIEW',padding=14)
        future.pack(fill='x',pady=(0,14))
        ttk.Label(future,text='Same 230,400-byte sample payload, split between A/B/C however you like.',
                  wraplength=840).pack(anchor='w')
        ttk.Label(future,text='For example A=10s + B=2s + C=4s = 16s total. No time-stretch required if it fits.',
                  style='Muted.TLabel',wraplength=840).pack(anchor='w',pady=(2,10))
        grid=ttk.Frame(future);grid.pack(fill='x')
        for ix,ch in enumerate('ABC'):
            col=ttk.Frame(grid);col.grid(row=0,column=ix,sticky='ew',padx=(0,12))
            grid.columnconfigure(ix,weight=1)
            ttk.Label(col,text='SAMPLE '+ch).pack(anchor='w')
            entry=ttk.Entry(col,width=9,textvariable=self.slot_values[ch])
            entry.pack(anchor='w',pady=(3,5))
            ttk.Label(col,textvariable=self.lines[ch],style='Muted.TLabel').pack(anchor='w')
        ttk.Label(future,text='seconds per slot',style='Muted.TLabel').pack(anchor='w',pady=(5,9))
        self.bar=tk.Canvas(future,height=34,highlightthickness=0,background=PANEL)
        self.bar.pack(fill='x')
        self.bar.bind('<Configure>',lambda _e:self._paint())
        ttk.Label(future,textvariable=self.summary,font=('Helvetica',12,'bold'),foreground=MINT).pack(anchor='w',pady=(9,5))
        row=ttk.Frame(future);row.pack(fill='x',pady=(8,3))
        ttk.Button(row,text='Use current waveform selection for A/B/C',command=self.from_selection).pack(side='left',padx=(0,7))
        ttk.Button(row,text='Try 10s / 2s / 4s',command=lambda:self.set_slots(10,2,4)).pack(side='left',padx=(0,7))
        ttk.Button(row,text='Reset 5.33s × 3',command=lambda:self.set_slots(*(st.ROM_SLOT_BYTES/st.SAMPLE_RATE,)*3)).pack(side='left')
        row2=ttk.Frame(future);row2.pack(fill='x',pady=(6,4))
        ttk.Button(row2,text='Export planning JSON…',command=self.export_plan).pack(side='left',padx=(0,7))
        ttk.Button(row2,text='Build staged FLEX bank (future)',command=self.export_flex_bank).pack(side='left',padx=(0,7))
        ttk.Button(row2,text='Load staged lengths',command=self.load_staged).pack(side='left',padx=(0,7))
        ttk.Label(row2,text='Cannot be transferred/flashed to the FM-1',style='Muted.TLabel').pack(side='left',padx=12)
        ttk.Label(future,textvariable=self.status,wraplength=840,foreground=ORANGE).pack(anchor='w',pady=(8,2))

        candidate=ttk.LabelFrame(f,text='240 KiB FLASH REGION  ·  4 KiB SECTOR-ISOLATED DESIGN (OFFLINE)' ,padding=14)
        candidate.pack(fill='x',pady=(0,14))
        ttk.Label(candidate,text='Physical addresses 0xA0000–0xDBFFF were examined on the FM-1. These bytes remain within the stock VM reservation.',
                  wraplength=840).pack(anchor='w')
        ttk.Label(candidate,textvariable=self.scan_status,foreground=MINT,wraplength=840).pack(anchor='w',pady=(6,3))
        ttk.Label(candidate,textvariable=self.control_status,style='Muted.TLabel',wraplength=840).pack(anchor='w',pady=(0,8))
        ttk.Label(candidate,textvariable=self.retention_status,style='Muted.TLabel',wraplength=840).pack(anchor='w',pady=(0,8))
        ttk.Label(candidate,text='CONSERVATIVE DESIGN: 60 × 4 KiB erase sectors; reserve 2 for hypothetical A/B catalogs; allocate every A/B/C clip in whole independent 4 KiB sectors. Page rounding alone is NOT enough for safe erase/replacement.',
                  style='Muted.TLabel',wraplength=840).pack(anchor='w',pady=(0,9))
        self.candidate_bar=tk.Canvas(candidate,height=35,highlightthickness=0,background=PANEL)
        self.candidate_bar.pack(fill='x')
        self.candidate_bar.bind('<Configure>',lambda _e:self._paint_candidate())
        ttk.Label(candidate,textvariable=self.candidate_summary,font=('Helvetica',12,'bold'),foreground=MINT,
                  wraplength=840).pack(anchor='w',pady=(9,5))
        for ch in 'ABC':
            ttk.Label(candidate,textvariable=self.candidate_lines[ch],style='Muted.TLabel').pack(anchor='w')
        buttons=ttk.Frame(candidate);buttons.pack(fill='x',pady=(10,4))
        ttk.Button(buttons,text='Import read-only scan report…',command=self.import_survey).pack(side='left',padx=(0,8))
        ttk.Button(buttons,text='Export candidate pool plan…',command=self.export_candidate).pack(side='left')
        ttk.Label(candidate,text='ZERO writable bytes authorised. This is a future DESIGN meter, not a memory meter for the currently installed firmware.',
                  wraplength=840,foreground=ORANGE).pack(anchor='w',pady=(6,0))

        nextbox=ttk.LabelFrame(f,text='DEVICE STORAGE TELEMETRY  ·  READ-ONLY REPORT (BETA 6.9.4)',padding=14)
        nextbox.pack(fill='x')
        ttk.Label(nextbox,textvariable=self.device_status,wraplength=840,foreground=ORANGE).pack(anchor='w')
        ttk.Label(nextbox,text='Beta 6.9.4 GET_CAPS reports declared ROM/flash geometry, NOT confirmed free sectors. '
                  'Only after hardware testing can the companion display *real* remaining internal space.',
                  style='Muted.TLabel',wraplength=840).pack(anchor='w',pady=(6,0))
        ttk.Label(nextbox,text='The 16-drum kit and project-save metadata require their own storage allowances; USB-drive capacity is separate.',
                  style='Muted.TLabel',wraplength=840).pack(anchor='w',pady=(5,0))

    def set_device_report(self,report):
        """Never equate declared flash capacity with safe writable space."""
        self.device_status.set(
            f'USB report: {report.embedded_rom_sample_bytes:,} bytes fixed embedded audio '
            f'({report.embedded_audio_seconds:.0f}s total) · flash chip ID match: '
            f'{"YES" if report.flash_chip_matches_at_boot else "NO"} · '
            f'stock VM reserved 0x{report.reserved_vm_start:05X}–0x{report.reserved_vm_end:05X}. '
            'Safe writable sample capacity: 0 bytes AUTHORISED.')

    def set_slots(self,a,b,c):
        for key,seconds in zip('ABC',(a,b,c)):
            self.slot_values[key].set(f'{seconds:.6f}')

    def values(self):
        return {ch:float(self.slot_values[ch].get().strip()) for ch in 'ABC'}

    def refresh(self):
        try:
            budget=st.compute_budget(self.values())
        except ValueError as e:
            self.summary.set('Enter valid non-negative durations for A / B / C')
            self.status.set(str(e))
            for line in self.lines.values():line.set('—')
            self._paint(None)
            self._refresh_candidate()
            return
        for entry in budget.slots:self.lines[entry.slot].set(f'{entry.payload_bytes:,} bytes')
        self.summary.set(f'{budget.total_seconds:.3f}s allocated  /  16.000s reference  ·  '
                         +(f'{budget.remaining_seconds:.3f}s still available' if budget.fits else
                           f'{budget.over_bytes:,} bytes OVER budget'))
        self.status.set(('Fits the reference payload: a future variable bank COULD hold this allocation.' if budget.fits else
                         'Exceeds the reference pool: shorten one or more slots, or use future verified expanded storage.')+
                        ' Nothing has been changed on the FM-1.')
        self._paint(budget)
        self._refresh_candidate()

    def _refresh_candidate(self):
        try:
            model=sectorplan.compute(self.values())
        except (ValueError,TypeError):
            self.candidate_summary.set('Enter valid A/B/C durations for conservative 4 KiB planning.')
            for value in self.candidate_lines.values():value.set('—')
            self._paint_candidate(None)
            return
        for clip in model.clips:
            would_fit=('candidate spare sectors suffice' if clip.hypothetical_atomic_replacement_possible else
                       'INSUFFICIENT spare sectors for a second copy')
            self.candidate_lines[clip.slot].set(
                f'{clip.slot}: {clip.seconds:.3f}s · {clip.payload_bytes:,} encoded B · '
                f'{clip.sectors} sectors ({clip.allocated_bytes:,} B) · '
                f'{clip.padding_bytes:,} B sector slack · replacement: {would_fit}')
        self.candidate_summary.set(
            f'{model.payload_sectors} of {model.available_sectors} DATA sectors allocated · '
            + (f'{model.remaining_sectors} spare '+('sector' if model.remaining_sectors==1 else 'sectors')+' (4 KiB each)' if model.fits_initial_bank else
               f'OVER budget by {model.over_sectors} '+('sector' if model.over_sectors==1 else 'sectors'))
            + ' · 0 writable bytes authorised')
        self._paint_candidate(model)

    def _paint_candidate(self,model=None):
        self.candidate_bar.delete('all')
        width=max(2,self.candidate_bar.winfo_width())
        height=max(2,self.candidate_bar.winfo_height())
        self.candidate_bar.create_rectangle(1,1,width-1,height-1,fill=PANEL,outline='#536575')
        try:model=model or sectorplan.compute(self.values())
        except (ValueError,TypeError):return
        x=1.0
        for label,sec,colour in [('Reserve',model.reserved_sectors,'#6e7886')]+[
                (c.slot,c.sectors,col) for c,col in zip(model.clips,(ORANGE,MINT,'#8da9f5'))]:
            ex=min(width-1,x+(width-2)*sec/model.total_sectors)
            if ex>x:self.candidate_bar.create_rectangle(x,2,ex,height-2,fill=colour,outline='')
            if ex-x>28:self.candidate_bar.create_text((x+ex)/2,height/2,text=label[:1],
                    fill=BG if label!='Reserve' else '#ffffff',font=('Helvetica',10,'bold'))
            x+=(width-2)*sec/model.total_sectors
        if model.over_sectors:
            self.candidate_bar.create_text(width-6,height/2,anchor='e',text='OVER',
                                           fill='#ffffff',font=('Helvetica',10,'bold'))

    def import_survey(self):
        file=filedialog.askopenfilename(title='Import a READ-ONLY FM-1 sector survey',
            filetypes=[('FM-1 page survey','*.txt'),('All files','*')])
        if not file:return
        try:
            result=survey.load_survey(Path(file))
            self._use_survey(result)
            messagebox.showinfo('Survey imported','Validated '+str(result.pages_completed)+
                ' read-only pages. This is a historical observation, NOT permission to write flash.')
        except (ValueError,OSError,UnicodeError) as exc:
            messagebox.showerror('Cannot verify scan report',str(exc))

    def export_candidate(self):
        try:
            values=self.values()
            sectorplan.compute(values)
            path=filedialog.asksaveasfilename(title='Export candidate FLASH plan (OFFLINE ONLY)',
                defaultextension='.bbplan.json',initialfile='BBoy_proposed_240KiB_flash.bbplan.json',
                filetypes=[('B-Boy planning JSON','*.bbplan.json')])
            if not path:return
            out=sectorplan.save(Path(path),values,self.survey.evidence() if self.survey else None)
            self.status.set('Exported read-only candidate planning file: '+str(out)+' — NOT flashable.')
        except (ValueError,OSError) as exc:
            messagebox.showerror('Cannot export candidate planning file',str(exc))

    def _paint(self,budget=None):
        self.bar.delete('all')
        w=max(1,self.bar.winfo_width());h=max(1,self.bar.winfo_height())
        self.bar.create_rectangle(1,1,w-1,h-1,fill=PANEL,outline='#536575')
        try:budget=budget or st.compute_budget(self.values())
        except ValueError:return
        x=1
        colors=('#ff9c43','#72cebd','#8da9f5')
        for i,slot in enumerate(budget.slots):
            width=(w-2)*slot.payload_bytes/budget.capacity_bytes
            ex=min(w-1,x+width)
            if ex>x:self.bar.create_rectangle(x,2,ex,h-2,fill=colors[i],outline='')
            if ex-x>30:self.bar.create_text((x+ex)/2,h/2,text=slot.slot,fill=BG,font=('Helvetica',11,'bold'))
            x+=width
        if budget.over_bytes:
            self.bar.create_text(w-8,h/2,anchor='e',text='OVER',fill='#ffffff',font=('Helvetica',10,'bold'))

    def from_selection(self):
        try:
            slot,seconds=self.selection_callback()
            if slot not in 'ABC' or seconds<=0:raise ValueError('Open audio and mark a START/END region first.')
            self.slot_values[slot].set(f'{seconds:.6f}')
        except ValueError as e:messagebox.showinfo('Choose an excerpt',str(e))

    def load_staged(self):
        try:
            seconds=variablebank.stage_durations(self.output_folder_callback())
            for ch in 'ABC':self.slot_values[ch].set(f'{seconds[ch]:.6f}')
        except Exception as e:messagebox.showerror('Could not load staged durations',str(e))

    def export_flex_bank(self):
        try:
            file,manifest=variablebank.export_bank(self.output_folder_callback())
            self.load_staged()
            self.status.set('FUTURE BANK ONLY: '+str(file)+'  ('+str(manifest['sample_payload_bytes'])+
                            ' bytes). Not compatible with the current FM-1 firmware.')
            messagebox.showinfo('Offline future bank prepared',
                                'Created '+str(file)+'\n\nNOT a flashable/current-FM-1 file.')
        except Exception as e:messagebox.showerror('Cannot build future shared bank',str(e))

    def export_plan(self):
        try:
            vals=self.values();st.compute_budget(vals)
            out=filedialog.asksaveasfilename(title='Export a design plan (not flashable)',
                  defaultextension='.bbplan.json',initialfile='BBoy_shared_sample_plan.bbplan.json',
                  filetypes=[('B-Boy planning JSON','*.bbplan.json')])
            if not out:return
            path=st.save_plan(Path(out),vals)
            self.status.set('Saved offline planning file: '+str(path)+' — NOT supported by current firmware.')
        except Exception as e:messagebox.showerror('Could not export plan',str(e))
