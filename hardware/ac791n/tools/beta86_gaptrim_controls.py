"""Beta 8.6: disable obsolete development-only NOR gap backup (SysEx 0x05).

No change to normal Companion identity, project sync 0x10..0x15, OTA or music DSP.
The old source remains under a reversible preprocessor guard.
"""
from __future__ import annotations
import hashlib
PARENT_SHA='21452931334298583789033663d929c7f9e5c0be991776076f32384ab0f5813f'
TARGET_SHA='5d8775cced52b26c61b5d24be2f30f69cfed23e63ace054f6d3a03cc124362de'
GAP_PARENT_SHA='436dd26203a540ade8de784331625aa5966272f61c97899b0266f73c73fd6e9b'
GAP_TARGET_SHA='ee813efd7f42842eadc554d52c43b9f9608d7aac758c906c56bdee3cfe88e662'
ENABLE='#define BBOY_PERFORMANCE_GAP_READ_DISABLED 1\n'
ANCHOR='#include "bb71g_gap_read.c"\n'
SIGNATURE='static __attribute__((noinline,used)) uint32_t bb71g_gap_service(void)\n{\n'
START='#if defined(BBOY_PERFORMANCE_GAP_READ_DISABLED) && BBOY_PERFORMANCE_GAP_READ_DISABLED\n    /* PERFORMANCE PROFILE: preserve OTA fallback; retired read-only NOR-gap backup. */\n    return 0u;\n#else\n'
END='#endif\n'

def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def patch_main(s):
    if sha(s)!=PARENT_SHA:raise ValueError('STOP: Beta 8.6 source parent not audited FM-1_771')
    if s.count(ANCHOR)!=1:raise ValueError('STOP: NOR include changed')
    result=s.replace(ANCHOR,ENABLE+ANCHOR,1)
    if sha(result)!=TARGET_SHA:raise ValueError('STOP: generated main source digest changed')
    return result

def shadow_main(s):
    if sha(s)!=TARGET_SHA:raise ValueError('STOP: Beta 8.6 main digest mismatch')
    if s.count(ENABLE+ANCHOR)!=1:raise ValueError('STOP: NOR guard duplicated or absent')
    result=s.replace(ENABLE+ANCHOR,ANCHOR,1)
    if sha(result)!=PARENT_SHA:raise ValueError('STOP: main reversal failed')
    return result

def patch_gap(s):
    if sha(s)!=GAP_PARENT_SHA:raise ValueError('STOP: pinned NOR service source differs')
    if s.count(SIGNATURE)!=1:raise ValueError('STOP: NOR service signature changed')
    p=s.index(SIGNATURE)+len(SIGNATURE)
    depth=1;i=p
    while depth:
        if s[i]=='{':depth+=1
        elif s[i]=='}':depth-=1
        i+=1
    if s[i-2:i]!='\n}':raise ValueError('STOP: NOR handler terminator changed')
    s=s[:i-1]+END+s[i-1:]
    s=s[:p]+START+s[p:]
    if sha(s)!=GAP_TARGET_SHA:raise ValueError('STOP: NOR profile source SHA changed')
    return s

def shadow_gap(s):
    if sha(s)!=GAP_TARGET_SHA:raise ValueError('STOP: NOR profile not recognised')
    if s.count(SIGNATURE+START)!=1:raise ValueError('STOP: missing NOR service wrapper')
    s=s.replace(SIGNATURE+START,SIGNATURE,1)
    p=s.index(SIGNATURE)+len(SIGNATURE)
    depth=1;i=p
    while depth:
        if s[i]=='{':depth+=1
        elif s[i]=='}':depth-=1
        i+=1
    if s[i-len(END)-1:i-1]!=END:raise ValueError('STOP: missing NOR closing guard')
    at=i-len(END)-1
    s=s[:at]+s[at+len(END):]
    if sha(s)!=GAP_PARENT_SHA:raise ValueError('STOP: original NOR service reversal failed')
    return s
