"""Beta 7.5.1: targeted Bass LFO filter de-zipper fix, based on audited FM-1_757.
Offline/reversible source patch. Does not write or access an FM-1 device.
"""
from __future__ import annotations
import hashlib
PARENT_SHA = '81ed6b2456a13a9d0b6a70596efe3484b7448df1eb4430af7767b80e3255f932'
MARKER = 'BB751 BASS LFO DEZIP 758'
def sha(s: str|bytes)->str:
    return hashlib.sha256(s.encode() if isinstance(s,str) else s).hexdigest()
REPLACEMENTS = (('static int8_t bb75_lfo_filter[2][2]; /* [LFO A/B][FM/BASS] -100..+100 */\n',
  'static int8_t bb75_lfo_filter[2][2]; /* [LFO A/B][FM/BASS] -100..+100 */\n'
  '/* Beta 7.5.1: bass cutoff slews per sample rather than stepping on 64-frame LFO ticks. */\n'
  'static uint16_t bb751_bass_alpha_live;\n'
  'static const char BB751_MARKER[] __attribute__((used))="BB751 BASS LFO DEZIP 758";\n'),
 ('    uint32_t c,l,idx;int32_t v,mod;\n'
  '    for(c=0u;c<6u;c++){\n'
  '        v=(int32_t)bb74_filter[c];\n'
  '        if(c==3u || c==5u){\n'
  '            uint32_t dest=c==3u?0u:1u;\n'
  '            mod=0;\n'
  '            for(l=0u;l<2u;l++){\n'
  '                /* 127 * 100 * 100 = 1,270,000; signed 32-bit safe.\n'
  '                 * Constant divisor only: no dynamic 64-bit divides in IRQ. */\n'
  '                mod+=(bb686_wave[l]*(int32_t)bb686_depth[l]*\n'
  '                     (int32_t)bb75_lfo_filter[l][dest])/12700;\n'
  '            }\n'
  '            v+=mod;\n'
  '            /* Stay in the selected LP or HP family during the modulation.\n'
  '             * OPEN is a useful default for an LFO-driven low-pass sweep. */\n'
  '            if(bb74_filter[c]<0 && v>0)v=0;\n'
  '            if(bb74_filter[c]>0 && v<0)v=0;\n'
  '            if(bb74_filter[c]==0 && mod)v=-(mod<0?-mod:mod);\n'
  '        }\n'
  '        if(v>100)v=100;\n'
  '        if(v< -100)v= -100;\n'
  '        bb75_enabled[c]=(uint8_t)(v!=0);\n'
  '        if(v){\n'
  '            idx=(uint32_t)(v<0?-v:v);\n'
  '            idx=(idx+2u)/5u;\n'
  '            if(idx>20u)idx=20u;\n'
  '            bb75_mode[c]=v<0?1u:2u;\n'
  '            bb75_alpha[c]=v<0?bb75_lp_coeff[idx]:bb75_hp_coeff[idx];\n'
  '        }\n'
  '    }\n',
  '    uint32_t c,l,idx;int32_t v,mod;\n'
  '    for(c=0u;c<6u;c++){\n'
  '        uint32_t bass_range=0u;\n'
  '        v=(int32_t)bb74_filter[c];\n'
  '        if(c==3u || c==5u){\n'
  '            uint32_t dest=c==3u?0u:1u;\n'
  '            mod=0;\n'
  '            for(l=0u;l<2u;l++){\n'
  '                int32_t route=(int32_t)bb75_lfo_filter[l][dest];\n'
  '                /* 127 * 100 * 100 = 1,270,000; signed 32-bit safe.\n'
  '                 * Constant divisor only: no dynamic 64-bit divides in IRQ. */\n'
  '                mod+=(bb686_wave[l]*(int32_t)bb686_depth[l]*route)/12700;\n'
  '                if(c==5u && bb686_depth[l] && route){\n'
  '                    uint32_t magnitude=(uint32_t)(route<0?-route:route);\n'
  '                    bass_range+=((uint32_t)bb686_depth[l]*magnitude+50u)/100u;\n'
  '                }\n'
  '            }\n'
  '            if(bass_range>100u)bass_range=100u;\n'
  '            if(c==5u && bb74_filter[c]==0 && bass_range){\n'
  '                /* A unipolar 0..depth low-pass sweep around centre. Holding\n'
  '                 * the insert enabled at the trough avoids rapid wet on/off\n'
  '                 * switching and the 2x-LFO cusp of the former abs(mod) map. */\n'
  '                v=-((int32_t)bass_range+mod+1)/2;\n'
  '                if(v>0)v=0;\n'
  '            }else{\n'
  '                v+=mod;\n'
  '                /* Stay in the selected LP or HP family during modulation. */\n'
  '                if(bb74_filter[c]<0 && v>0)v=0;\n'
  '                if(bb74_filter[c]>0 && v<0)v=0;\n'
  '                /* Preserve the existing working FM filter/LFO semantics. */\n'
  '                if(c==3u && bb74_filter[c]==0 && mod)v=-(mod<0?-mod:mod);\n'
  '            }\n'
  '        }\n'
  '        if(v>100)v=100;\n'
  '        if(v< -100)v= -100;\n'
  '        /* On bass, a routed LFO keeps the filter wet through its zero crossing:\n'
  '         * at zero cutoff the widest pole is used, not a bypass transition. */\n'
  '        bb75_enabled[c]=(uint8_t)(v!=0 || (c==5u && bass_range));\n'
  '        if(bb75_enabled[c]){\n'
  '            idx=(uint32_t)(v<0?-v:v);\n'
  '            idx=(idx+2u)/5u;\n'
  '            if(idx>20u)idx=20u;\n'
  '            bb75_mode[c]=v<0?1u:(v>0?2u:(bb74_filter[c]>0?2u:1u));\n'
  '            bb75_alpha[c]=bb75_mode[c]==1u?bb75_lp_coeff[idx]:bb75_hp_coeff[idx];\n'
  '        }\n'
  '    }\n'),
 ('    delta=sample-bb75_pole[channel];\n    updated=(int64_t)delta*(int64_t)bb75_alpha[channel];\n',
  '    /* Only bass receives this additional smoothing; other channels retain\n'
  '     * the confirmed Beta 7.5 behaviour. No heap, float or 64-bit divides. */\n'
  '    if(channel==5u){\n'
  '        int32_t live=(int32_t)bb751_bass_alpha_live;\n'
  '        int32_t diff=(int32_t)bb75_alpha[5]-live;\n'
  '        if(diff){\n'
  '            int32_t step=diff/64;\n'
  '            if(!step)step=diff>0?1:-1;\n'
  '            live+=step;\n'
  '            bb751_bass_alpha_live=(uint16_t)live;\n'
  '        }\n'
  '    }\n'
  '    delta=sample-bb75_pole[channel];\n'
  '    updated=(int64_t)delta*(int64_t)(channel==5u?bb751_bass_alpha_live:bb75_alpha[channel]);\n'))

def patch(source: str)->str:
    if sha(source)!=PARENT_SHA:raise ValueError('STOP: FM-1_757 source does not match independently audited parent')
    for i,(old,new) in enumerate(REPLACEMENTS):
        if source.count(old)!=1:raise ValueError(f'STOP: 7.5.1 edit anchor {i} count {source.count(old)}')
        source=source.replace(old,new,1)
    if source.count(MARKER)!=1:raise ValueError('STOP: 7.5.1 patch marker missing/duplicated')
    return source

def shadow(source: str)->str:
    if source.count(MARKER)!=1:raise ValueError('STOP: 7.5.1 marker absent/duplicated')
    for i,(old,new) in reversed(list(enumerate(REPLACEMENTS))):
        if source.count(new)!=1:raise ValueError(f'STOP: 7.5.1 inverse anchor {i} count {source.count(new)}')
        source=source.replace(new,old,1)
    if sha(source)!=PARENT_SHA:raise ValueError('STOP: 7.5.1 cannot reconstruct exact audited FM-1_757')
    return source
