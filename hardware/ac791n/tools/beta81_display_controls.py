"""Beta 8.1: exact FM-1_766 display-only visible-strip culling. Review only."""
from __future__ import annotations
import hashlib
PARENT_SHA='ac0efe2b1d22faa50cca8d7eb526b274be1a0110504627f41b5ab5eb777348a8'
TARGET_SHA='21ac9c0c7552a4d3a9003cce0955c9d9bd7141d6666650d01d2012126c4f4b1b'
PAIRS=[('    bb40_view_range(&a,&b);\n    bb903_rect(px,sy,BB40_VIEW_X,BB40_WAVE_TOP,BB40_VIEW_W,BB40_WAVE_H,BB_BLACK);', '    /* No waveform primitive intersects strips outside its vertical bounds. */\n    if(sy+BB903_STRIP_H<=BB40_WAVE_TOP || sy>=BB40_WAVE_TOP+BB40_WAVE_H)return;\n    bb40_view_range(&a,&b);\n    bb903_rect(px,sy,BB40_VIEW_X,BB40_WAVE_TOP,BB40_VIEW_W,BB40_WAVE_H,BB_BLACK);'), ('    for(i=0u;i<16u;i++){\n        p=(uint32_t)BB432_DRUM_KEY_TO_PAD[i];x=(i/8u)*119u+8u;y=48u+(i%8u)*18u;\n        bb40_num3(number,i+1u);', '    for(i=0u;i<16u;i++){\n        /* Each label uses a 7-row font: skip labels outside this strip. */\n        y=48u+(i%8u)*18u;\n        if(y+7u<=sy || y>=sy+BB903_STRIP_H)continue;\n        p=(uint32_t)BB432_DRUM_KEY_TO_PAD[i];x=(i/8u)*119u+8u;\n        bb40_num3(number,i+1u);'), ('        for(c=0u;c<6u;c++){\n            x=13u+c*39u;\n            level=bb74_layer==BB74_LEVEL?', '        for(c=0u;c<6u;c++){\n            /* Entire fader column invisible in this strip: omit all six calculations. */\n            if(sy+BB903_STRIP_H<=51u || sy>=197u)continue;\n            x=13u+c*39u;\n            level=bb74_layer==BB74_LEVEL?'), ('            bb903_text(px,sy,(int32_t)x,51,name[c],\n                (c==5u?bb65_muted:bb53_mute[c])?BB_RED:BB_WHITE,1);\n            bb903_rect(px,sy,(int32_t)x,74,7,108,BB430_DARK);\n            fill=level*108u/(bb74_layer==BB74_FILTER?200u:100u);y=182u-fill;\n            bb903_rect(px,sy,(int32_t)x,(int32_t)y,7,(int32_t)fill,\n                (c==5u?bb65_muted:bb53_mute[c])?BB_DIM:\n                (c==5u?BB_GREEN:(c==3u?BB40_ORANGE:BB_CYAN)));\n            bb40_num3(value,bb74_layer==BB74_FILTER?\n                (uint32_t)(bb74_filter[c]<0?-bb74_filter[c]:bb74_filter[c]):level);\n            bb903_text(px,sy,(int32_t)(x-5u),190,value,BB_WHITE,1);', '            if(sy+BB903_STRIP_H>51u && sy<58u)\n                bb903_text(px,sy,(int32_t)x,51,name[c],\n                    (c==5u?bb65_muted:bb53_mute[c])?BB_RED:BB_WHITE,1);\n            if(sy+BB903_STRIP_H>74u && sy<182u){\n                bb903_rect(px,sy,(int32_t)x,74,7,108,BB430_DARK);\n                fill=level*108u/(bb74_layer==BB74_FILTER?200u:100u);y=182u-fill;\n                bb903_rect(px,sy,(int32_t)x,(int32_t)y,7,(int32_t)fill,\n                    (c==5u?bb65_muted:bb53_mute[c])?BB_DIM:\n                    (c==5u?BB_GREEN:(c==3u?BB40_ORANGE:BB_CYAN)));\n            }\n            if(sy+BB903_STRIP_H>190u && sy<197u){\n                bb40_num3(value,bb74_layer==BB74_FILTER?\n                    (uint32_t)(bb74_filter[c]<0?-bb74_filter[c]:bb74_filter[c]):level);\n                bb903_text(px,sy,(int32_t)(x-5u),190,value,BB_WHITE,1);\n            }')]
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def patch(s):
    if sha(s)!=PARENT_SHA:raise ValueError('STOP: pinned FM-1_766 source mismatch')
    for before,after in PAIRS:
        if s.count(before)!=1:raise ValueError('STOP: ambiguous Beta81 source anchor')
        s=s.replace(before,after,1)
    if sha(s)!=TARGET_SHA:raise ValueError('STOP: unexpected Beta81 source digest')
    return s
def shadow(s):
    if sha(s)!=TARGET_SHA:raise ValueError('STOP: modified Beta81 candidate')
    for before,after in reversed(PAIRS):
        if s.count(after)!=1:raise ValueError('STOP: ambiguous Beta81 reverse anchor')
        s=s.replace(after,before,1)
    if sha(s)!=PARENT_SHA:raise ValueError('STOP: candidate not reversible to audited FM-1_766')
    return s
