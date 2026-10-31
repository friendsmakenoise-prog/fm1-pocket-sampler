#!/usr/bin/env python3
"""Stage BI FIX5: read-only BBX2 CAPS proof for the already verified FM-1_805.

The ONLY BBX2 operation this tool can send is CAPS (0x20).
No BEGIN/DATA/VERIFY/COMMIT/ABORT/READ messages, no firmware, no NOR writes.
Do not infer that a virgin NOR slot is available from a successful CAPS reply.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import sys
import time
import zlib

PROJECT = Path.home()/'Documents/GitHub/fm1-pocket-sampler'
PREPARED = Path.home()/'Documents/FM1 B-Boy/Prepared Samples'
PIN_HELPER = 'd42f8dcf732207d11948ba7972b1bf1c3bfec40ee8db9b79392370917ff12b50'
PIN_AUDIO = '45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6'
PIN_CRC = 'd807b786'
EXPECTED_ID = 'FM-1_805'

class Stop(RuntimeError):
    pass

def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def preflight(repo: Path, folder: Path) -> None:
    if not repo.is_dir() or repo.is_symlink():
        raise Stop('Expected repository missing or symlinked')
    helper=repo/'companion/bboy_usb.py'
    if helper.is_symlink() or not helper.is_file() or digest(helper.read_bytes()) != PIN_HELPER:
        raise Stop('STOP: recovered bboy_usb.py is absent or differs from verified FIX3/FIX4 copy')
    for relative in ('companion/bboy_onecopy_wire.py','scripts/stagebi_provision_test.py'):
        path=repo/relative
        if not path.is_file() or path.is_symlink():
            raise Stop('Missing or symlinked repository module: '+relative)
    audio=folder/'A.ulaw'
    if audio.is_symlink() or not audio.is_file():
        raise Stop('Prepared Sample A missing or symlinked')
    data=audio.read_bytes()
    if len(data)!=76800 or digest(data)!=PIN_AUDIO or f'{zlib.crc32(data)&0xffffffff:08x}'!=PIN_CRC:
        raise Stop('Prepared Sample A differs from the verified FIX1-FIX4 file')
    meta=folder/'A.json'
    if meta.is_symlink() or not meta.is_file():
        raise Stop('A.json missing or symlinked')
    try:
        m=json.loads(meta.read_text(encoding='utf8'))
    except (ValueError, UnicodeError, OSError) as exc:
        raise Stop('Invalid A.json: '+str(exc)) from exc
    if not isinstance(m,(list,dict)):
        raise Stop('A.json top-level format unexpected')
    print('PASS: pinned Companion USB helper and exact prepared 76,800-byte Sample A')
    print('PASS: A.json parses; SHA256 '+PIN_AUDIO+'; CRC32 '+PIN_CRC)

def verify_wire(wire) -> None:
    if (wire.PFX!=b'\x7d\x42\x42\x03' or wire.CAPS != 0x20 or wire.ACK != 0x60 or
        wire.COUNT != 2400 or wire.BYTES != 76800 or wire.SLOTS != 'ABC' or
        wire.STATUSES.get('ok') != 0):
        raise Stop('Unexpected BBX2 wire constants; no MIDI sent')

def caps_exchange(mido, wire, port: str, nonce: int, timeout: float=5.0) -> None:
    """Send ONE CAPS command and accept only a validated matching BG_OK ACK."""
    verify_wire(wire)
    packet=wire.packet(wire.CAPS,'A',nonce)
    if packet[:5]!=wire.PFX+bytes((wire.CAPS,)) or len(packet)!=12:
        raise Stop('CAPS request framing changed; no MIDI sent')
    with mido.open_input(port) as rx, mido.open_output(port) as tx:
        tuple(rx.iter_pending())  # ignore stale pending replies
        tx.send(mido.Message('sysex',data=packet))
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            for msg in rx.iter_pending():
                if getattr(msg,'type',None)!='sysex':
                    continue
                raw=bytes(msg.data)
                if raw[:5]!=wire.PFX+bytes((wire.ACK,)):
                    continue
                try:
                    status,_=wire.parse_ack(raw,op=wire.CAPS,slot='A',nonce=nonce,index=0)
                except ValueError as exc:
                    if 'Stale/wrong-session' in str(exc):
                        continue
                    raise Stop('Malformed BBX2 CAPS reply: '+str(exc)) from exc
                if status!=wire.STATUSES['ok']:
                    raise Stop('BBX2 CAPS refused with status '+str(status))
                print('PASS: LIVE BBX2 CAPS ACK = OK (0x20 / 0x60) on '+repr(port))
                return
            time.sleep(.01)
    raise Stop('No matching BBX2 CAPS reply received; no provisioning occurred')

def run(repo: Path, folder: Path, port: str, caps: bool=False) -> None:
    print('STAGE BI FIX5 — BBX2 CAPS-ONLY GATE (NO NOR/FLASH WRITES)')
    preflight(repo,folder)
    sys.path.insert(0,str(repo/'companion'))
    import bboy_onecopy_wire as wire
    verify_wire(wire)
    if not caps:
        print('LOCAL PASS: no MIDI port opened and no device packets sent.')
        print('To request read-only BBX2 CAPS: --caps-only --port '+repr(port))
        return
    import mido
    import bboy_usb
    inputs=list(mido.get_input_names());outputs=list(mido.get_output_names())
    print('CoreMIDI INPUTS:',repr(inputs))
    print('CoreMIDI OUTPUTS:',repr(outputs))
    if port not in inputs or port not in outputs:
        raise Stop('Exact input/output port missing: '+repr(port))
    available=bboy_usb.list_ports()
    if port not in available.inputs or port not in available.outputs:
        raise Stop('Companion helper cannot see exact MIDI pair '+repr(port))
    identity=bboy_usb.probe_identity(port,port,timeout=3.0)
    print('Live identity:',repr(identity))
    if identity!=EXPECTED_ID:
        raise Stop('Wrong device identity; BBX2 CAPS not sent')
    caps_exchange(mido,wire,port,secrets.randbelow(16384),timeout=5.0)
    print('RESULT: DEVICE BBX2 SERVICE CONFIRMED; sample NOR NOT read/erased/programmed.')
    print('HOLD: a CAPS pass does NOT establish virgin-slot status or authorise a physical write.')

def main() -> int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--caps-only',action='store_true',help='Sends one non-destructive BBX2 CAPS request after exact live identity match')
    p.add_argument('--port',default='Felucca',help='Exact MIDI port from the passed FIX4 probe')
    a=p.parse_args()
    try:
        run(PROJECT,PREPARED,a.port,a.caps_only)
        return 0
    except Exception as exc:
        print('STOP:',exc,file=sys.stderr)
        print('No NOR flash, sample transfer, project changes or firmware installation initiated.',file=sys.stderr)
        return 2
if __name__=='__main__':
    raise SystemExit(main())
