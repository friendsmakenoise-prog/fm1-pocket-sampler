"""Small Bass patch controls inside existing full Companion Bank Transfer/DX7 tab.

No new app/root, no firmware flashing, and no MIDI in the import action.
Uses shared DX7 .syx choice and starting physical-bank backup controls.
"""
from __future__ import annotations
from pathlib import Path
import tkinter as tk
from tkinter import ttk,messagebox

import bboy_beta123_bass_bank as bass
import bboy_dx7_patch_prep as syx

PRESET_NAMES=('ROUND','BOOM BAP','RUBBER','REESE','ACID BITE','DX SLAP',
              'PUNCH 808','WOOD BASS','FM GROWL','GARAGE REED')

def attach(tab,dx):
    panel=ttk.LabelFrame(dx,text='FM812 BASS — 10 REPLACEABLE FM VOICES',padding=10)
    panel.pack(fill='x',pady=(8,12))
    ttk.Label(panel,text='Shares the current validated 8 KiB DX7 bank, '
              'so no new NOR sector is used. The first edit adds the Bass '
              'voices; subsequent edits preserve all others.',
              wraplength=780).pack(anchor='w',pady=(0,7))
    ttk.Label(panel,text='Use the existing DX7 bank readback and Yamaha .syx '
              'import controls above; then choose the Bass slot below.',
              wraplength=780).pack(anchor='w')
    ttk.Label(panel,text='Replace Bass preset:').pack(anchor='w',pady=(8,2))
    tab.b123_target=tk.StringVar(value='')
    combo=ttk.Combobox(panel,textvariable=tab.b123_target,
                       values=[f'{i+1:02d}  {n}' for i,n in enumerate(PRESET_NAMES)],
                       state='readonly',width=42)
    combo.pack(anchor='w',pady=(0,8))
    combo.current(0)
    ttk.Button(panel,text='Prepare selected Bass patch (offline)',
               command=lambda:prepare(tab)).pack(anchor='w',pady=(2,4))
    ttk.Label(panel,text='After preparation, click the existing verified '
              'bank transfer button below. FM811 cannot accept BBS1; '
              'physical writes require FM812 and HOME+SELECT.',
              style='Muted.TLabel',wraplength=780).pack(anchor='w')

def prepare(tab):
    if tab.running:return
    try:
        base=tab.dx7_base_path.get()
        src=tab.dx7_syx_path.get()
        source_index=tab.dx7_source_combo.current()
        target=tab.b123_target.get()
        if not base or not src or source_index<0 or not target:
            raise ValueError('Choose current DX7 base bank, Yamaha source voice and Bass target')
        number=int(target.split()[0])-1
        seed=Path(__file__).with_name('BBOY_Bass10_seed.bin')
        image,manifest=bass.prepare_patch(base,src,source_index,number,seed)
        import bboy_dx7_wire as wire
        wire.inspect_bank(wire.read_bank(image))
        tab.dx7_path.set(str(image))
        tab.dx7_status.set(
            f'BASS PREPARED OFFLINE: preset {number+1:02d} ← '
            f'{manifest["replacement_voice_name"]}. '
            'All 50 DX7 voices and other nine Bass presets preserved. '
            'Use the EXISTING transfer button below when ready.')
        tab.status.set('FM812 Bass bank ready; no hardware operation yet.')
    except Exception as e:
        messagebox.showerror('Bass preparation stopped',str(e))
