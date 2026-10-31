"""FM-1_803: read-only, freshness-checked RAM project & original-audio backup.

BB72's 0x10 INFO and 0x11 READ only. No 0x12 BEGIN, 0x13 WRITE,
0x14 COMMIT, firmware update, or on-device NOR writes. A backup is eligible
only when the RAM snapshot's generation increased after the user armed it.
The included authenticated FM803 image supplies the exact original sounds and
firmware-contained factory drum/synth assets; no external file references.
"""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import secrets
import struct
import tempfile
import time
import zipfile
import zlib

IDENTITY='FM-1_803'
SUPPORTED_IDENTITIES=('FM-1_803','FM-1_804')
FIRMWARE_SHA='cf224c899a60fd878f75840dc501f8750844787c4b53cd9ed59ea4214fd8137e'
BBP_BANK='d8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4'
AUDIO_SHA={
 'A':'621b3aa4de9beaa4217b85a0bbbebed27ccbe8427cb9483ed658d43536659205',
 'B':'c3419b81fcf24655e03ddadbec112f6902716ea578549e902d75c34889f04f86',
 'C':'6491178314fc372d14fabef12d4fa45f752fb57ec8f4eb47a3578fdfa2ac66d0',
}
AUDIO_OFF={'A':0x1ae96,'B':0x2da96,'C':0x40696} # flash plaintext offsets; not app-relative
PREFIX=b'\x7d\x42\x42\x01'
STATUS={0:'OK',1:'No RAM snapshot',2:'Busy: stop transport and release keys',
        3:'Invalid response',4:'Bank mismatch',5:'Sequence mismatch',6:'Bounds error'}
CHUNK=32
LIMIT=7616


def sha(b:bytes)->str:return hashlib.sha256(b).hexdigest()


def parse_bbp1(data:bytes)->dict:
    if not isinstance(data,bytes) or not 56<=len(data)<=LIMIT or data[:4]!=b'BBP1':
        raise ValueError('STOP: incomplete/invalid BBP1 RAM snapshot')
    version,hsize,length,generation,crc=struct.unpack_from('<HHIII',data,4)
    if (version,hsize,length)!=(1,56,len(data)) or data[54:56]!=b'\0\0':
        raise ValueError('STOP: incompatible BBP1 header')
    if data[20:52].hex()!=BBP_BANK:
        raise ValueError('STOP: BBP1 sample-bank identity differs from authenticated FM-1_803')
    if (zlib.crc32(data[:16]+b'\0'*4+data[20:])&0xffffffff)!=crc:
        raise ValueError('STOP: BBP1 CRC failed')
    count=struct.unpack_from('<H',data,52)[0]
    if count!=8:raise ValueError('STOP: full eight-section musical snapshot required')
    at=56;sections=[];sizes={}
    for expected in range(1,9):
        if at+4>len(data):raise ValueError('STOP: truncated section header')
        tag,n=struct.unpack_from('<HH',data,at);at+=4
        if tag!=expected or n==0 or at+n>len(data):raise ValueError('STOP: missing/out-of-order musical section')
        payload=data[at:at+n];sections.append(tag);sizes[tag]=n
        if tag==5 and n!=78:raise ValueError('STOP: full 78-byte mixer/FX section not captured')
        if tag==8:
            if n<12 or payload[0]!=1:raise ValueError('STOP: invalid ARP section')
            f,b=struct.unpack_from('<HH',payload,1)
            if f>256 or b>256 or 12+5*f+4*b!=n or payload[5]>6:
                raise ValueError('STOP: invalid ARP lengths')
        at+=n
    if at!=len(data):raise ValueError('STOP: unexpected trailing BBP1 data')
    if generation==0:raise ValueError('STOP: RAM snapshot generation is zero')
    return {'generation':generation,'record_length':len(data),'record_sha256':sha(data),
            'bank_fingerprint':BBP_BANK,'sections':sections,'section_bytes':sizes,
            'captures':['sequencer','drums','sampler chops','synth and bass edits',
                        'mixer/FX','global tempo','bass sequencer','arpeggiator']}


def packet(op:int,nonce:int,index:int|None=None)->bytes:
    if op not in (0x10,0x11) or not 0<=nonce<16384:raise ValueError('Read-only project commands only')
    data=bytearray(PREFIX+bytes((op,nonce&127,nonce>>7)))
    if op==0x11:
        if index is None or not 0<=index<16384:raise ValueError('Invalid READ index')
        data.extend((index&127,index>>7))
    data.append((127-sum(data)%128)&127)
    return bytes(data)


def parse_reply(raw:bytes,op:int,nonce:int):
    if not isinstance(raw,bytes) or len(raw)!=75 or raw[:5]!=PREFIX+bytes((op+0x40,)) or \
       raw[5:7]!=bytes((nonce&127,nonce>>7)) or any(v>=128 for v in raw) or sum(raw)%128!=127:
        raise ValueError('STOP: malformed or stale BB72 response')
    status=raw[7];index=raw[8]|raw[9]<<7
    if status not in STATUS:raise ValueError('STOP: unknown BB72 status')
    wire=raw[10:74]
    if any(v>15 for v in wire):raise ValueError('STOP: invalid 7-bit nibble payload')
    return status,index,bytes((wire[2*i]<<4)|wire[2*i+1] for i in range(32))


def exchange(rx,tx,mido,op,nonce,index=None,timeout=2.0):
    request=packet(op,nonce,index)
    for attempt in range(3):
        tuple(rx.iter_pending()) # never mistake stale packets for new requests
        tx.send(mido.Message('sysex',data=request))
        until=time.monotonic()+timeout
        while time.monotonic()<until:
            for msg in rx.iter_pending():
                if getattr(msg,'type',None)!='sysex':continue
                raw=bytes(msg.data)
                if raw[:5]!=PREFIX+bytes((op+0x40,)) or raw[5:7]!=bytes((nonce&127,nonce>>7)):
                    continue
                status,ack,data=parse_reply(raw,op,nonce)
                if op==0x11 and ack!=index:continue
                if status not in (0,1 if op==0x10 else 0):
                    raise RuntimeError('FM-1: '+STATUS[status])
                return status,ack,data
            time.sleep(.005)
    raise TimeoutError(f'No FM-1_803 BB72 reply for read-only command 0x{op:02X}')


def read_live(input_name:str,output_name:str,progress=None):
    """Return (record|None, metadata|None). Readback only, no on-device actions."""
    import bboy_usb
    ports=bboy_usb.list_ports()
    if input_name not in ports.inputs or output_name not in ports.outputs:
        raise ValueError('FM-1 USB ports not available; refresh Projects / Sync')
    identity=bboy_usb.probe_identity(input_name,output_name,timeout=3.0)
    if identity not in SUPPORTED_IDENTITIES:raise ValueError('STOP: requires FM-1_803/804, got '+str(identity))
    mido=bboy_usb._mido()
    with mido.open_input(input_name) as rx,mido.open_output(output_name) as tx:
        nonce=secrets.randbelow(16384)
        status,size,bank=exchange(rx,tx,mido,0x10,nonce)
        if bank.hex()!=BBP_BANK:raise ValueError('STOP: device BBP1 bank does not match FM-1_803')
        if status==1:return None,None
        if not 56<=size<=LIMIT:raise ValueError('STOP: device offered invalid BBP1 size')
        rec=bytearray()
        for index in range((size+CHUNK-1)//CHUNK):
            s,ack,chunk=exchange(rx,tx,mido,0x11,nonce,index)
            if s!=0 or ack!=index:raise ValueError('STOP: RAM project chunk not confirmed')
            rec.extend(chunk)
            if progress and (index+1)%16==0:progress(min(len(rec),size),size)
        record=bytes(rec[:size]);meta=parse_bbp1(record)
        meta['device_identity']=identity
        if progress:progress(size,size)
        return record,meta


def original_audio_from_firmware(image:bytes)->dict[str,bytes]:
    """No original audio inference: all three must occur exactly once in authenticated image."""
    if sha(image)!=FIRMWARE_SHA:raise ValueError('STOP: FM-1_803 reference firmware SHA mismatch')
    # Authenticate UFW and decode the physical flash with the pinned read-only parser.
    import stagebb_readonly_fwsc as fwsc
    _,members=fwsc.parse(image,IDENTITY)
    plain=fwsc.decrypt_flash(members[0]['raw'])
    found={}
    for slot in 'ABC':
        off=AUDIO_OFF[slot]
        data=plain[off:off+76800]
        if len(data)!=76800 or sha(data)!=AUDIO_SHA[slot] or plain.count(data)!=1:
            raise ValueError('STOP: original sound '+slot+' not authentic and unique')
        found[slot]=data
    return found


def archive_backup(dst:Path,record:bytes,*,firmware_path:Path,device_identity='FM-1_803'):
    """Atomic publish, complete archive readback; requires verified 8-section record."""
    if device_identity not in SUPPORTED_IDENTITIES:raise ValueError('STOP: unsupported backup source firmware')
    meta=parse_bbp1(record)
    firmware_path=Path(firmware_path).expanduser()
    if firmware_path.is_symlink():raise ValueError('STOP: reference firmware may not be symlinked')
    image=firmware_path.read_bytes()
    audio=original_audio_from_firmware(image)
    dst=Path(dst).expanduser()
    if dst.suffix!='.bboybackup' or dst.is_symlink() or dst.exists():
        raise ValueError('STOP: use a new .bboybackup filename; never overwrite')
    if not dst.parent.is_dir():raise ValueError('STOP: backup destination folder missing')
    payload={'song.bbp1':record,'firmware/FM1_BBoy_803.fwsc':image}
    payload.update({f'audio/{s}.ulaw':v for s,v in audio.items()})
    metadata={'format':'BBOY-COMPLETE-FM803-V1','firmware_identity':IDENTITY,
      'firmware_sha256':sha(image),'source_device_identity':device_identity,
      'firmware_reference_role':'AUTHENTICATED FM803 FACTORY-SOUND REFERENCE, NOT FM804 INSTALLED IMAGE',
      'record':meta,'active_phrase_audio_sha256':sha(b''.join(audio[s] for s in 'ABC')),
      'included_assets':'Exact original A/B/C audio plus authenticated full bootable firmware with stock drums and factory presets',
      'bytes_sha256':{k:sha(v) for k,v in payload.items()},
      'on_device_nor_written':False,'flash_restore_automatic':False,
      'note':'RAM musical state + authenticated factory audio reference. FM804 is not the embedded reference firmware; no hot-swap has occurred.'}
    fd,tmp=tempfile.mkstemp(prefix='.bboy-backup-',suffix='.partial',dir=dst.parent)
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            z.writestr('manifest.json',json.dumps(metadata,indent=2,sort_keys=True)+'\n')
            for k,v in payload.items():z.writestr(k,v)
        verify_archive(Path(tmp))
        # Atomic no-replace to refuse accidental overwrite even after checking.
        os.link(tmp,dst)
        verify_archive(dst)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return {'file':str(dst),'generation':meta['generation'],'sha256':sha(dst.read_bytes()),
            'project_bytes':len(record),'audio_bytes':sum(len(x) for x in audio.values()),
            'complete_and_verified':True,'firmware_sha256':sha(image)}


def verify_archive(path:Path)->dict:
    path=Path(path)
    with zipfile.ZipFile(path) as z:
        entries=z.infolist();names=[i.filename for i in entries]
        expected={'manifest.json','song.bbp1','firmware/FM1_BBoy_803.fwsc','audio/A.ulaw','audio/B.ulaw','audio/C.ulaw'}
        if set(names)!=expected or len(names)!=len(expected) or any(i.is_dir() or i.file_size>1000000 for i in entries):
            raise ValueError('STOP: unexpected backup archive structure')
        meta=json.loads(z.read('manifest.json'))
        if meta.get('source_device_identity','FM-1_803') not in SUPPORTED_IDENTITIES:
            raise ValueError('STOP: unsupported device source identity')
        if meta.get('firmware_identity')!=IDENTITY:
            raise ValueError('STOP: authenticated factory audio reference identity differs')
        if meta.get('format')!='BBOY-COMPLETE-FM803-V1' or set(meta.get('bytes_sha256',{}))!=expected-{'manifest.json'}:
            raise ValueError('STOP: unsupported backup manifest')
        for name,digest in meta['bytes_sha256'].items():
            if sha(z.read(name))!=digest:raise ValueError('STOP: backup member corruption: '+name)
        if json.loads(json.dumps(parse_bbp1(z.read('song.bbp1'))))!=meta['record']:
            raise ValueError('STOP: BBP1 metadata changed')
        aud=original_audio_from_firmware(z.read('firmware/FM1_BBoy_803.fwsc'))
        for slot in 'ABC':
            if z.read(f'audio/{slot}.ulaw')!=aud[slot]:raise ValueError('STOP: bank audio mismatch')
        if sha(b''.join(aud[s] for s in 'ABC'))!=meta['active_phrase_audio_sha256']:
            raise ValueError('STOP: bank concatenation mismatch')
    return meta
