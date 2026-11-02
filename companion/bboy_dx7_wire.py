"""BK11J: DX7 bank inspection and isolated 0x04 USB-frame preparation.

No MIDI imports and NO live hardware send path. 2-sector NOR ownership is
unresolved; this module can only inspect, plan, and send to a host simulator.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
import struct
import zlib

MAGIC = b'BK11'
MAP_SHA = '54ff3fd3367187c075022abebe66cccba15ad65bc30f5259666e8465ae5238c0'
SIZE, CHUNK, CHUNKS = 8192, 32, 256
PFX=b'\x7d\x42\x42\x04'
CAPS,BEGIN,DATA,VERIFY,ABORT,READ_BEGIN,READ,READ_END=range(0x30,0x38)
OK,ACCEPT,VERIFIED,LOCKED,BUSY,INVALID,SESSION,ORDER,CRC,IO,MISSING=range(11)
class BankError(ValueError):pass

def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def crc(data:bytes)->int:return zlib.crc32(data)&0xffffffff

def inspect_bank(data:bytes)->dict:
    if len(data)!=SIZE or data[:4]!=MAGIC:
        raise BankError('not an 8,192-byte BK11 bank image')
    if struct.unpack_from('<6I',data,4)!=(1,50,128,6400,crc(data[64:192]),crc(data[192:6592])):
        raise BankError('header, map or voice CRC mismatch')
    if crc(data[:60])!=struct.unpack_from('<I',data,60)[0]:
        raise BankError('header CRC mismatch')
    if hashlib.sha256(data[64:6592]).digest()!=data[28:60]:
        raise BankError('bank SHA-256 mismatch')
    if sha(data[64:192])!=MAP_SHA:
        raise BankError('FM808 128-position preset map changed')
    if sorted(v for v in data[64:192] if v!=255)!=list(range(50)):
        raise BankError('preset positions not one-to-one')
    if data[6592:]!=b'\xff'*(SIZE-6592):
        raise BankError('padding must be erased FF')
    return {'bytes':SIZE,'image_sha256':sha(data),'voice_slots':50,
            'mapped_positions':50,'upload_chunks':CHUNKS,'crc32':f'{crc(data):08x}'}

def read_bank(path:Path)->bytes:
    if path.is_symlink() or not path.is_file() or path.stat().st_size!=SIZE:
        raise BankError('missing, symlinked or non-8192-byte image: '+str(path))
    data=path.read_bytes();inspect_bank(data);return data

def packet(op:int,nonce:int,index:int=0,payload:bytes=b'')->bytes:
    if op not in range(CAPS,READ_END+1):raise BankError('invalid operation')
    if not 1<=nonce<16384:raise BankError('nonce out of 14-bit range')
    if not 0<=index<CHUNKS:raise BankError('index out of range')
    if op not in (DATA,READ) and index!=0:raise BankError('unexpected index')
    count={BEGIN:4,DATA:32}.get(op,0)
    if len(payload)!=count:raise BankError('wrong payload size')
    body=bytearray(PFX+bytes((op,nonce&127,(nonce>>7)&127,0,index&127,(index>>7)&127,count)))
    for b in payload:body.extend((b>>4,b&15))
    body.append((127-sum(body)%128)&127)
    return bytes(body)

def parse_reply(raw:bytes,*,op:int,nonce:int,index:int=0,with_data:bool=False)->tuple[int,bytes]:
    expected=79 if with_data else 15
    if len(raw)!=expected or raw[0]!=0xf0 or raw[-1]!=0xf7 or raw[1:6]!=PFX+b'\x60':
        raise BankError('malformed 0x04 reply')
    if any(x>127 for x in raw[1:-1]) or (sum(raw[1:-1])%128)!=127:
        raise BankError('reply checksum or 7-bit field failed')
    if raw[6]!=op or raw[7]|raw[8]<<7!=nonce or raw[9]!=0 or raw[10]|raw[11]<<7!=index:
        raise BankError('stale/wrong-session or wrong-index reply')
    status=raw[12]
    if status>10:raise BankError('unknown reply status')
    if not with_data:return status,b''
    if any(b>15 for b in raw[13:-2]):raise BankError('invalid nibble in readback')
    return status,bytes((raw[13+i*2]<<4)|raw[14+i*2] for i in range(32))

def planned_frames(data:bytes,nonce:int):
    """Precise 0x04 wire sequence; caller must not dispatch to real MIDI."""
    inspect_bank(data)
    yield packet(CAPS,nonce)
    yield packet(BEGIN,nonce,payload=struct.pack('<I',crc(data)))
    for i in range(CHUNKS):yield packet(DATA,nonce,index=i,payload=data[i*32:(i+1)*32])
    yield packet(VERIFY,nonce)
    yield packet(READ_BEGIN,nonce)
    for i in range(CHUNKS):yield packet(READ,nonce,index=i)
    yield packet(READ_END,nonce)
