"""Beta 8.8.1 / FM-1_780 — small wet-only delay interpolation.

Source-pinned and reversible from the independently audited FM-1_779.
No change to the G.711 ring, feedback, send, FX UI, samples or LED logic.
No hardware IO or permission to write flash.
"""
from __future__ import annotations
import hashlib

PARENT_SHA = 'c43381709b23cc5409d1e3b473ca7d7644b33462523182d15fb3d8c40d699cf0'
TARGET_SHA = '4724aaa341b4097c8678bd18e73eeb1186422e62c997edd976ab5367149d303b'  # Exact digest of the pinned FM-1_779 -> 780 C source.
TARGET = 'FM-1_780'
MARKER = 'BB881 WET OUTPUT DECLICK 780'

EDITS = (
    (
        'static uint32_t bb77_tail,bb77_active;\n',
        'static uint32_t bb77_tail,bb77_active;\n'
        '/* FM-1_780 wet-output-only interpolation. 8 extra static bytes;\n'
        ' * leave bb77_wet_hold and its feedback path bit-for-bit unchanged. */\n'
        'static const char BB881_MARKER[] __attribute__((used))="BB881 WET OUTPUT DECLICK 780";\n'
        'static int32_t bb881_wet_out,bb881_wet_step;\n',
        'add eight-byte wet-output interpolation state',
    ),
    (
        '        bb77_wet_hold=bb77_ulaw_decode((uint8_t)(bb77_ring[read]^0xFFu))*256;\n'
        '    }\n'
        '    /* Shared return amount remains fixed at 60% for this hardware phase.',
        '        bb77_wet_hold=bb77_ulaw_decode((uint8_t)(bb77_ring[read]^0xFFu))*256;\n'
        '        /* Two adjacent stored samples, read one decimated frame apart.\n'
        '         * Interpolate the audible WET return at 44.1 kHz without\n'
        '         * touching G.711 encoding, feedback gain or the stored ring.\n'
        '         * Delay frames are always >=8, so read+1 is already stored. */\n'
        '        {uint32_t ahead=read+1u;int32_t next;\n'
        '         if(ahead==BB77_RING)ahead=0u;\n'
        '         next=bb77_ulaw_decode((uint8_t)(bb77_ring[ahead]^0xFFu))*256;\n'
        '         bb881_wet_out=bb77_wet_hold;\n'
        '         bb881_wet_step=(next-bb77_wet_hold)>>3u;}\n'
        '    }else{\n'
        '        bb881_wet_out+=bb881_wet_step;\n'
        '    }\n'
        '    /* Shared return amount remains fixed at 60% for this hardware phase.',
        'decode next stored frame and ramp wet output only',
    ),
    (
        '    sum=dry+(((int64_t)bb77_wet_hold*19661LL)>>15);',
        '    sum=dry+(((int64_t)bb881_wet_out*19661LL)>>15);',
        'use smoothed wet return while retaining old G.711 feedback',
    ),
    (
        '        if(!bb77_tail){bb77_active=0u;bb77_wet_hold=0;bb77_sum=0;}',
        '        if(!bb77_tail){bb77_active=0u;bb77_wet_hold=0;bb77_sum=0;\n'
        '            bb881_wet_out=0;bb881_wet_step=0;}',
        'clear wet interpolation when tail expires',
    ),
)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def patch(source: str) -> str:
    if sha(source) != PARENT_SHA:
        raise ValueError('STOP: expected exact audited FM-1_779 source SHA')
    result = source
    for old, new, label in EDITS:
        if result.count(old) != 1:
            raise ValueError(f'STOP: missing or ambiguous FM-1_780 source edit {label}: {result.count(old)}')
        result = result.replace(old, new, 1)
    if result.count(MARKER) != 1 or result.count('#define BB77_RING 2560u') != 1:
        raise ValueError('STOP: wet smoothing marker / original delay ring altered')
    if result.count('bb77_tail=352800u;') != 1:
        raise ValueError('STOP: original 8-second delay tail altered')
    if TARGET_SHA and sha(result) != TARGET_SHA:
        raise ValueError('STOP: FM-1_780 target generated-source SHA differs')
    return result


def shadow(source: str) -> str:
    if not TARGET_SHA or sha(source) != TARGET_SHA:
        raise ValueError('STOP: unverified FM-1_780 source for reverse check')
    result = source
    for old, new, label in reversed(EDITS):
        if result.count(new) != 1:
            raise ValueError(f'STOP: cannot reverse unique FM-1_780 edit {label}')
        result = result.replace(new, old, 1)
    if sha(result) != PARENT_SHA:
        raise ValueError('STOP: reversing 780 did not recover exact 779')
    return result


def validate_lineage(root):
    """Validate 773→775→778→779→780 from exactly pinned sources; no device IO."""
    from pathlib import Path
    import beta871_comp_punch_controls as ctrl775
    import beta878_chop_only_controls as ctrl778
    import beta880_memory_recovery_controls as ctrl779
    baseline = Path(root)/'hardware/ac791n/baselines/bboy_fm773_source.c'
    if not baseline.is_file() or sha(baseline.read_text()) != ctrl775.PARENT_SHA:
        raise ValueError('STOP: exact FM-1_773 baseline source missing or different')
    source775=ctrl775.patch(baseline.read_text())
    source778=ctrl778.patch(source775)
    if ctrl778.sha(source778) != ctrl778.TARGET_SHA:
        raise ValueError('STOP: 778 SHA invalid')
    orig=ctrl779.TARGET_SHA
    try:
        ctrl779.TARGET_SHA = PARENT_SHA
        source779=ctrl779.patch(source778)
        if ctrl779.shadow(source779) != source778:
            raise ValueError('STOP: 779 parent reverse invalid')
    finally:
        ctrl779.TARGET_SHA=orig
    source780=patch(source779)
    if not TARGET_SHA or sha(source780) != TARGET_SHA or shadow(source780) != source779:
        raise ValueError('STOP: 780 source SHA or exact 779 reverse invalid')
    return source779,source780
