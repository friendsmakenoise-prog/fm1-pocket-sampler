#!/usr/bin/env python3
"""Pinned original FM-1 128-voice DX7 VMEM cartridge, 128*128 bytes.

Recovered by KingParamount/fm1-factory-presets, published with CC0 capture
contribution; voice parameter rights trace to original Yamaha/DX7 community.
This loader deliberately does NOT substitute a different 128-patch bank.
"""
from __future__ import annotations
import hashlib
import os
import urllib.request
from pathlib import Path

BANK_URL = 'https://raw.githubusercontent.com/KingParamount/fm1-factory-presets/main/banks/FM-1_factory_128voices_packed.bin'
GIT_BLOB_SHA1 = '529ae43435c1766206295ca5fbf69ace55eaeabb'
BANK_BYTES = 128*128
ORIGINAL_SLOTS=(0,1,2,3,32,33,34,35)
EXPECTED_NAMES=('PIANO 1','ORGAN 1','SYN LEAD 1','SYN PAD 1','GUITAR 1','DS GUITAR1','BASS 1','SYN BASS1')


def validate_bank(raw: bytes, factory_reference=None):
    if len(raw) != BANK_BYTES:
        raise ValueError(f'FM1 factory 128 bank size mismatch {len(raw)} != {BANK_BYTES}')
    got=hashlib.sha1(b'blob '+str(len(raw)).encode('ascii')+b'\0'+raw).hexdigest()
    if got!=GIT_BLOB_SHA1:
        raise ValueError(f'FM1 factory bank Git blob mismatch {got}')
    chunks=[raw[i*128:(i+1)*128] for i in range(128)]
    for k,(pos,expected) in enumerate(zip(ORIGINAL_SLOTS,EXPECTED_NAMES)):
        if factory_reference is not None and chunks[pos] != factory_reference[k]:
            raise ValueError(f'Original FM1 factory slot {pos} not byte-identical to validated Beta 4.6 source')
        name=chunks[pos][118:128].decode('ascii').strip()
        if name!=expected:
            raise ValueError(f'Unexpected original FM1 factory slot {pos}: {name!r}')
    for i,entry in enumerate(chunks):
        if any(x < 32 or x > 126 for x in entry[118:128]):
            raise ValueError(f'Nonprintable voice name at slot {i}')
    return chunks


def load_bank(cache_file:Path, factory_reference=None):
    cache_file=Path(cache_file)
    explicit=os.environ.get('FM1_FACTORY128_BIN')
    sources=([Path(explicit)] if explicit else [])+[cache_file]
    for file in sources:
        if file.is_file():
            try:
                blob=file.read_bytes()
                validate_bank(blob,factory_reference)
                return blob
            except ValueError as e:
                raise SystemExit(f'STOP: corrupt/untrusted FM1 factory-bank file {file}: {e}')
    try:
        with urllib.request.urlopen(BANK_URL,timeout=25) as response:
            blob=response.read(BANK_BYTES+1)
    except Exception as e:
        raise SystemExit('STOP: cannot fetch exact original FM1 factory bank. '
                         'Place FM-1_factory_128voices_packed.bin in hardware/ac791n/build/ '
                         'or set FM1_FACTORY128_BIN to the verified file. '+str(e))
    try:validate_bank(blob,factory_reference)
    except ValueError as e:raise SystemExit('STOP: downloaded bank validation failed: '+str(e))
    cache_file.parent.mkdir(parents=True,exist_ok=True)
    cache_file.write_bytes(blob)
    return blob


def unpack_vmem(b:bytes):
    if len(b)!=128:raise ValueError('VMEM format requires 128-byte voice')
    v=bytearray(155)
    for op in range(6):
        p=17*op;u=21*op
        v[u:u+11]=b[p:p+11]
        v[u+11]=b[p+11]&3;v[u+12]=(b[p+11]>>2)&3
        v[u+13]=b[p+12]&7;v[u+14]=b[p+13]&3
        v[u+15]=(b[p+13]>>2)&7;v[u+16]=b[p+14]
        v[u+17]=b[p+15]&1;v[u+18]=(b[p+15]>>1)&31
        v[u+19]=b[p+16];v[u+20]=(b[p+12]>>3)&15
    v[126:135]=b[102:111]
    v[135]=b[111]&7;v[136]=(b[111]>>3)&1
    v[137:141]=b[112:116]
    v[141]=b[116]&1;v[142]=(b[116]>>1)&7;v[143]=(b[116]>>4)&7
    v[144]=b[117];v[145:155]=b[118:128]
    return bytes(v)


def c_bank(raw:bytes):
    # Verified before C source generation. Never materialise 128 expanded VCED
    # arrays: the hardware needs exactly one selected 155-byte scratch patch.
    validate_bank(raw)
    def row(x):return ','.join(str(b) for b in x)
    lines=[
      '/* Original FM1 factory DX7 VMEM: pinned Git blob '+GIT_BLOB_SHA1+' */',
      '#define BB54_FACTORY_COUNT 128u',
      'static const char BB54_BANK_MARKER[] __attribute__((used)) = "FM FACTORY 128 VOICES 958";',
      'static const uint8_t BB54_PACKED[BB54_FACTORY_COUNT][128] = {']
    for i in range(128):lines.append('    {'+row(raw[i*128:(i+1)*128])+'},')
    lines.extend(['};',
      '_Static_assert(sizeof(BB54_PACKED)==16384u,"FM1 128 voice VMEM bank length");',
      'static uint8_t bb54_vced[155];',
      'static uint8_t bb54_cached_index=255u;',
      'static char bb54_label[16];',
    ])
    lines.append(r'''
static const uint8_t *bb54_voice_data(void)
{
    uint32_t idx=(uint32_t)bb46_factory_index,op,p,u,i;
    const uint8_t *b;
    uint8_t *v=bb54_vced;
    if(idx>=BB54_FACTORY_COUNT){
        /* Keep the fully validated original eight-voice VCED payload and
         * diagnostic A-E bank reachable for stock/binary parity checks. */
        if(idx<BB54_FACTORY_COUNT+BB46_FACTORY_COUNT)
            return BB46_FACTORY_VCED[idx-BB54_FACTORY_COUNT];
        return BB_DX7_VOICE_BANK[bb_patch_index];
    }
    if(bb54_cached_index==(uint8_t)idx)return bb54_vced;
    b=BB54_PACKED[idx];
    for(op=0u;op<6u;op++){
        p=op*17u;u=op*21u;
        for(i=0u;i<11u;i++)v[u+i]=b[p+i];
        v[u+11u]=b[p+11u]&3u;
        v[u+12u]=(b[p+11u]>>2u)&3u;
        v[u+13u]=b[p+12u]&7u;
        v[u+14u]=b[p+13u]&3u;
        v[u+15u]=(b[p+13u]>>2u)&7u;
        v[u+16u]=b[p+14u];
        v[u+17u]=b[p+15u]&1u;
        v[u+18u]=(b[p+15u]>>1u)&31u;
        v[u+19u]=b[p+16u];
        v[u+20u]=(b[p+12u]>>3u)&15u;
    }
    for(i=0u;i<9u;i++)v[126u+i]=b[102u+i];
    v[135]=b[111]&7u;v[136]=(b[111]>>3u)&1u;
    for(i=0u;i<4u;i++)v[137u+i]=b[112u+i];
    v[141]=b[116]&1u;v[142]=(b[116]>>1u)&7u;
    v[143]=(b[116]>>4u)&7u;v[144]=b[117];
    for(i=0u;i<10u;i++)v[145u+i]=b[118u+i];
    /* Human-friendly 001..128 label, same preset throughout note lifetime. */
    i=idx+1u;
    bb54_label[0]=(char)('0'+((i/100u)%10u));
    bb54_label[1]=(char)('0'+((i/10u)%10u));
    bb54_label[2]=(char)('0'+(i%10u));bb54_label[3]=' ';
    for(i=0u;i<10u;i++)bb54_label[i+4u]=(char)b[118u+i];
    bb54_label[14]=0;
    bb54_cached_index=(uint8_t)idx;
    return bb54_vced;
}
static const char *bb54_voice_name(void)
{
    (void)bb54_voice_data();
    return bb46_factory_index<BB54_FACTORY_COUNT?bb54_label:"ENGINEERING";
}
''')
    return '\n'.join(lines)
