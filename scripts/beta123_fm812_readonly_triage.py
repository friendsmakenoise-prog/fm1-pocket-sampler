#!/usr/bin/env python3
"""Read-only FM812 field triage: USB identity and physical A/B/C/DX7 bank reads.

No firmware update, no erase, no write commands, no sysex BEGIN/DATA/COMMIT.
Uses the SAME read-only 0x03/0x04 protocol proven on FM811. Each read
completes READ_BEGIN -> READ chunks -> READ_END or returns MISSING.
A MISSING reply means "not recognised as a valid owned bank"; it alone
does NOT prove data was erased: invalid CRC, mount fault or erased NOR
can all produce that result.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
DEFAULT_BACKUP=Path.home()/'Documents/FM1 B-Boy/FM811_PreLean_NOR_Backups/FM811_NOR_20261104T225040644528Z'
EXPECTED={'A':'2696fb8933034962953a8fc309eea8c37f3a6888386c6aa3c1d064c34d4eb53e',
          'B':'5a31df512f2eb42c872e1b1ff1f56ab0260a9e9bb543a01e9447681453bdd134',
          'C':'a2f9407af719bd21e7107421b03ff032059803e72bcfd3e473bea6e316db6399',
          'DX7':'1ba92fc8a97a44a0cf1bb29aafeef7f8f01270c4596117ce58c23a6c417b76d3'}
LENGTH={'A':76800,'B':76800,'C':76800,'DX7':8192}

def sha(data):return hashlib.sha256(data).hexdigest()

def validate_backup(root,slots):
    root=Path(root).expanduser()
    if not root.is_dir() or root.is_symlink():
        raise ValueError('trusted pre-FM812 NOR backup directory unavailable: '+str(root))
    known={}
    for slot in slots:
        path=root/('dx7_bank.bin' if slot=='DX7' else slot+'.ulaw')
        if not path.is_file() or path.is_symlink():
            raise ValueError('verified pre-FM812 backup file missing: '+str(path))
        data=path.read_bytes()
        if len(data)!=LENGTH[slot] or sha(data)!=EXPECTED[slot]:
            raise ValueError('pre-FM812 backup SHA mismatch: '+str(path))
        known[slot]=data
    return known

def diagnose(port,slots,backup=DEFAULT_BACKUP):
    sys.path.insert(0,str(ROOT/'companion'))
    import beta100_sample_swap as sample
    import beta122_dx7_swap as dx7
    import bboy_dx7_wire as dx7wire  # legacy BK11 currently installed on FM812
    swire,usb=sample.modules()
    saved=validate_backup(backup,slots)
    ports=usb.list_ports()
    if port not in ports.inputs or port not in ports.outputs:
        raise ValueError('exact MIDI IN and OUT port not found: '+port)
    identity=usb.probe_identity(port,port,timeout=3.0)
    if identity not in ('FM-1_811','FM-1_812'):
        raise ValueError('unexpected identity '+repr(identity)+' — no reads attempted')
    report={'type':'BBOY-NOR-READONLY-TRIAGE-V1',
            'timestamp_utc':datetime.now(timezone.utc).isoformat(),
            'firmware':identity,'port':port,'hardware_modified':False,
            'write_operations':False,'slots':{}}
    mido=usb._mido()
    for slot in slots:
        print('READ ONLY',slot,'— checking owned-bank readback...',flush=True)
        try:
            with mido.open_input(port) as rx,mido.open_output(port) as tx:
                data=(dx7._read_bank(rx,tx,mido,dx7wire) if slot=='DX7'
                      else sample._read(rx,tx,mido,swire,slot))
            if data is None:
                report['slots'][slot]={'state':'MISSING_OR_INVALID',
                                      'note':'firmware did not recognise bank; erase vs validation fault unresolved'}
                print(slot,'MISSING/INVALID (not proof of erased NOR)',flush=True)
                continue
            same=data==saved[slot]
            report['slots'][slot]={
                'state':'EXACT_BACKUP_MATCH' if same else 'DIFFERENT_VALID_BANK',
                'bytes':len(data),'sha256':sha(data),
                'matches_pre_flash_backup':same}
            print(slot,report['slots'][slot]['state'],
                  len(data),'bytes SHA256',sha(data),flush=True)
        except Exception as exc:
            report['slots'][slot]={'state':'READ_FAILED',
                                  'error':type(exc).__name__+': '+str(exc)}
            print(slot,'READ FAILED:',type(exc).__name__,str(exc),flush=True)
    print(json.dumps(report,indent=2))
    if all(v['state']=='EXACT_BACKUP_MATCH' for v in report['slots'].values()):
        print('ALL REQUESTED BANKS BYTE-EXACT: diagnose boot mounting/audio next; do not rewrite NOR')
        return 0
    if any(v['state']=='READ_FAILED' for v in report['slots'].values()):
        print('NO WRITES PERFORMED. Investigate USB/firmware before restoring any bank')
        return 2
    print('NO WRITES PERFORMED. Some banks missing/different; do not infer erasure without low-level check')
    return 3

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port',default='Felucca')
    p.add_argument('--slot',choices=['A','B','C','DX7','all'],default='A')
    p.add_argument('--backup',type=Path,default=DEFAULT_BACKUP)
    a=p.parse_args()
    try:
        slots=list('ABC')+['DX7'] if a.slot=='all' else [a.slot]
        return diagnose(a.port,slots,a.backup)
    except (ImportError,OSError,RuntimeError,ValueError,KeyboardInterrupt) as exc:
        print('STOP read-only FM812 diagnostic:',exc,file=sys.stderr)
        return 2

if __name__=='__main__':
    raise SystemExit(main())
