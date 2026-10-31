"""Companion 0.14.41: explicit FM-1_803 restore panel inside Projects / Sync.

Installs without changing legacy Project Sync buttons or their version allowlists.
Only the newly labelled restore controls can send BB72 BEGIN/WRITE/COMMIT.
"""
from __future__ import annotations
import threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import bboy_restore_803 as restore


class ProjectRestorePanel:
    def __init__(self, tab):
        self.tab = tab
        self.root = tab.root
        self.plan = None
        self.busy = False
        outer = ttk.LabelFrame(tab.frame, text='FM-1_803 / 804 · VERIFIED RAM PROJECT RESTORE', padding=12)
        outer.pack(fill='x', padx=0, pady=(17, 10))
        ttk.Label(outer, text='Open a complete .bboybackup, verify all musical sections + original sounds, then explicitly replace the RAM song.',
                  wraplength=760).pack(anchor='w', pady=(0, 8))
        ttk.Label(outer, text='This does not install sound samples or firmware and cannot save to flash. Stop transport and release all keys first.',
                  wraplength=760).pack(anchor='w', pady=(0, 8))
        commands = ttk.Frame(outer)
        commands.pack(anchor='w')
        self.open_button = ttk.Button(commands, text='1  OPEN + VERIFY COMPLETE BACKUP', command=self.open_archive)
        self.open_button.pack(side='left', padx=(0, 8))
        self.send_button = ttk.Button(commands, text='2  RESTORE SONG TO FM-1_803/804 RAM', command=self.send, state='disabled')
        self.send_button.pack(side='left')
        self.progress = ttk.Progressbar(outer, maximum=100, mode='determinate')
        self.progress.pack(fill='x', pady=(12, 5))
        self.status = tk.StringVar(value='No verified complete backup selected. Your existing song is unchanged.')
        ttk.Label(outer, textvariable=self.status, wraplength=760).pack(anchor='w', pady=(5, 0))

    def _state(self, value):
        self.busy = value
        self.open_button.configure(state='disabled' if value else 'normal')
        self.send_button.configure(state='disabled' if value or self.plan is None else 'normal')
        # Avoid racing the pre-existing project transfer controls, which share ports.
        self.tab.working = value
        for button in self.tab.buttons:
            button.configure(state='disabled' if value else 'normal')

    def _finish(self, error=None, result=None):
        self._state(False)
        if error is not None:
            self.status.set('RESTORE STOPPED: ' + str(error))
            messagebox.showerror('FM-1_803 project restore', str(error))
        elif result is not None:
            self.progress['value'] = 100
            self.status.set(f'VERIFIED RAM RESTORE ✓  generation {result["generation"]} · '
                            f'{result["bytes"]:,} bytes · {result["chunks"]} blocks.\n'
                            'Live FM-1 project read back byte-for-byte; no flash write during USB restore.')
            messagebox.showinfo('Project restored to RAM',
                                'Verified: the FM-1 returned the exact musical-state record after COMMIT.\n\n'
                                'This transfer only restores RAM. For FM804, press HOME SAVE separately to persist the project.')

    def open_archive(self):
        if self.busy or self.tab.working:
            return
        file = filedialog.askopenfilename(title='Choose a complete FM-1_803 backup',
            filetypes=[('B-Boy verified backup', '*.bboybackup')])
        if not file:
            return
        self.plan = None
        self.progress['value'] = 0
        self._state(True)
        self.status.set('Verifying original audio, firmware, archive manifest and eight-section song…')
        def worker():
            try:
                plan = restore.prepare(Path(file))
                def success():
                    self.plan = plan
                    self._state(False)
                    self.status.set(f'COMPLETE BACKUP VERIFIED: {plan.file.name}\n'
                        f'Song {plan.song_bytes:,} B, generation {plan.generation}, 8 sections. '
                        'No MIDI transmission. Choose RESTORE only if you want to replace the live RAM song.')
                self.root.after(0, success)
            except Exception as exc:
                self.root.after(0, lambda e=str(exc): self._finish(error=e))
        threading.Thread(target=worker, daemon=True, name='bboy-803-verify-archive').start()

    def send(self):
        if self.busy or self.tab.working or self.plan is None:
            return
        try:
            inp, out = self.tab._ports()
        except Exception as exc:
            messagebox.showwarning('Select USB ports', str(exc))
            return
        plan = self.plan
        if not messagebox.askyesno('Replace the current FM-1 RAM song?',
            'WARNING: THIS WILL REPLACE YOUR CURRENT LIVE SONG AND RAM SNAPSHOT.\n\n'
            'Any unsaved sequencer, chop, mixer, drum, synth or bass changes on the instrument may be lost.\n\n'
            f'Backup: {plan.file.name}\n'
            f'Saved song: {plan.song_bytes:,} bytes, generation {plan.generation}\n\n'
            'Before continuing, STOP the transport and release all keys.\n'
            'This does NOT write flash, install sample audio or update firmware.\n\n'
            'Replace the current RAM song?'):
            return
        self._state(True)
        self.progress['value'] = 0
        self.status.set('Checking FM-1_803/804 identity, sample-bank match and backup integrity…')
        def progress(done, total):
            try:
                self.root.after(0, lambda d=done, t=total: (
                    self.progress.configure(value=100 * d / t),
                    self.status.set(f'Restoring FM-1_803 RAM song: {d:,}/{t:,} bytes sent. '
                                    'Do not unplug or play keys.')))
            except (RuntimeError, tk.TclError):
                pass
        def worker():
            try:
                result = restore.restore_live(plan, inp, out, confirmed=True, progress=progress)
                self.root.after(0, lambda r=result: self._finish(result=r))
            except Exception as exc:
                self.root.after(0, lambda e=str(exc): self._finish(error=e))
        threading.Thread(target=worker, daemon=True, name='bboy-803-restore-song').start()


def attach_restore_ui(tab):
    if getattr(tab, '_fm803_restore_panel', None) is not None:
        raise RuntimeError('STOP: FM-1_803 Restore panel already mounted')
    tab._fm803_restore_panel = ProjectRestorePanel(tab)
    return tab._fm803_restore_panel
