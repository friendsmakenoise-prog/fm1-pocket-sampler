#!/usr/bin/env python3
"""Explicit READ-ONLY FM-1 gap backup, for use ONLY after independent hardware approval.

Requires separately audited Stage G firmware installed. Reading the gap (even
if all FF) DOES NOT establish that firmware/app has permission to erase/write.
Never sends MIDI firmware update, flash write, or erase commands.
"""
from __future__ import annotations
import argparse,hashlib,json,time
from pathlib import Path

BASE=0x93000
LENGTH=0x4000
CHUNK=32
COUNT=LENGTH//CHUNK
REQUEST_HEAD=(0x7D,0x42,0x42,0x01,0x05)
RESPONSE_HEAD=(0xF0,0x7D,0x42,0x42,0x01,0x45)

def request(index:int,nonce:int)->tuple[int,...]:
    if not (0<=index<COUNT and 0<=nonce<16384):raise ValueError('range/nonce')
    p=index//8;c=index%8
    return REQUEST_HEAD+(nonce&127,(nonce>>7)&127,p&127,(p>>7)&127,c)

def decode(raw:bytes|list[int],index:int,nonce:int)->bytes:
    p=index//8;c=index%8
    raw=bytes(raw)
    if len(raw)!=79 or tuple(raw[:6])!=RESPONSE_HEAD or raw[-1]!=0xF7:
        raise ValueError('STOP: incompatible or truncated SysEx frame')
    if any(x&0x80 for x in raw[1:-1]):raise ValueError('STOP: invalid SysEx 7-bit payload')
    if (sum(raw[1:78])&127)!=127:raise ValueError('STOP: SysEx checksum mismatch')
    if tuple(raw[6:11])!=(nonce&127,(nonce>>7)&127,p&127,(p>>7)&127,c):
        raise ValueError('STOP: nonce/page/chunk mismatch; stale or wrong device reply')
    if raw[11]!=0 or raw[12]!=1:
        raise ValueError(f'STOP: device read rejected (status={raw[11]}, flash_ok={raw[12]})')
    data=raw[13:77]
    if any(x>15 for x in data):raise ValueError('STOP: invalid nibble in raw gap bytes')
    return bytes((data[i]<<4)|data[i+1] for i in range(0,64,2))

def resolve(items:list[str],choice:str,kind:str)->str:
    if choice in items:return choice
    matches=[x for x in items if choice.lower() in x.lower()]
    if len(matches)!=1:raise ValueError(f'STOP: {kind} MIDI port ambiguous/missing: {choice}; available {items}')
    return matches[0]

def scan(input_port,output_port,timeout:float=1.8,progress=print)->bytes:
    import mido
    out=bytearray()
    for i in range(COUNT):
        nonce=(i*71+103)&0x3FFF
        frame=request(i,nonce)
        # Three tries max. Each answer must match nonce and the complete location.
        found=None
        for attempt in range(3):
            output_port.send(mido.Message('sysex',data=frame))
            stop=time.monotonic()+timeout
            while time.monotonic()<stop:
                for msg in input_port.iter_pending():
                    if msg.type!='sysex':continue
                    b=bytes((0xF0,*msg.data,0xF7))
                    # Ignore unrelated/late MIDI frames; reject malformed replies
                    # claiming this exact protocol, rather than accepting them.
                    if tuple(b[:6])!=RESPONSE_HEAD:continue
                    try: found=decode(b,i,nonce)
                    except ValueError as e:
                        if 'nonce/page/chunk mismatch' in str(e):continue
                        raise
                    break
                if found is not None:break
                time.sleep(0.005)
            if found is not None:break
        if found is None:raise TimeoutError(f'STOP: no correct reply for gap chunk {i}/{COUNT}')
        out.extend(found)
        if i%64==63:progress(f'Read-only backup: {len(out):,} / {LENGTH:,} bytes')
    if len(out)!=LENGTH:raise ValueError('STOP: incomplete backup')
    return bytes(out)

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--list',action='store_true',help='List MIDI input and output ports, no device I/O')
    a.add_argument('--input',help='Exact or unique partial FM-1 MIDI input name')
    a.add_argument('--output',help='Exact or unique partial FM-1 MIDI output name')
    a.add_argument('--backup',type=Path,help='Local .bin file; refuses overwrite')
    a.add_argument('--confirmed-installed-identity',help='Manually verified FM-1 version')
    a.add_argument('--execute-readonly',action='store_true',help='Explicitly arm READ-ONLY 16KiB gap backup')
    x=a.parse_args()
    try:import mido
    except ImportError:raise SystemExit('STOP: mido MIDI Python package missing (no setup attempted).')
    inputs=mido.get_input_names();outputs=mido.get_output_names()
    if x.list:
        print('Input ports:',inputs);print('Output ports:',outputs);return
    if (not x.execute_readonly or x.confirmed_installed_identity!='FM-1_750' or
        not x.input or not x.output or x.backup is None):
        raise SystemExit('STOP: requires --execute-readonly, --confirmed-installed-identity FM-1_750, --input, --output, and --backup')
    dst=x.backup.expanduser().resolve()
    if dst.exists() or dst.with_suffix(dst.suffix+'.json').exists():
        raise SystemExit('STOP: backup/report already exists; will not overwrite')
    ip=resolve(inputs,x.input,'input');op=resolve(outputs,x.output,'output')
    print('READ-ONLY 0x93000..0x97000. This backup does NOT grant storage ownership.')
    with mido.open_input(ip) as rx,mido.open_output(op) as tx:
        content=scan(rx,tx)
    summary={'firmware_confirmed':'FM-1_750', 'physical_begin':f'0x{BASE:05X}',
             'physical_end_exclusive':f'0x{BASE+LENGTH:05X}',
             'bytes':len(content),'sha256':hashlib.sha256(content).hexdigest(),
             'all_ff':all(b==0xFF for b in content),
             'ff_bytes':content.count(0xFF),'zero_bytes':content.count(0),
             'storage_write_authorised_bytes':0,
             'note':'Physical readback only; vendor ownership and M-UPGRADE preservation still unverified.'}
    dst.parent.mkdir(parents=True,exist_ok=True)
    dst.write_bytes(content)
    dst.with_suffix(dst.suffix+'.json').write_text(json.dumps(summary,indent=2)+'\n')
    print('BACKUP SAVED:',dst);print(json.dumps(summary,indent=2))
if __name__=='__main__':main()
