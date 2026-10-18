"""Beta 7.9A guarded profiles; source pinned to audited FM-1_763."""
from __future__ import annotations
import hashlib,os
PARENT_SHA='e29b516dfe39d64d1b78eb4a2e7c3279978d8f3e9d30c0a6d6d2029e26d346aa'
MARKER='BB79 PAD DUCK DSP STAGE A 764'
PROFILE=os.environ.get('BB79_DUCK_PROFILE','mini')
PROFILES={
    'mini': '/* Beta 7.9A: six-bus pad-triggered ducking. Control updates each 64 samples.\n * Existing pad mapping / attack / release / per-bus amounts are retained.\n */\nstatic const char BB79_MARKER[] __attribute__((used))="BB79 PAD DUCK DSP STAGE A 764";\nstatic uint8_t bb79_phase,bb79_attacking,bb79_env;\nstatic volatile uint8_t bb79_trigger;\nstatic void bb79_frame_start(void)\n{\n    uint8_t step;\n    if(++bb79_phase!=64u)return;\n    bb79_phase=0u;\n    if(bb79_trigger){\n        bb79_trigger=0u;\n        bb79_attacking=1u;\n        if(!bb74_duck_attack){bb79_env=255u;bb79_attacking=0u;}\n    }\n    if(bb79_attacking){\n        step=(uint8_t)(2u+((250u-bb74_duck_attack)>>3));\n        if(bb79_env>=255u-step){bb79_env=255u;bb79_attacking=0u;}\n        else bb79_env=(uint8_t)(bb79_env+step);\n    }else if(bb79_env){\n        step=(uint8_t)(2u+((250u-bb74_duck_release)>>5));\n        bb79_env=(uint8_t)(bb79_env<=step?0u:(uint32_t)bb79_env-step);\n    }\n }\nstatic int64_t bb79_channel_bus(uint32_t ch,int64_t input)\n{\n    uint32_t cut;\n    if(ch>=6u || !bb79_env || !bb74_duck[ch])return input;\n    cut=(((uint32_t)bb74_duck[ch]*bb79_env)*9u)>>10;\n    return (input*(int64_t)(256u-cut))>>8;\n}\n',
    'cached': '/* Beta 7.9A: six-bus pad-triggered ducking. Control updates each 64 samples.\n * Existing pad mapping / attack / release / per-bus amounts are retained.\n */\nstatic const char BB79_MARKER[] __attribute__((used))="BB79 PAD DUCK DSP STAGE A 764";\nstatic uint8_t bb79_phase,bb79_attacking,bb79_env;\nstatic volatile uint8_t bb79_trigger;\nstatic uint8_t bb79_cut[6];\nstatic void bb79_frame_start(void)\n{\n    uint8_t step;\n    if(++bb79_phase!=64u)return;\n    bb79_phase=0u;\n    if(bb79_trigger){\n        bb79_trigger=0u;\n        bb79_attacking=1u;\n        if(!bb74_duck_attack){bb79_env=255u;bb79_attacking=0u;}\n    }\n    if(bb79_attacking){\n        step=(uint8_t)(2u+((250u-bb74_duck_attack)>>3));\n        if(bb79_env>=255u-step){bb79_env=255u;bb79_attacking=0u;}\n        else bb79_env=(uint8_t)(bb79_env+step);\n    }else if(bb79_env){\n        step=(uint8_t)(2u+((250u-bb74_duck_release)>>5));\n        bb79_env=(uint8_t)(bb79_env<=step?0u:(uint32_t)bb79_env-step);\n    }\n    for(uint32_t ch=0;ch<6u;ch++)\n        bb79_cut[ch]=(uint8_t)((((uint32_t)bb74_duck[ch]*bb79_env)*9u)>>10);\n}\nstatic int64_t bb79_channel_bus(uint32_t ch,int64_t input)\n{\n    if(ch>=6u || !bb79_cut[ch])return input;\n    return (input*(int64_t)(256u-bb79_cut[ch]))>>8;\n}\n',
    'punch': '/* Beta 7.9A: six-bus pad-triggered ducking. Control updates each 64 samples.\n * Existing pad mapping / attack / release / per-bus amounts are retained.\n */\nstatic const char BB79_MARKER[] __attribute__((used))="BB79 PAD DUCK DSP STAGE A 764";\nstatic uint8_t bb79_phase,bb79_attacking,bb79_env;\nstatic volatile uint8_t bb79_trigger;\nstatic uint8_t bb79_cut[6];\nstatic void bb79_frame_start(void)\n{\n    uint8_t step;\n    if(++bb79_phase!=64u)return;\n    bb79_phase=0u;\n    if(bb79_trigger){\n        bb79_trigger=0u;\n        bb79_attacking=1u;\n        if(!bb74_duck_attack){bb79_env=255u;bb79_attacking=0u;}\n    }\n    if(bb79_attacking){\n        step=(uint8_t)(2u+((250u-bb74_duck_attack)>>3));\n        if(bb79_env>=255u-step){bb79_env=255u;bb79_attacking=0u;}\n        else bb79_env=(uint8_t)(bb79_env+step);\n    }else if(bb79_env){\n        step=(uint8_t)(2u+((250u-bb74_duck_release)>>5));\n        bb79_env=(uint8_t)(bb79_env<=step?0u:(uint32_t)bb79_env-step);\n    }\n    for(uint32_t ch=0;ch<6u;ch++)\n        bb79_cut[ch]=(uint8_t)(((uint32_t)bb74_duck[ch]*bb79_env)>>7);\n}\nstatic int64_t bb79_channel_bus(uint32_t ch,int64_t input)\n{\n    if(ch>=6u || !bb79_cut[ch])return input;\n    return (input*(int64_t)(256u-bb79_cut[ch]))>>8;\n}\n',
}
if PROFILE not in PROFILES:raise ValueError('STOP: unknown BB79_DUCK_PROFILE')
DSP=PROFILES[PROFILE]

CHANGES=(
    ('static __attribute__((noinline,used)) void bb_sample_trigger(uint32_t pad)\n{',
     'static void bb79_on_pad_trigger(uint32_t pad);\nstatic __attribute__((noinline,used)) void bb_sample_trigger(uint32_t pad)\n{\n    bb79_on_pad_trigger(pad);'),
    ('static int64_t bb76_insert_bus(uint32_t channel,int64_t input)\n{',
     DSP+'\nstatic int64_t bb76_insert_bus(uint32_t channel,int64_t input)\n{'),
    ('return bb77_delay_tap_bus(channel,bb76_crush_sample(channel,bb75_filter_bus(channel,input)));',
     'return bb77_delay_tap_bus(channel,bb79_channel_bus(channel,bb76_crush_sample(channel,bb75_filter_bus(channel,input))));'),
    ('            bb77_delay_begin();\n            int32_t raw[BB55_POLY_VOICES]={',
     '            bb79_frame_start();\n            bb77_delay_begin();\n            int32_t raw[BB55_POLY_VOICES]={'),
    ('static const uint8_t BB432_DRUM_KEY_TO_PAD[BB_SAMPLE_PAD_COUNT] __attribute__((used)) = {7u,6u,4u,3u,2u,5u,1u,0u,8u,9u,10u,11u,12u,13u,14u,15u};',
     'static const uint8_t BB432_DRUM_KEY_TO_PAD[BB_SAMPLE_PAD_COUNT] __attribute__((used)) = {7u,6u,4u,3u,2u,5u,1u,0u,8u,9u,10u,11u,12u,13u,14u,15u};\n'
     '/* Manual + sequenced pad events; duck source is the displayed drum pad. */\n'
     'static void bb79_on_pad_trigger(uint32_t pad)\n{\n'
     '    if(pad==(uint32_t)BB432_DRUM_KEY_TO_PAD[bb74_duck_source])\n'
     '        bb79_trigger=1u;\n}'),
)

def sha(x):return hashlib.sha256(x.encode() if isinstance(x,str) else x).hexdigest()
def patch(parent):
    if sha(parent)!=PARENT_SHA:raise ValueError('STOP: firmware source is NOT pinned FM-1_763')
    out=parent
    for idx,(old,new) in enumerate(CHANGES):
        if out.count(old)!=1:raise ValueError(f'STOP: anchor {idx} count {out.count(old)}')
        out=out.replace(old,new,1)
    if out.count(MARKER)!=1:raise ValueError('STOP: missing/duplicate beta 7.9 marker')
    return out
def shadow(src):
    if src.count(MARKER)!=1:raise ValueError('STOP: missing marker')
    for idx,(old,new) in reversed(list(enumerate(CHANGES))):
        if src.count(new)!=1:raise ValueError(f'STOP: reverse anchor {idx}')
        src=src.replace(new,old,1)
    if sha(src)!=PARENT_SHA:raise ValueError('STOP: patched source not reversibly identical')
    return src
