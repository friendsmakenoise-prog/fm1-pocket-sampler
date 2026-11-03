"""B-BOY Beta 1.2.0: A/B/C + DX7 bank transfer tab INSIDE the full Companion.

No independent Tk root, no firmware flashing, no USB operation at startup.
Actual writes require exact FM-1_811 identity, physical confirmation, and the
existing separate host clients' backup/verify/commit gates. FM808 is read-only.
"""
from __future__ import annotations

import json
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

import beta100_sample_swap as samples
import beta101_recovery as recovery
import beta110_dx7_swap as dx7
import bboy_usb


class BankTransferTab:
    def __init__(self, tabs, root, companion):
        self.root = root
        self.companion = companion
        self.frame = ttk.Frame(tabs)
        self.events = queue.Queue()
        self.running = False
        self._closed = False
        self.port = tk.StringVar(value='')
        self.sample_path = tk.StringVar(value='No sample selected — prepare one in A/B/C Sampler')
        self.dx7_path = tk.StringVar(value='No DX7 bank selected')
        self.sample_mode = tk.StringVar(value='backup-replace')
        self.status = tk.StringVar(value='Ready. No device actions occur until you choose a transfer.')
        self.dx7_status = tk.StringVar(value='Select a prepared 8 KiB BK11 bank image.')
        self.progress = tk.StringVar(value='')
        self._busy_buttons = []

        holder = ttk.Frame(self.frame)
        holder.pack(fill='both', expand=True)
        canvas = tk.Canvas(holder, highlightthickness=0, background='#17212b')
        scroll = ttk.Scrollbar(holder, orient='vertical', command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        canvas.pack(side='left', fill='both', expand=True)
        body = ttk.Frame(canvas, padding=18)
        window = canvas.create_window((0, 0), window=body, anchor='nw')
        body.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>', lambda e: canvas.itemconfigure(window, width=e.width))

        ttk.Label(body, text='B-BOY  /  BANK TRANSFER', style='Title.TLabel').pack(anchor='w', pady=(0, 5))
        ttk.Label(body, text='Part of the complete Companion · A/B/C first, DX7 alongside it',
                  style='Muted.TLabel').pack(anchor='w', pady=(0, 12))
        usb = ttk.LabelFrame(body, text='USB / CONNECTED FM-1', padding=12)
        usb.pack(fill='x', pady=(0, 12))
        prow = ttk.Frame(usb)
        prow.pack(fill='x')
        ttk.Label(prow, text='Shared FM-1 MIDI port:').pack(side='left', padx=(0, 8))
        self.port_select = ttk.Combobox(prow, textvariable=self.port, state='readonly', width=36)
        self.port_select.pack(side='left', fill='x', expand=True, padx=(0, 8))
        ttk.Button(prow, text='Refresh', command=self.refresh_ports).pack(side='left', padx=(0, 8))
        self.probe_button = ttk.Button(prow, text='Read firmware ID', command=self.probe)
        self.probe_button.pack(side='left')
        ttk.Label(usb, text='FM808: read-only identity / existing Companion remains usable. '
                  'Writing requires installed FM-1_811 firmware.', style='Muted.TLabel',
                  wraplength=800).pack(anchor='w', pady=(8, 0))

        sections = ttk.Notebook(body)
        sections.pack(fill='both', expand=True)
        abc = ttk.Frame(sections, padding=12)
        dx = ttk.Frame(sections, padding=12)
        sections.add(abc, text='  Sample A / B / C  ')
        sections.add(dx, text='  DX7 bank  ')
        self.sections = sections

        ttk.Label(abc, text='Use the existing sampler for trimming and preparation',
                  style='Title.TLabel').pack(anchor='w', pady=(0, 5))
        ttk.Label(abc, text='Prepare A/B/C in the main Sampler tab, then load that exact 76,800-byte '
                  'µ-law file here. Your existing waveform editor, bank library and recordings are unchanged.',
                  wraplength=790).pack(anchor='w', pady=(0, 10))
        row = ttk.Frame(abc)
        row.pack(fill='x', pady=(0, 7))
        ttk.Button(row, text='Open existing waveform editor',
                   command=self.open_sample_editor).pack(side='left', padx=(0, 8))
        ttk.Button(row, text='Use prepared A/B/C slot',
                   command=self.use_prepared_slot).pack(side='left', padx=(0, 8))
        ttk.Button(row, text='Choose WAV / µ-law…', command=self.choose_sample).pack(side='left')
        ttk.Label(abc, textvariable=self.sample_path, wraplength=790).pack(anchor='w', pady=(2, 8))
        slotrow = ttk.Frame(abc)
        slotrow.pack(anchor='w')
        ttk.Label(slotrow, text='Target physical sample:').pack(side='left', padx=(0, 10))
        # Share the existing Companion slot selection; no competing A/B/C state.
        for s in 'ABC':
            ttk.Radiobutton(slotrow, text=s, variable=self.companion.slot,
                            value=s).pack(side='left', padx=(0, 12))
        ttk.Button(abc, text='Validate prepared sample (offline)',
                   command=self.validate_sample).pack(anchor='w', pady=(10, 8))
        ttk.Radiobutton(abc, text='Back Up & Replace (read occupied slot twice and save copy)',
                        variable=self.sample_mode, value='backup-replace').pack(anchor='w')
        ttk.Radiobutton(abc, text='Replace Anyway (discard occupied sample)',
                        variable=self.sample_mode, value='replace-anyway').pack(anchor='w')
        row = ttk.Frame(abc)
        row.pack(fill='x', pady=(10, 3))
        self.sample_button = ttk.Button(row, text='Replace selected A/B/C sample on FM-1',
                                        command=self.send_sample)
        self.sample_button.pack(side='left', padx=(0, 10))
        self.recover_button = ttk.Button(row, text='Recover interrupted sample from backup…',
                                         command=self.recover_sample)
        self.recover_button.pack(side='left')
        self._busy_buttons.extend((self.sample_button, self.recover_button))
        ttk.Label(abc, text='5.333 s per sample at 14.4 kHz · changes are heard after reboot. '
                  'A failed/interrupted upload may leave that slot silent until recovered.',
                  style='Muted.TLabel', wraplength=790).pack(anchor='w', pady=(8, 0))

        ttk.Label(dx, text='DX7 bank / physical NOR', style='Title.TLabel').pack(anchor='w')
        ttk.Label(dx, text='Use a prepared BK11 8,192-byte bank image. The existing Companion bank '
                  'library and .syx files are preserved; this control uploads a validated bank image.',
                  wraplength=790).pack(anchor='w', pady=(5, 9))
        ttk.Button(dx, text='Choose 8 KiB DX7 bank…', command=self.choose_dx7).pack(anchor='w')
        ttk.Label(dx, textvariable=self.dx7_path, wraplength=790).pack(anchor='w', pady=(7, 6))
        self.dx7_button = ttk.Button(dx, text='Back up existing DX7 bank & send new bank',
                                     command=self.send_dx7)
        self.dx7_button.pack(anchor='w', pady=(6, 9))
        self._busy_buttons.append(self.dx7_button)
        ttk.Label(dx, textvariable=self.dx7_status, wraplength=790).pack(anchor='w', pady=(0, 8))
        ttk.Label(dx, text='Two physical NOR readbacks and a local backup before replacing an existing '
                  'bank. Full byte-exact readback after transfer. Reboot to use the new bank.',
                  style='Muted.TLabel', wraplength=790).pack(anchor='w')

        ttk.Separator(body).pack(fill='x', pady=(15, 10))
        ttk.Label(body, textvariable=self.status, wraplength=820).pack(anchor='w', pady=4)
        ttk.Label(body, textvariable=self.progress, style='Muted.TLabel', wraplength=820).pack(anchor='w')
        ttk.Label(body, text='No firmware updater runs from Bank Transfer. FM811 is a review candidate '
                  'until separately approved and installed.', style='Muted.TLabel',
                  wraplength=820).pack(anchor='w', pady=(8, 0))
        root.after(110, self._poll)
        root.after(250, self.refresh_ports)

    def refresh_ports(self):
        if self.running:
            return
        try:
            ports = bboy_usb.list_ports()
            available = sorted(set(ports.inputs).intersection(ports.outputs))
            self.port_select['values'] = available
            if self.port.get() not in available:
                pair = bboy_usb.likely_pair(ports)
                choice = pair[0] if pair and pair[0] == pair[1] else (available[0] if len(available) == 1 else '')
                self.port.set(choice)
            self.status.set('USB ports refreshed. Select the exact FM-1 port before transferring.')
        except Exception as exc:
            self.status.set('USB ports unavailable: ' + str(exc))

    def _selected_port(self):
        port = self.port.get()
        ports = bboy_usb.list_ports()
        if not port or port not in ports.inputs or port not in ports.outputs:
            raise ValueError('Select a connected, matching FM-1 MIDI input/output port.')
        return port

    def probe(self):
        try:
            port = self._selected_port()
        except Exception as exc:
            messagebox.showwarning('FM-1 USB', str(exc))
            return
        self._run_job('Checking device identity', lambda: {
            'read_only_identity': bboy_usb.probe_identity(port, port, timeout=3.0),
            'note': 'No NOR operation. Live replacement requires FM-1_811.'})

    def open_sample_editor(self):
        self.companion.tabs.select(self.companion.sample_frame)

    def open_prepared_slot(self):
        self.use_prepared_slot()
        self.companion.tabs.select(self.frame)
        self.sections.select(0)

    def use_prepared_slot(self):
        slot = self.companion.slot.get()
        selected = Path(self.companion.destination.get()).expanduser() / (slot + '.ulaw')
        if not selected.is_file():
            messagebox.showwarning('Sample not prepared',
                f'No {slot}.ulaw found at:\n{selected}\n\n'
                'In A/B/C Sampler, choose your waveform and click Prepare selected slot first.')
            return
        try:
            info = samples.preview(slot, selected)
        except Exception as exc:
            messagebox.showerror('Invalid prepared sample', str(exc))
            return
        self.sample_path.set(str(selected))
        self.status.set(f'Prepared Sample {slot}: {info["sha256"][:18]}… · {info["seconds"]}s')

    def choose_sample(self):
        filename = filedialog.askopenfilename(title='Choose sample to replace on FM-1',
                      filetypes=[('WAV / µ-law samples', '*.wav *.ulaw'), ('All files', '*.*')])
        if filename:
            self.sample_path.set(filename)
            self.validate_sample()

    def validate_sample(self):
        try:
            info = samples.preview(self.companion.slot.get(), self.sample_path.get())
            self.status.set('VALIDATED OFFLINE: ' + json.dumps(info, sort_keys=True))
        except Exception as exc:
            messagebox.showerror('Sample format', str(exc))

    def choose_dx7(self):
        filename = filedialog.askopenfilename(title='Choose prepared 8 KiB DX7 bank',
                      filetypes=[('BK11 DX7 bank', '*.bin')])
        if not filename:
            return
        try:
            info = dx7.inspect_file(Path(filename))
        except Exception as exc:
            messagebox.showerror('DX7 bank invalid', str(exc))
            return
        self.dx7_path.set(filename)
        self.dx7_status.set(f'VALIDATED OFFLINE · {info["voice_slots"]} voices · '
                             f'{info["bytes"]:,} B · SHA-256 {info["image_sha256"][:20]}…')

    def _run_job(self, heading, function):
        if self.running:
            return
        self.running = True
        for button in self._busy_buttons:
            button.configure(state='disabled')
        self.probe_button.configure(state='disabled')
        self.status.set(heading + '…')
        self.progress.set('')
        def worker():
            try:
                outcome = function()
                self.events.put(('done', outcome))
            except Exception as exc:
                self.events.put(('error', str(exc)))
        threading.Thread(target=worker, daemon=True).start()

    def _confirm_at_device(self):
        gate = threading.Event()
        answer = []
        self.events.put(('confirm', (gate, answer)))
        if not gate.wait(timeout=120):
            raise RuntimeError('Physical confirmation timed out. No BEGIN sent.')
        if not answer or not answer[0]:
            raise RuntimeError('Physical confirmation cancelled. No BEGIN sent.')

    def _progress(self, stage, done, total):
        self.events.put(('progress', (stage, done, total)))

    def _poll(self):
        try:
            while True:
                kind, value = self.events.get_nowait()
                if kind == 'confirm':
                    gate, answer = value
                    try:
                        answer.append(messagebox.askokcancel('Confirm on the physical FM-1',
                            'Stop sequencer and audio playback, release keys and open HOME.\n\n'
                            'Hold HOME + SELECT on the FM-1, then click OK while holding both.\n'
                            'Keep the FM-1 powered and USB connected throughout the transfer.'))
                    finally:
                        gate.set()
                elif kind == 'progress':
                    stage, done, total = value
                    self.progress.set(f'{stage}: {done}/{total} chunks')
                else:
                    self.running = False
                    for button in self._busy_buttons:
                        button.configure(state='normal')
                    self.probe_button.configure(state='normal')
                    if kind == 'done':
                        self.status.set('PASS: ' + json.dumps(value, sort_keys=True, default=str))
                        self.progress.set('Completed. Reboot the FM-1 after verified bank replacement.')
                    else:
                        self.status.set('STOP: ' + str(value))
                        messagebox.showerror('B-BOY Bank Transfer stopped', str(value))
        except queue.Empty:
            pass
        if not self._closed:
            try:
                self.root.after(110, self._poll)
            except tk.TclError:
                self._closed = True

    def send_sample(self):
        if self.running:
            return
        slot = self.companion.slot.get()
        mode = self.sample_mode.get()
        source = Path(self.sample_path.get()).expanduser()
        try:
            samples.preview(slot, source)
            port = self._selected_port()
        except Exception as exc:
            messagebox.showerror('Sample not ready', str(exc))
            return
        warning = ('This replaces Sample ' + slot + ' in PHYSICAL NOR.\n'
                   'The current audio may be lost if the transfer is interrupted.\n'
                   'The device must be running FM-1_811, with stopped audio and HOME+SELECT.\n'
                   'Companion will verify the complete new sample by readback.\n\nContinue?')
        if not messagebox.askyesno('Replace Sample ' + slot + '?', warning):
            return
        phrase = ('BACK UP AND REPLACE ' if mode == 'backup-replace' else 'REPLACE ANYWAY ') + slot
        typed = simpledialog.askstring('Confirm Sample ' + slot,
                                       'Type exactly:\n' + phrase, parent=self.root)
        if typed != phrase:
            return
        self._run_job('Replacing Sample ' + slot,
            lambda: samples.send(slot, source, port, mode, typed,
                                 progress=self._progress,
                                 begin_confirm=self._confirm_at_device))

    def recover_sample(self):
        if self.running:
            return
        slot = self.companion.slot.get()
        path = filedialog.askopenfilename(title=f'Choose verified {slot}.ulaw backup',
                                          filetypes=[('µ-law backup', '*.ulaw')])
        if not path:
            return
        try:
            recovery.verified_backup(Path(path), slot)
            port = self._selected_port()
        except Exception as exc:
            messagebox.showerror('Backup invalid', str(exc))
            return
        if not messagebox.askyesno('Recover interrupted sample?',
             f'Only a firmware-recognised interrupted Sample {slot} can be recovered.\n'
             'An unknown or still-valid slot is protected. Proceed?'):
            return
        typed = simpledialog.askstring('Confirm recovery',
                                       'Type exactly:\nRECOVER ' + slot, parent=self.root)
        if typed != 'RECOVER ' + slot:
            return
        self._run_job('Recovering Sample ' + slot,
            lambda: recovery.recover(slot, Path(path), port, typed,
                                     progress=self._progress,
                                     begin_confirm=self._confirm_at_device))

    def send_dx7(self):
        if self.running:
            return
        source = Path(self.dx7_path.get()).expanduser()
        try:
            dx7.inspect_file(source)
            port = self._selected_port()
        except Exception as exc:
            messagebox.showerror('DX7 bank not ready', str(exc))
            return
        if not messagebox.askyesno('Replace DX7 bank in physical NOR?',
            'Requires FM-1_811 and stopped playback. Existing bank will be read twice, '
            'saved on your Mac and then replaced. A complete physical readback follows.\n\nContinue?'):
            return
        typed = simpledialog.askstring('DX7 confirmation',
                                       'Type exactly:\nREPLACE DX7 BANK', parent=self.root)
        if typed != 'REPLACE DX7 BANK':
            return
        self._run_job('Backing up and transferring DX7 bank',
            lambda: dx7.send(source, port, typed,
                             progress=self._progress,
                             confirm=self._confirm_at_device))
