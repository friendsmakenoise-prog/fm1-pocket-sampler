"""Stage BG BBX2 one-copy wire format: OFFLINE planning and strict parsing only.

NO MIDI send/open, no flash or firmware operations. Receipt-only 0x02 is
intentionally separate from destructive 0x03. Live transfer requires a later
firmware bridge AND explicit owner interaction; this module cannot upload.
"""
from __future__ import annotations
import hashlib
import zlib

PFX=b'\x7d\x42\x42\x03'
ACK=0x60
CAPS,BEGIN,DATA,VERIFY,COMMIT,ABORT,READ_BEGIN,READ,READ_END=range(0x20,0x29)
SLOTS='ABC'
CHUNK=32
BYTES=76800
COUNT=2400
STATUSES={'ok':0,'accepted':1,'verified':2,'locked':3,'busy':4,'bad':5,
          'session':6,'order':7,'crc':8,'io':9,'missing':10}


def crc7(data:bytes)->int:
    return (127-(sum(data)&127))&127


def packet(op:int,slot:str,nonce:int,index:int=0,payload:bytes=b'')->bytes:
    if slot not in SLOTS or not (0<=nonce<16384 and 0<=index<16384):
        raise ValueError('Invalid slot/nonce/index')
    if op not in range(CAPS,READ_END+1):
        raise ValueError('Unknown BBX2 opcode')
    expected=4 if op==BEGIN else CHUNK if op==DATA else 0
    if len(payload)!=expected or (op not in (DATA,READ) and index!=0):
        raise ValueError('Invalid payload length or index for BBX2 operation')
    body=bytearray(PFX+bytes((op,nonce&127,nonce>>7,SLOTS.index(slot),index&127,index>>7,len(payload))))
    for b in payload:body.extend((b>>4,b&15))
    body.append(crc7(body))
    return bytes(body)


def parse_ack(data:bytes,*,op:int,slot:str,nonce:int,index:int=0,with_audio:bool=False):
    """data is MIDI SysEx body, no F0/F7. Return status and 32-byte readback."""
    expected=77 if with_audio else 13
    if not isinstance(data,bytes) or len(data)!=expected or data[:5]!=PFX+bytes((ACK,)) or any(x>127 for x in data):
        raise ValueError('Malformed or foreign BBX2 reply')
    if (data[5]!=op or data[6:8]!=bytes((nonce&127,nonce>>7)) or
        data[8]!=SLOTS.index(slot) or data[9:11]!=bytes((index&127,index>>7))):
        raise ValueError('Stale/wrong-session BBX2 acknowledgement')
    if sum(data)&127!=127 or data[11] not in STATUSES.values():
        raise ValueError('BBX2 reply checksum/status invalid')
    if not with_audio:
        return data[11],b''
    nibbles=data[12:76]
    if len(nibbles)!=64 or any(b>15 for b in nibbles):
        raise ValueError('Invalid BBX2 sample readback nibble')
    return data[11],bytes((nibbles[i]<<4)|nibbles[i+1] for i in range(0,64,2))


def plan_upload(slot:str,audio:bytes,nonce:int):
    """Compute offline protocol frames. Never issues COMMIT automatically."""
    if slot not in SLOTS or not isinstance(audio,bytes) or len(audio)!=BYTES:
        raise ValueError('One-copy upload requires exactly 76,800 bytes')
    checksum=zlib.crc32(audio)&0xffffffff
    return {'slot':slot,'count':COUNT,'sha256':hashlib.sha256(audio).hexdigest(),
            'crc32':f'{checksum:08x}',
            'begin':packet(BEGIN,slot,nonce,payload=checksum.to_bytes(4,'little')),
            'data_frames':(packet(DATA,slot,nonce,i,audio[CHUNK*i:CHUNK*(i+1)]) for i in range(COUNT)),
            'verify':packet(VERIFY,slot,nonce),
            'commit_requires_separate_confirmation':packet(COMMIT,slot,nonce)}


def verify_readback(original:bytes,received:bytes)->dict:
    if len(original)!=BYTES or len(received)!=BYTES:
        raise ValueError('Incomplete sample readback')
    if received!=original:
        raise ValueError('FM-1 readback does not match staged sample')
    return {'bytes':BYTES,'crc32':f'{zlib.crc32(received)&0xffffffff:08x}',
            'sha256':hashlib.sha256(received).hexdigest()}
