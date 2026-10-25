#!/usr/bin/env python3
"""Report exact installed Companion source fingerprints. No modification or I/O to FM-1."""
from __future__ import annotations
import hashlib
from pathlib import Path
import sys
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import importlib.util
SPEC=importlib.util.spec_from_file_location('bboy_companion_783_installer',ROOT/'scripts/install-companion-fm783-projectsync.py')
MOD=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)

TARGET=('bboy_projectsync.py','bboy_projectfile.py','bboy_projectui.py')
APPS=[
    Path.home()/'Applications/B-Boy Companion.app',
    Path('/Applications/B-Boy Companion.app'),
    Path.home()/'Downloads/FM1_BBoy_Companion_v1429/Install B-Boy Companion.app',
]
OUT=ROOT/'hardware/ac791n/build/Companion_FM783_InstalledApp_Audit.txt'


def report_app(app):
    lines=['APP: '+str(app)]
    runtime=app/'Contents/Resources/CompanionRuntime'
    if not runtime.is_dir():
        lines.append('  COMPANION RUNTIME: MISSING / DIFFERENT LAYOUT')
        return lines
    lines.append('  RUNTIME: '+str(runtime))
    for name in TARGET:
        # Never follow symlinks or recurse into unrelated application files.
        files=[runtime/name,runtime/'companion'/name]
        existing=[p for p in files if p.is_file() and not p.is_symlink()]
        if len(existing)!=1:
            lines.append('  '+name+': MISSING / AMBIGUOUS ('+str(len(existing))+')')
            continue
        p=existing[0]
        raw=p.read_bytes()
        blob=MOD.git_blob_sha(raw)
        try:txt=raw.decode('utf-8')
        except UnicodeDecodeError:
            lines.append('  '+name+': NOT UTF-8 SOURCE')
            continue
        lines.extend([
            '  '+name+': '+str(p.relative_to(runtime)),
            '    bytes: '+str(len(raw)),
            '    git_blob_sha1: '+blob,
            '    same_as_repo_legacy_pin: '+str(blob==MOD.PINNED[name]),
            '    mentions_FM-1_783: '+str('FM-1_783' in txt),
            '    mentions_FM-1_778: '+str('FM-1_778' in txt),
            '    has_FX_extension_marker: '+str('FM783_PROJECT_SYNC_EXTENSION_V1' in txt),
        ])
    return lines


def main():
    lines=[
        'FM-1 B-BOY COMPANION — FM-1_783 INSTALLED APP READ-ONLY AUDIT',
        'NO APP WRITES, USB, MIDI, DEVICE TRANSFERS, FLASH OR FIRMWARE ACTIONS.',
        'UTC: '+datetime.now(timezone.utc).isoformat(),
        'Repository: '+str(ROOT),
        'Installed app probe: only known B-Boy Companion app paths; no broad disk search.',
    ]
    for name in TARGET:
        path=ROOT/'companion'/name
        if path.is_file() and not path.is_symlink():
            raw=path.read_bytes()
            lines.append('REPO '+name+': '+MOD.git_blob_sha(raw)+
                         ' (legacy baseline='+str(MOD.git_blob_sha(raw)==MOD.PINNED[name])+')')
        else:lines.append('REPO '+name+': NOT AVAILABLE')
    count=0
    for app in APPS:
        if app.is_dir():
            lines.extend(report_app(app))
            count+=1
    if not count:lines.append('APP NOT FOUND AT THE THREE KNOWN PATHS')
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))
    print('\nUPLOAD:',OUT)

if __name__=='__main__':main()
