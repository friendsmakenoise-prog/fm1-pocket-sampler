"""Beta 8.7.1: increase usable VCA gain reduction and reduce DSP code.
Pinned to independently audited 773 source (unchanged code in 774 sample-only).
"""
import hashlib
PARENT_SHA='9143d7ccaa89d08168b1f497ecb52339ab6a1f1b43179afd1dd363088565c87c'
TARGET_SHA='9cec28c19543e31ec95cf1c5c09ded638c982fa4f372df7d1f4e2cf944d21070'
OLD_TARGET='static uint16_t bb87_normal_target(uint16_t peak,uint8_t amount)\n{\n    uint32_t threshold,scaled;\n    if(!amount)return 32768u;\n    threshold=350u+(uint32_t)(100u-amount)*18u;\n    if((uint32_t)peak<=threshold)return 32768u;\n    scaled=(threshold<<15)/(uint32_t)peak;\n    return (uint16_t)((32768u+scaled)>>1); /* 2:1 feed-forward */\n}'
NEW_TARGET='static uint16_t bb87_normal_target(uint16_t peak,uint8_t amount)\n{\n    uint32_t threshold,cut;\n    if(!amount)return 32768u;\n    /* Soft-to-strong VCA: 0..12 dB peak reduction, no variable divide. */\n    threshold=160u+(uint32_t)(100u-amount)*12u;\n    if((uint32_t)peak<=threshold)return 32768u;\n    cut=(((uint32_t)peak-threshold)*(uint32_t)amount)>>2;\n    if(cut>24576u)cut=24576u;\n    return (uint16_t)(32768u-cut);\n}'
OLD_PEAK='    m=bb87_abs16(high);\n    if(bb87_abs16(x)>>2>m)m=(uint16_t)(bb87_abs16(x)>>2);'
NEW_PEAK='    m=bb87_abs16(high);\n    {uint16_t floor=(uint16_t)(bb87_abs16(x)>>2);\n     if(floor>m)m=floor;}'
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def patch(s):
    if sha(s)!=PARENT_SHA:raise ValueError('STOP: FM-1_773 compressor source does not match pinned audited source')
    for old,new in [(OLD_TARGET,NEW_TARGET),(OLD_PEAK,NEW_PEAK)]:
        if s.count(old)!=1:raise ValueError('STOP: ambiguous or missing VCA source anchor')
        s=s.replace(old,new,1)
    if sha(s)!=TARGET_SHA:raise ValueError('STOP: generated compressor source digest differs')
    return s
def shadow(s):
    if sha(s)!=TARGET_SHA:raise ValueError('STOP: revised compressor source digest differs')
    for old,new in [(OLD_PEAK,NEW_PEAK),(OLD_TARGET,NEW_TARGET)]:
        if s.count(new)!=1:raise ValueError('STOP: cannot reverse changed VCA anchor')
        s=s.replace(new,old,1)
    if sha(s)!=PARENT_SHA:raise ValueError('STOP: revised source not reversibly identical to 773')
    return s
