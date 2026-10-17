"""FM-1_757: exactly pinned reversible six-bus filter/LFO patch over FM-1_756.
Review-only: never writes device flash or project storage."""
from __future__ import annotations
import hashlib
PARENT_SHA = 'fe1abbc3962c85e2037f2d1a2b7aee7cbf42dc6930052970fe6cc1ef912f8a6f'
MARKER = "BB75 AUDIBLE SIX BUS FILTER LFO 757"

def sha(v: str | bytes)->str:
    return hashlib.sha256(v.encode() if isinstance(v,str) else v).hexdigest()

REPLACEMENTS = (('static inline int32_t bb53_gain_i32(int32_t input,uint32_t channel)\n'
  '{\n'
  '    return bb53_mute[channel]?0:(int32_t)(((int64_t)input*(int64_t)bb53_level[channel])/100);\n'
  '}\n',
  'static inline int32_t bb53_gain_i32(int32_t input,uint32_t channel)\n'
  '{\n'
  '    return bb53_mute[channel]?0:(int32_t)(((int64_t)input*(int64_t)bb53_level[channel])/100);\n'
  '}\n'
  '/* One bus filter invocation per output sample, not once per overlapping\n'
  ' * drum voice or sampler chop. Definition follows the existing LFO engine. */\n'
  'static int64_t bb75_filter_bus(uint32_t channel,int64_t input);\n'),
 ('static int32_t bb_sample_mix_one(int32_t synth)\n{\n    uint32_t pad;\n    int64_t mix = synth;\n',
  'static int32_t bb_sample_mix_one(int32_t synth)\n{\n    uint32_t pad;\n    int64_t mix = synth;\n    int64_t drum_bus=0;\n'),
 ('        mix += bb53_gain_i32(sample24,4u);\n', '        drum_bus += bb53_gain_i32(sample24,4u);\n'),
 ('        else\n            v->phase_q16 += v->step_q16;\n    }\n\n    if (mix > 0x03FFFFFF) mix = 0x03FFFFFF;\n',
  '        else\n'
  '            v->phase_q16 += v->step_q16;\n'
  '    }\n'
  '    /* The 16 simultaneous drum voices feed one bus/one filter pole. */\n'
  '    mix += bb75_filter_bus(4u,drum_bus);\n'
  '\n'
  '    if (mix > 0x03FFFFFF) mix = 0x03FFFFFF;\n'),
 ('static int32_t bb_chop_mix_one(int32_t synth)\n'
  '{\n'
  '    uint32_t t;\n'
  '    int64_t mix = synth;\n'
  '    for (t=0u; t<BB410_TRACKS; t++) {\n'
  '        if (bb_chop_current[t].active)\n'
  '            mix += bb53_gain_i32(bb_chop_render_voice(t, &bb_chop_current[t], 32767),t);\n'
  '        if (bb_chop_tail[t].active && bb_chop_tail_fade[t]) {\n'
  '            uint32_t r = bb_chop_tail_fade[t];\n'
  '            int32_t g;\n'
  '            if (r > BB_CHOP_CROSSFADE) r = BB_CHOP_CROSSFADE;\n'
  '            g = (int32_t)(r << 9);\n'
  '            mix += bb53_gain_i32(bb_chop_render_voice(t, &bb_chop_tail[t], g),t);\n'
  '            if (bb_chop_tail_fade[t]) bb_chop_tail_fade[t]--;\n'
  '            if (!bb_chop_tail_fade[t]) bb_chop_voice_clear(&bb_chop_tail[t]);\n'
  '        }\n'
  '    }\n'
  '    if (mix > 0x03FFFFFF) mix = 0x03FFFFFF;\n'
  '    if (mix < -0x04000000) mix = -0x04000000;\n'
  '    return (int32_t)mix;\n'
  '}\n',
  'static int32_t bb_chop_mix_one(int32_t synth)\n'
  '{\n'
  '    uint32_t t;\n'
  '    int64_t mix = synth;\n'
  '    for (t=0u; t<BB410_TRACKS; t++) {\n'
  '        int64_t bus=0;\n'
  '        if (bb_chop_current[t].active)\n'
  '            bus += bb53_gain_i32(bb_chop_render_voice(t, &bb_chop_current[t], 32767),t);\n'
  '        if (bb_chop_tail[t].active && bb_chop_tail_fade[t]) {\n'
  '            uint32_t r = bb_chop_tail_fade[t];\n'
  '            int32_t g;\n'
  '            if (r > BB_CHOP_CROSSFADE) r = BB_CHOP_CROSSFADE;\n'
  '            g = (int32_t)(r << 9);\n'
  '            bus += bb53_gain_i32(bb_chop_render_voice(t, &bb_chop_tail[t], g),t);\n'
  '            if (bb_chop_tail_fade[t]) bb_chop_tail_fade[t]--;\n'
  '            if (!bb_chop_tail_fade[t]) bb_chop_voice_clear(&bb_chop_tail[t]);\n'
  '        }\n'
  '        mix += bb75_filter_bus(t,bus);\n'
  '    }\n'
  '    if (mix > 0x03FFFFFF) mix = 0x03FFFFFF;\n'
  '    if (mix < -0x04000000) mix = -0x04000000;\n'
  '    return (int32_t)mix;\n'
  '}\n'),
 ('static int64_t bb686_gain_sample(int64_t sample,uint32_t track)\n'
  '{\n'
  '    int32_t delta=bb686_target[track]-bb686_live[track];\n'
  '    bb686_live[track]+=delta/32;\n'
  '    return (sample*(int64_t)bb686_live[track])>>15;\n'
  '}\n',
  'static int64_t bb686_gain_sample(int64_t sample,uint32_t track)\n'
  '{\n'
  '    int32_t delta=bb686_target[track]-bb686_live[track];\n'
  '    bb686_live[track]+=delta/32;\n'
  '    return (sample*(int64_t)bb686_live[track])>>15;\n'
  '}\n'
  '\n'
  '/* Beta 7.5: first audible insert. Six independent one-pole LP/HP bus filters.\n'
  ' * No sample buffers, heap, flash writes, new voices, or changed FX routing.\n'
  ' * Filter coeffs change once per existing 64-frame LFO block; the bypass mix\n'
  ' * approaches the target gradually to avoid hard transitions. FM and BASS\n'
  ' * receive optional signed LFO A/B routes; other channels are manual for now.\n'
  ' * Each bus is processed before the inherited final summing/muting/master.\n'
  ' */\n'
  'static const char BB75_MARKER[] __attribute__((used))="BB75 AUDIBLE SIX BUS FILTER LFO 757";\n'
  'static const uint16_t bb75_lp_coeff[21]={\n'
  '    29860u,27925u,25524u,22813u,19973u,17170u,14531u,12135u,\n'
  '    10024u,8205u,6668u,5387u,4331u,3469u,2770u,2207u,\n'
  '    1755u,1393u,1105u,875u,693u};\n'
  'static const uint16_t bb75_hp_coeff[21]={\n'
  '    117u,153u,201u,264u,347u,456u,599u,785u,1029u,\n'
  '    1346u,1759u,2294u,2983u,3866u,4988u,6397u,8142u,\n'
  '    10263u,12777u,15661u,18830u};\n'
  'static int32_t bb75_pole[6];\n'
  'static uint16_t bb75_alpha[6],bb75_wet[6];\n'
  'static uint8_t bb75_enabled[6],bb75_mode[6];\n'
  'static int8_t bb75_lfo_filter[2][2]; /* [LFO A/B][FM/BASS] -100..+100 */\n'
  'static void bb75_filter_prepare(void)\n'
  '{\n'
  '    uint32_t c,l,idx;int32_t v,mod;\n'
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
  '    }\n'
  '}\n'
  'static int64_t bb75_filter_bus(uint32_t channel,int64_t input)\n'
  '{\n'
  '    int32_t sample,delta,wet,target,fx;\n'
  '    int64_t updated;\n'
  '    if(channel>=6u)return input;\n'
  '    /* Keep internal arithmetic bounded while retaining the exact dry input\n'
  '     * when bypassed (including very loud multi-voice transients). */\n'
  '    sample=input>0x03FFFFFFLL?0x03FFFFFF:\n'
  '           (input<(-0x04000000LL)?(-0x04000000):(int32_t)input);\n'
  '    target=bb75_enabled[channel]?32767:0;\n'
  '    wet=(int32_t)bb75_wet[channel];\n'
  '    if(wet!=target){\n'
  '        delta=(target-wet)/32;\n'
  '        if(!delta)delta=target>wet?1:-1;\n'
  '        wet+=delta;\n'
  '        bb75_wet[channel]=(uint16_t)wet;\n'
  '    }\n'
  '    if(!wet){\n'
  '        bb75_pole[channel]=sample;return input; /* bit-identical bypass */\n'
  '    }\n'
  '    delta=sample-bb75_pole[channel];\n'
  '    updated=(int64_t)delta*(int64_t)bb75_alpha[channel];\n'
  '    bb75_pole[channel]+=(int32_t)(updated>>15);\n'
  '    fx=bb75_mode[channel]==1u?bb75_pole[channel]:\n'
  '       sample-bb75_pole[channel];\n'
  '    return input+((((int64_t)fx-(int64_t)sample)*(int64_t)wet)>>15);\n'
  '}\n'),
 ('        bb686_lfo_block();\n        uint8_t handoff', '        bb686_lfo_block();\n        bb75_filter_prepare();\n        uint8_t handoff'),
 ('            s=(int32_t)bb686_gain_sample((int64_t)s,0u);\n            {int64_t bass=',
  '            s=(int32_t)bb75_filter_bus(3u,bb686_gain_sample((int64_t)s,0u));\n            {int64_t bass='),
 ('             if(!bb65_muted && bb65_level){\n'
  '                 int64_t bs=((bass*(int64_t)bb65_level)/100)*(int64_t)(1u<<bb65_boost);\n'
  '                 together+=bb686_gain_sample(bs,1u);\n'
  '             }\n',
  '             {int64_t bass_bus=0;\n'
  '              if(!bb65_muted && bb65_level){\n'
  '                  int64_t bs=((bass*(int64_t)bb65_level)/100)*(int64_t)(1u<<bb65_boost);\n'
  '                  bass_bus=bb686_gain_sample(bs,1u);\n'
  '              }\n'
  '              together+=bb75_filter_bus(5u,bass_bus);\n'
  '             }\n'),
 ('        bb903_text(px,sy,8,145,"CUTOFF: AFTER FILTER FX",BB_DIM,1);\n'
  '        bb903_text(px,sy,8,181,"0 = NO MODULATION",BB_CYAN,1);\n'
  '        bb903_text(px,sy,8,207,"ALG LFO A/B K1 FM VOL",BB_WHITE,1);\n'
  '        bb903_text(px,sy,8,223,"K2 BASS VOL  LFO EXIT",BB_DIM,1);\n',
  '        bb903_text(px,sy,8,145,"FM FILTER",BB_WHITE,1);\n'
  '        bb903_text(px,sy,137,145,bb75_lfo_filter[n][0]<0?"-":"+",BB_CYAN,1);\n'
  '        bb40_num3(d,(uint32_t)(bb75_lfo_filter[n][0]<0?-bb75_lfo_filter[n][0]:bb75_lfo_filter[n][0]));\n'
  '        bb903_text(px,sy,151,145,d,BB_WHITE,1);\n'
  '        bb903_text(px,sy,8,177,"BASS FILTER",BB_WHITE,1);\n'
  '        bb903_text(px,sy,137,177,bb75_lfo_filter[n][1]<0?"-":"+",BB_CYAN,1);\n'
  '        bb40_num3(d,(uint32_t)(bb75_lfo_filter[n][1]<0?-bb75_lfo_filter[n][1]:bb75_lfo_filter[n][1]));\n'
  '        bb903_text(px,sy,151,177,d,BB_WHITE,1);\n'
  '        bb903_text(px,sy,8,207,"ALG LFO A/B  K1/K2 VOLUME",BB_WHITE,1);\n'
  '        bb903_text(px,sy,8,223,"K3 FM FILT K4 BASS FILT",BB_DIM,1);\n'),
 ('    int32_t k2=fm1_in.enc_steps[BB40_ENC_K2];\n    uint32_t e,n;int32_t v;\n',
  '    int32_t k2=fm1_in.enc_steps[BB40_ENC_K2];\n'
  '    int32_t k3=fm1_in.enc_steps[BB40_ENC_K3];\n'
  '    int32_t k4=fm1_in.enc_steps[BB40_ENC_K4];\n'
  '    uint32_t e,n;int32_t v;\n'),
 ('        if(k2){v=(int32_t)bb686_vol[n][1]+k2*5;if(v<(-100))v=(-100);if(v>100)v=100;bb686_vol[n][1]=(int8_t)v;bb430_mark_page();}\n    }\n}\n',
  '        if(k2){v=(int32_t)bb686_vol[n][1]+k2*5;if(v<(-100))v=(-100);if(v>100)v=100;bb686_vol[n][1]=(int8_t)v;bb430_mark_page();}\n'
  '        if(k3){v=(int32_t)bb75_lfo_filter[n][0]+k3*5;if(v<(-100))v=(-100);if(v>100)v=100;bb75_lfo_filter[n][0]=(int8_t)v;bb430_mark_page();}\n'
  '        if(k4){v=(int32_t)bb75_lfo_filter[n][1]+k4*5;if(v<(-100))v=(-100);if(v>100)v=100;bb75_lfo_filter[n][1]=(int8_t)v;bb430_mark_page();}\n'
  '    }\n'
  '}\n'),
 ('        bb903_text(px,sy,8,225,"PRE=SRC / UI ONLY - FX INACTIVE",BB_RED,1);\n',
  '        bb903_text(px,sy,8,225,"PRE=SRC / FILTER ONLY ACTIVE",BB_GREEN,1);\n'),
 ('        bb903_text(px,sy,8,225,"UI TEST ONLY - FX DSP INACTIVE",BB_RED,1);\n',
  '        bb903_text(px,sy,8,225,bb74_layer==BB74_FILTER?\n'
  '            "AUDIBLE LP / OPEN / HP - LFO":\n'
  '            "FILTER ACTIVE / OTHER FX PENDING",BB_GREEN,1);\n'))

def patch(source: str)->str:
    if sha(source)!=PARENT_SHA:raise ValueError("STOP: not pinned audited FM-1_756 source")
    for i,(old,new) in enumerate(REPLACEMENTS):
        if source.count(old)!=1:raise ValueError(f"STOP: Beta75 edit anchor {i} count {source.count(old)}")
        source=source.replace(old,new,1)
    if source.count(MARKER)!=1:raise ValueError("STOP: Beta75 marker missing/duplicate")
    return source

def shadow(source: str)->str:
    if source.count(MARKER)!=1:raise ValueError("STOP: Beta75 marker missing/duplicate")
    for i,(old,new) in reversed(list(enumerate(REPLACEMENTS))):
        if source.count(new)!=1:raise ValueError(f"STOP: Beta75 inverse anchor {i} count {source.count(new)}")
        source=source.replace(new,old,1)
    if sha(source)!=PARENT_SHA:raise ValueError("STOP: cannot reconstruct exact FM-1_756 source")
    return source
