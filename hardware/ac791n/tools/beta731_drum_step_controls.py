"""FM-1 B-Boy 7.3.1: reversible, source-pinned drum STEP pad-selection guard.

Input is the independently audited FM-1_753 generated C source. This does not
change ARP DSP, USB, snapshots, project formats, recovery or persistent flash.
"""
from __future__ import annotations
import hashlib

PARENT_753_SHA = 'ca869377f7b5a4b7b5fa185d3511dca13b99b827e76f1f5ac1609067f8a1b18e'
MARKER = 'BB731 DRUM SELECT FIRST 754'

def sha(data: str) -> str:
    return hashlib.sha256(data.encode('utf-8')).hexdigest()

# Exact anchors, no regex, fuzzy replacements, or fallback to a different source.
CHANGES = (
('''static uint8_t bb52_step_armed; /* stopped DR SEQ: first tap selects, next tap writes */
''','''static uint8_t bb52_step_armed; /* stopped STEP: first press selects, second writes */
static const char BB731_MARKER[] __attribute__((used))="BB731 DRUM SELECT FIRST 754";
'''),
('''            /* Selecting/auditioning any pad is always safe when unarmed. */
            bb440_handle_key_event(pad);
''','''            /* STEP only: pad changes and the first press after arming are
             * selection/audition events, not edits. A second press of the
             * same selected pad writes the current step. REC/OVR/WAIT still
             * use the original real-time key handler without interception. */
            if(!bb430_seq_running && bb440_rec_mode==BB440_REC_STEP){
                if(bb52_step_armed)bb440_handle_key_event(pad);
                else{bb52_step_armed=1u;bb431_seq_mark(BB440_INFO_MASK);}
            }else bb440_handle_key_event(pad);
'''),
('''        bb440_armed_track=bb440_rec_mode==BB440_REC_OFF?0xFFu:(uint8_t)t;
        bb430_seq_record=(uint8_t)(bb440_rec_mode!=BB440_REC_OFF);
''','''        bb440_armed_track=bb440_rec_mode==BB440_REC_OFF?0xFFu:(uint8_t)t;
        /* Entering drum STEP always requires one deliberate selection press,
         * including when the pad was already selected before pressing REC. */
        if(t==BB430_TRACK_DR && bb440_rec_mode==BB440_REC_STEP)
            bb52_step_armed=0u;
        bb430_seq_record=(uint8_t)(bb440_rec_mode!=BB440_REC_OFF);
'''),
)

def patch(parent: str) -> str:
    if sha(parent) != PARENT_753_SHA:
        raise ValueError('STOP: source is not the exact independently audited FM-1_753')
    result = parent
    for i,(old,new) in enumerate(CHANGES):
        count = result.count(old)
        if count != 1:
            raise ValueError(f'STOP: 7.3.1 edit anchor {i} found {count} times')
        result = result.replace(old,new,1)
    if result.count(MARKER) != 1:
        raise ValueError('STOP: drum selection patch marker not unique')
    return result

def shadow(changed: str) -> str:
    if changed.count(MARKER) != 1:
        raise ValueError('STOP: not the marked 7.3.1 source')
    result=changed
    for i,(old,new) in reversed(list(enumerate(CHANGES))):
        count=result.count(new)
        if count!=1:raise ValueError(f'STOP: 7.3.1 reverse anchor {i} found {count} times')
        result=result.replace(new,old,1)
    if sha(result)!=PARENT_753_SHA:
        raise ValueError('STOP: 7.3.1 reverse check does not reconstruct audited 753')
    return result

def inherited_shadow_after_bridge_strip(stripped: str, inherited_73) -> str:
    """Only adjust an ephemeral validator view: reinsert exact 721 include,
    reverse the 7.3.1 delta to 753, then give stripped 753 to validated 7.3
    reverse chain. Never change the real compiler input.
    """
    bridge='#include "bb721_arp_bridge.c"\n'
    anchor='#include "bb72_project_sync.c"\n'
    if stripped.count(bridge)!=0 or stripped.count(anchor)!=1:
        raise ValueError('STOP: unexpected inherited bridge-stripped source')
    full=stripped.replace(anchor,bridge+anchor,1)
    previous=shadow(full)
    if previous.count(bridge)!=1 or previous.count(bridge+anchor)!=1:
        raise ValueError('STOP: unexpected 7.3 bridge position')
    return inherited_73(previous.replace(bridge,'',1))
