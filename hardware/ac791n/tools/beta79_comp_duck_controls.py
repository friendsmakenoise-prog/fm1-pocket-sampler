"""Beta 7.9: exact pinned FM-1_763 -> FM-1_764 compression / ducking DSP.

Low-RAM seven-bus VCA-style compressor (6 pre-delay sends plus master),
low-end-aware master+drum detectors, and single selected-drum duck event. Block-rate detector/gain changes, no division
in the per-sample gain path, no additional delay/scratch audio ring.
"""
from __future__ import annotations
import hashlib

PARENT_SHA='e29b516dfe39d64d1b78eb4a2e7c3279978d8f3e9d30c0a6d6d2029e26d346aa'
MARKER='BB79 SIX BUS COMP DRUM DUCK MASTER 764'
DSP=r'''/* Beta 7.9: six mono bus compressor/duck stages BEFORE delay sends, plus
 * independent master compressor AFTER delay and beat-repeat. One fixed-size
 * envelope/peak per bus; NO allocated audio buffers and NO floating point.
 * Detector and gain targets update once per 64 output frames (1.45ms);
 * 64-bit intermediate multiplies only, no 64-bit division. The selected pad
 * source is the DISPLAYED P01..P16 drum key, mapped to the internal pad ID.
 * Drum events originate from the existing manual AND sequenced trigger path.
 * Delay feedback does NOT pass through the channel compressors again.
 */
static const char BB79_MARKER[] __attribute__((used))="BB79 SIX BUS COMP DRUM DUCK MASTER 764";
#define BB79_BLOCK 64u
#define BB79_UNITY 32767u
static uint32_t bb79_peak[7],bb79_env[7];
/* Sidechain only: 1-pole ~110Hz HP on drum and master detector.
 * Full-band 1/8-level safety reference prevents a detector blind spot.
 * The AUDIO is never high-passed or bass attenuated by this stage. */
static int32_t bb79_sc_lp[2];
static uint16_t bb79_comp_gain[7]={32767u,32767u,32767u,32767u,32767u,32767u,32767u};
static uint16_t bb79_gain[7]={32767u,32767u,32767u,32767u,32767u,32767u,32767u};
static uint8_t bb79_phase,bb79_duck_stage;
static volatile uint8_t bb79_duck_trigger;
static uint16_t bb79_duck_elapsed,bb79_duck_attack_ticks,bb79_duck_release_ticks;
static uint16_t bb79_duck_env,bb79_duck_base;

static uint32_t bb79_magnitude(int64_t v)
{
    uint64_t mag=(uint64_t)(v<0?-v:v);
    if(mag>8388607u)mag=8388607u;
    return (uint32_t)mag;
}
/* Low-frequency-aware detector, not an audio EQ. At 44.1kHz, a 1/64
 * low-pass coefficient yields ~110 Hz HP corner. A reduced full-band
 * reference keeps extreme sub energy visible without kick-driven pumping. */
static uint32_t bb79_detect(uint32_t ch,int64_t input)
{
    uint32_t full=bb79_magnitude(input);
    uint32_t n;
    int32_t sample,delta,high;
    if(ch!=4u && ch!=6u)return full;
    n=(ch==4u)?0u:1u;
    sample=(input>8388607LL)?8388607:((input<-8388608LL)?-8388608:(int32_t)input);
    delta=sample-bb79_sc_lp[n];
    bb79_sc_lp[n]+=(delta>>6); /* no 64-bit division helper */
    high=sample-bb79_sc_lp[n];
    {uint32_t hp=bb79_magnitude((int64_t)high),guard=full>>3;
     return hp>guard?hp:guard;}
}
static uint16_t bb79_comp_target(uint32_t ch,uint32_t env)
{
    uint32_t amount=(uint32_t)(ch==6u?bb74_master_comp:bb74_comp[ch]);
    uint32_t threshold,ratio256,desired,scaled,gain;
    if(!amount)return BB79_UNITY;
    /* Progressive musical response: 2.30m -> 0.80m threshold,
     * 1:1 -> ~3.73:1 ratio. No automatic makeup gain: no low-end
     * saturation from a hidden +dB stage when the COMP knob increases. */
    threshold=2300000u-amount*15000u;
    ratio256=256u+amount*7u;
    if(env<=threshold)gain=BB79_UNITY;
    else{
        /* Safe 32-bit control maths; no target-specific __divdi3. */
        desired=threshold+(((env-threshold)<<8)/ratio256);
        scaled=env>>7;
        gain=((desired>>7)*BB79_UNITY)/scaled;
        if(gain>BB79_UNITY)gain=BB79_UNITY;
    }
    return (uint16_t)gain;
}
static void bb79_duck_step(void)
{
    uint32_t ticks;
    if(bb79_duck_trigger){
        bb79_duck_trigger=0u;
        bb79_duck_base=bb79_duck_env;
        bb79_duck_elapsed=0u;
        ticks=((uint32_t)bb74_duck_attack*441u+320u)/640u;
        bb79_duck_attack_ticks=(uint16_t)(ticks>255u?255u:ticks);
        ticks=((uint32_t)bb74_duck_release*441u+320u)/640u;
        bb79_duck_release_ticks=(uint16_t)(ticks? ticks:1u);
        if(!bb79_duck_attack_ticks){bb79_duck_env=BB79_UNITY;bb79_duck_stage=2u;}
        else bb79_duck_stage=1u;
    }
    if(bb79_duck_stage==1u){
        if(++bb79_duck_elapsed>=bb79_duck_attack_ticks){
            bb79_duck_env=BB79_UNITY;
            bb79_duck_elapsed=0u;bb79_duck_stage=2u;
        }else{
            bb79_duck_env=(uint16_t)(bb79_duck_base+
                ((uint32_t)(BB79_UNITY-bb79_duck_base)*bb79_duck_elapsed)/bb79_duck_attack_ticks);
        }
    }else if(bb79_duck_stage==2u){
        if(++bb79_duck_elapsed>=bb79_duck_release_ticks){
            bb79_duck_env=0u;bb79_duck_stage=0u;
        }else{
            bb79_duck_env=(uint16_t)(BB79_UNITY-
                (BB79_UNITY*(uint32_t)bb79_duck_elapsed)/bb79_duck_release_ticks);
        }
    }
}
static void bb79_update_block(void)
{
    uint32_t c;
    bb79_duck_step();
    for(c=0u;c<7u;c++){
        uint32_t peak=bb79_peak[c],env=bb79_env[c];
        uint32_t target,comp,duck=BB79_UNITY;
        bb79_peak[c]=0u;
        if(peak>env)env+=(peak-env+3u)>>2; /* ~6 ms detector attack */
        else env-=(env-peak+63u)>>6;       /* ~90 ms detector release */
        bb79_env[c]=env;
        target=bb79_comp_target(c,env);
        if(target==BB79_UNITY && (c==6u || bb74_comp[c]==0u))
            comp=BB79_UNITY;
        else comp=((uint32_t)bb79_comp_gain[c]*3u+target+2u)>>2;
        if(comp>BB79_UNITY)comp=BB79_UNITY;
        bb79_comp_gain[c]=(uint16_t)comp;
        if(c!=6u && bb74_duck[c]){
            uint32_t depth=((uint32_t)bb74_duck[c]*29490u+50u)/100u; /* 90% max */
            duck=BB79_UNITY-((depth*(uint32_t)bb79_duck_env)>>15);
        }
        bb79_gain[c]=(uint16_t)(duck==BB79_UNITY?comp:((comp*duck)>>15));
    }
}
static void bb79_frame_start(void)
{
    if(++bb79_phase>=BB79_BLOCK){bb79_phase=0u;bb79_update_block();}
}
static int64_t bb79_channel_bus(uint32_t ch,int64_t input)
{
    uint32_t mag;
    if(ch>=6u)return input;
    mag=bb79_detect(ch,input);
    if(mag>bb79_peak[ch])bb79_peak[ch]=mag;
    /* No enabled dynamics, finished duck or unity gain = EXACT bypass. */
    if((!bb74_comp[ch] && (!bb74_duck[ch] || bb79_duck_env==0u)) ||
       bb79_gain[ch]==BB79_UNITY)return input;
    return (input*(int64_t)bb79_gain[ch])>>15;
}
static int64_t bb79_master_bus(int64_t input)
{
    uint32_t mag=bb79_detect(6u,input);
    if(mag>bb79_peak[6])bb79_peak[6]=mag;
    if(!bb74_master_comp || bb79_gain[6]==BB79_UNITY)return input;
    return (input*(int64_t)bb79_gain[6])>>15;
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
    ('             s=(int32_t)echoed;}\n            s=(int32_t)(((int64_t)s*(int64_t)master)>>12);',
     '             s=(int32_t)bb79_master_bus(echoed);}\n            s=(int32_t)(((int64_t)s*(int64_t)master)>>12);'),
    ('static const uint8_t BB432_DRUM_KEY_TO_PAD[BB_SAMPLE_PAD_COUNT] __attribute__((used)) = {7u,6u,4u,3u,2u,5u,1u,0u,8u,9u,10u,11u,12u,13u,14u,15u};',
     'static const uint8_t BB432_DRUM_KEY_TO_PAD[BB_SAMPLE_PAD_COUNT] __attribute__((used)) = {7u,6u,4u,3u,2u,5u,1u,0u,8u,9u,10u,11u,12u,13u,14u,15u};\n'
     '/* Triggered by both manual pads and sequenced hits, irrespective of drum mute. */\n'
     'static void bb79_on_pad_trigger(uint32_t pad)\n{\n'
     '    if(pad==(uint32_t)BB432_DRUM_KEY_TO_PAD[bb74_duck_source])\n'
     '        bb79_duck_trigger=1u;\n}'),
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
