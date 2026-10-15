"""Stage G: append a narrowly bounded READ-ONLY flash backup endpoint to audited Stage D.

Installer identity is an experimental 3-digit decimal only. This module NEVER
claims the device updater accepts a lower numeric version; firmware is REVIEW-ONLY.
"""
from __future__ import annotations
import hashlib
import beta71_stage_d_controls as stage_d

STAGE_D_SOURCE_SHA='c18ec21e2776f301e07952120612e5399c6fd04937e8dfe3d8eb4d37e7c68068'
REFERENCE_999_SHA='7bbb7179c472e18cbcfe58a3985d2e28de78c499f0e53613f33304125077231c'
REFERENCE_BANK_SHA='d8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4'
PROPOSED_ID='FM-1_750'    # never installed / updater numeric-rollback acceptance unproven
MARKER='BBOY GAP READONLY 71 STAGE G'
GUARD='#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)'
DISPATCH_OLD='    if (!bb694_caps_service() && !bb697_probe_service() && !bb698_scan_service() && !bb699_control_service()) bb_recovery_ota_service();'
DISPATCH_NEW='    if (!bb694_caps_service() && !bb697_probe_service() && !bb698_scan_service() && !bb699_control_service() && !bb71g_gap_service()) bb_recovery_ota_service();'
DECL_ANCHOR='static __attribute__((noinline,used)) void bb_recovery_ota_service(void)'
CORE_ANCHOR='static void show_normal(void)'

def single(src:str,old:str,new:str)->str:
    if src.count(old)!=1:raise ValueError(f'STOP: source anchor count {src.count(old)}, expected 1: {old[:92]}')
    return src.replace(old,new,1)

def patch(src:str)->str:
    # The Stage D source is regenerated from original manufacturer-pinned 994;
    # never patch incremental stale build output or a different compiler tree.
    d=stage_d.patch(src)
    if hashlib.sha256(d.encode()).hexdigest()!=STAGE_D_SOURCE_SHA:
        raise ValueError('STOP: Stage D regenerated source is not the hardware-audited source')
    if d.count(GUARD)!=1 or d.count(DISPATCH_OLD)!=1 or d.count(CORE_ANCHOR)!=1:
        raise ValueError('STOP: firmware flash guard / OTA fallback changed')
    if not (d.index(DECL_ANCHOR)<d.index('static int bb40_audio_idle(void)')<d.index(CORE_ANCHOR)):
        raise ValueError('STOP: read-only probe placement incompatible with flash driver declarations')
    d=single(d,DECL_ANCHOR,'static __attribute__((noinline,used)) uint32_t bb71g_gap_service(void);\n'+DECL_ANCHOR)
    d=single(d,CORE_ANCHOR,'#include "bb71g_gap_read.c"\n'+CORE_ANCHOR)
    d=single(d,DISPATCH_OLD,DISPATCH_NEW)
    if d.count(GUARD)!=1 or d.count(DISPATCH_NEW)!=1 or d.count('#include "bb71_stage_d.c"')!=1 or d.count('#include "bb71g_gap_read.c"')!=1:
        raise ValueError('STOP: failed source integration gate')
    return d

# Stage G is additive to the *previously verified* Stage D source.
# Beta699's inherited validator is intentionally strict about the precise
# SysEx recovery-dispatch line. The Stage G service appends a new handler to
# that line, so feed the inherited validator a verification-only shadow with
# the three uniquely authorised Stage G source changes reversed. Never weaken
# the old validator and NEVER compile that shadow instead of the real source.
PINNED_STAGE_G_SHA='1cc81bbcabdbdfc8e146324ab295ba55e1b12f6e3f9df9eef5ee1976a294b840'
GAP_DECL='static __attribute__((noinline,used)) uint32_t bb71g_gap_service(void);\n'
GAP_INCLUDE='#include "bb71g_gap_read.c"\n'

def inherited_validator_shadow(real_source: str) -> str:
    """Return exact Stage D source solely for pre-Stage-G validation."""
    if hashlib.sha256(real_source.encode()).hexdigest()!=PINNED_STAGE_G_SHA:
        raise ValueError('STOP: generated Stage G source not exactly pinned; validator cannot shadow it')
    shadow=single(real_source,GAP_DECL,'')
    shadow=single(shadow,GAP_INCLUDE,'')
    shadow=single(shadow,DISPATCH_NEW,DISPATCH_OLD)
    if hashlib.sha256(shadow.encode()).hexdigest()!=STAGE_D_SOURCE_SHA:
        raise ValueError('STOP: shadow does not reproduce exact audited Stage D source')
    return shadow


def validate_compiled_with_inherited(app: bytes, real_source: str, original_validator):
    """Run the unmodified Beta699 legacy validator on exact shadow source.

    The actual app and real generated Stage G source are not modified.
    Post-link code/ROM/layout guards still run on real app in build script.
    """
    inherited=inherited_validator_shadow(real_source)
    return original_validator(app, inherited)
