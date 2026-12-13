#!/usr/bin/env python3
"""Exact FM846 render-call seam. Source-only; no physical worker activation."""
import hashlib,zipfile,sys
from pathlib import Path
ZIP='e2dab923078785737ac5b9309fa2a7b4477991e232314d310cf2ad467323ec52'
SOURCE='B242_FM846_FILTER_CHARACTERS_REVIEW_ONLY_DO_NOT_FLASH.c'
MAIN='23db55230155cc3769e0879687a4421b84b5e9c388a8928c6dab40e8bcc5bb58'
BLOCK='0a6dabaf107d5899204aaf7e7a39e3014ee7fbfaa15a2e822575402f97888ec1'
def sha(b):return hashlib.sha256(b).hexdigest()
def transform(s):
    if sha(s.encode())!=MAIN:raise ValueError('exact FM846 main required')
    a=s.index('        if(bb_msfa_voice_active(&bb_voice))bb_msfa_voice_compute');b=s.index('        now=fm1_ticks();bb212_work[1]',a)
    old=s[a:b]
    if sha(old.encode())!=BLOCK:raise ValueError('render block drift')
    new='''#ifdef B250_REVIEW_PARALLEL
        bb_msfa_voice_t *v250[7]={&bb_voice,&bb47_extra_voice,&bb55_voice3,&bb55_voice4,&bb58_voice5,&bb58_voice6,&bb65_voice};
        int32_t *o250[7]={bb_msfa_block,bb47_extra_block,bb55_block3,bb55_block4,bb58_block5,bb58_block6,bb65_block};
        if(b250_render(b250_get_link(),v250,o250)==B250_FATAL)b250_audio_fault();
#else
'''+old+'#endif\n'
    inc='#include "bboy_msfa_core.h"'
    add='''
#ifdef B250_REVIEW_PARALLEL
#include "b250_render.h"
extern b250_link *b250_get_link(void);
extern void b250_audio_fault(void) __attribute__((noreturn));
#endif'''
    if s.count(inc)!=1:raise ValueError('header anchor drift')
    candidate=(s[:a]+new+s[b:]).replace(inc,inc+add,1)
    if candidate.replace(inc+add,inc,1).replace(new,old,1)!=s:raise ValueError('unexpected source edit')
    return candidate
if __name__=='__main__':
    raw=Path(sys.argv[1]).read_bytes()
    if sha(raw)!=ZIP:raise SystemExit('STOP: exact native archive required')
    with zipfile.ZipFile(sys.argv[1]) as z:
        if z.testzip():raise SystemExit('STOP: ZIP CRC')
        s=z.read(SOURCE).decode()
    c=transform(s);print('PASS source-only',sha(c.encode()),'default exact original voice block retained; no physical activation')
