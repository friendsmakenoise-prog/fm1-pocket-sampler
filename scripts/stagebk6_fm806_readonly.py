#!/usr/bin/env python3
"""Stage BK6: FM-1_806 post-update physical NOR readback of Slot A.

Permitted live BBX2 operations: CAPS (0x20), READ_BEGIN (0x26), READ
(0x27), READ_END (0x28). Never initiates uploads, erase, program, commit,
firmware flash, or sample activation. A power cycle must be performed by
and confirmed by the operator; this script cannot independently prove it.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import importlib
import json
import secrets
import sys
import time
import zlib
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
COMPANION=ROOT/'companion'
IDENTITY='FM-1_806'
USB_PIN='d42f8dcf732207d11948ba7972b1bf1c3bfec40ee8db9b79392370917ff12b50'
SOURCE_SHA='45ccea6483b05a8e0237f0c78aa43443a72ae03b6e9a032e9198bad6cfa6e5e6'
SOURCE_CRC='d807b786'
FOLDER=Path.home()/'Documents/FM1 B-Boy/Prepared Samples'
SOURCE=FOLDER/'A.ulaw'
MANIFEST=FOLDER/'A.json'
BI_READBACK=FOLDER/'StageBI_Readback/FM805_SlotA_45ccea6483b0_NOR_readback.ulaw'
OUTPUT=FOLDER/'StageBK6_PostUpdate_Readback'

class StopBK6(Exception):
    pass

def stop(why):
    raise StopBK6(why)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def crc(data):
    return f'{zlib.crc32(data)&0xffffffff:08x}'

def verify_local():
    """Check both independent, exact references without opening MIDI ports."""
    for file in (SOURCE,MANIFEST,BI_READBACK):
        if file.is_symlink() or not file.is_file():
            stop('Missing or symlinked input: '+str(file))
    original=SOURCE.read_bytes()
    previous=BI_READBACK.read_bytes()
    for name,data in (('prepared A.ulaw',original),('prior Stage BI NOR readback',previous)):
        if len(data)!=76800 or sha(data)!=SOURCE_SHA or crc(data)!=SOURCE_CRC:
            stop(name+' is NOT the exact verified Sample A; no device operation')
    if previous!=original:
        stop('Stage BI readback and original audio differ, stopping')
    try:
        metadata=json.loads(MANIFEST.read_text(encoding='utf-8'))
    except (OSError,UnicodeError,ValueError) as exc:
        stop('A.json could not be parsed: '+str(exc))
    if not isinstance(metadata,dict):
        stop('A.json must be a JSON object')
    print('PASS: prepared Sample A and Stage BI PHYSICAL NOR readback are byte-exact equals')
    print('PASS: 76,800 bytes | SHA256',SOURCE_SHA,'| CRC32',SOURCE_CRC)
    print('PASS: A.json valid')
    return original

def load_wire():
    if str(COMPANION) not in sys.path:sys.path.insert(0,str(COMPANION))
    try:
        wire=importlib.import_module('bboy_onecopy_wire')
    except ImportError as exc:
        stop('Missing companion/bboy_onecopy_wire.py: '+str(exc))
    if (wire.PFX!=b'\x7d\x42\x42\x03' or wire.ACK!=0x60 or
        wire.SLOTS!='ABC' or wire.CHUNK!=32 or wire.BYTES!=76800 or
        wire.COUNT!=2400 or
        (wire.CAPS,wire.READ_BEGIN,wire.READ,wire.READ_END)!=(0x20,0x26,0x27,0x28) or
        wire.STATUSES.get('ok')!=0 or wire.STATUSES.get('accepted')!=1 or
        wire.STATUSES.get('verified')!=2):
        stop('BBX2 readback protocol contract changed; halt')
    print('PASS: BBX2 READ-ONLY wire contract pinned')
    return wire

def get_device(port):
    helper=COMPANION/'bboy_usb.py'
    if helper.is_symlink() or not helper.is_file() or sha(helper.read_bytes())!=USB_PIN:
        stop('Recovered USB helper not at verified fingerprint; no MIDI opened')
    if str(COMPANION) not in sys.path:sys.path.insert(0,str(COMPANION))
    usb=importlib.import_module('bboy_usb')
    ports=usb.list_ports()
    print('CoreMIDI inputs:',list(ports.inputs))
    print('CoreMIDI outputs:',list(ports.outputs))
    if port not in ports.inputs or port not in ports.outputs:
        stop('Exact input/output MIDI port not present: '+port)
    identity=usb.probe_identity(port,port,timeout=3.0)
    print('Live identity:',repr(identity))
    if identity!=IDENTITY:
        stop('Wrong firmware identity; expected FM-1_805, no BBX2 command sent')
    return usb._mido()

# This whitelist is the only site from which live BBX2 opcodes can be sent.
def exchange(rx,tx,mido,wire,op,nonce,*,index=0,timeout=2.5):
    if op not in (wire.CAPS,wire.READ_BEGIN,wire.READ,wire.READ_END):
        stop('Forbidden BBX2 opcode in read-only Stage BK6')
    if not (0<=index<wire.COUNT) or (op!=wire.READ and index!=0):
        stop('Invalid BBX2 readback index')
    frame=wire.packet(op,'A',nonce,index)
    # Only the idempotent READ packet may be retried on an ACK loss. The
    # firmware caches exactly the last read chunk for a duplicate request.
    attempts=3 if op==wire.READ else 1
    for attempt in range(attempts):
        if attempt==0:tuple(rx.iter_pending())
        tx.send(mido.Message('sysex',data=frame))
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            for msg in rx.iter_pending():
                if getattr(msg,'type',None)!='sysex':continue
                data=bytes(msg.data)
                if not data.startswith(wire.PFX+bytes((wire.ACK,))):continue
                with_audio=(op==wire.READ and len(data)==77)
                try:
                    status,payload=wire.parse_ack(data,op=op,slot='A',nonce=nonce,index=index,with_audio=with_audio)
                except ValueError as exc:
                    if 'Stale/wrong-session' in str(exc):continue
                    stop(f'Malformed read-only BBX2 response opcode=0x{op:02x} index={index}: {exc}')
                expected=wire.STATUSES['ok'] if op==wire.CAPS else wire.STATUSES['verified'] if op==wire.READ_END else wire.STATUSES['accepted']
                if status!=expected:
                    name=next((name.upper() for name,number in wire.STATUSES.items() if number==status),str(status))
                    stop(f'Device returned {name} for READ-ONLY opcode 0x{op:02x}, chunk {index}')
                if op==wire.READ and (not with_audio or len(payload)!=32):
                    stop('NOR READ returned missing/incomplete audio')
                return payload
            time.sleep(0.006)
        if attempt+1<attempts:
            print(f'READ timeout at chunk {index}; retrying identical read-only request',flush=True)
    stop(f'Read-only ACK timed out opcode 0x{op:02x} chunk {index}. Stop; do not run a write/provision command.')

def read_physical(rx,tx,mido,wire,nonce):
    exchange(rx,tx,mido,wire,wire.CAPS,nonce,timeout=3.0)
    print('PASS: live BBX2 CAPS')
    exchange(rx,tx,mido,wire,wire.READ_BEGIN,nonce,timeout=12.0)
    print('PASS: FM806 BBX2 validated Slot A header and CRC; readback started')
    result=bytearray()
    for i in range(wire.COUNT):
        result.extend(exchange(rx,tx,mido,wire,wire.READ,nonce,index=i))
        if (i+1)%200==0:
            print(f'FM806 POST-UPDATE READBACK A: {i+1}/{wire.COUNT}',flush=True)
    exchange(rx,tx,mido,wire,wire.READ_END,nonce,timeout=10.0)
    print('PASS: firmware-verified NOR readback stream CRC')
    return bytes(result)

def verify_bytes(original,post_reboot):
    if len(post_reboot)!=76800 or post_reboot!=original:
        stop('FM806 POST-UPDATE NOR READBACK MISMATCH. Preserve output and original reference; do not re-provision')
    if sha(post_reboot)!=SOURCE_SHA or crc(post_reboot)!=SOURCE_CRC:
        stop('POST-UPDATE digest mismatch; do not re-provision')
    return {'bytes':len(post_reboot),'sha256':sha(post_reboot),'crc32':crc(post_reboot)}

def save_report(data,result,port):
    if OUTPUT.is_symlink():stop('Output folder is symlink: '+str(OUTPUT))
    OUTPUT.mkdir(parents=True,exist_ok=True)
    if not OUTPUT.is_dir():stop('Output is not a directory')
    suffix=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    name=f'FM806_SlotA_StageBK6_PostUpdate_{suffix}'
    wave=OUTPUT/(name+'.ulaw')
    report=OUTPUT/(name+'.json')
    if wave.exists() or wave.is_symlink() or report.exists() or report.is_symlink():
        stop('Refusing overwrite of Stage BK6 evidence files')
    document={
        'stage':'BK6', 'result':'PASS: FM806 POST-UPDATE PHYSICAL NOR READBACK',
        'device_identity':IDENTITY,'midi_port':port,'slot':'A',
        'trial_context':'Post FM805 -> FM806 firmware update; do not infer raw XIP mapping from BBX2 readback',
        'sample':result,
        'prepared_audio':str(SOURCE),
        'stagebi_verified_readback':str(BI_READBACK),
        'stagebk6_verified_readback':str(wave),
        'checked_utc':datetime.now(timezone.utc).isoformat(),
        'safety':'Read-only BBX2 CAPS/READ_BEGIN/READ/READ_END. No NOR write/erase/commit.',
        'playback':'FM806 custom A was reported to fall back to factory; this BBX2 result does not prove XIP',
    }
    with wave.open('xb') as handle:handle.write(data)
    with report.open('x',encoding='utf-8') as handle:
        json.dump(document,handle,indent=2)
        handle.write('\n')
    print('SAVED STAGE BK6 READBACK:',wave)
    print('SAVED STAGE BK6 REPORT:',report)

def save_failure(message,port):
    """Save only metadata; never dump raw flash bytes on any failed operation."""
    try:
        OUTPUT.mkdir(parents=True,exist_ok=True)
        if OUTPUT.is_symlink():return
        suffix=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        out=OUTPUT/f'BK6_FM806_STOP_{suffix}.json'
        result={
          'stage':'BK6','result':'STOP — NO CONCLUSION ABOUT XIP',
          'device_target':IDENTITY,'midi_port':port,'error':message,
          'classification':classify_error(message),
          'interpretation':'A rejected READ_BEGIN may mean missing/damaged BBF1 header or sample, or transport/firmware status; it is not proof of an erase.',
          'sample_A_expected_sha256':SOURCE_SHA,
          'no_write_or_erase_operations':True,
          'timestamp_utc':datetime.now(timezone.utc).isoformat(),
        }
        with out.open('x',encoding='utf-8') as f:json.dump(result,f,indent=2);f.write('\n')
        print('SAVED BK6 STOP REPORT:',out)
    except Exception as e:print('Could not write BK6 failure report:',str(e),file=sys.stderr)

def classify_error(message):
    if 'READ-ONLY opcode 0x26' in message and any(x in message for x in ('NOT_READY','ERROR','CRC','LOCKED')):
        return 'NOR_READ_BEGIN_REFUSED — COMMITTED SAMPLE NOT VERIFIED'
    if 'READ-ONLY opcode 0x26' in message and 'BUSY' in message:
        return 'DEVICE_BUSY_OR_ACTIVE_SESSION'
    if 'Wrong firmware identity' in message:
        return 'WRONG_FIRMWARE_IDENTITY'
    if 'READ-ONLY opcode 0x27' in message or 'READ-ONLY opcode 0x28' in message:
        return 'NOR_READBACK_INCOMPLETE'
    if 'timed out' in message:
        return 'USB_MIDI_TIMEOUT'
    return 'READ_ONLY_PROBE_STOPPED'

def run(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check',action='store_true',help='offline-only references/protocol check; sends no MIDI')
    mode.add_argument('--verify',action='store_true',help='read physical NOR in currently running FM806')
    parser.add_argument('--port',default='',help='exact, paired MIDI endpoint, e.g. Felucca')
    args=parser.parse_args(argv)
    print('STAGE BK6 — FM-1_806 POST-FIRMWARE-UPDATE SLOT A DIAG; READ ONLY')
    try:
        original=verify_local()
        wire=load_wire()
        if args.check:
            print('PASS: STAGE BK6 OFFLINE CHECK; NO MIDI OR DEVICE OPERATIONS')
            return 0
        if not args.port:stop('--verify requires explicit --port Felucca')
        print('BEFORE VERIFY: keep FM806 running, close Companion and stop all playback/preview.')
        print('No reboot, firmware flash, upload or re-provisioning is needed.')
        mido=get_device(args.port)
        nonce=secrets.randbelow(16384)
        with mido.open_input(args.port) as rx,mido.open_output(args.port) as tx:
            physical=read_physical(rx,tx,mido,wire,nonce)
        result=verify_bytes(original,physical)
        print('PASS: FM806 STILL READS STORED SAMPLE A BYTE-EXACT',result)
        print('NEXT: Since FM806 plays factory A, inspect XIP validation/boot gating—not NOR sample data.')
        save_report(physical,result,args.port)
        print('RESULT: STAGE BK6 FM806 PHYSICAL NOR PERSISTENCE PASS, BUT XIP PATH UNPROVEN.')
        return 0
    except (StopBK6,KeyboardInterrupt,EOFError) as exc:
        message=str(exc) or 'interrupted'
        print('STOP:',message,file=sys.stderr)
        if args.verify and args.port:
            save_failure(message,args.port)
        return 2
    except Exception as exc:
        print('STOP: '+repr(exc),file=sys.stderr)
        if args.verify and args.port:
            save_failure(repr(exc),args.port)
        print('No sample/NOR/firmware write commands exist in this script. Preserve output.',file=sys.stderr)
        return 2

if __name__=='__main__':
    sys.exit(run())
