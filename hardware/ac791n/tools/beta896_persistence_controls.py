"""FM-1_785: strictly reversible FM-1_783 main C HOME journal bridge patch.

The only hardware behaviour enabled is original RAM SAVE/LOAD. The complete
journal source is kept host-only until physical ownership is established;
linking dead NOR code consumed the protected app reserve.
"""
from __future__ import annotations
import hashlib

BASE_SHA='c978a47a2a76aa5ab465be2b121aa3d275461388c27d47c30b884e627b9c546c'
TARGET='FM-1_785'
MARKER='BB785 PERSISTENCE BRIDGE SAFE RAM 785'
LEGACY_MARKER='BB783 SAVE HOME RAM SNAPSHOT 783'
JOURNAL_INCLUDE='#include "bbn_persistence_bridge.c"\n'
EDITS=(
    ('static void bb783_home_save_controls(uint32_t pressed,uint32_t released,',
     'static void bb785_save_after_snapshot(void);\n'
     'static void bb785_load_or_restore(uint32_t notes);\n'
     'static void bb783_home_save_controls(uint32_t pressed,uint32_t released,',
     'forward declarations'),
    ('bb783_save_long=1u;bb71_restore_snapshot(notes);',
     'bb783_save_long=1u;bb785_load_or_restore(notes);',
     'long-SAVE RAM/persistent load bridge'),
    ('if(!bb783_save_long)bb71_take_snapshot(notes);',
     'if(!bb783_save_long){bb71_take_snapshot(notes);bb785_save_after_snapshot();}',
     'short-SAVE RAM/persistent save bridge'),
    ('"SAVE / HOLD LOAD"',
     '"RAM SAVE / LOAD"',
     'explicitly indicate not yet persistent'),
)

def sha(value:str)->str:return hashlib.sha256(value.encode('utf-8')).hexdigest()

def replace_exact(s,old,new,why):
    if s.count(old)!=1:raise ValueError('STOP: missing/duplicated FM785 anchor '+why)
    return s.replace(old,new,1)

def patch(s:str)->str:
    if sha(s)!=BASE_SHA:raise ValueError('STOP: incoming main source is not audited FM-1_783')
    out=s
    for old,new,why in EDITS:out=replace_exact(out,old,new,why)
    if JOURNAL_INCLUDE.strip() in out:raise ValueError('STOP: journal already included')
    out+='\n/* FM-1_785 compact RAM-safe journal seam; hardware adapter not linked. */\n'+JOURNAL_INCLUDE
    if out.count(LEGACY_MARKER)!=1 or out.count(JOURNAL_INCLUDE)!=1:
        raise ValueError('STOP: incorrect linked marker/include contract')
    return out

def shadow(s:str)->str:
    suffix='\n/* FM-1_785 compact RAM-safe journal seam; hardware adapter not linked. */\n'+JOURNAL_INCLUDE
    if not s.endswith(suffix):raise ValueError('STOP: unexpected tail in FM-1_785 main source')
    out=s[:-len(suffix)]
    for old,new,why in reversed(EDITS):out=replace_exact(out,new,old,why)
    if sha(out)!=BASE_SHA:raise ValueError('STOP: failed to reverse to exact FM-1_783')
    return out
