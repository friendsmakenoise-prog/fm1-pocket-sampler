#!/usr/bin/env python3
"""Snapshot the NOW-WORKING FM812 NOR A/B/C and DX7+Bass, read-only.

All four active NOR banks are downloaded TWICE and checked for byte-for-byte
agreement before writing a new, timestamped archive on the Mac. The DX7
reader's historic legacy-BK11 validator is replaced *locally*, in memory,
with the FM812-aware BK11/BBS1 validator; the proven physical READ protocol
remains unchanged. No MIDi BEGIN, DATA, VERIFY or COMMIT is sent.
This script will also accept a legacy DX7-only BK11 bank, recording Bass=0,
so a falsely assumed BBS1 upload cannot be described as successful.
"""
from __future__ import annotations
import argparse
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[1]
DEFAULT=Path.home()/'Documents/FM1 B-Boy/FM812_PostRestore_NOR_Backups'
SAMPLE_BYTES=76800
DX7_BYTES=8192

def need(condition,message):
    if not condition:raise RuntimeError('STOP FM812 post-restore snapshot: '+message)
def sha(raw):return hashlib.sha256(raw).hexdigest()

def snapshot(port='Felucca',output_root=DEFAULT):
    sys.path.insert(0,str(ROOT/'companion'))
    import beta100_sample_swap as sample
    import beta122_dx7_swap as dx7
    import bboy_dx7_wire as legacy_wire
    import bboy_beta123_bass_bank as combined
    swire,usb=sample.modules()
    ports=usb.list_ports()
    need(port in ports.inputs and port in ports.outputs,
         'device must appear as the same selected MIDI IN/OUT port')
    identity=usb.probe_identity(port,port,timeout=3.0)
    need(identity=='FM-1_812',
         'this backup is only for physical FM-1_812; found '+repr(identity))
    # The legacy 0x04 codec is unchanged; substitute only the bank
    # validator so that the 1,600-byte BBS1 trailer is accepted.
    wire=SimpleNamespace(**{name:getattr(legacy_wire,name)
                             for name in dir(legacy_wire)
                             if not name.startswith('__')})
    wire.inspect_bank=combined.inspect_bank
    mido=usb._mido()
    banks={}
    with mido.open_input(port) as rx,mido.open_output(port) as tx:
        for slot in 'ABC':
            print('Reading current FM812 Sample',slot,'twice (read-only)...',flush=True)
            first=sample._read(rx,tx,mido,swire,slot)
            second=sample._read(rx,tx,mido,swire,slot)
            need(first is not None and second is not None and
                 len(first)==SAMPLE_BYTES and first==second,
                 'invalid or inconsistent physical '+slot+' sample bank')
            banks[slot+'.ulaw']=first
        print('Reading FM812 DX7/Bass bank twice (read-only)...',flush=True)
        first=dx7._read_bank(rx,tx,mido,wire)
        second=dx7._read_bank(rx,tx,mido,wire)
        need(first is not None and second is not None and
             len(first)==DX7_BYTES and first==second,
             'invalid or inconsistent physical DX7/Bass bank')
        layout=combined.inspect_bank(first)
        banks['dx7_bass_bank.bin']=first
    root=Path(output_root).expanduser()
    need(not root.is_symlink(),'backup root must not be symlinked')
    root.mkdir(parents=True,exist_ok=True)
    directory=root/('FM812_NOR_'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    need(not directory.exists() and not directory.is_symlink(),
         'new timestamped backup destination already exists')
    temp=Path(tempfile.mkdtemp(prefix='.fm812-snapshot-',dir=root))
    try:
        manifest={
            'schema':'BBOY-FM812-POSTRESTORE-NOR-BACKUP-V1',
            'firmware':identity,'read_only':True,
            'physical_double_read_verified':True,'device_modified':False,
            'samples_may_differ_from_pre_fm812_backups':True,
            'dx7_format':layout['format'],'dx7_voices':layout['dx7_voices'],
            'bass_voices':layout['bass_voices'],
            'content':{name:{'bytes':len(data),'sha256':sha(data)}
                       for name,data in sorted(banks.items())},
            'warning':'A future M-UPGRADE flash may erase NOR; save this whole folder off-device',
        }
        for name,data in banks.items():
            target=temp/name
            with target.open('xb') as handle:
                handle.write(data)
                handle.flush()
                os.fsync(handle.fileno())
            need(target.read_bytes()==data,'saved copy differs: '+name)
        with (temp/'manifest.json').open('x',encoding='utf-8') as handle:
            json.dump(manifest,handle,indent=2)
            handle.write('\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.rename(temp,directory)
    finally:
        if temp.exists():shutil.rmtree(temp,ignore_errors=True)
    print('PASS: FM812 physical double-read sound snapshot:',directory)
    for name,meta in manifest['content'].items():
        print(name,meta['bytes'],'bytes',meta['sha256'])
    print('DX7:',layout['dx7_voices'],'voices; Bass:',layout['bass_voices'],
          'voices; bank:',layout['format'])
    if layout['bass_voices']==0:
        print('NOTICE: a valid LEGACY DX7 bank is installed; Bass extension not yet present')
    print('NO DEVICE WRITE, NO FIRMWARE FLASH')
    return directory,manifest

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',default='Felucca')
    parser.add_argument('--output-root',type=Path,default=DEFAULT)
    a=parser.parse_args(argv)
    try:
        snapshot(a.port,a.output_root)
        return 0
    except (RuntimeError,OSError,ValueError,ImportError,KeyboardInterrupt) as e:
        print('STOP FM812 snapshot:',e,file=sys.stderr)
        return 1

if __name__=='__main__':
    raise SystemExit(main())
