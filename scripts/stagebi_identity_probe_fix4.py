#!/usr/bin/env python3
"""FM-1_805 Stage BI FIX4: read-only MIDI identity handshake ONLY.

No sample transfers, no NOR, no firmware updates, no save/load commands.
Default status checks filenames/hashes/port names, but sends ZERO MIDI.
--probe delegates solely to the *already installed*, exact-pinned Companion
bboy_usb.probe_identity implementation for a single identity-only query.
"""
from __future__ import annotations
import argparse
import ast
import hashlib
import json
from pathlib import Path
import sys
import zlib

REPO = Path.home()/'Documents/GitHub/fm1-pocket-sampler'
PREP = Path.home()/'Documents/FM1 B-Boy/Prepared Samples'
HELPER_SHA='d42f8dcf732207d11948ba7972b1bf1c3bfec40ee8db9b79392370917ff12b50'
SAMPLE_SHA='45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6'
SAMPLE_CRC='d807b786'
IDENTITY='FM-1_805'

class Stop(RuntimeError):
    pass

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def inspect_files(repo: Path, prepared: Path) -> None:
    for name in ('scripts/stagebi_provision_test.py','companion/bboy_onecopy_wire.py'):
        if not (repo/name).is_file():
            raise Stop('Missing existing Stage BI project module: '+name)
    helper=repo/'companion/bboy_usb.py'
    if helper.is_symlink() or not helper.is_file():
        raise Stop('Expected recovered USB helper missing or symlinked: '+str(helper))
    raw=helper.read_bytes()
    digest=sha(raw)
    if digest!=HELPER_SHA:
        raise Stop('USB helper differs from the recovered, previously verified Companion copy; no MIDI sent. SHA '+digest)
    tree=ast.parse(raw,filename=str(helper))
    functions={n.name for n in tree.body if isinstance(n,ast.FunctionDef)}
    if not {'probe_identity','list_ports','_mido'}.issubset(functions):
        raise Stop('Recovered USB helper lacks its expected identity/port interface')
    audio=prepared/'A.ulaw'
    if audio.is_symlink() or not audio.is_file():
        raise Stop('Prepared Sample A missing or symlinked')
    blob=audio.read_bytes()
    crc=f'{zlib.crc32(blob)&0xffffffff:08x}'
    if len(blob)!=76800 or sha(blob)!=SAMPLE_SHA or crc!=SAMPLE_CRC:
        raise Stop('Sample A differs from the proven preflight; NO DEVICE OPERATIONS')
    metadata=prepared/'A.json'
    if metadata.is_symlink():
        raise Stop('Prepared A.json is a symlink')
    data=json.loads(metadata.read_text(encoding='utf-8'))
    if not isinstance(data,(dict,list)):
        raise Stop('A.json structure unexpected')
    print('PASS: recovered USB helper pinned SHA256 '+digest)
    print('PASS: prepared A.ulaw (76,800 bytes) SHA256 '+SAMPLE_SHA+' CRC32 '+SAMPLE_CRC)
    print('PASS: A.json parses')

def midi_ports():
    import mido
    return list(mido.get_input_names()),list(mido.get_output_names())

def load_helper(repo:Path):
    # Import only after exact SHA verification. No uploader is imported.
    sys.path.insert(0,str(repo/'companion'))
    import bboy_usb
    return bboy_usb

def run(repo: Path, prepared: Path, port: str, probe: bool=False) -> bool:
    print('STAGE BI FIX4 — READ-ONLY FM805 IDENTITY GATE')
    inspect_files(repo,prepared)
    inputs,outputs=midi_ports()
    print('CoreMIDI inputs:',repr(inputs))
    print('CoreMIDI outputs:',repr(outputs))
    if port not in inputs or port not in outputs:
        raise Stop('Selected exact MIDI port '+repr(port)+' not present as input and output; NO SEND')
    print('PASS: exact paired MIDI port '+repr(port)+' is visible')
    if not probe:
        print('STATUS-ONLY PASS: ZERO MIDI sends. To send an identity-only request, run --probe --port '+repr(port))
        return True
    helper=load_helper(repo)
    available=helper.list_ports()
    if port not in available.inputs or port not in available.outputs:
        raise Stop('Companion USB helper does not see the requested pair; NO SEND')
    print('Identity-only probe selected. No sample, firmware, project or NOR commands are in this script.', flush=True)
    try:
        identity=helper.probe_identity(port,port,timeout=3.0)
    except Exception as exc:
        raise Stop('No verified FM-1_805 identity reply: '+str(exc)) from exc
    print('Device identity reply:',repr(identity))
    if identity!=IDENTITY:
        raise Stop('Connected port is NOT confirmed as FM-1_805; no provisioning authorised')
    print('PASS: LIVE FM-1_805 IDENTITY VERIFIED over '+repr(port))
    print('HOLD: physical factory A/B/C playback and standalone SAVE/LOAD confirmations still required.')
    print('NOR WRITES: NOT AUTHORISED. Script cannot upload audio.')
    return True

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--port',default='Felucca',help='Exact MIDI input/output name; FIX3 reported Felucca')
    p.add_argument('--probe',action='store_true',help='Opt into ONE read-only identity handshake using pinned existing Companion helper')
    a=p.parse_args()
    try:
        return 0 if run(REPO,PREP,a.port,a.probe) else 2
    except Exception as exc:
        print('STOP:',exc,file=sys.stderr)
        print('No provisioning, erase, commit or sample transfer was initiated.',file=sys.stderr)
        return 2
if __name__=='__main__':
    raise SystemExit(main())
