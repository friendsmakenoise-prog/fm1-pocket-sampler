"""Beta 8.0 review-only LCD strip renderer optimisation over audited FM-1_765.
Pixel output is unchanged. No DSP, audio buffer, transport, flash, or LCD driver edits.
"""
from __future__ import annotations
import hashlib
PARENT_SHA = '5e40613b1881f3a5af1cb4fed14f511bc1e56e7acd45edaf0700782e008f1b2a'
TARGET_SHA = 'ac0efe2b1d22faa50cca8d7eb526b274be1a0110504627f41b5ab5eb777348a8'
PAIRS = [('static void bb903_text(uint16_t *px, uint32_t sy, int32_t x, int32_t y, const char *txt, uint16_t c, uint32_t scale)\n{{\n    while (*txt) {{', 'static void bb903_text(uint16_t *px, uint32_t sy, int32_t x, int32_t y, const char *txt, uint16_t c, uint32_t scale)\n{{\n    /* Entire glyph row is off-strip: avoid rasterising invisible characters.\n     * LCD strip clipping remains unchanged and pixel-identical. */\n    if(y + (int32_t)(7u*scale) <= (int32_t)sy || y >= (int32_t)(sy+BB903_STRIP_H))return;\n    while (*txt) {{'), ('    for (r=0u;r<4u;r++) for (c=0u;c<16u;c++) {\n        s=r*16u+c; x=8u+c*14u; y=44u+r*31u;', '    for (r=0u;r<4u;r++) {\n        /* Redraw only cells intersecting this 24-pixel LCD strip. */\n        y=44u+r*31u;\n        if(y+20u<=sy || y>=sy+BB903_STRIP_H)continue;\n        for (c=0u;c<16u;c++) {\n        s=r*16u+c; x=8u+c*14u;'), ('        if ((c&3u)==0u) bb903_rect(px,sy,x,y+17u,11,2,BB40_ORANGE);\n    }\n\n    if (bb440_tools_open)', '        if ((c&3u)==0u) bb903_rect(px,sy,x,y+17u,11,2,BB40_ORANGE);\n        }\n    }\n\n    if (bb440_tools_open)'), ('    for(r=0u;r<4u;r++)for(c=0u;c<16u;c++){\n        s=r*16u+c;x=8u+c*14u;y=44u+r*31u;', '    for(r=0u;r<4u;r++){\n        y=44u+r*31u;\n        if(y+20u<=sy || y>=sy+BB903_STRIP_H)continue;\n        for(c=0u;c<16u;c++){\n        s=r*16u+c;x=8u+c*14u;'), ('        if((bb66_step_tick(s)%384u)==0u)bb903_rect(px,sy,x,y+17u,11,3,BB40_ORANGE);\n    }\n    if(bb66_tools_open)', '        if((bb66_step_tick(s)%384u)==0u)bb903_rect(px,sy,x,y+17u,11,3,BB40_ORANGE);\n        }\n    }\n    if(bb66_tools_open)'), ('    for(r=0u;r<4u;r++)for(c=0u;c<16u;c++){\n            uint32_t x=8u+c*14u,y=44u+r*31u,local=r*16u+c;', '    for(r=0u;r<4u;r++){\n        uint32_t y=44u+r*31u;\n        if(y+20u<=sy || y>=sy+BB903_STRIP_H)continue;\n        for(c=0u;c<16u;c++){\n            uint32_t x=8u+c*14u,local=r*16u+c;'), ('            if((c&3u)==0u)bb903_rect(px,sy,x,y+17u,11,2,BB40_ORANGE);\n        }\n    }\n    if(bb440_tools_open)', '            if((c&3u)==0u)bb903_rect(px,sy,x,y+17u,11,2,BB40_ORANGE);\n        }\n        }\n    }\n    if(bb440_tools_open)')]
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def patch(source):
    if sha(source)!=PARENT_SHA:raise ValueError('STOP: pinned FM-1_765 source mismatch')
    for old,new in PAIRS:
        if source.count(old)!=1:raise ValueError('STOP: ambiguous UI renderer anchor')
        source=source.replace(old,new,1)
    if sha(source)!=TARGET_SHA:raise ValueError('STOP: unexpected generated source SHA')
    return source
def shadow(source):
    if sha(source)!=TARGET_SHA:raise ValueError('STOP: invalid UI candidate')
    for old,new in reversed(PAIRS):
        if source.count(new)!=1:raise ValueError('STOP: ambiguous reverse UI anchor')
        source=source.replace(new,old,1)
    if sha(source)!=PARENT_SHA:raise ValueError('STOP: UI optimisation not reversible')
    return source
