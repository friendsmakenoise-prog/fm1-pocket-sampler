"""Beta 7.2 B-Boy project transfer over USB MIDI, exclusively RAM.

No firmware upgrade, flash reads, NOR writes or erases. Supports legacy FM-1_751..778 and audited FM-1_783/784 FX snapshots. FM-1_779..782 excluded until independently confirmed.
The device requires stopped playback/recording, no held notes and exact bank.
"""
from __future__ import annotations
import hashlib
import secrets
import struct
import time
import zlib
import bboy_fxproject_783 as fx783  # FM783_FX_SYNC_PREVIEW
from pathlib import Path

PREFIX=bytes((0x7d,0x42,0x42,0x01))
CHUNK=32
LIMIT=7616
ID='FM-1_783'
SUPPORTED=fx783.SUPPORTED_FIRMWARE
STATUS={0:'OK',1:'No saved RAM snapshot; on FM-1_783/784 stop playback, go HOME and tap SAVE',
        2:'FM-1 busy; stop playback/recording and release all keys',
        3:'Invalid project or incomplete transfer',4:'Prepared sample bank does not match FM-1',
        5:'Unexpected/out-of-order chunk or no active transfer',6:'Record too large or invalid chunk'}


def parse_bbp1(data:bytes, expected_bank:bytes|None=None):
    """Strict Stage D BBP1 v1 parse; never accepts a partial/truncated record."""
    if not isinstance(data,bytes) or not 56<=len(data)<=LIMIT or data[:4]!=b'BBP1':
        raise ValueError('Invalid BBP1 signature or 7,616-byte size limit')
    version,hsize,length,gen,crc=struct.unpack_from('<HHIII',data,4)
    if (version,hsize,length)!=(1,56,len(data)) or data[54:56]!=b'\0\0':
        raise ValueError('Unsupported BBP1 version, flags or length')
    stored=data[20:52]
    if expected_bank is not None and stored!=expected_bank:
        raise ValueError('Project bank SHA-256 differs from selected FM-1 bank')
    expected=zlib.crc32(data[:16]+b'\0\0\0\0'+data[20:])&0xffffffff
    if crc!=expected:raise ValueError('BBP1 CRC32 mismatch')
    count=struct.unpack_from('<H',data,52)[0]
    if not 1<=count<=24:raise ValueError('BBP1 section count invalid')
    tags=[];i=56
    for _ in range(count):
        if i+4>len(data):raise ValueError('Truncated BBP1 section header')
        tag,n=struct.unpack_from('<HH',data,i);i+=4
        if tag==0 or tag in tags or n==0 or i+n>len(data):
            raise ValueError('Duplicate/empty/truncated BBP1 section')
        tags.append(tag);i+=n
    if i!=len(data):raise ValueError('BBP1 trailing bytes')
    if tags not in ([1,2,3,4,5,6,7],[1,2,3,4,5,6,7,8]):
        raise ValueError('Expected pinned 7-section legacy or 8-section 7.2.1 project')
    if len(tags)==8:
        # Validate the extra musical-state section even for offline Open.
        at=56
        for tag in tags:
            t,n=struct.unpack_from('<HH',data,at);at+=4
            if t==8:
                payload=data[at:at+n]
                if len(payload)<12 or payload[0]!=1:
                    raise ValueError('Invalid ARP section version/size')
                f,b=struct.unpack_from('<HH',payload,1)
                if f>256 or b>256 or len(payload)!=12+5*f+4*b or payload[5]>6:
                    raise ValueError('Invalid ARP event counts/size')
                if any((x if x<128 else x-256) not in range(-26,27) for x in payload[6:12]):
                    raise ValueError('Invalid chord intervals')
                cursor=12
                for _ in range(f):
                    if payload[cursor+2]>26 or not payload[cursor+3] or payload[cursor+4]>127:
                        raise ValueError('Invalid FM printed ARP')
                    cursor+=5
                for _ in range(b):
                    if payload[cursor+2]>26 or not payload[cursor+3]:
                        raise ValueError('Invalid bass printed ARP')
                    cursor+=4
            at+=n
    fx=fx783.inspect_record(data,tags)
    return {'generation':gen,'bank_sha256':stored.hex(),'length':len(data),
            'sections':tags,'sha256':hashlib.sha256(data).hexdigest(),**fx}


def crc7(body:bytes)->int:return (127-(sum(body)&127))&127


def request(op:int,nonce:int,index:int|None=None,block:bytes|None=None)->bytes:
    if op not in range(0x10,0x16) or not 0<=nonce<16384:raise ValueError('Sync opcode/nonce')
    body=bytearray(PREFIX+bytes((op,nonce&127,nonce>>7)))
    if op in (0x11,0x12,0x13):
        if index is None or not 0<=index<16384:raise ValueError('Sync index')
        body.extend((index&127,index>>7))
    if op==0x13:
        if block is None or len(block)!=CHUNK:raise ValueError('32-byte chunk required')
        for x in block:body.extend((x>>4,x&15))
    body.append(crc7(body))
    return bytes(body)


def response(raw:bytes,op:int,nonce:int):
    """Message is without outer F0/F7 (as provided by mido)."""
    if (len(raw)!=75 or raw[:4]!=PREFIX or raw[4]!=op+0x40 or
            raw[5]!=nonce&127 or raw[6]!=(nonce>>7) or any(c&128 for c in raw) or
            sum(raw)&127!=127):
        raise ValueError('STOP: malformed/stale/foreign sync reply')
    status=raw[7];index=raw[8]|(raw[9]<<7)
    if status not in STATUS:raise ValueError('STOP: unknown sync status')
    wire=raw[10:74]
    if len(wire)!=64 or any(c>15 for c in wire):raise ValueError('STOP: non-nibble sync data')
    data=bytes((wire[i]<<4)|wire[i+1] for i in range(0,64,2))
    return status,index,data


def exchange(rx,tx,op,nonce,index=None,block=None,timeout=2.0,allow_empty=False):
    import mido
    msg=request(op,nonce,index,block)
    for attempt in range(3):
        tx.send(mido.Message('sysex',data=msg))
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            for reply in rx.iter_pending():
                if reply.type!='sysex':continue
                raw=bytes(reply.data)
                if raw[:4]!=PREFIX or len(raw)<5 or raw[4]!=(op+0x40):continue
                # A delayed response to a previous request: discard but never
                # accept a wrong matching nonce as a successful response.
                if len(raw)<7 or raw[5]!=nonce&127 or raw[6]!=(nonce>>7):continue
                status,ack,data=response(raw,op,nonce)
                if op in (0x11,0x13) and index is not None:
                    wanted=index if op==0x11 else index+1
                    if ack!=wanted:continue # duplicate/late reply from an earlier chunk
                if status and not (allow_empty and op==0x10 and status==1):
                    raise RuntimeError('FM-1: '+STATUS[status])
                return ack,data
            time.sleep(.007)
    raise TimeoutError(f'No valid FM-1 sync response for operation 0x{op:02X}')


def _open(input_name,output_name):
    import bboy_usb
    m=bboy_usb._mido()
    ports=bboy_usb.list_ports()
    if input_name not in ports.inputs or output_name not in ports.outputs:
        raise ValueError('Select exact available USB-MIDI ports, not substrings')
    # Firmware must be explicitly identified before engaging project transfer.
    identity=bboy_usb.probe_identity(input_name,output_name)
    if identity not in SUPPORTED:raise RuntimeError(f'STOP: unsupported firmware {identity}; FM-1_751..778 and audited FM-1_783/784 supported')
    return m,identity


def _read(rx,tx,progress=lambda a,b:None):
    nonce=secrets.randbelow(16384)
    size,bank=exchange(rx,tx,0x10,nonce)
    if not 56<=size<=LIMIT:raise ValueError('Device offered unsupported record size')
    record=bytearray()
    for chunk in range((size+CHUNK-1)//CHUNK):
        ack,data=exchange(rx,tx,0x11,nonce,index=chunk)
        if ack!=chunk:raise ValueError('Out-of-order FM-1 project block')
        record.extend(data);progress(min(len(record),size),size)
    result=bytes(record[:size]);parse_bbp1(result,bank)
    return result,bank


def _upload(rx,tx,record:bytes,bank:bytes,progress=lambda a,b:None):
    parse_bbp1(record,bank)
    nonce=secrets.randbelow(16384)
    # Check device bank BEFORE BEGIN invalidates its existing RAM snapshot.
    _,installed=exchange(rx,tx,0x10,nonce,allow_empty=True)
    if installed!=bank:raise ValueError('Hardware bank differs: rebuild matching sample firmware first')
    started=False
    try:
        n,_=exchange(rx,tx,0x12,nonce,index=len(record))
        if n!=len(record):raise ValueError('BEGIN size not acknowledged')
        started=True
        for i in range((len(record)+CHUNK-1)//CHUNK):
            payload=record[i*CHUNK:(i+1)*CHUNK].ljust(CHUNK,b'\0')
            ack,_=exchange(rx,tx,0x13,nonce,index=i,block=payload)
            if ack!=i+1:raise ValueError('WRITE chunk sequence mismatch')
            progress(min((i+1)*CHUNK,len(record)),len(record))
        ack,_=exchange(rx,tx,0x14,nonce)
        if ack!=(len(record)+CHUNK-1)//CHUNK:
            raise ValueError('COMMIT chunk count mismatch')
    except Exception:
        if started:
            try:exchange(rx,tx,0x15,nonce,timeout=.5)
            except Exception:pass
        raise


def get_from_device(input_name,output_name,progress=lambda a,b:None)->tuple[bytes,bytes]:
    m,fw=_open(input_name,output_name)
    with m.open_input(input_name) as rx,m.open_output(output_name) as tx:
        tuple(rx.iter_pending())
        rec,bank=_read(rx,tx,progress)
        fx783.validate_target(fw,parse_bbp1(rec,bank))
        return rec,bank


def send_to_device(input_name,output_name,record:bytes,progress=lambda a,b:None):
    info=parse_bbp1(record)
    m,fw=_open(input_name,output_name)
    fx783.validate_target(fw,info)  # STOP before opening MIDI/upload BEGIN
    with m.open_input(input_name) as rx,m.open_output(output_name) as tx:
        tuple(rx.iter_pending());_upload(rx,tx,record,bytes.fromhex(info['bank_sha256']),progress)
