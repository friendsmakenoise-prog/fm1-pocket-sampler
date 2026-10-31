#!/usr/bin/env python3
"""Stage BI FM-1_805 first NOR Slot A trial: one-shot, user-confirmed.

This is NOT a sound-swap/playback test. FM805 continues to play embedded A/B/C.
--check: local-only, no MIDI sends, no NOR access.
--provision A --port Felucca: explicit first-time NOR operation, destructive
inside FM805's reserved sound A window ONLY, after physical HOME+SELECT.

CAUTION: BEGIN immediately erases one NOR sector on a virgin slot. If the run
fails mid-transfer, existing Stage BI firmware refuses reuse of non-virgin
space. Do NOT retry; preserve logs and arrange recovery review.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib
import json
import secrets
import sys
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPANION = ROOT / 'companion'
EXPECTED_IDENTITY = 'FM-1_805'
EXPECTED_HELPER_SHA256 = 'd42f8dcf732207d11948ba7972b1bf1c3bfec40ee8db9b79392370917ff12b50'
EXPECTED_AUDIO_SHA256 = '45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6'
EXPECTED_AUDIO_CRC32 = 'd807b786'
SOURCE = Path.home() / 'Documents/FM1 B-Boy/Prepared Samples/A.ulaw'
MANIFEST = SOURCE.with_suffix('.json')
RESULT_DIR = SOURCE.parent / 'StageBI_Readback'
RESULT_NAME = 'FM805_SlotA_45ccea6483b0_NOR_readback.ulaw'


class StopTrial(Exception):
    pass


def stop(reason: str) -> None:
    raise StopTrial(reason)


def require_protocol():
    if str(COMPANION) not in sys.path:
        sys.path.insert(0, str(COMPANION))
    try:
        wire = importlib.import_module('bboy_onecopy_wire')
    except ImportError as e:
        stop('BBX2 wire module not available in companion/: '+str(e))
    if (wire.PFX != b'\x7d\x42\x42\x03' or wire.ACK != 0x60 or
        wire.SLOTS != 'ABC' or wire.CHUNK != 32 or wire.BYTES != 76800 or
        wire.COUNT != 2400 or [wire.CAPS,wire.BEGIN,wire.DATA,wire.VERIFY,
                                wire.COMMIT,wire.READ_BEGIN,wire.READ,wire.READ_END]
        != [0x20,0x21,0x22,0x23,0x24,0x26,0x27,0x28]):
        stop('BBX2 wire contract differs from reviewed FM805 protocol')
    return wire


def verify_source(source: Path, manifest: Path):
    if source.is_symlink() or manifest.is_symlink() or not source.is_file() or not manifest.is_file():
        stop('Prepared A.ulaw/A.json missing, or symlink encountered')
    blob = source.read_bytes()
    actual_sha = hashlib.sha256(blob).hexdigest()
    actual_crc = f'{zlib.crc32(blob)&0xffffffff:08x}'
    if len(blob) != 76800 or actual_sha != EXPECTED_AUDIO_SHA256 or actual_crc != EXPECTED_AUDIO_CRC32:
        stop('Prepared Sample A changed since FIX5; STOP and repeat review, do not provision')
    try:
        info = json.loads(manifest.read_text(encoding='utf-8'))
    except (OSError, UnicodeError, ValueError) as e:
        stop('A.json not readable JSON: '+str(e))
    if not isinstance(info, dict):
        stop('A.json expected an object/dictionary')
    print(f'PASS: prepared Sample A {len(blob):,} bytes | SHA256 {actual_sha} | CRC32 {actual_crc}')
    print('PASS: A.json parses as a JSON object')
    return blob


def helper_and_ports(port: str):
    helper_path = COMPANION / 'bboy_usb.py'
    if not helper_path.is_file() or helper_path.is_symlink():
        stop('Recovered bboy_usb.py helper missing')
    digest = hashlib.sha256(helper_path.read_bytes()).hexdigest()
    if digest != EXPECTED_HELPER_SHA256:
        stop('bboy_usb.py helper changed: '+digest)
    if str(COMPANION) not in sys.path:
        sys.path.insert(0, str(COMPANION))
    usb = importlib.import_module('bboy_usb')
    ports = usb.list_ports()
    print('CoreMIDI inputs:', list(ports.inputs))
    print('CoreMIDI outputs:', list(ports.outputs))
    if port not in ports.inputs or port not in ports.outputs:
        stop('Expected exact paired CoreMIDI port is not visible: '+port)
    identity = usb.probe_identity(port,port,timeout=3.0)
    print('Live identity:',repr(identity))
    if identity != EXPECTED_IDENTITY:
        stop('STOP: wrong firmware identity; required FM-1_805')
    print('PASS: FM-1_805 identity verified')
    return usb._mido()


def exchange(rx, tx, mido, wire, op, nonce, *, index=0, payload=b'', timeout=2.0, retries=0):
    frame = wire.packet(op, 'A', nonce, index, payload)
    for attempt in range(retries+1):
        # Explicitly discard old replies before the first send only.
        if attempt == 0:
            tuple(rx.iter_pending())
        tx.send(mido.Message('sysex', data=frame))
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for reply in rx.iter_pending():
                if getattr(reply,'type',None)!='sysex':
                    continue
                body=bytes(reply.data)
                if body[:5] != wire.PFX + bytes((wire.ACK,)):
                    continue
                with_audio=(op == wire.READ and len(body)==77)
                try:
                    status, audio = wire.parse_ack(body,op=op,slot='A',nonce=nonce,index=index,with_audio=with_audio)
                except ValueError as exc:
                    if 'Stale/wrong-session' in str(exc):
                        continue
                    stop(f'Malformed BBX2 ACK at opcode {op:02x} chunk {index}: {exc}')
                if status not in (wire.STATUSES['ok'],wire.STATUSES['accepted'],wire.STATUSES['verified']):
                    name=next((k.upper() for k,v in wire.STATUSES.items() if v==status),str(status))
                    stop(f'Device {name} at BBX2 opcode 0x{op:02x} chunk {index}. '
                         'If BEGIN was accepted, do not retry this slot.')
                if op == wire.READ and (not with_audio or len(audio)!=32):
                    stop('NOR READ ACK contained no complete 32-byte audio chunk')
                return status, audio
            time.sleep(.006)
        if attempt < retries:
            print(f'ACK lost for {op:02x} chunk {index}; retry same identical packet only',flush=True)
    stop(f'ACK timeout op=0x{op:02x} chunk={index}. STOP; never restart an interrupted NOR transfer.')


def require_status(status, expected, reason):
    if status != expected:
        stop(reason)


def confirm_exact(text: str, exact: str):
    reply=input(text).strip()
    if reply != exact:
        stop('Confirmation not received; operation stopped. If BEGIN occurred, do not retry.')


def target_check():
    if RESULT_DIR.is_symlink():
        stop('StageBI_Readback is a symlink')
    RESULT_DIR.mkdir(parents=True, exist_ok=True)
    if not RESULT_DIR.is_dir():
        stop('Readback destination not a folder')
    target=RESULT_DIR / RESULT_NAME
    report=target.with_suffix('.json')
    if target.exists() or target.is_symlink() or report.exists() or report.is_symlink():
        stop('Readback target already exists; refuse overwrite. No NOR commands sent.')
    # Confirm writable before BEGIN, without altering user data.
    import tempfile
    with tempfile.TemporaryFile(dir=RESULT_DIR):
        pass
    return target,report


def run_live(blob: bytes, wire, port: str):
    mido = helper_and_ports(port)
    target, report = target_check()  # Must pass BEFORE NOR writes.
    print('\nWARNING: physical BEGIN on a virgin slot will ERASE the first 4 KiB sector.')
    print('If interrupted, FM-1_805 will refuse future provisioning until recovery.')
    print('FM-1_805 still plays EMBEDDED factory A/B/C even after this test.')
    confirm_exact('Enter ARM NOR A to acknowledge irreversible one-shot test: ', 'ARM NOR A')
    with mido.open_input(port) as rx, mido.open_output(port) as tx:
        nonce=secrets.randbelow(16384)
        status,_=exchange(rx,tx,mido,wire,wire.CAPS,nonce,retries=0)
        require_status(status,wire.STATUSES['ok'],'BBX2 CAPS not OK; no NOR write')
        print('PASS: fresh live BBX2 CAPS acknowledgement')
        print('\nSTOP the transport and previews; release all keys. Go to HOME screen.')
        print('HOLD physical HOME + SELECT together WHILE entering the next confirmation.')
        confirm_exact('While HOLDING HOME + SELECT, enter BEGIN A: ', 'BEGIN A')
        crc=zlib.crc32(blob)&0xffffffff
        begun=False
        begin_attempted=False
        try:
            begin_attempted=True
            status,_=exchange(rx,tx,mido,wire,wire.BEGIN,nonce,payload=crc.to_bytes(4,'little'),timeout=15.0,retries=0)
            require_status(status,wire.STATUSES['accepted'],'BEGIN not accepted; no audio data transmitted')
            begun=True
            print('BEGIN ACCEPTED: slot was virgin and physical chord accepted. RELEASE HOME + SELECT.')
            print('Writing exactly 2,400 x 32-byte audio chunks. Do not unplug or interrupt.')
            for i in range(wire.COUNT):
                chunk=blob[i*32:(i+1)*32]
                status,_=exchange(rx,tx,mido,wire,wire.DATA,nonce,index=i,payload=chunk,timeout=2.0,retries=2)
                require_status(status,wire.STATUSES['accepted'],f'DATA chunk {i} not accepted')
                if (i+1)%200==0:
                    print(f'UPLOAD A: {i+1}/{wire.COUNT}',flush=True)
            status,_=exchange(rx,tx,mido,wire,wire.VERIFY,nonce,timeout=15.0,retries=0)
            require_status(status,wire.STATUSES['verified'],'Device NOR CRC verification failed')
            print('PASS: FM-1 verified full NOR audio CRC before COMMIT.')
            print('CAUTION: header is not committed yet. Refusing COMMIT leaves slot unusable.')
            confirm_exact('Enter COMMIT A to install verified header and enable readback: ', 'COMMIT A')
            status,_=exchange(rx,tx,mido,wire,wire.COMMIT,nonce,timeout=10.0,retries=0)
            require_status(status,wire.STATUSES['verified'],'COMMIT reply not verified')
            print('PASS: NOR header committed. Reading back all 76,800 bytes.')
            read_nonce=secrets.randbelow(16384)
            status,_=exchange(rx,tx,mido,wire,wire.READ_BEGIN,read_nonce,timeout=10.0,retries=0)
            require_status(status,wire.STATUSES['accepted'],'NOR readback session was not accepted')
            received=bytearray()
            for i in range(wire.COUNT):
                status,chunk=exchange(rx,tx,mido,wire,wire.READ,read_nonce,index=i,timeout=2.0,retries=2)
                require_status(status,wire.STATUSES['accepted'],f'NOR readback chunk {i} failed')
                received.extend(chunk)
                if (i+1)%200==0:
                    print(f'READBACK A: {i+1}/{wire.COUNT}',flush=True)
            status,_=exchange(rx,tx,mido,wire,wire.READ_END,read_nonce,timeout=10.0,retries=0)
            require_status(status,wire.STATUSES['verified'],'NOR stream CRC verification failed')
            result=wire.verify_readback(blob,bytes(received))
            if result['sha256'] != EXPECTED_AUDIO_SHA256 or result['crc32'] != EXPECTED_AUDIO_CRC32:
                stop('Actual NOR readback digest mismatch')
            print('PASS: BYTE-EXACT ACTUAL NOR READBACK',result)
            # Save only AFTER the live byte-exact verification has passed.
            with target.open('xb') as fh:
                fh.write(received)
            payload={'result':'PASS: PHYSICAL NOR BYTE-EXACT READBACK','identity':EXPECTED_IDENTITY,
                     'port':port,'slot':'A','bytes':76800,'sha256':result['sha256'],
                     'crc32':result['crc32'],'readback_file':str(target),
                     'note':'FM-1_805 still uses embedded factory audio for playback.'}
            with report.open('x', encoding='utf-8') as fh:
                json.dump(payload,fh,indent=2)
                fh.write('\n')
            print('SAVED READBACK:',target)
            print('SAVED REPORT:',report)
            print('RESULT: STAGE BI PHYSICAL NOR STORAGE PASS. Audio playback still factory.')
        except BaseException:
            if begin_attempted:
                print('\nCRITICAL STOP: BEGIN was SENT; Slot A may already have been erased/programmed even if its ACK was lost. DO NOT RETRY or ERASE. Preserve output for review.',file=sys.stderr)
            raise


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check',action='store_true',help='local sample/protocol check; no device operations')
    mode.add_argument('--provision',choices=['A'],help='explicit one-time physical NOR test')
    p.add_argument('--port',default='',help='paired CoreMIDI port, e.g. Felucca')
    args=p.parse_args(argv)
    print('STAGE BI FM805 FIRST PHYSICAL NOR SLOT A TRIAL — FIX6')
    try:
        blob=verify_source(SOURCE,MANIFEST)
        wire=require_protocol()
        print('PASS: Stage BI BBX2 wire protocol contract')
        if args.check:
            print('PASS: OFFLINE CHECK; no MIDI, NOR, flash, firmware or project writes.')
            return 0
        if args.provision!='A' or not args.port:
            stop('Physical test requires --provision A --port Felucca')
        run_live(blob,wire,args.port)
        return 0
    except (StopTrial,KeyboardInterrupt,EOFError) as exc:
        print('STOP:',str(exc) or 'Interrupted',file=sys.stderr)
        return 2
    except Exception as exc:
        print('STOP: unexpected error:',repr(exc),file=sys.stderr)
        print('If BEGIN was accepted, DO NOT RESTART. Preserve this full Terminal log.',file=sys.stderr)
        return 2


if __name__=='__main__':
    sys.exit(main())
