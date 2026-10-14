"""Fail-closed Beta71 Stage C RAM-only sampler sequencer save/restore insertion.

Pinned generated source belongs to the user's FM-1_994 source evidence. The new
source is only a compiler INPUT until separately linked, rebanked and audited.
"""
from __future__ import annotations
import hashlib
from pathlib import Path

PINNED_SOURCE_SHA = 'e5291b3d1cc3de9abfb3d28de026b5e2dba058c24cd7f8c98b76e0afaca2fc8b'
PINNED_PATCHED_SHA = 'c521add97c0ea219e6476332f3084c35615e93c63275759ea46d85834cb99721'
PINNED_997_FW_SHA = 'ddb72849cf25fae4891d3ebe64da3c1102eeb3b764c4ad0e395f2792c0babe69'
BANK_997_SHA = 'd8ed3e70d3013e7c5b132129dbb260930f0fee1da9fc8f535105a8b4e841abb4'
BANK_997_BYTES = bytes.fromhex(BANK_997_SHA)
MARKER = 'BBOY RAM SAVE SEQ 71 STAGE C'

INSERT = r'''/* B-BOY BETA 7.1 STAGE C -- RAM-ONLY sequencer snapshot prototype.
 * HOME: tap REC save; hold REC >=900ms restore. No flash, no USB writes.
 * NOT a full project: excludes detailed multi-drum hits, sample chops,
 * FM patch/FX, detailed velocities/timing. Power loss destroys snapshot.
 * Bank fingerprint is bound to the exact pinned FM-1_997 samples and must
 * be independently validated after linking/rebanking to FM-1_998.
 */
#include "bb71_project_format.c"
static const char BB71_RAM_MARKER[] __attribute__((used)) = "BBOY RAM SAVE SEQ 71 STAGE C";
static const uint8_t bb71_bank[32] = {__BANK_BYTES__};
#define BB71_SEQQTY (BB430_SEQ_TRACKS * BB430_SEQ_STEPS)
#define BB71_SECPAY (BB71_SEQQTY + BB430_SEQ_TRACKS * 4u + BB65_STEPS + 1u)
#define BB71_RAM_CAP 1024u
#define BB71_REC_HOLD_MS 900u
static uint8_t bb71_record[BB71_RAM_CAP];
static uint8_t bb71_capture_payload[BB71_SECPAY];
static size_t bb71_record_size;
static uint32_t bb71_generation;
static uint32_t bb71_rec_down_time;
static uint8_t bb71_record_valid,bb71_rec_tracking,bb71_rec_long;
static uint8_t bb71_status; /* 1 RAM SAVED, 2 RAM LOADED, 3 STOP FIRST, 4 INVALID */
static uint32_t bb71_snapshot_allowed(uint32_t notes)
{
    return !bb430_seq_running && !bb440_countin_active &&
           !bb440_recording_active && !bb66_recording &&
           !bb40_manual_armed && !bb40_preview.active &&
           !(notes & 0x07FFFFFFu);
}
static void bb71_take_snapshot(uint32_t notes)
{
    bb71_section sections[2];size_t at=0u,outsz=0u;uint32_t t;
    uint8_t globals[2];int result;
    if(!bb71_snapshot_allowed(notes)){bb71_status=3u;bb430_mark_page();return;}
    /* Main five lanes include the base drum lane but not individual pad hits. */
    for(t=0u;t<BB430_SEQ_TRACKS;t++){
        bb71_copy_bytes(bb71_capture_payload+at,bb430_seq_event[t],BB430_SEQ_STEPS);
        at+=BB430_SEQ_STEPS;
    }
    bb71_copy_bytes(bb71_capture_payload+at,bb440_seq_length,BB430_SEQ_TRACKS);at+=BB430_SEQ_TRACKS;
    bb71_copy_bytes(bb71_capture_payload+at,bb440_seq_grid,BB430_SEQ_TRACKS);at+=BB430_SEQ_TRACKS;
    bb71_copy_bytes(bb71_capture_payload+at,bb440_seq_swing,BB430_SEQ_TRACKS);at+=BB430_SEQ_TRACKS;
    bb71_copy_bytes(bb71_capture_payload+at,bb440_seq_mute,BB430_SEQ_TRACKS);at+=BB430_SEQ_TRACKS;
    bb71_copy_bytes(bb71_capture_payload+at,bb65_pattern,BB65_STEPS);at+=BB65_STEPS;
    bb71_capture_payload[at++]=bb65_length;
    if(at!=BB71_SECPAY){bb71_status=4u;bb430_mark_page();return;}
    globals[0]=(uint8_t)bb430_bpm;globals[1]=(uint8_t)(bb430_bpm>>8);
    sections[0].tag=BB71_SEC_SEQUENCER;sections[0].bytes=bb71_capture_payload;sections[0].length=(uint16_t)at;
    sections[1].tag=BB71_SEC_GLOBAL;sections[1].bytes=globals;sections[1].length=2u;
    /* The previous valid snapshot remains intact if encoding fails. */
    result=bb71_encode(bb71_record,sizeof(bb71_record),bb71_bank,
                       bb71_generation+1u,sections,2u,&outsz);
    if(result==BB71_OK){
        bb71_generation++;bb71_record_size=outsz;bb71_record_valid=1u;bb71_status=1u;
    }else bb71_status=4u;
    bb430_mark_page();
}
static void bb71_restore_snapshot(uint32_t notes)
{
    bb71_section sections[2];bb71_metadata info;size_t at=0u;
    uint32_t t,i;uint16_t bpm;int result;
    if(!bb71_snapshot_allowed(notes)){bb71_status=3u;bb430_mark_page();return;}
    if(!bb71_record_valid){bb71_status=4u;bb430_mark_page();return;}
    result=bb71_decode(bb71_record,bb71_record_size,bb71_bank,sections,2u,&info);
    if(result!=BB71_OK || info.section_count!=2u ||
       sections[0].tag!=BB71_SEC_SEQUENCER || sections[0].length!=BB71_SECPAY ||
       sections[1].tag!=BB71_SEC_GLOBAL || sections[1].length!=2u){
        bb71_status=4u;bb430_mark_page();return;
    }
    bpm=(uint16_t)sections[1].bytes[0] | ((uint16_t)sections[1].bytes[1]<<8);
    if(bpm<40u || bpm>240u){bb71_status=4u;bb430_mark_page();return;}
    /* Validate all user lengths BEFORE applying anything. */
    at=BB71_SEQQTY;
    for(i=0u;i<BB430_SEQ_TRACKS;i++){
        uint8_t length=sections[0].bytes[at+i];
        if(length==0u || length>BB430_SEQ_STEPS){
            bb71_status=4u;bb430_mark_page();return;
        }
    }
    if(sections[0].bytes[BB71_SECPAY-1u]==0u ||
       sections[0].bytes[BB71_SECPAY-1u]>BB65_STEPS){
        bb71_status=4u;bb430_mark_page();return;
    }
    at=0u;
    for(t=0u;t<BB430_SEQ_TRACKS;t++){
        bb71_copy_bytes(bb430_seq_event[t],sections[0].bytes+at,BB430_SEQ_STEPS);
        at+=BB430_SEQ_STEPS;
    }
    bb71_copy_bytes(bb440_seq_length,sections[0].bytes+at,BB430_SEQ_TRACKS);at+=BB430_SEQ_TRACKS;
    bb71_copy_bytes(bb440_seq_grid,sections[0].bytes+at,BB430_SEQ_TRACKS);at+=BB430_SEQ_TRACKS;
    bb71_copy_bytes(bb440_seq_swing,sections[0].bytes+at,BB430_SEQ_TRACKS);at+=BB430_SEQ_TRACKS;
    bb71_copy_bytes(bb440_seq_mute,sections[0].bytes+at,BB430_SEQ_TRACKS);at+=BB430_SEQ_TRACKS;
    bb71_copy_bytes(bb65_pattern,sections[0].bytes+at,BB65_STEPS);at+=BB65_STEPS;
    bb65_length=sections[0].bytes[at];bb430_bpm=bpm;
    bb430_seq_step=0u;bb430_seq_record=0u;
    bb440_undo_valid=0u;bb66_undo_good=0u;
    bb71_status=2u;bb430_mark_page();
}
static void bb71_home_rec_controls(uint32_t pressed,uint32_t released,
                                   uint32_t now,uint32_t notes)
{
    const uint32_t rec=(1u<<BB430_BTN_REC);
    if(bb430_page!=BB430_PAGE_HOME || bb691_open || bb690_open || bb686_page){
        bb71_rec_tracking=0u;bb71_rec_long=0u;return;
    }
    if(pressed&rec){bb71_rec_tracking=1u;bb71_rec_long=0u;bb71_rec_down_time=now;}
    if(bb71_rec_tracking && !bb71_rec_long && (fm1_in.buttons&rec) &&
       (uint32_t)(now-bb71_rec_down_time)>=BB71_REC_HOLD_MS*1000u*FM1_TICKS_PER_US){
        bb71_rec_long=1u;bb71_restore_snapshot(notes);
    }
    if((released&rec) && bb71_rec_tracking){
        if(!bb71_rec_long)bb71_take_snapshot(notes);
        bb71_rec_tracking=0u;bb71_rec_long=0u;
    }
}
'''

def patch(source: str, bank_sha_hex: str=BANK_997_SHA) -> str:
    if hashlib.sha256(source.encode()).hexdigest()!=PINNED_SOURCE_SHA:
        raise ValueError("STOP: regenerated Beta699 C source differs from user Stage B evidence")
    if source.count('static void bb430_handle_buttons(uint32_t notes)\n{')!=1:
        raise ValueError('STOP: FM-1 button handler anchor changed')
    if source.count('    if (bb430_page==BB430_PAGE_HOME) {\n        if (p&(1u<<BB430_BTN_SEL))')!=1:
        raise ValueError('STOP: expected HOME branch changed')
    for required in ('static uint8_t bb430_seq_event[BB430_SEQ_TRACKS][BB430_SEQ_STEPS];',
                     'bb440_seq_length[BB430_SEQ_TRACKS]','bb65_pattern[BB65_STEPS]',
                     'bb440_recording_active','bb66_recording',
                     '#define FL_RANGE_OK(off, n) FL_IN((off), (n), 0x000E0000u, 0x000E5000u)'):
        if required not in source:raise ValueError('STOP: expected snapshot/safety declaration absent: '+required)
    if len(bank_sha_hex)!=64 or bytes.fromhex(bank_sha_hex)!=BANK_997_BYTES:
        raise ValueError('STOP: requested bank does not match pinned hardware sample bank')
    label=','.join('0x'+bank_sha_hex[i:i+2] for i in range(0,64,2))
    source=source.replace('static void bb430_handle_buttons(uint32_t notes)\n{',
        INSERT.replace('__BANK_BYTES__',label)+'\nstatic void bb430_handle_buttons(uint32_t notes)\n{',1)
    source=source.replace('    if (bb430_page==BB430_PAGE_HOME) {\n        if (p&(1u<<BB430_BTN_SEL))',
        '    if (bb430_page==BB430_PAGE_HOME) {\n        bb71_home_rec_controls(p,r,now,notes);\n        if (p&(1u<<BB430_BTN_SEL))',1)
    # Existing HOME footer changes only; no new LCD refresh schedule.
    old='bb903_text(px,sy,8,228,"SEQ / PLAY GLOBAL",BB_DIM,1);'
    if source.count(old)!=1:raise ValueError('STOP: HOME footer anchor moved')
    new='bb903_text(px,sy,8,228,bb71_status==1u?"RAM SAVED":(bb71_status==2u?"RAM LOADED":(bb71_status==3u?"STOP PLAY FIRST":(bb71_status==4u?"NO VALID SNAPSHOT":"REC SAVE / HOLD LOAD"))),BB_DIM,1);'
    source=source.replace(old,new,1)
    if source.count(MARKER)!=1:raise ValueError('STOP: RAM save integration marker missing/duplicated')
    for unsafe in ('ota_erase(', 'ota_write(', 'fl_write(', 'fl_erase(', 'ota_prog('):
        if unsafe in INSERT:raise ValueError('STOP: unsafe flash primitive in RAM capture')
    return source
