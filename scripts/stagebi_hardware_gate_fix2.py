#!/usr/bin/env python3
"""Stage BI FM-1_805 physical-trial HOST-ONLY review gate.

Absolutely no MIDI sends or flash writes. Only filesystem reads and optional
MIDI port enumeration. This is not authorisation to provision NOR.
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, json, os, sys, zlib
from pathlib import Path

EXPECTED_LEN = 76800
EXPECTED_SHA = '45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6'
EXPECTED_CRC = 'd807b786'

def check(folder: Path, repo: Path, *, list_ports=False, out=print) -> bool:
    out('Stage BI FM-1_805 HOST GATE FIX2 — READ ONLY; ZERO MIDI SENDS')
    folder = folder.expanduser().resolve()
    repo = repo.expanduser().resolve()
    out('Repository: ' + str(repo))
    out('Prepared folder: ' + str(folder))
    problems = []
    if not (repo/'scripts/stagebi_provision_test.py').is_file():
        problems.append('Missing original Stage BI uploader — STOP')
    if not (repo/'companion/bboy_onecopy_wire.py').is_file():
        problems.append('Missing BBX2 wire module — STOP')
    f = folder/'A.ulaw'
    if not f.is_file():
        problems.append('Prepared A.ulaw missing — STOP')
    else:
        blob=f.read_bytes()
        digest=hashlib.sha256(blob).hexdigest()
        crc=f'{zlib.crc32(blob)&0xffffffff:08x}'
        out(f'Audio: {len(blob):,} bytes | SHA256 {digest} | CRC32 {crc}')
        if len(blob)!=EXPECTED_LEN or digest!=EXPECTED_SHA or crc!=EXPECTED_CRC:
            problems.append('Prepared audio differs from the previously validated Slot A — STOP')
    metadata=folder/'A.json'
    if not metadata.is_file():
        problems.append('A.json missing — STOP')
    else:
        try:
            obj=json.loads(metadata.read_text(encoding='utf-8'))
            if not isinstance(obj,(list,dict)):
                raise ValueError('top-level JSON must be object/array')
            out('PASS: A.json parses')
        except (OSError,ValueError,UnicodeError) as e:
            problems.append(f'A.json not readable/valid — STOP: {e}')
    # Stage BI live provisioning depends on a helper absent in the mainline
    # Github snapshot; prior FIX1 uploader may have installed it on the Mac.
    paths = [repo/'scripts/bboy_usb.py',repo/'companion/bboy_usb.py']
    found = [p for p in paths if p.is_file()]
    if found:
        out('PASS: Local bboy_usb helper found: '+str(found[0]))
    else:
        problems.append('bboy_usb.py helper not found in scripts/ or companion/ — STOP; inspect previous Host Uploader FIX1')
    if list_ports:
        try:
            import mido
            out('MIDI inputs (enumeration only): '+repr(mido.get_input_names()))
            out('MIDI outputs (enumeration only): '+repr(mido.get_output_names()))
        except Exception as e:
            problems.append('Cannot enumerate MIDI ports: '+repr(e))
    out('Device operations: NONE. Factory A/B/C and SAVE/LOAD must be tested manually.')
    if problems:
        for err in problems:out('STOP: '+err)
        out('RESULT: HOST GATE NOT YET CLEARED. NO HARDWARE WRITES.')
        return False
    out('RESULT: HOST FILES READY FOR REVIEW ONLY.')
    out('NOT AUTHORISED: Physical NOR write awaits manual playback/SAVE/LOAD checks,')
    out('device identity confirmation, empty-slot protection and uploader review.')
    return True

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo',type=Path,default=Path.home()/'Documents/GitHub/fm1-pocket-sampler')
    p.add_argument('--folder',type=Path,default=Path.home()/'Documents/FM1 B-Boy/Prepared Samples')
    p.add_argument('--list-ports',action='store_true',help='Enumerate MIDI names only, never open/send')
    a=p.parse_args()
    sys.exit(0 if check(a.folder,a.repo,list_ports=a.list_ports) else 2)

if __name__=='__main__':main()
