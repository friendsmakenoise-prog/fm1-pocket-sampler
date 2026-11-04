#!/usr/bin/env python3
"""Read-only FM811 snapshot: A/B/C and installed DX7 NOR bank, twice each.

Run while the working FM811 is installed, before any future FM812 flash.
This script NEVER sends BEGIN, DATA, COMMIT, ERASE, nor calls a firmware updater.
Only calls the existing host clients' READ_BEGIN/READ/READ_END operations.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = Path.home() / 'Documents/FM1 B-Boy/FM811_PreLean_NOR_Backups'


def need(ok, reason):
    if not ok:
        raise RuntimeError('STOP NOR backup: ' + reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(port, output_root=DEFAULT):
    sys.path.insert(0, str(ROOT / 'companion'))
    import beta100_sample_swap as sample
    import beta122_dx7_swap as dx7
    import bboy_dx7_wire as wire
    s_wire, usb = sample.modules()
    ports = usb.list_ports()
    need(port and port in ports.inputs and port in ports.outputs,
         'FM-1 MIDI input/output port must match')
    identity = usb.probe_identity(port, port, timeout=3.0)
    need(identity == 'FM-1_811', 'backup must be from working FM-1_811, got '+repr(identity))
    mido = usb._mido()
    data = {}
    with mido.open_input(port) as rx, mido.open_output(port) as tx:
        for slot in 'ABC':
            print('Reading sample '+slot+' twice (read-only)...', flush=True)
            first = sample._read(rx,tx,mido,s_wire,slot)
            second = sample._read(rx,tx,mido,s_wire,slot)
            need(first is not None and first == second and len(first) == 76800,
                 'invalid/missing physical sample '+slot+' or inconsistent reads')
            data[slot+'.ulaw'] = first
        print('Reading installed DX7 bank twice (read-only)...', flush=True)
        first = dx7._read_bank(rx,tx,mido,wire)
        second = dx7._read_bank(rx,tx,mido,wire)
        need(first is not None and first == second and len(first) == 8192,
             'missing/invalid physical DX7 bank or inconsistent reads')
        wire.inspect_bank(first)
        data['dx7_bank.bin'] = first
    root = Path(output_root).expanduser()
    need(not root.is_symlink(), 'backup directory is a symlink')
    root.mkdir(parents=True, exist_ok=True)
    folder = root / ('FM811_NOR_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    need(not folder.exists(), 'snapshot destination already exists')
    temp = Path(tempfile.mkdtemp(prefix='.fm811-nor-', dir=root))
    try:
        manifest = {
            'schema': 'BBOY-FM811-PRELEAN-NOR-BACKUP-V1',
            'firmware': identity,
            'read_only': True,
            'physical_double_read_verified': True,
            'device_modified': False,
            'content': {name: {'sha256': sha(raw), 'bytes':len(raw)}
                        for name,raw in sorted(data.items())},
            'warning': 'Firmware rollback does not restore user NOR data',
        }
        for name,raw in data.items():
            dst = temp / name
            with dst.open('xb') as f:
                f.write(raw)
                f.flush()
                os.fsync(f.fileno())
            need(dst.read_bytes() == raw, 'saved snapshot mismatch for '+name)
        with (temp / 'manifest.json').open('x') as f:
            json.dump(manifest,f,indent=2)
            f.write('\n')
        os.rename(temp,folder)
    finally:
        if temp.exists():
            shutil.rmtree(temp,ignore_errors=True)
    return folder,manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',default='Felucca')
    parser.add_argument('--output-root',type=Path,default=DEFAULT)
    args = parser.parse_args(argv)
    try:
        folder,manifest = snapshot(args.port,args.output_root)
        print('PASS: Double-read NOR backup complete',folder)
        for name,row in manifest['content'].items():
            print(name,row['bytes'],'bytes',row['sha256'])
        print('NO DEVICE WRITE, NO FIRMWARE FLASH')
        return 0
    except (OSError,ValueError,RuntimeError,ImportError,KeyboardInterrupt) as exc:
        print('STOP NOR backup:',exc,file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
