"""B-BOY Companion Beta 1.1.0: A/B/C swap + marked recovery + DX7 bank transfer.

Separate desktop development panel. Does not replace or modify any installed
macOS Companion app. All write buttons require explicit user confirmation and
are device-identity gated to FM-1_811, which is NOT yet approved for flashing.
"""
from __future__ import annotations
import json
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from beta101_companion import Beta101Panel
import beta110_dx7_swap as dx7


class Beta110Panel(Beta101Panel):
    def __init__(self, root):
        super().__init__(root)
        root.title('B-BOY COMPANION · Beta 1.1.0 · A/B/C + DX7 Bank Swap')
        root.geometry('900x720')
        root.minsize(780, 630)
        self.dx_events = queue.Queue()
        self.dx_path = tk.StringVar(value='No DX7 image selected')
        self.dx_status = tk.StringVar(value='Choose a prepared 8 KiB BK11 bank. FM811 required for live upload.')
        tabs = next(w for w in root.winfo_children() if isinstance(w, ttk.Notebook))
        frame = tabs.nametowidget(tabs.tabs()[1])
        ttk.Separator(frame).pack(fill='x', pady=(18, 12))
        ttk.Label(frame, text='DX7 bank transfer', font=('Helvetica', 13, 'bold')).pack(anchor='w')
        ttk.Label(frame, text='Existing bank: two physical NOR reads and a verified Mac backup before replacement.',
                  wraplength=770).pack(anchor='w', pady=5)
        ttk.Button(frame, text='Select 8 KiB DX7 bank…', command=self.choose_dx7).pack(anchor='w', pady=6)
        ttk.Label(frame, textvariable=self.dx_path, wraplength=770).pack(anchor='w', pady=4)
        self.dx_send = ttk.Button(frame, text='Back up existing DX7 bank & send new bank',
                                  command=self.send_dx7)
        self.dx_send.pack(anchor='w', pady=8)
        ttk.Label(frame, textvariable=self.dx_status, wraplength=770, foreground='#167d77').pack(anchor='w', pady=5)
        ttk.Label(frame, text='On FM-1: stop playback; hold HOME + SELECT during upload BEGIN. '
                  'Reboot after verified upload. A/B/C sample slots are unaffected.',
                  wraplength=770).pack(anchor='w', pady=8)
        root.after(100, self._poll_dx7)

    def choose_dx7(self):
        path = filedialog.askopenfilename(title='Choose prepared DX7 bank image',
                                          filetypes=[('BK11 8KiB image', '*.bin')])
        if not path:
            return
        try:
            result = dx7.inspect_file(Path(path))
        except Exception as exc:
            messagebox.showerror('DX7 bank format', str(exc))
            return
        self.dx_path.set(path)
        self.dx_status.set('Validated: ' + result['image_sha256'][:20] +
                           '… · 50 voices · 8,192 B')

    def _poll_dx7(self):
        try:
            while True:
                kind, result = self.dx_events.get_nowait()
                if kind == 'progress':
                    label, done, total = result
                    self.dx_status.set(f'{label}: {done}/{total} chunks')
                else:
                    self.running = False
                    self.dx_send.configure(state='normal')
                    self.send_button.configure(state='normal')
                    if hasattr(self, 'recover_button'):
                        self.recover_button.configure(state='normal')
                    if kind == 'done':
                        self.dx_status.set(json.dumps(result, indent=2))
                    else:
                        self.dx_status.set(str(result))
                        messagebox.showerror('DX7 transfer stopped', str(result))
        except queue.Empty:
            pass
        self.root.after(100, self._poll_dx7)

    def send_dx7(self):
        if self.running:
            return
        path = Path(self.dx_path.get())
        try:
            dx7.inspect_file(path)
        except Exception as exc:
            messagebox.showerror('Choose a valid DX7 image', str(exc))
            return
        if not messagebox.askyesno('Replace DX7 physical NOR bank?',
            'This will replace the 8 KiB custom DX7 bank, if present.\n\n'
            'Companion will FIRST read it twice and save a verified copy.\n'
            'The FM-1 must run FM-1_811 (not the currently installed FM808).\n'
            'Keep the FM-1 powered during transfer. Continue?'):
            return
        typed = simpledialog.askstring('DX7 replacement', 'Type exactly:\nREPLACE DX7 BANK')
        if typed != 'REPLACE DX7 BANK':
            return
        self.running = True
        self.dx_send.configure(state='disabled')
        self.send_button.configure(state='disabled')
        if hasattr(self, 'recover_button'):
            self.recover_button.configure(state='disabled')
        port = self.port.get()
        def job():
            try:
                result = dx7.send(path, port, typed,
                    progress=lambda name, done, total: self.dx_events.put(('progress', (name, done, total))),
                    confirm=self._confirm_on_device)
                self.dx_events.put(('done', result))
            except Exception as exc:
                self.dx_events.put(('error', exc))
        threading.Thread(target=job, daemon=True).start()


if __name__ == '__main__':
    main = tk.Tk()
    Beta110Panel(main)
    main.mainloop()
