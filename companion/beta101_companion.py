"""Beta 1.0.1 Companion add-on: occupied A/B/C + marked interruption recovery.
Keeps the standalone Beta100 companion; does not touch the installed macOS app.
"""
from __future__ import annotations
import json,threading
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from beta100_companion import Beta100Panel
import beta101_recovery as recovery

class Beta101Panel(Beta100Panel):
    def __init__(self,root):
        super().__init__(root)
        root.title('B-BOY COMPANION · Beta 1.0.1 · A/B/C + DX7')
        root.geometry('860x680');root.minsize(750,620)
        tabs=next(w for w in root.winfo_children() if isinstance(w,ttk.Notebook))
        abc=tabs.nametowidget(tabs.tabs()[0])
        ttk.Separator(abc).pack(fill='x',pady=(10,8))
        ttk.Label(abc,text='Interrupted upload recovery',font=('Helvetica',12,'bold')).pack(anchor='w')
        ttk.Label(abc,text='Only a Beta 1.0.1-marked interrupted slot can be recovered; '
                  'unknown data stays locked.',wraplength=770).pack(anchor='w')
        self.recover_button=ttk.Button(abc,text='Recover A/B/C from verified backup...',
                                      command=self.recover)
        self.recover_button.pack(anchor='w',pady=5)
    def _poll(self):
        super()._poll()
        if hasattr(self,'recover_button') and not self.running:
            self.recover_button.configure(state='normal')

    def recover(self):
        if self.running:return
        slot=self.slot.get()
        path=filedialog.askopenfilename(title='Select verified '+slot+'.ulaw backup',
                                         filetypes=[('µ-law backup','*.ulaw')])
        if not path:return
        try:recovery.verified_backup(Path(path),slot)
        except Exception as exc:
            messagebox.showerror('Backup validation failed',str(exc));return
        if not messagebox.askyesno('Recover interrupted '+slot,
             'This will erase the marked interrupted '+slot+' sample and restore '+
             'the selected verified backup. A power cut can interrupt recovery again.\n'
             'The unit must be running FM-1_811 Beta 1.0.1. Continue?'):return
        phrase='RECOVER '+slot
        typed=simpledialog.askstring('Confirm NOR recovery','Type exactly: '+phrase)
        if typed!=phrase:return
        self.running=True;self.send_button.configure(state='disabled')
        self.recover_button.configure(state='disabled')
        port=self.port.get()
        def job():
            try:
                result=recovery.recover(slot,Path(path),port,typed,
                    progress=lambda label,a,b:self.events.put(('progress',(label,a,b))),
                    begin_confirm=self._confirm_on_device)
                self.events.put(('done',result))
            except Exception as exc:self.events.put(('error',str(exc)))
        threading.Thread(target=job,daemon=True).start()

if __name__=='__main__':
    root=tk.Tk();Beta101Panel(root);root.mainloop()
