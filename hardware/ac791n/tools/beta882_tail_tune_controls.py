"""B-Boy Beta 8.8.2 / FM-1_781: shorter musical delay tail.

Exact 780 source -> 781 changes only: FX1 feedback cap (88->78),
5-second idle tail (8->5), and 16384-frame wet-only end fade.
No additional audio buffers, storage, USB or hardware-device access.
"""
from __future__ import annotations
import hashlib
PARENT_SHA='4724aaa341b4097c8678bd18e73eeb1186422e62c997edd976ab5367149d303b'
TARGET_SHA='610b515305939ccfb39df7004e9e9a8a07d9bb89ab8811ed624f61e467f02e2f'
TARGET='FM-1_781'
MARKER='BB882 FIVE SECOND TAIL FADE 781'
EDITS=(
    ('static const char BB881_MARKER[] __attribute__((used))="BB881 WET OUTPUT DECLICK 780";',
     'static const char BB881_MARKER[] __attribute__((used))="BB881 WET OUTPUT DECLICK 780";\n/* Beta 8.8.2: 5-second maximum tail and 16384-frame wet-only shutdown fade.\n * Preserve the 2560-byte ring, 8-sample de-click interpolation and feedback codec. */\nstatic const char BB882_MARKER[] __attribute__((used))="BB882 FIVE SECOND TAIL FADE 781";',
     'marker'),
    ('static void bb77_delay_prepare(uint32_t bpm)\n{\n    uint32_t n=0u,quarter;\n',
     'static void bb77_delay_prepare(uint32_t bpm)\n{\n    uint32_t n=0u,quarter;\n    /* Also normalise a value restored by older project state before the\n     * cached mode/tempo early-return; UI and DSP then agree on 78% max. */\n    if(bb74_feedback>78u)bb74_feedback=78u;\n',
     'cap loaded feedback'),
    ('if(clipped){bb77_active=1u;bb77_tail=352800u;} /* 8s max tail */',
     'if(clipped){bb77_active=1u;bb77_tail=220500u;} /* 5s maximum after last send */',
     'five second active timer'),
    ('     * Existing GLO K2 sets 0..88% feedback (not a master send amount). */',
     '     * Existing GLO K2 sets 0..78% feedback (not a master send amount). */',
     'feedback documentation'),
    ('    sum=dry+(((int64_t)bb881_wet_out*19661LL)>>15);',
     '    /* Keep full-fidelity dry audio and the original gritty feedback path.\n     * Fade only the audible wet output over the final 16384 samples\n     * (~372 ms at 44.1 kHz). Power-of-two scale avoids a variable divide\n     * and reaches near-silence before the existing tail-off reset. */\n    {int64_t wet=(((int64_t)bb881_wet_out*19661LL)>>15);\n     if(!bb77_frame_send && bb77_tail<16384u)\n         wet=(wet*(int64_t)bb77_tail)>>14u;\n     sum=dry+wet;}',
     'wet-only final fade'),
    ('if(next>88)next=88;',
     'if(next>78)next=78;',
     'feedback knob cap'),
)

def sha(source:str)->str:
    return hashlib.sha256(source.encode('utf-8')).hexdigest()

def patch(source:str)->str:
    if sha(source)!=PARENT_SHA:
        raise ValueError('STOP: expected exact FM-1_780 source')
    out=source
    for old,new,label in EDITS:
        if out.count(old)!=1:
            raise ValueError('STOP: missing/ambiguous 781 edit '+label)
        out=out.replace(old,new,1)
    if sha(out)!=TARGET_SHA or out.count(MARKER)!=1:
        raise ValueError('STOP: 781 source fingerprint or marker mismatch')
    if (out.count('#define BB77_RING 2560u')!=1 or
        out.count('bb77_tail=220500u;')!=1 or
        out.count('if(next>78)next=78;')!=1 or
        out.count('BB881 WET OUTPUT DECLICK 780')!=1):
        raise ValueError('STOP: 781 intended delay geometry missing')
    return out

def shadow(source:str)->str:
    if sha(source)!=TARGET_SHA:
        raise ValueError('STOP: unverified 781 generated source')
    out=source
    for old,new,label in reversed(EDITS):
        if out.count(new)!=1:
            raise ValueError('STOP: cannot reverse 781 edit '+label)
        out=out.replace(new,old,1)
    if sha(out)!=PARENT_SHA:
        raise ValueError('STOP: reversing 781 did not recover exact 780')
    return out

def validate_lineage(root):
    """Verify pinned 773->775->778->779->780->781, no device operations."""
    from pathlib import Path
    import beta881_delay_declick_controls as base
    s779,s780=base.validate_lineage(Path(root))
    if sha(s780)!=PARENT_SHA:
        raise ValueError('STOP: exact 780 parent source unavailable')
    s781=patch(s780)
    if shadow(s781)!=s780:
        raise ValueError('STOP: cannot reverse final source')
    return s780,s781
