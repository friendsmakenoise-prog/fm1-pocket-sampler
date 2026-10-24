"""Beta 8.9.1 / FM-1_783: use hardware SAVE (bit 9) for HOME RAM capture/restore.

Exact, reversible FM-1_781 main-source edit. Stage D FM-1_782 FX project
snapshot is left byte-identical; this patch only changes HOME button routing,
label and indicator. No NOR/VM/device writes or Companion USB changes.
"""
from __future__ import annotations
import hashlib
PARENT_SHA = '610b515305939ccfb39df7004e9e9a8a07d9bb89ab8811ed624f61e467f02e2f'
TARGET_SHA = 'c978a47a2a76aa5ab465be2b121aa3d275461388c27d47c30b884e627b9c546c'
TARGET = 'FM-1_783'
MARKER = 'BB783 SAVE HOME RAM SNAPSHOT 783'
SAVE_BIT = 9
REC_BIT = 13
EDITS = (
    ('#define BB430_BTN_REC 13u',
     '#define BB430_BTN_REC 13u\n/* Hardware SAVE is button bit 9 (0x200); REC stays bit 13. */\n#define BB783_BTN_SAVE 9u\nstatic const char BB783_SAVE_MARKER[] __attribute__((used))="BB783 SAVE HOME RAM SNAPSHOT 783";', 'save button identity'),
    (' * HOME: tap REC save; hold REC >=900ms restore. No flash, no USB writes.',
     ' * HOME: tap SAVE capture; hold SAVE >=900ms restore. No flash writes.', 'documentation'),
    ('#define BB71_REC_HOLD_MS 900u',
     '#define BB783_SAVE_HOLD_MS 900u', 'long hold'),
    ('static uint32_t bb71_rec_down_time;\nstatic uint8_t bb71_record_valid,bb71_rec_tracking,bb71_rec_long;',
     'static uint32_t bb783_save_down_time;\nstatic uint8_t bb71_record_valid,bb783_save_tracking,bb783_save_long;', 'state fields'),
    ('static void bb71_home_rec_controls(uint32_t pressed,uint32_t released,\n                                   uint32_t now,uint32_t notes)\n{\n    const uint32_t rec=(1u<<BB430_BTN_REC);\n    if(bb430_page!=BB430_PAGE_HOME || bb691_open || bb690_open || bb686_page){\n        bb71_rec_tracking=0u;bb71_rec_long=0u;return;\n    }\n    if(pressed&rec){bb71_rec_tracking=1u;bb71_rec_long=0u;bb71_rec_down_time=now;}\n    if(bb71_rec_tracking && !bb71_rec_long && (fm1_in.buttons&rec) &&\n       (uint32_t)(now-bb71_rec_down_time)>=BB71_REC_HOLD_MS*1000u*FM1_TICKS_PER_US){\n        bb71_rec_long=1u;bb71_restore_snapshot(notes);\n    }\n    if((released&rec) && bb71_rec_tracking){\n        if(!bb71_rec_long)bb71_take_snapshot(notes);\n        bb71_rec_tracking=0u;bb71_rec_long=0u;\n    }\n}\n',
     'static void bb783_home_save_controls(uint32_t pressed,uint32_t released,\n                                   uint32_t now,uint32_t notes)\n{\n    const uint32_t save=(1u<<BB783_BTN_SAVE);\n    if(bb430_page!=BB430_PAGE_HOME || bb691_open || bb690_open || bb686_page){\n        bb783_save_tracking=0u;bb783_save_long=0u;return;\n    }\n    if(pressed&save){bb783_save_tracking=1u;bb783_save_long=0u;bb783_save_down_time=now;}\n    if(bb783_save_tracking && !bb783_save_long && (fm1_in.buttons&save) &&\n       (uint32_t)(now-bb783_save_down_time)>=BB783_SAVE_HOLD_MS*1000u*FM1_TICKS_PER_US){\n        bb783_save_long=1u;bb71_restore_snapshot(notes);\n    }\n    if((released&save) && bb783_save_tracking){\n        if(!bb783_save_long)bb71_take_snapshot(notes);\n        bb783_save_tracking=0u;bb783_save_long=0u;\n    }\n}\n', 'save handler'),
    ('    if (bb430_page==BB430_PAGE_SEQ || bb430_page==BB65_PAGE_BASS_SEQ)\n        owned|=(1u<<BB440_BTN_GLO)',
     '    /* Consume SAVE only on HOME; leave other pages and REC intact. */\n    if (bb430_page==BB430_PAGE_HOME)owned|=(1u<<BB783_BTN_SAVE);\n    if (bb430_page==BB430_PAGE_SEQ || bb430_page==BB65_PAGE_BASS_SEQ)\n        owned|=(1u<<BB440_BTN_GLO)', 'button edge ownership'),
    ('        bb71_home_rec_controls(p,r,now,notes);',
     '        bb783_home_save_controls(p,r,now,notes);', 'home dispatch'),
    ('"REC SAVE / HOLD LOAD"',
     '"SAVE / HOLD LOAD"', 'home footer'),
    ('                avail|=(1u<<BB430_BTN_SEL); break;',
     '                avail|=(1u<<BB430_BTN_SEL)|(1u<<BB783_BTN_SAVE); break;', 'HOME SAVE LED'),
)

def sha(source: str)->str:
    return hashlib.sha256(source.encode('utf-8')).hexdigest()

def patch(source: str)->str:
    if sha(source)!=PARENT_SHA:
        raise ValueError('STOP: expected exact FM-1_781 main source from FM-1_782')
    out=source
    for old,new,label in EDITS:
        if out.count(old)!=1: raise ValueError('STOP: missing/ambiguous SAVE edit: '+label)
        out=out.replace(old,new,1)
    if sha(out)!=TARGET_SHA or out.count(MARKER)!=1:
        raise ValueError('STOP: SAVE main-source digest/marker mismatch')
    if 'bb783_home_save_controls(p,r,now,notes);' not in out:
        raise ValueError('STOP: SAVE handler not connected to HOME')
    return out

def shadow(source: str)->str:
    if sha(source)!=TARGET_SHA:
        raise ValueError('STOP: unverified FM-1_783 main source')
    out=source
    for old,new,label in reversed(EDITS):
        if out.count(new)!=1: raise ValueError('STOP: cannot reverse SAVE edit: '+label)
        out=out.replace(new,old,1)
    if sha(out)!=PARENT_SHA:
        raise ValueError('STOP: reverse did not recover exact FM-1_781 main source')
    return out
