#!/usr/bin/env python3
"""Eight original FM-1 factory DX7 VMEM voices (128 packed bytes each).

Source: https://github.com/KingParamount/fm1-factory-presets
  banks/FM-1_factory_128voices_packed.bin
Git blob SHA1 for original 16384-byte bank: 529ae43435c1766206295ca5fbf69ace55eaeabb
Entries 0,1,2,3,32,33,34,35 in original order (0-based).

M-VAVE-original patch parameter payloads; project uses the recovered reference
solely to compare/emulate the user's FM-1 factory-sound behaviour.
"""
from __future__ import annotations
import hashlib

# Each continuous 256-character span is one DX7 packed VMEM voice.
# Kept as hex so source/binary fidelity can be audited byte for byte.
PACKED_HEX = '''
5f1d1432635f00002900130073184f02005f141432635f00000000000003006302005f1d1432635f0000000000003b185902005f141432635f0000000000003b086302005f32234e634b0000000000003b1c3a1c0060191943634b00000000000053086302005e435f3c3232323204060f21000028185049414e4f2031202020
5c36165a630000000000000038005e06005c50165a636363000000000048005e02005c50165a636363000000000060005e00005c503652636363000000000058005e02325c14165a6363610000000a0008005e02015c50165a636363000000000028005e00004b504b3c323232321f082300000020184f5247414e2031202020
410f0a3c632d000027001e0048086308004b140a32635f4b00270000002a0863020046140f41632d000027001e00280863080050190f37635f4b00270000004a086302005a1e1463635a005f00000000430c00040050190f3c635f61002700630c30006308005555555532323232040021000000400c53594e204c4541442031
6308072563616100480020020800430400630807256361610048001f0220004306006308072563605f0048001a0210004d020032060631635a5a003863000370085f01396305042561616100270f0c0560004f020035050f31635a5a002763000750085f0127614b5e42333132320e0f1b001f00191853594e20504144203120
134c384163553800000028003a0c630448632b374163000000000023003a0c4a1c005157164b635c0000000000003c105206004e57074b635c0000220900003b006302004a551946635f0000272300033b1c550a004a550a46635f0000000000003c006302005555555532323232070f1e000000381847554954415220312020
631d0157633d0c0020631301390063080063604f5763105a00200000003a0063000063636358633059003000000039005802006323105a63633100200000013a005f00006314145d6300000020000000380059020063140c4663503c0020000000380063020062626262323232320d0a312a0463200c44532047554954415231
5e23201163336363370a00032a0c4d0001633c2e13635d4c00000000003a1c63000063585e6363443363000000003a1463075c635a3263634a00003600000004104e0c0000363863003d4e003600000075076302006350192d63630000000000003a005e01005e435f3c323232320f061127390f180c424153532031202020
206338144663000000000000007f004b0e1563371632623d3e00000000003000542006635c7f32353d3e00000000003800540c00632316326356560000000000390455020063220f4655000000000000003a044a0e006318133763565600000000003a086302005e435f3c32323232100e23000500300c53594e20424153533120
'''
FACTORY_SLOTS = (0,1,2,3,32,33,34,35)
EXPECTED_NAMES = ('PIANO 1', 'ORGAN 1', 'SYN LEAD 1', 'SYN PAD 1',
                  'GUITAR 1','DS GUITAR1','BASS 1','SYN BASS1')

def packed_voices():
    bank=bytes.fromhex(''.join(PACKED_HEX.split()))
    if len(bank)!=128*len(FACTORY_SLOTS):
        raise ValueError(f'factory-packed selection has {len(bank)} bytes, expected 1024')
    voices=[bank[i*128:(i+1)*128] for i in range(len(FACTORY_SLOTS))]
    for i,v in enumerate(voices):
        n=v[118:128].decode('ascii').strip()
        if n!=EXPECTED_NAMES[i]:
            raise ValueError(f'factory slot {FACTORY_SLOTS[i]} name {n!r}, expected {EXPECTED_NAMES[i]!r}')
    return voices

def unpack_vmem_voice(b: bytes) -> bytes:
    """Lossless unpack of one 128-byte DX7 VMEM into 155-byte VCED.

    Format verified against Dexed Cartridge::packProgram and Yamaha VMEM bit map.
    """
    if len(b)!=128: raise ValueError('DX7 VMEM voice must have 128 bytes')
    v=bytearray(155)
    for op in range(6):
        p=17*op; u=21*op
        v[u:u+11]=b[p:p+11]
        v[u+11]=b[p+11]&3
        v[u+12]=(b[p+11]>>2)&3
        v[u+13]=b[p+12]&7
        v[u+14]=b[p+13]&3
        v[u+15]=(b[p+13]>>2)&7
        v[u+16]=b[p+14]
        v[u+17]=b[p+15]&1
        v[u+18]=(b[p+15]>>1)&31
        v[u+19]=b[p+16]
        v[u+20]=(b[p+12]>>3)&15
    v[126:135]=b[102:111]
    v[135]=b[111]&7
    v[136]=(b[111]>>3)&1
    v[137:141]=b[112:116]
    v[141]=b[116]&1
    v[142]=(b[116]>>1)&7
    v[143]=(b[116]>>4)&7
    v[144]=b[117]
    v[145:155]=b[118:128]
    return bytes(v)

def pack_vced_voice(v: bytes) -> bytes:
    if len(v)!=155: raise ValueError('DX7 VCED must have 155 bytes')
    b=bytearray(128)
    for op in range(6):
        p=17*op;u=21*op
        b[p:p+11]=v[u:u+11]
        b[p+11]=(v[u+11]&3)|((v[u+12]&3)<<2)
        b[p+12]=(v[u+13]&7)|((v[u+20]&15)<<3)
        b[p+13]=(v[u+14]&3)|((v[u+15]&7)<<2)
        b[p+14]=v[u+16]
        b[p+15]=(v[u+17]&1)|((v[u+18]&31)<<1)
        b[p+16]=v[u+19]
    b[102:111]=v[126:135]
    b[111]=(v[135]&7)|((v[136]&1)<<3)
    b[112:116]=v[137:141]
    b[116]=(v[141]&1)|((v[142]&7)<<1)|((v[143]&7)<<4)
    b[117]=v[144]
    b[118:128]=v[145:155]
    return bytes(b)

def validated_voices():
    ps=packed_voices();vs=[unpack_vmem_voice(x) for x in ps]
    for i,(a,b) in enumerate(zip(ps,vs)):
        if pack_vced_voice(b)!=a:
            raise ValueError(f'factory original VMEM voice {FACTORY_SLOTS[i]} roundtrip differs')
    return vs

def c_bank():
    vs=validated_voices()
    def row(v):
        return ','.join(str(b) for b in v)
    txt='static const uint8_t BB46_FACTORY_VCED[8][155] = {\n'
    for i,v in enumerate(vs):
        txt+=f'    /* {FACTORY_SLOTS[i]:03d} {EXPECTED_NAMES[i]} */\n    {{{row(v)}}},\n'
    txt+='};\n'
    txt+='_Static_assert(sizeof(BB46_FACTORY_VCED) == 8u*155u, "DX7 factory VCED length");\n'
    txt+='static const char *const BB46_FACTORY_NAMES[8] = {\n'
    txt+='    '+', '.join('"'+n.strip()+'"' for n in EXPECTED_NAMES)+'\n};\n'
    return txt

if __name__=='__main__':
    for slot,v in zip(FACTORY_SLOTS,validated_voices()):
        print(slot,v[145:155].decode('ascii').strip(), 'VCED_SHA256',hashlib.sha256(v).hexdigest())
