"""B212 FM830 phase diagnostic, source/native review only.
Does not import B210's rejected arithmetic or B209 gate changes.
"""
from pathlib import Path
import hashlib
import argparse
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
PARENT_SHA="f6cf70b7a442b5c2457006c0976464c5cbe3ae05a24316066bf80027e26d55dd"
def once(s,a,b):
    if s.count(a)!=1:raise RuntimeError("B212 anchor drift: "+a[:100])
    return s.replace(a,b,1)
STATE="""/* B212: diagnostic only. Timings are ticks accumulated per audio half. */
static const char BB212_MARK[] __attribute__((used))="B212 PHASE DIAGNOSTICS";
static uint32_t bb212_work[3],bb212_peak[3],bb212_late,bb212_flip;
static uint32_t bb212_drawn_late=0xffffffffu,bb212_drawn_flip=0xffffffffu;
static void bb212_reset(void){
    uint32_t i;for(i=0;i<3u;i++)bb212_peak[i]=0u;
    bb212_late=bb212_flip=0u;
}
static void bb212_num(char *p,uint32_t n){
    uint32_t i;if(n>9999u)n=9999u;
    for(i=4u;i;i--){p[i-1u]=(char)('0'+n%10u);n/=10u;}p[4]=0;
}
"""
def refine(s):
    s=once(s,"static volatile uint32_t bb_fm_peak_us;","static volatile uint32_t bb_fm_peak_us;\n"+STATE)
    s=once(s,"    const int32_t master=(int32_t)bb_master_q12;\n    for(b=0u;b<BB_HALF_FRAMES/BB_MSFA_N;b++){","    const int32_t master=(int32_t)bb_master_q12;\n    uint32_t stamp,now;\n    bb212_work[0]=bb212_work[1]=bb212_work[2]=0u;\n    for(b=0u;b<BB_HALF_FRAMES/BB_MSFA_N;b++){\n        stamp=fm1_ticks();")
    s=once(s,"        if(bb_msfa_voice_active(&bb_voice))bb_msfa_voice_compute(&bb_voice,bb_msfa_block);","        now=fm1_ticks();bb212_work[0]+=now-stamp;stamp=now;\n        if(bb_msfa_voice_active(&bb_voice))bb_msfa_voice_compute(&bb_voice,bb_msfa_block);")
    s=once(s,"        active=(uint32_t)bb_msfa_voice_active(&bb_voice)+","        now=fm1_ticks();bb212_work[1]+=now-stamp;stamp=now;\n        active=(uint32_t)bb_msfa_voice_active(&bb_voice)+")
    s=once(s,"        if(handoff)bb_fm_commit_pending();\n    }\n}","        if(handoff)bb_fm_commit_pending();\n        bb212_work[2]+=fm1_ticks()-stamp;\n    }\n}")
    s=once(s,"    bb_fm_last_us = us; if (us > bb_fm_peak_us) bb_fm_peak_us = us;\n    bb_audio_ack_half(); bb_audio_halves++;","""    bb_fm_last_us=us;
    if(us>BB_AUDIO_HALF_US && bb212_late!=0xffffffffu)bb212_late++;
    /* A changed free half is evidence of a DMA boundary crossing while
     * rendering; a sticky pending bit cannot count all missed boundaries. */
    if(bb_audio_free_half()!=half && bb212_flip!=0xffffffffu)bb212_flip++;
    if(us>bb_fm_peak_us){
        uint32_t i;bb_fm_peak_us=us;
        for(i=0;i<3u;i++)bb212_peak[i]=bb212_work[i]/FM1_TICKS_PER_US;
    }
    bb_audio_ack_half(); bb_audio_halves++;""")
    s=once(s,"if (pressed && bb_prev_notes == 0u && !bb_fm_voice_active()) bb_fm_peak_us = 0;","if (pressed && bb_prev_notes == 0u && !bb_fm_voice_active()) {bb_fm_peak_us=0;bb212_reset();}")
    s=once(s,"bb_fm_peak_us=0u;bb59_peak_active=0u;","bb_fm_peak_us=0u;bb212_reset();bb59_peak_active=0u;")
    s=once(s,"bb591_drawn_us!=bb_fm_peak_us) &&\n           !(bb903_dirty_mask&BB136_STATUS_PHYSICAL_MASK) &&\n           !(bb903_prepared && bb903_prepared_strip>=13u))\n            bb903_mark(BB903_STATUS_MASK);","bb591_drawn_us!=bb_fm_peak_us || bb212_drawn_late!=bb212_late || bb212_drawn_flip!=bb212_flip) &&\n           !bb903_dirty_mask && !bb903_prepared)\n            bb903_mark_full();")
    s=once(s,'    bb903_text(px,sy,8u,9u,"SYNTH PERFORMANCE",0xF81Fu,2);','''    bb903_text(px,sy,8u,9u,"SYNTH PERFORMANCE",0xF81Fu,2);
    {char ctl[5],ops[5],mix[5],late[5],flip[5];
     bb212_num(ctl,bb212_peak[0]);bb212_num(ops,bb212_peak[1]);bb212_num(mix,bb212_peak[2]);
     bb212_num(late,bb212_late);bb212_num(flip,bb212_flip);
     bb903_text(px,sy,8u,32u,"CTL",0x94B5u,1);bb903_text(px,sy,32u,32u,ctl,0xFFFFu,1);
     bb903_text(px,sy,84u,32u,"OPS",0x94B5u,1);bb903_text(px,sy,108u,32u,ops,0xFFFFu,1);
     bb903_text(px,sy,160u,32u,"MIX",0x94B5u,1);bb903_text(px,sy,184u,32u,mix,0xFFFFu,1);
     bb903_text(px,sy,8u,155u,"LATE",0xF800u,1);bb903_text(px,sy,40u,155u,late,0xFFFFu,1);
     bb903_text(px,sy,100u,155u,"FLIP",0xF800u,1);bb903_text(px,sy,132u,155u,flip,0xFFFFu,1);
    }''')
    s=once(s,"            bb591_drawn_us=bb_fm_peak_us;","            bb591_drawn_us=bb_fm_peak_us;\n            bb212_drawn_late=bb212_late;bb212_drawn_flip=bb212_flip;")
    return s
def sha(b):return hashlib.sha256(b).hexdigest()
