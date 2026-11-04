"""B-BOY FM812 proposed combined DX7+Bass 8-KiB NOR image (HOST ONLY).

Keep the 50-voice BK11 header/map/packed-DX7 bytes completely unchanged.
Its historically FF-filled 1,600-byte tail can carry ten Bass VCED voices
(10*155=1550), a 16-byte independently CRC-protected BBS1 header and 34 FF.
NO new NOR sector is allocated. The legacy FM811 device intentionally rejects
this format; DO NOT send to FM811. Future FM812 firmware must validate it first.
"""
from __future__ import annotations
import hashlib
from pathlib import Path
import struct
import zlib

import bboy_dx7_wire as old_wire

SIZE=8192
BASS_MAGIC=b'BBS1'
BASS_VERSION=1
BASS_COUNT=10
VCED=155
TAIL_OFFSET=6592
HEADER_BYTES=16
BASS_START=TAIL_OFFSET+HEADER_BYTES
BASS_END=BASS_START+BASS_COUNT*VCED
assert BASS_END==8158 and SIZE-BASS_END==34
OP_LIMITS=(99,99,99,99,99,99,99,99,99,99,99,3,3,7,3,7,99,1,31,99,14)
GLOBAL_LIMITS=(99,)*8+(31,7,1)+(99,)*4+(1,5,7,48)

class BassBankError(ValueError):
    pass

def need(ok,reason):
    if not ok:raise BassBankError(reason)

def sha(b):return hashlib.sha256(b).hexdigest()
def crc(b):return zlib.crc32(b)&0xffffffff


def inspect_vced(v):
    need(len(v)==VCED, 'Bass voice needs 155-byte unpacked DX7 VCED')
    for op in range(6):
        for i,maximum in enumerate(OP_LIMITS):
            need(v[op*21+i]<=maximum,
                 f'Bass operator {op+1} field {i} out of range')
    for i,maximum in enumerate(GLOBAL_LIMITS):
        need(v[126+i]<=maximum,f'Bass global field {i} out of range')
    need(all(n<128 for n in v[145:155]), 'Bass name must be 7-bit ASCII')
    return v


def _base_check(image):
    """Validate BK11 header, map, DX7 voices, SHA without assuming FF tail."""
    need(len(image)==SIZE and image[:4]==b'BK11', 'not an 8192-byte BK11 bank')
    h=struct.unpack_from('<6I',image,4)
    need(h==(1,50,128,6400,crc(image[64:192]),crc(image[192:6592])),
         'invalid original BK11 map or packed DX7 CRC')
    need(struct.unpack_from('<I',image,60)[0]==crc(image[:60]) and
         hashlib.sha256(image[64:6592]).digest()==image[28:60],
         'BK11 header CRC or SHA mismatch')
    need(sha(image[64:192])==old_wire.MAP_SHA and
         sorted(x for x in image[64:192] if x!=255)==list(range(50)),
         'unexpected original 128-position preset map')


def inspect_bank(image,*,require_bass=False):
    """Accept valid legacy BK11 or new, stricter BK11+BBS1 image."""
    _base_check(image)
    tail=image[TAIL_OFFSET:]
    if tail==b'\xff'*1600:
        need(not require_bass,'FM812 bank is missing BBS1 Bass voices')
        return {'image_sha256':sha(image),'bytes':SIZE,'dx7_voices':50,
                'bass_voices':0,'format':'BK11-legacy'}
    need(tail[:4]==BASS_MAGIC, 'unknown non-erased BK11 tail')
    version,count,size,flags,voices_crc=struct.unpack_from('<HHHHI',tail,4)
    need((version,count,size,flags)==(BASS_VERSION,BASS_COUNT,VCED,0),
         'wrong Bass bank version, count, VCED size or reserved flags')
    voices=image[BASS_START:BASS_END]
    need(voices_crc==crc(voices),'Bass extension voice CRC mismatch')
    need(image[BASS_END:]==b'\xff'*(SIZE-BASS_END),'Bass bank padding not FF')
    for i in range(BASS_COUNT):
        inspect_vced(voices[i*VCED:(i+1)*VCED])
    return {'image_sha256':sha(image),'bytes':SIZE,'dx7_voices':50,
            'bass_voices':10,'format':'BK11+BBS1'}


def read_bank(path,*,require_bass=False):
    p=Path(path).expanduser()
    need(p.is_file() and not p.is_symlink() and p.stat().st_size==SIZE,
         'missing/symlinked/wrong-size BK11 image')
    data=p.read_bytes()
    inspect_bank(data,require_bass=require_bass)
    return data


def assemble_bass(base,voices):
    """Rebuild only tail; preserves every existing DX7 voice and preset mapping."""
    inspect_bank(base)
    need(len(voices)==BASS_COUNT,'exactly 10 bass VCED voices required')
    for v in voices:inspect_vced(v)
    packed=b''.join(voices)
    tail=bytearray(b'\xff'*1600)
    tail[:4]=BASS_MAGIC
    struct.pack_into('<HHH',tail,4,BASS_VERSION,BASS_COUNT,VCED)
    struct.pack_into('<H',tail,10,0)
    struct.pack_into('<I',tail,12,crc(packed))
    tail[HEADER_BYTES:HEADER_BYTES+len(packed)]=packed
    result=base[:TAIL_OFFSET]+bytes(tail)
    inspect_bank(result,require_bass=True)
    need(result[:TAIL_OFFSET]==base[:TAIL_OFFSET],
         'DX7 packed bank or map was changed')
    return result


def replace_bass(image, index, voice):
    inspect_bank(image,require_bass=True)
    need(type(index) is int and 0<=index<10,'Bass target must be 0..9')
    inspect_vced(voice)
    all_voices=[image[BASS_START+i*VCED:BASS_START+(i+1)*VCED]
                for i in range(BASS_COUNT)]
    all_voices[index]=bytes(voice)
    result=assemble_bass(image,all_voices)
    need(result[:TAIL_OFFSET]==image[:TAIL_OFFSET],
         'changing bass unexpectedly altered DX7 data')
    for i in range(10):
        if i!=index:
            need(result[BASS_START+i*VCED:BASS_START+(i+1)*VCED]==
                 image[BASS_START+i*VCED:BASS_START+(i+1)*VCED],
                 'unselected bass voice changed')
    return result


def from_vmem(packed):
    """Decode a Yamaha DX7 128-byte packed voice to 155-byte VCED like BK11B C."""
    need(len(packed)==128 and all(x<128 for x in packed),
         'VMEM packed DX7 voice must contain exactly 128 7-bit values')
    v=bytearray(155)
    for op in range(6):
        p=op*17;u=op*21
        v[u:u+11]=packed[p:p+11]
        v[u+11]=packed[p+11]&3
        v[u+12]=(packed[p+11]>>2)&3
        v[u+13]=packed[p+12]&7
        v[u+14]=packed[p+13]&3
        v[u+15]=(packed[p+13]>>2)&7
        v[u+16]=packed[p+14]
        v[u+17]=packed[p+15]&1
        v[u+18]=(packed[p+15]>>1)&31
        v[u+19]=packed[p+16]
        v[u+20]=(packed[p+12]>>3)&15
    v[126:135]=packed[102:111]
    v[135]=packed[111]&7
    v[136]=(packed[111]>>3)&1
    v[137:141]=packed[112:116]
    v[141]=packed[116]&1
    v[142]=(packed[116]>>1)&7
    v[143]=(packed[116]>>4)&7
    v[144]=packed[117]
    v[145:155]=packed[118:128]
    return bytes(inspect_vced(v))


def name(v):
    inspect_vced(v)
    return bytes(v[145:155]).decode('ascii',errors='replace').strip() or '(unnamed)'
