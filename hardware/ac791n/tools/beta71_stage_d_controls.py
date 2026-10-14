"""Fail-closed Stage D extension of the proven Stage C HOME REC RAM snapshot.

Requires original pinned generated FM-1_994 source. This patch uses the exact
Stage C source transformation, replaces only its snapshot routines with the
Stage D musical-state module and increases RAM buffer with explicit memory gate.
Never authorises flash reads/writes/erases or USB update changes.
"""
from __future__ import annotations
import hashlib
import beta71_ram_controls as stage_c

PINNED_SOURCE_SHA = stage_c.PINNED_SOURCE_SHA
PINNED_997_FW_SHA = '04b94a20461eddfa1bf60afccd3b63e50385d0a4fa15599d1f82c24ed865dba6' # FM-1_998 hardware-confirmed
BANK_997_SHA=stage_c.BANK_997_SHA
MARKER='BBOY RAM MUSICAL STATE 71 STAGE D'
STAGE_C_PATCHED_SHA=stage_c.PINNED_PATCHED_SHA

def patch(source:str)->str:
    first=stage_c.patch(source)
    if hashlib.sha256(first.encode()).hexdigest()!=STAGE_C_PATCHED_SHA:
        raise ValueError('STOP: generated Stage C does not match independently audited source')
    begin='static void bb71_take_snapshot(uint32_t notes)\n{'
    end='static void bb71_home_rec_controls(uint32_t pressed,uint32_t released,'
    if first.count(begin)!=1 or first.count(end)!=1:raise ValueError('STOP: Stage C RAM save/restore anchors missing')
    a=first.index(begin);b=first.index(end)
    if not a<b:raise ValueError('STOP: source order changed')
    first=first[:a]+'#include "bb71_stage_d.c"\n'+first[b:]
    pairs=[
       ('#define BB71_RAM_CAP 1024u','#define BB71_RAM_CAP 8192u'),
       ('static uint8_t bb71_capture_payload[BB71_SECPAY];','/* Stage D uses bounded independent capture sections. */'),
       ('bb71_status==4u?"NO VALID SNAPSHOT":"REC SAVE / HOLD LOAD"',
        'bb71_status==4u?"NO VALID SNAPSHOT":(bb71_status==5u?"SNAPSHOT FULL":"REC SAVE / HOLD LOAD")'),
    ]
    for old,new in pairs:
        if first.count(old)!=1:raise ValueError('STOP: expected Stage C integration anchor changed: '+old)
        first=first.replace(old,new,1)
    if first.count('#include "bb71_stage_d.c"')!=1 or first.count(stage_c.MARKER)!=1:
        raise ValueError('STOP: incorrect native Stage D inclusion')
    if '#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)' not in first:
        raise ValueError('STOP: original OTA-only flash owner guard absent')
    return first
