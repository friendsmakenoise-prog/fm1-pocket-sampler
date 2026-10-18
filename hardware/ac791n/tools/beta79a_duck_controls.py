"""Beta 7.9A: exact pinned FM-1_763 -> FM-1_764 duck-only first DSP stage.

Low-RAM seven-bus VCA-style compressor (6 pre-delay sends plus master),
low-end-aware master+drum detectors, and single selected-drum duck event. Block-rate detector/gain changes, no division
in the per-sample gain path, no additional delay/scratch audio ring.
"""
from __future__ import annotations
import hashlib

PARENT_SHA='e29b516dfe39d64d1b78eb4a2e7c3279978d8f3e9d30c0a6d6d2029e26d346aa'
MARKER='BB79 PAD DUCK DSP STAGE A 764'
DSP=r'''/* Beta79A compact six-bus trigger duck. No compressor DSP in stage A.
 * Envelope is a block-rate VCA control; attack/release exponential.
 */
static const char BB79_MARKER[] __attribute__((used))="BB79 PAD DUCK DSP STAGE A 764";
static uint8_t bb79_phase,bb79_attacking;
static volatile uint8_t bb79_trigger;
static uint16_t bb79_env;
static void bb79_frame_start(void)
{
    if(++bb79_phase!=64u)return;
    bb79_phase=0u;
    if(bb79_trigger){
        bb79_trigger=0u;
        bb79_attacking=1u;
        if(!bb74_duck_attack){bb79_env=32767u;bb79_attacking=0u;}
    }
    if(bb79_attacking){
        uint32_t shift=1u+(((uint32_t)bb74_duck_attack+16u)>>5);
        uint32_t step=((32767u-bb79_env)>>(shift>6u?6u:shift))+1u;
        uint32_t next=bb79_env+step;
        bb79_env=(uint16_t)(next>32767u?32767u:next);
        if(bb79_env>=32000u)bb79_attacking=0u;
    }else if(bb79_env){
        uint32_t shift=3u+(((uint32_t)bb74_duck_release+32u)>>6);
        uint32_t step=(bb79_env>>(shift>6u?6u:shift))+1u;
        bb79_env=(uint16_t)(step>=bb79_env?0u:bb79_env-step);
    }
}
static int64_t bb79_channel_bus(uint32_t ch,int64_t input)
{
    uint32_t gain;
    if(ch>=6u || !bb74_duck[ch] || !bb79_env)return input;
    gain=32767u-((((uint32_t)bb74_duck[ch]*295u)*bb79_env)>>15);
    return (input*(int64_t)gain)>>15;
}
'''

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
