"""FM-1 B-Boy Beta7.3 reversible, pinned workflow-only source transformation.

Applies ONLY to the audited FM-1_752 generated C (not the original 994 seed).
No storage, USB, sample-bank, DSP synthesis or recovery changes.
"""
from __future__ import annotations
import hashlib

PARENT_SHA = '7daef512840c79241f0a7fe777b8bd6f2c075d263c70232f797f1e39e2d4221c'
MARKER='BB73 STEP ARM ARP WAIT SAFE 753'

def sha(text): return hashlib.sha256(text.encode('utf-8')).hexdigest()

# Exact substitutions; a reverse transform reconstructs the entire parent bit-for-bit.
# No regex, no fuzzy matching, no fallback if a parent revision differs.
PATCHES = [
('''#define BB440_REC_WAIT 3u\n''','''#define BB440_REC_WAIT 3u\n#define BB440_REC_STEP 4u /* stopped key entry is explicitly REC-armed */\nstatic const char BB73_MARKER[] __attribute__((used))="BB73 STEP ARM ARP WAIT SAFE 753";\n#define BB73_ARP_TRIGGER 0xFFFFFFFFu /* WAIT starter: not a musical note */\n'''),
('''#define BB66_WAIT 3u\n''','''#define BB66_WAIT 3u\n#define BB66_STEP 4u /* stopped bass key entry must be armed */\n'''),
('''    static const char *const v[4]={"OFF","REC","OVR","WAIT"};\n    return v[bb440_rec_mode<4u?bb440_rec_mode:0u];\n''','''    static const char *const v[5]={"OFF","REC","OVR","WAIT","STEP"};\n    return v[bb440_rec_mode<5u?bb440_rec_mode:0u];\n'''),
('''        bb440_store_event(track,0u,event,0u,0u);\n        bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));\n        return;\n    }\n    if (bb430_seq_running && bb440_recording_active && bb440_record_track==track) {\n        bb430_record_event(event); return;\n    }\n    if (!bb430_seq_running && bb440_rec_mode==BB440_REC_OFF) bb440_step_entry(event);\n''','''        /* An ARP chord triggers WAIT, but its physical root is NOT step zero. */\n        if(event!=BB73_ARP_TRIGGER)bb440_store_event(track,0u,event,0u,0u);\n        bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));\n        return;\n    }\n    if (bb430_seq_running && bb440_recording_active && bb440_record_track==track) {\n        if(event!=BB73_ARP_TRIGGER)bb430_record_event(event);\n        return;\n    }\n    if (!bb430_seq_running && bb440_rec_mode==BB440_REC_STEP &&\n       event!=BB73_ARP_TRIGGER)bb440_step_entry(event);\n'''),
('''        bb440_rec_mode=(uint8_t)((bb440_rec_mode+1u)&3u);\n        bb440_armed_track=bb440_rec_mode==BB440_REC_OFF?0xFFu:(uint8_t)t;\n''','''        /* OFF > STEP > WAIT > REC > OVR > OFF. PLAY starts REC/OVR;\n         * WAIT still starts on first musical key, STEP never starts transport. */\n        bb440_rec_mode=(uint8_t)(bb440_rec_mode==BB440_REC_OFF?BB440_REC_STEP:\n            bb440_rec_mode==BB440_REC_STEP?BB440_REC_WAIT:\n            bb440_rec_mode==BB440_REC_WAIT?BB440_REC_REC:\n            bb440_rec_mode==BB440_REC_REC?BB440_REC_OVR:BB440_REC_OFF);\n        bb440_armed_track=bb440_rec_mode==BB440_REC_OFF?0xFFu:(uint8_t)t;\n'''),
('''        if(bb49_mode==2u) bb49_chord_record_route(notes,1u);\n        else {\n            bb48_record_release(notes);\n            for(k=0u;k<27u;k++)if(pressed&(1u<<k)){\n                bb440_handle_key_event(k);bb48_record_press(k);\n            }\n        }\n''','''        if(bb49_mode==2u) bb49_chord_record_route(notes,1u);\n        else if(bb49_mode==3u){\n            /* The arp itself prints clock notes. Do not store held triggers as\n             * ordinary notes (previously caused a lingering first note). */\n            bb48_record_release(0u);\n            if(pressed && !bb430_seq_running && bb440_rec_mode==BB440_REC_WAIT)\n                bb440_handle_key_event(BB73_ARP_TRIGGER);\n        }else {\n            bb48_record_release(notes);\n            for(k=0u;k<27u;k++)if(pressed&(1u<<k)){\n                bb440_handle_key_event(k);bb48_record_press(k);\n            }\n        }\n'''),
('''            if(!bb430_seq_running && bb440_rec_mode==BB440_REC_OFF){\n                if(bb52_step_armed)bb440_handle_key_event(pad);\n                else{bb52_step_armed=1u;bb431_seq_mark(BB440_INFO_MASK);}\n            }else bb440_handle_key_event(pad);\n''','''            /* Selecting/auditioning any pad is always safe when unarmed. */\n            bb440_handle_key_event(pad);\n'''),
('''    }else if(!bb430_seq_running && bb66_mode==BB66_OFF && !bb440_countin_active){\n        bb66_snapshot();step=(uint32_t)bb65_edit_step;\n''','''    }else if(!bb430_seq_running && bb66_mode==BB66_STEP && !bb440_countin_active){\n        bb66_snapshot();step=(uint32_t)bb65_edit_step;\n'''),
('''    }else{bb66_mode=(uint8_t)((bb66_mode+1u)%4u);bb65_record=(uint8_t)(bb66_mode!=BB66_OFF);}\n''','''    }else{\n        bb66_mode=(uint8_t)(bb66_mode==BB66_OFF?BB66_STEP:\n            bb66_mode==BB66_STEP?BB66_WAIT:bb66_mode==BB66_WAIT?BB66_REC:\n            bb66_mode==BB66_REC?BB66_OVR:BB66_OFF);\n        bb65_record=(uint8_t)(bb66_mode!=BB66_OFF);\n    }\n'''),
('''       (bb66_mode==BB66_REC?"REC":(bb66_mode==BB66_OVR?"OVR":"WAIT"));\n''','''       (bb66_mode==BB66_REC?"REC":(bb66_mode==BB66_OVR?"OVR":\n       (bb66_mode==BB66_STEP?"STEP":"WAIT")));\n'''),
('''static uint8_t bb684_last_direction=1u;\n''','''static uint8_t bb684_last_direction=1u;\nstatic uint8_t bb73_bass_arp_dir=1u;\nstatic uint32_t bb73_bass_random=0x73b0a714u;\n'''),
('''static uint32_t bb65_arp_pick(uint32_t held)\n{\n    uint32_t i,n=0u,key[27];\n    for(i=0u;i<27u;i++)if(held&(1u<<i))key[n++]=i;\n    if(!n)return BB65_NONE;\n    i=bb65_arp_index++%n;\n    return key[bb65_arp==2u?(n-1u-i):i];\n}\n''','''static uint32_t bb65_arp_pick(uint32_t held)\n{\n    uint32_t i,n=0u,key[27];\n    for(i=0u;i<27u;i++)if(held&(1u<<i))key[n++]=i;\n    if(!n)return BB65_NONE;\n    if(bb65_arp==4u){ /* RANDOM, same xorshift family as synth */\n        uint32_t x=bb73_bass_random;x^=x<<13;x^=x>>17;x^=x<<5;\n        bb73_bass_random=x;return key[x%n];\n    }\n    if(bb65_arp==3u){ /* UPDN: no duplicated endpoints */\n        if(bb65_arp_index>=n)bb65_arp_index=(uint8_t)(n-1u);\n        i=bb65_arp_index;\n        if(n>1u){\n            if(bb73_bass_arp_dir){\n                if((uint32_t)bb65_arp_index+1u>=n){bb73_bass_arp_dir=0u;--bb65_arp_index;}\n                else ++bb65_arp_index;\n            }else{\n                if(bb65_arp_index==0u){bb73_bass_arp_dir=1u;++bb65_arp_index;}\n                else --bb65_arp_index;\n            }\n        }\n        return key[i];\n    }\n    i=bb65_arp_index++%n;\n    return key[bb65_arp==2u?(n-1u-i):i];\n}\n'''),
('''        uint32_t rate=bb65_arp_rate==0u?12u:(bb65_arp_rate==1u?24u:48u);\n''','''        /* Preserve old saved rate indices 0..2, add the two triplet modes. */\n        static const uint8_t rate_table[5]={12u,24u,48u,32u,16u};\n        uint32_t rate=rate_table[bb65_arp_rate<5u?bb65_arp_rate:1u];\n'''),
('''    span=(60000000u/((uint32_t)bb430_bpm*4u))*FM1_TICKS_PER_US;\n    if(bb65_arp_rate==0u)span/=2u;\n    if(bb65_arp_rate==2u)span*=2u;\n''','''    {\n        static const uint8_t rate_table[5]={12u,24u,48u,32u,16u};\n        uint32_t ticks=rate_table[bb65_arp_rate<5u?bb65_arp_rate:1u];\n        span=bb440_ppqn_period_ticks()*ticks;\n    }\n'''),
('''        bb903_text(px,sy,105,88,bb65_arp==1u?"UP":"DOWN",BB_GREEN,1);\n''','''        static const char *const dir[5]={"OFF","UP","DOWN","UPDN","RND"};\n        bb903_text(px,sy,105,88,dir[bb65_arp<5u?bb65_arp:0u],BB_GREEN,1);\n'''),
('''        bb903_text(px,sy,105,111,bb65_arp_rate==0u?"1/32":\n                   (bb65_arp_rate==1u?"1/16":"1/8"),BB_GREEN,1);\n''','''        static const char *const rates[5]={"1/32","1/16","1/8","1/8T","1/16T"};\n        bb903_text(px,sy,105,111,rates[bb65_arp_rate<5u?bb65_arp_rate:1u],BB_GREEN,1);\n'''),
('''    bb903_text(px,sy,47,125,bb65_arp==0u?"OFF":(bb65_arp==1u?"UP":"DOWN"),BB_GREEN,1);\n''','''    {static const char *const dir[5]={"OFF","UP","DOWN","UPDN","RND"};\n     bb903_text(px,sy,47,125,dir[bb65_arp<5u?bb65_arp:0u],BB_GREEN,1);}\n'''),
('''                bb65_arp=bb65_arp==1u?2u:1u;\n                bb684_last_direction=bb65_arp;\n                bb65_local_active=0u;bb430_mark_page();\n''','''                /* Bass now mirrors synth: UP, DOWN, UPDN, RANDOM. */\n                bb65_arp=(uint8_t)(bb65_arp>=4u?1u:bb65_arp+1u);\n                bb684_last_direction=bb65_arp;\n                bb65_arp_index=0u;bb73_bass_arp_dir=1u;\n                bb65_local_active=0u;bb65_stop_note();bb430_mark_page();\n'''),
('''                if(bb65_arp){v=(int32_t)bb65_arp_rate+k3;while(v<0)v+=3;bb65_arp_rate=(uint8_t)(v%3);}\n''','''                if(bb65_arp){v=(int32_t)bb65_arp_rate+k3;while(v<0)v+=5;bb65_arp_rate=(uint8_t)(v%5);\n                    bb65_local_active=0u;bb65_stop_note();}\n'''),
('''    if(!bb65_local_active){bb65_local_active=1u;bb65_local_next=now;bb65_local_off=now;}\n''','''    if(!bb65_local_active){bb65_local_active=1u;bb65_local_next=now;bb65_local_off=now;\n        bb65_arp_index=0u;bb73_bass_arp_dir=1u;}\n'''),
('''    uint32_t now=fm1_ticks();\n    bb430_seq_running=1u; bb430_seq_step=0u; bb440_transport_tick=0u;\n    bb440_dispatch_tick(0u);\n''','''    uint32_t now=fm1_ticks();\n    /* Release any live free-running ARP note BEFORE clocked tick zero. */\n    if(bb65_local_active){bb65_local_active=0u;bb65_stop_note();}\n    if(bb49_mode==3u && bb49_local_running){\n        bb49_local_running=0u;bb49_arp_note=0xFFu;bb48_drive(bb49_physical);\n    }\n    bb430_seq_running=1u; bb430_seq_step=0u; bb440_transport_tick=0u;\n    bb440_dispatch_tick(0u);\n'''),
('''    for (r=0u;r<4u;r++) for (c=0u;c<16u;c++) {\n        s=r*16u+c; x=8u+c*14u; y=44u+r*31u;\n''','''    /* FM and Bass now mark printed ARP cells the same way (orange square). */\n    uint8_t bb73_fm_cells[BB430_SEQ_STEPS]={0};\n    if(t==BB430_TRACK_FM && bb440_seq_length[t]){\n        uint32_t ai,unit=bb440_grid_ticks(bb440_seq_grid[t]);\n        if(unit)for(ai=0u;ai<bb49_print_count;ai++){\n            uint32_t cell=(((uint32_t)bb49_print[ai].tick+unit/2u)/unit)%bb440_seq_length[t];\n            bb73_fm_cells[cell]=1u;\n        }\n    }\n    for (r=0u;r<4u;r++) for (c=0u;c<16u;c++) {\n        s=r*16u+c; x=8u+c*14u; y=44u+r*31u;\n'''),
('''        if (s==edit) { bb903_rect(px,sy,x,y,11,1,BB_CYAN); bb903_rect(px,sy,x,y+15u,11,1,BB_CYAN); }\n        if ((c&3u)==0u) bb903_rect(px,sy,x,y+17u,11,2,BB40_ORANGE);\n''','''        if(t==BB430_TRACK_FM && bb73_fm_cells[s])\n            bb903_rect(px,sy,x+3u,y+6u,5u,5u,BB40_ORANGE);\n        if (s==edit) { bb903_rect(px,sy,x,y,11,1,BB_CYAN); bb903_rect(px,sy,x,y+15u,11,1,BB_CYAN); }\n        if ((c&3u)==0u) bb903_rect(px,sy,x,y+17u,11,2,BB40_ORANGE);\n'''),
]

def patch(parent:str)->str:
    if sha(parent)!=PARENT_SHA:
        raise ValueError('STOP: Beta 7.2.1 generated source SHA mismatch, refusing unsafe patch')
    text=parent
    for i,(old,new) in enumerate(PATCHES):
        n=text.count(old)
        if n!=1:raise ValueError(f'STOP: workflow anchor {i} matched {n} times')
        text=text.replace(old,new,1)
    if text.count(MARKER)!=1:raise ValueError('STOP: workflow linked marker missing')
    return text

def shadow(patched:str)->str:
    if patched.count(MARKER)!=1:raise ValueError('STOP: not a Beta 7.3 candidate')
    text=patched
    for i,(old,new) in reversed(list(enumerate(PATCHES))):
        n=text.count(new)
        if n!=1:raise ValueError(f'STOP: reverse anchor {i} matched {n} times')
        text=text.replace(new,old,1)
    if sha(text)!=PARENT_SHA:raise ValueError('STOP: reverse audit does not match FM-1_752 parent')
    return text


# Beta 7.2.1 validator strips the late ARP bridge include BEFORE it invokes
# sync.shadow_for_inherited(). The 7.3 reversible transform is pinned to the
# *full* 752 source, including that include. Reconstitute it at its only exact
# anchor solely in this offline validator view, reverse 7.3 with SHA check,
# then remove it again for the inherited 7.2 checks. Never edit compiled C.
def shadow_after_parent_bridge_strip(stripped:str)->str:
    bridge='#include "bb721_arp_bridge.c"\n'
    anchor='#include "bb72_project_sync.c"\n'
    if stripped.count(bridge)!=0 or stripped.count(anchor)!=1:
        raise ValueError('STOP: inherited validator ARP bridge handoff changed')
    restored_full=shadow(stripped.replace(anchor,bridge+anchor,1))
    if restored_full.count(bridge)!=1 or restored_full.count(bridge+anchor)!=1:
        raise ValueError('STOP: inherited bridge position changed')
    return restored_full.replace(bridge,'',1)
