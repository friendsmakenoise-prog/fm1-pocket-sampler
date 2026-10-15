"""Exact, fail-closed, additive patch on audited Stage G generated FM-1 source."""
from __future__ import annotations
import hashlib
import beta71_stage_g_controls as stage_g

PARENT_SHA='1cc81bbcabdbdfc8e146324ab295ba55e1b12f6e3f9df9eef5ee1976a294b840'
MARKER='BBOY USB PROJECT SYNC BETA72'
TARGET='FM-1_751'  # chosen to avoid equal-version M-UPGRADE refusal
OLD=stage_g.DISPATCH_NEW
NEW=OLD.replace(' && !bb71g_gap_service())',' && !bb71g_gap_service() && !bb72_sync_service())')
DECL='static __attribute__((noinline,used)) uint32_t bb72_sync_service(void);\n'
INC='#include "bb72_project_sync.c"\n'
ANCHOR='static const char BB71G_MARKER[]'  # this lives in included C, NOT generated source
SRC_INCLUDE='#include "bb71g_gap_read.c"\n'
EXPECTED_GUARD=stage_g.GUARD

def one(s,old,new):
    if s.count(old)!=1:raise ValueError(f'STOP: expected one anchor, found {s.count(old)}: {old[:80]}')
    return s.replace(old,new,1)

def patch(original_source):
    src=stage_g.patch(original_source)
    if hashlib.sha256(src.encode()).hexdigest()!=PARENT_SHA:
        raise ValueError('STOP: parent Stage G generated C unexpectedly changed')
    src=one(src,'static __attribute__((noinline,used)) uint32_t bb71g_gap_service(void);\n',
                'static __attribute__((noinline,used)) uint32_t bb71g_gap_service(void);\n'+DECL)
    src=one(src,SRC_INCLUDE,SRC_INCLUDE+INC)
    src=one(src,OLD,NEW)
    if src.count(EXPECTED_GUARD)!=1 or src.count(NEW)!=1 or src.count(INC)!=1:
        raise ValueError('STOP: dispatch, flash ownership guard or include changed')
    return src

def shadow_for_inherited(real_source):
    """Revert ONLY the three source-level sync insertions for inherited audits."""
    shadow=one(real_source,DECL,'')
    shadow=one(shadow,INC,'')
    shadow=one(shadow,NEW,OLD)
    if hashlib.sha256(shadow.encode()).hexdigest()!=PARENT_SHA:
        raise ValueError('STOP: inherited shadow no longer matches exact Stage G source')
    return shadow
