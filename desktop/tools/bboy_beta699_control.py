#!/usr/bin/env python3
"""Beta 6.9.9 / FM-1_994: non-destructive flash read POSITIVE CONTROL.

Compares two 256-byte raw NOR read fingerprints from known programmed
locations with the raw flash.bin bytes in the exact firmware FWSC package.
NEVER sends write or erase requests. No storage capacity authorised.
"""
from __future__ import annotations
import argparse,binascii,datetime as dt,hashlib,importlib,struct,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import bboy_beta697_probe as old
MAGIC=old.MAGIC
REQ=MAGIC+(0x04,)
REPLY=MAGIC+(0x44,)
SITES=(0x4000,0x5000)
SIZE=256
TIMEOUT_S=3.0
PINNED_PROD='FM-1_994'

def fnv(b):
    v=0x811c9dc5
    for x in b:v=((v^x)*0x1000193)&0xffffffff
    return v

def crypt(b,k=0xffff):
    b=bytearray(b)
    for i in range(len(b)):
        b[i]^=k&255
        k=((k<<1)^(0x1021 if (k&0x8000) else 0))&65535
    return bytes(b)

def read_fwsc_control_bytes(path:Path):
    raw=path.read_bytes()
    if len(raw)!=699956:raise old.ProtocolError('expected exact FWSC envelope length')
    logical=bytearray()
    for i in range(20): logical.extend(raw[i*0x30:i*0x30+0x2f])
    logical.extend(raw[20*0x30:]); logical=bytes(logical)
    tag=bytes([(ord(PINNED_PROD[i])+i+1)&255 if i<len(PINNED_PROD) else 0x7d for i in range(20)])
    marks=bytes(raw[i*0x30+0x2f] for i in range(20))
    if marks!=tag:raise old.ProtocolError('FWSC package is not FM-1_994')
    head=crypt(logical[:64]);hc,lc,_,count,_,_,target=struct.unpack('<HHIHHI48s',head)
    if binascii.crc_hqx(head[2:],0)!=hc or count!=8 or target.split(b'\0')[0]!=b'AC791N':
        raise old.ProtocolError('FWSC outer header identity/CRC incorrect')
    if binascii.crc_hqx(logical[0x40:0x40+count*0x50],0)!=lc:
        raise old.ProtocolError('FWSC entry table CRC incorrect')
    fwflash=None
    for i in range(count):
        ent=crypt(logical[0x40+i*0x50:0x40+(i+1)*0x50])
        _,_,dcrc,_,offset,size,_,_,name=struct.unpack('<HHHHIII44s16s',ent)
        if name.split(b'\0')[0]==b'flash.bin':
            if offset+size>len(logical) or size!=0x93000:raise old.ProtocolError('invalid flash.bin extent')
            fwflash=logical[offset:offset+size]
            if binascii.crc_hqx(fwflash,0)!=dcrc:raise old.ProtocolError('flash.bin outer checksum invalid')
    if fwflash is None:raise old.ProtocolError('missing flash.bin')
    return [(a,sum(b==0xff for b in fwflash[a:a+SIZE]),sum(b==0 for b in fwflash[a:a+SIZE]),fnv(fwflash[a:a+SIZE])) for a in SITES]

def request(nonce,site):
    if type(site)!=int or site not in (0,1):raise ValueError('only two pinned positive-control locations')
    if len(nonce)!=2 or any(type(x)!=int or x<0 or x>=128 for x in nonce):raise ValueError('bad 7-bit nonce')
    return list(REQ+tuple(nonce)+(site,))

def parse(data,nonce,site):
    data=tuple(data)
    if len(data)!=20 or data[:5]!=REPLY:raise old.ProtocolError('control reply length/opcode mismatch')
    if data[5:7]!=tuple(nonce) or data[7]!=site:raise old.ProtocolError('stale nonce or wrong control location')
    if not old.checksum_valid(data):raise old.ProtocolError('control response checksum mismatch')
    status,chip=data[8:10]
    ff=data[10]+(data[11]<<7)
    zero=data[12]+(data[13]<<7)
    h=old.decode_u32_7(data[14:19])
    if status not in range(4) or chip not in (0,1) or ff+zero>SIZE:
        raise old.ProtocolError('invalid control status/count')
    if status and (ff or zero or h):raise old.ProtocolError('error response contains data')
    if not status and not chip:raise old.ProtocolError('flash read without chip identity')
    return dict(site=site,offset=SITES[site],status=status,chip=chip,ff=ff,zero=zero,fnv32=h)

def query(mido,midi_in,midi_out,nonce,site):
    list(midi_in.iter_pending())
    midi_out.send(mido.Message('sysex',data=request(nonce,site)))
    deadline=time.monotonic()+TIMEOUT_S
    while time.monotonic()<deadline:
        for msg in midi_in.iter_pending():
            if msg.type!='sysex':continue
            data=tuple(msg.data)
            if data[:5]!=REPLY:continue
            if len(data)<8 or data[5:7]!=tuple(nonce):continue
            return parse(data,nonce,site)
        time.sleep(0.008)
    raise old.ProtocolError('Timed out waiting for physical control reply at site '+str(site))

def report_text(started,in_name,out_name,firm,expected,actual,problem):
    ls=['FM-1 B-BOY BETA 6.9.9 / FM-1_994 — NOR READ POSITIVE CONTROL',
        '='*68,'UTC: '+str(started),'MIDI IN: '+str(in_name),'MIDI OUT: '+str(out_name),
        'FWSC reference: '+str(firm),'FWSC SHA256: '+hashlib.sha256(Path(firm).read_bytes()).hexdigest(),
        'No device erase, program, write, allocation or raw flash data request.',
        'Control addresses are known-programmed application flash, outside candidate VM and OTA.',
        'No persistent sample-storage bytes authorised.',
        'SITE OFFSET PACKAGE_FF DEVICE_FF PACKAGE_FNV DEVICE_FNV RESULT']
    passed=0
    for site,(off,ff,zero,h) in enumerate(expected):
        v=next((x for x in actual if x['site']==site),None)
        ok=v is not None and v['status']==0 and v['chip']==1 and v['ff']==ff and v['zero']==zero and v['fnv32']==h
        if ok:passed+=1
        ls.append(f'{site} 0x{off:05X} {ff} {v["ff"] if v is not None else "-"} 0x{h:08X} '+
                  (f'0x{v["fnv32"]:08X}' if v is not None else '-')+f' {"MATCH" if ok else "MISMATCH/NOT_READ"}')
    if problem:ls.append('STOP: '+problem)
    ls.append('RESULT: '+('POSITIVE FLASH READ CONTROLS MATCH 2/2' if passed==2 and not problem else 'INCOMPLETE OR MISMATCH; DO NOT CLAIM VM ERASURE VALIDATED'))
    ls.append('FINAL: Read controls cannot establish manufacturer VM ownership or write permission.')
    return '\n'.join(ls)+'\n'

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--firmware',default='hardware/ac791n/build/FM1_BBoy_Hardware_Beta699.fwsc')
    ap.add_argument('--report',default='hardware/ac791n/build/Beta699_Physical_Read_Control.txt')
    ap.add_argument('--input');ap.add_argument('--output')
    args=ap.parse_args(argv)
    try:
        fw=Path(args.firmware);expected=read_fwsc_control_bytes(fw)
        if any(x[1]>=SIZE for x in expected):raise old.ProtocolError('control contains no programmed bytes')
        mido=importlib.import_module('mido');importlib.import_module('rtmidi')
        inp,out=old.select_ports(mido,args.input,args.output)
    except (OSError,ImportError,old.ProtocolError) as exc:
        print('STOP: local setup / programmed reference invalid:',exc,file=sys.stderr);return 2
    print('FM-1_994 physical flash read POSITIVE CONTROL — two 256-byte reads, no writes')
    for site,(off,ff,zero,h) in enumerate(expected):
        print(f'Control {site}: programmed app address 0x{off:05X}, expected FNV32 0x{h:08X}, FF={ff}, zero={zero}')
    print('Close Companion, stop transport and notes, then ensure the installed firmware is FM-1_994.')
    if input('Type YES to run two read-only positive controls: ').strip()!='YES':
        print('Cancelled; no device access');return 0
    started=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    results=[];problem=None
    try:
        with mido.open_input(inp) as mi,mido.open_output(out) as mo:
            nonce=old.get_nonce()
            caps=old.request_reply(mido,mi,mo,old.make_request(1,nonce),1,nonce)
            if caps['flash_ok']!=1 or caps['verified_writable_bytes']!=0:
                raise old.ProtocolError('GET_CAPS JEDEC or writable storage guard unexpected')
            for site in (0,1):
                v=query(mido,mi,mo,old.get_nonce(),site)
                results.append(v)
                if v['status'] or v['chip']!=1:
                    raise old.ProtocolError('control returned error/non-idle status: '+str(v['status']))
                off,ff,zero,h=expected[site]
                if (v['ff'],v['zero'],v['fnv32'])!=(ff,zero,h):
                    raise old.ProtocolError('known-programmed flash fingerprint mismatch at '+hex(off))
                print('MATCH:',hex(off),'FNV32',hex(h))
    except (KeyboardInterrupt,OSError,RuntimeError,old.ProtocolError) as exc:
        problem='User interrupted' if isinstance(exc,KeyboardInterrupt) else str(exc)
        print('STOP:',problem,file=sys.stderr)
    report=Path(args.report);report.parent.mkdir(parents=True,exist_ok=True)
    report.write_text(report_text(started,inp,out,fw,expected,results,problem))
    print('Saved:',report.resolve())
    return 0 if len(results)==2 and problem is None else 2
if __name__=='__main__':raise SystemExit(main())
