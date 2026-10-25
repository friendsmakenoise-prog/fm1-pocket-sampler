#!/usr/bin/env python3
"""Pinned, source-only Companion FM-1_783 project-sync compatibility update.

--check: read-only Git-blob pin, change-anchor and Python syntax validation.
--apply: creates backups and atomically updates the three pinned Python files.
Does not modify .app bundles or talk to FM-1, USB, MIDI, firmware, or flash.
"""
from __future__ import annotations
import argparse
import hashlib
import os
from pathlib import Path
import py_compile
import tempfile
import shutil
import sys

REPO = Path(__file__).resolve().parents[1]
PINNED = {
    'bboy_projectsync.py': '2a8e09f6642f4150e9ad4b165116071ae1c14ce8',
    'bboy_projectfile.py': '0752d2f9bef13a440aaedff99491d4c674b1127d',
    'bboy_projectui.py': '4513b9e0f75324cde04befd37cd2df8e3ead8ce9',
}
MARKER = '# FM783_PROJECT_SYNC_EXTENSION_V1'


def git_blob_sha(raw: bytes) -> str:
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def substitute(source: str, old: str, new: str, name: str) -> str:
    n = source.count(old)
    if n != 1:
        raise ValueError('STOP: ' + name + ': expected one source anchor, found ' + str(n) + ': ' + repr(old[:65]))
    return source.replace(old, new, 1)


def patch_sync(s: str) -> str:
    s = substitute(s, 'import zlib\n', 'import zlib\nimport bboy_fxproject_783 as fx783  ' + MARKER + '\n', 'sync import')
    s = substitute(s, "SUPPORTED=('FM-1_751','FM-1_752')", "SUPPORTED=fx783.SUPPORTED_FIRMWARE", 'sync supported')
    s = substitute(s, "if identity not in SUPPORTED:raise RuntimeError(f'STOP: needs FM-1_751 or audited FM-1_752; unit says {identity}')",
                   "if identity not in SUPPORTED:raise RuntimeError(f'STOP: FM-1_783 FX sync or compatible legacy firmware required; unit says {identity}')", 'sync identity')
    s = substitute(s,
        "    return {'generation':gen,'bank_sha256':stored.hex(),'length':len(data),\n            'sections':tags,'sha256':hashlib.sha256(data).hexdigest()}",
        "    fx=fx783.inspect_record(data,tags)\n"
        "    return {'generation':gen,'bank_sha256':stored.hex(),'length':len(data),\n"
        "            'sections':tags,'sha256':hashlib.sha256(data).hexdigest(),**fx}", 'sync parse')
    s = substitute(s,
        "    if len(info['sections'])==8 and fw!='FM-1_752':\n"
        "        raise ValueError('8-section musical projects require firmware FM-1_752; current firmware only supports legacy 7-section projects')",
        "    fx783.validate_target(fw,info)  # Must fail before USB BEGIN", 'sync upload guard')
    # Enforce inbound identity/format match before the UI archives the project.
    s = substitute(s,
        "    with m.open_input(input_name) as rx,m.open_output(output_name) as tx:\n"
        "        tuple(rx.iter_pending());return _read(rx,tx,progress)",
        "    with m.open_input(input_name) as rx,m.open_output(output_name) as tx:\n"
        "        tuple(rx.iter_pending())\n"
        "        rec,bank=_read(rx,tx,progress)\n"
        "        fx783.validate_target(fw,parse_bbp1(rec,bank))\n"
        "        return rec,bank", 'sync inbound compatibility')
    return s


def patch_file(s: str) -> str:
    s = substitute(s,
        "              'desktop_extensions':{'fx_schema':1,'effects':[]},",
        "              'desktop_extensions':{'fx_schema':1,'effects':[]},\n"
        "              'fx_snapshot':{'in_bbp1':meta['fx_included'],'section_bytes':meta['fx_section_bytes']},  " + MARKER,
        'project manifest')
    s = substitute(s, "        meta=sync.parse_bbp1(record)\n        if (manifest.get('format')",
        "        meta=sync.parse_bbp1(record)\n"
        "        stamped=manifest.get('fx_snapshot')\n"
        "        if stamped is not None and (not isinstance(stamped,dict) or\n"
        "             stamped.get('in_bbp1') is not meta['fx_included'] or\n"
        "             stamped.get('section_bytes') != meta['fx_section_bytes']):\n"
        "            raise ValueError('Project FX manifest disagrees with authenticated BBP1 record')\n"
        "        if (manifest.get('format')", 'project open integrity')
    return s


def patch_ui(s: str) -> str:
    s = substitute(s, "import bboy_projectfile as projects\n", "import bboy_projectfile as projects\nimport bboy_fxproject_783 as fx783  " + MARKER + "\n", 'ui import')
    s = substitute(s,
        "USB Project Sync: FM-1_751 legacy projects or FM-1_752 complete ARP projects; Stage G 750 cannot sync.",
        "Project Sync: FM-1_783 FX-complete, FM-1_752 ARP legacy or FM-1_751 legacy (bank match required).", 'ui status')
    s = substitute(s,
        "On FM-1: STOP the transport, release the keys, HOME → tap REC to create a RAM snapshot.\\n",
        "On FM-1_783: STOP transport, release keys, HOME → tap SAVE to capture a RAM snapshot.\\n",
        'ui snapshot instruction')
    s = substitute(s,
        "'After Send, the project is immediately recalled into RAM. Power-off still loses on-device changes.\\n'",
        "'Older FM-1_751/752 units use HOME → tap REC instead. FX-complete projects need FM-1_783.\\n'\n"
        "                             'After Send, the project is immediately recalled into RAM. Power-off still loses on-device changes.\\n'",
        'ui legacy help')
    s = substitute(s, "Ports refreshed; select FM-1_751 or FM-1_752.",
                   "Ports refreshed; select FM-1_783 or compatible legacy FM-1 MIDI ports.", 'ui refresh')
    s = substitute(s,
        "                manifest=projects.save_file(dst,rec,bank)\n"
        "                details=' (verified prepared bank embedded)' if manifest['embedded_bank'] else ' (song only; bank not located)'\n"
        "                self.queue.put(('success','Saved: '+str(dst)+details))",
        "                manifest=projects.save_file(dst,rec,bank)\n"
        "                meta=sync.parse_bbp1(rec)\n"
        "                details=' (verified prepared bank embedded)' if manifest['embedded_bank'] else ' (song only; bank not located)'\n"
        "                self.queue.put(('success','Saved: '+str(dst)+details+' · '+fx783.summary(meta)))", 'ui save')
    s = substitute(s,
        "            self.selected.set(f'{self.current_path.name} · {len(record)} B · bank {meta[\"bank_sha256\"][:12]}…')",
        "            details=sync.parse_bbp1(record)\n"
        "            self.selected.set(f'{self.current_path.name} · {len(record)} B · bank {meta[\"bank_sha256\"][:12]}… · {fx783.summary(details)}')",
        'ui open')
    return s


TRANSFORMS = {'bboy_projectsync.py':patch_sync, 'bboy_projectfile.py':patch_file,
              'bboy_projectui.py':patch_ui}


def prepare(companion: Path) -> tuple[dict, dict]:
    changes = {}
    originals = {}
    for name, sha in PINNED.items():
        path = companion / name
        if path.is_symlink() or not path.is_file():
            raise ValueError('STOP: missing or symlinked Companion source: '+str(path))
        raw=path.read_bytes()
        if MARKER.encode() in raw:
            raise ValueError('STOP: project-sync source is already patched or partially patched: '+name)
        if git_blob_sha(raw) != sha:
            raise ValueError('STOP: Companion source differs from pinned repository version: '+name+
                             ' (no files modified; supply that source for a merge)')
        next_text = TRANSFORMS[name](raw.decode('utf-8'))
        compile(next_text,str(path),'exec')
        changes[path]=next_text.encode('utf-8')
        originals[path]=raw
    helper=companion/'bboy_fxproject_783.py'
    if not helper.is_file() or MARKER.encode() in helper.read_bytes():
        # Marker is only for patched originals, not the new helper module.
        raise ValueError('STOP: missing/modified FX-compatibility helper')
    compile(helper.read_text(), str(helper), 'exec')
    return changes, originals


def apply(changes: dict, originals: dict, companion: Path) -> None:
    backup=companion/'fm783_projectsync_backup'
    backup.mkdir(exist_ok=True)
    # Create all backups and validate all live source fingerprints BEFORE any write.
    for path,old in originals.items():
        out=backup/(path.name+'.'+git_blob_sha(old)[:12]+'.bak')
        if out.exists() and out.read_bytes()!=old:
            raise ValueError('STOP: backup already exists with different contents: '+str(out))
        if not out.exists():out.write_bytes(old)
    for path,old in originals.items():
        if path.read_bytes()!=old:raise ValueError('STOP: source changed during verification: '+str(path))
    done=[]
    try:
        for path,payload in changes.items():
            fd,tmp=tempfile.mkstemp(prefix='.'+path.name+'.fm783-',dir=path.parent)
            try:
                with os.fdopen(fd,'wb') as file:file.write(payload)
                os.replace(tmp,path)
                done.append(path)
            finally:
                if os.path.exists(tmp):os.unlink(tmp)
    except Exception:
        for path in reversed(done):path.write_bytes(originals[path])
        raise


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true',help='Verify source, syntax and patch; no files modified')
    parser.add_argument('--apply',action='store_true',help='Backup then modify repository Companion source')
    parser.add_argument('--root',type=Path,default=REPO,help='Repository root containing companion/ (not .app)')
    args=parser.parse_args()
    if args.check == args.apply:parser.error('Choose exactly one of --check or --apply')
    companion=args.root.expanduser().resolve()/'companion'
    changes,originals=prepare(companion)
    if args.apply:
        apply(changes,originals,companion)
        print('SOURCE UPDATED:',companion)
        print('Backups:',companion/'fm783_projectsync_backup')
        print('NOTE: This does not automatically rebuild or modify an installed macOS .app.')
    else:print('PINNED COMPANION FM-1_783 PATCH: READ-ONLY SOURCE/SYNTAX CHECK PASS')
    for path,data in changes.items():print(path.name,len(data),'bytes')
    print('USB and firmware untouched. No project archive was created, changed or sent.')

if __name__=='__main__':
    try:main()
    except (ValueError,OSError,UnicodeError) as exc:raise SystemExit(str(exc))
