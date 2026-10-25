#!/usr/bin/env python3
"""FM-1 B-Boy Stage M: authenticated, read-only USB-MIDI full-flash backup.

ONLY compatible with separately audited/installed Stage M FM-1_784 diagnostic.
Does NOT install firmware or send any NOR erase/program or OTA commands.
DO NOT send full-flash dumps to anyone; they contain private/project/device data.
"""
from __future__ import annotations
import argparse,hashlib,os,secrets,sys,time
from pathlib import Path

SIZE=1_048_576
CHUNK=32
PAGE_CHUNKS=8
COUNT=SIZE//CHUNK
REQ=(0x7d,0x42,0x42,0x01,0x06)
RESP=(0xf0,0x7d,0x42,0x42,0x01,0x46)

class ReadFailure(RuntimeError):pass

def frame_request(index:int,nonce:int)->tuple[int,...]:
    if not (0<=index<COUNT and 0<=nonce<16384):raise ValueError('index / nonce outside 14-bit range')
    page,chunk=divmod(index,PAGE_CHUNKS)
    return REQ+(nonce&127,(nonce>>7)&127,page&127,(page>>7)&127,chunk)

def frame_decode(raw, index:int, nonce:int)->bytes:
    raw=bytes(raw)
    if len(raw)!=79 or tuple(raw[:6])!=RESP or raw[-1]!=0xf7:
        raise ReadFailure('bad or unrelated reply length/header')
    if any(x>=128 for x in raw[1:-1]):raise ReadFailure('invalid SysEx seven-bit data')
    if sum(raw[1:78])&127!=127:raise ReadFailure('invalid reply checksum')
    page,chunk=divmod(index,PAGE_CHUNKS)
    if tuple(raw[6:11])!=(nonce&127,(nonce>>7)&127,page&127,(page>>7)&127,chunk):
        raise ReadFailure('stale/mismatched nonce, page or chunk')
    if raw[11]!=0 or raw[12]!=1:
        raise ReadFailure(f'FLASH READ BLOCKED (status={raw[11]}, flash_ok={raw[12]}); must be in app USB RECOVERY mode')
    if any(v>15 for v in raw[13:77]):raise ReadFailure('invalid nibble in flash payload')
    return bytes((raw[j]<<4)|raw[j+1] for j in range(13,77,2))

def choose(names, requested, kind):
    if requested not in names:raise ReadFailure(f'FM-1 {kind} port not present as an EXACT name: {requested!r}; available: {names}')
    return requested

def read_once(inp,out,timeout:float,log=print)->bytes:
    import mido
    result=bytearray(SIZE)
    for i in range(COUNT):
        nonce=secrets.randbelow(16384)
        sent=frame_request(i,nonce)
        received=None
        for attempt in range(3):
            out.send(mido.Message('sysex',data=sent))
            deadline=time.monotonic()+timeout
            while time.monotonic()<deadline:
                for msg in inp.iter_pending():
                    if msg.type!='sysex':continue
                    frame=bytes((0xf0,*msg.data,0xf7))
                    if tuple(frame[:6])!=RESP:continue
                    try: received=frame_decode(frame,i,nonce)
                    except ReadFailure as e:
                        if 'stale/mismatched' in str(e):continue
                        raise
                    break
                if received is not None:break
                time.sleep(0.002)
            if received is not None:break
        if received is None:raise ReadFailure(f'timed out at offset 0x{i*CHUNK:05x}; NO FILE SAVED')
        result[i*CHUNK:(i+1)*CHUNK]=received
        if (i+1)%512==0:log(f'  {((i+1)*CHUNK):,}/{SIZE:,} B received')
    return bytes(result)

def save_verified(data:bytes, directory:Path)->tuple[Path,Path]:
    directory=directory.expanduser().resolve()
    a=directory/'flash-read-1.bin';b=directory/'flash-read-2.bin'
    if a.exists() or b.exists():raise ReadFailure('backup names exist; refusing overwrite')
    # Both device reads must already be compared to be eligible for this call.
    if len(data)!=SIZE:raise ReadFailure('incomplete flash dump')
    directory.mkdir(parents=True,exist_ok=True)
    written=[]
    try:
        for file in (a,b):
            tmp=file.with_suffix('.bin.partial')
            if tmp.exists():raise ReadFailure('stale .partial backup; inspect it manually')
            with tmp.open('xb') as f:
                f.write(data);f.flush();os.fsync(f.fileno())
            if tmp.read_bytes()!=data:raise ReadFailure('local disk verification failed')
            os.replace(tmp,file)
            written.append(file)
    except BaseException:
        # Avoid leaving a plausible but incomplete pair on disk.
        for p in written:p.unlink(missing_ok=True)
        raise
    return a,b

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--list',action='store_true',help='list ports only, send NOTHING')
    p.add_argument('--input',help='exact USB-MIDI input name')
    p.add_argument('--output',help='exact USB-MIDI output name')
    p.add_argument('--execute-readonly',action='store_true',help='explicitly authorise READ requests only')
    p.add_argument('--confirmed-firmware',help='requires FM-1_784: do not use on FM-1_783')
    p.add_argument('--confirm-app-recovery',action='store_true',help='FM-1 screen must show its app USB RECOVERY mode')
    p.add_argument('--timeout',type=float,default=1.8,help='seconds per attempt, default 1.8')
    p.add_argument('--destination',type=Path,default=Path.home()/'Documents/FM1 B-Boy/Full Flash Backup')
    a=p.parse_args()
    try:
        import mido
    except ImportError:
        raise SystemExit('STOP: mido and python-rtmidi required on the Mac Python runtime')
    ins=mido.get_input_names();outs=mido.get_output_names()
    if a.list:
        print('Inputs:',ins);print('Outputs:',outs);return 0
    if (not a.execute_readonly or a.confirmed_firmware!='FM-1_784' or
            not a.confirm_app_recovery or not a.input or not a.output or a.timeout<0.2 or a.timeout>10):
        raise SystemExit('STOP: --execute-readonly, --confirmed-firmware FM-1_784, --confirm-app-recovery, exact --input/--output required.')
    src=choose(ins,a.input,'input');dst=choose(outs,a.output,'output')
    if (a.destination.expanduser()/'flash-read-1.bin').exists() or (a.destination.expanduser()/'flash-read-2.bin').exists():
        raise SystemExit('STOP: backup destination already holds a previous dump; use a NEW directory')
    print('READ-ONLY FULL FLASH: 0x00000..0xFFFFF. NO firmware writes/erases.')
    print('Keep FM-1 on APP USB RECOVERY screen; do NOT run music/Companion simultaneously.')
    with mido.open_input(src) as rx, mido.open_output(dst) as tx:
        print('PASS 1 OF 2');first=read_once(rx,tx,a.timeout)
        print('PASS 2 OF 2');second=read_once(rx,tx,a.timeout)
    if first!=second:raise SystemExit('STOP: two independent physical reads DIFFER; neither backup is saved')
    print('MATCH:',hashlib.sha256(first).hexdigest())
    x,y=save_verified(first,a.destination)
    print('VERIFIED LOCAL FILES:',x,y)
    print('Use Stage L verifier on these local files. NEVER upload the full dumps.')
    return 0

if __name__=='__main__':
    try:raise SystemExit(main())
    except ReadFailure as e:raise SystemExit('STOP: '+str(e))
