"""B300: bit-identical 32-bit drum math on original B288 CPU0 and CPU1.

Read-only source transform from the SHA-pinned B288 native artifact. Only
arithmetic within the two drum sample loops changes; no DSP topology, FM,
voice counts, transport, CPU1 mailbox, flash or device access changes.
"""
from __future__ import annotations
import hashlib

MAIN_SHA='850c60395c06793ad7dccd4a8862576cd103850b52c05d8d75c2e7b2ec128815'
HOST_SHA='3da164d4078e22d2b2cd092ba61f788c242bb65949a09640b81f57b5ceb18100'

INTERP_OLD='x = s0 + (int32_t)(((int64_t)(s1 - s0) * (int64_t)frac) >> 16);'
INTERP_NEW='''{int32_t delta=s1-s0;
        uint32_t product=(uint32_t)(delta<0?-delta:delta)*frac;
        x=s0+(delta<0?-(int32_t)((product+65535u)>>16):(int32_t)(product>>16));}'''
FADE_OLD='gain_q15 = (int32_t)(((int64_t)gain_q15 * rg) >> 15);'
FADE_NEW='gain_q15 = (int32_t)((gain_q15 * rg) >> 15);'
SAMPLE_OLD='sample24 = (int32_t)(((int64_t)x * gain_q15) >> BB_SAMPLE_MIX_SHIFT);'
SAMPLE_NEW='sample24 = (int32_t)((x * gain_q15) >> BB_SAMPLE_MIX_SHIFT);'
SERIAL_GAIN_OLD='drum_bus += bb53_gain_i32(sample24,4u);'
SERIAL_GAIN_NEW='drum_bus += bb53_mute[4]?0:(int32_t)((sample24*(int32_t)bb53_level[4])/100);'
REMOTE_GAIN_OLD='drum_bus += (S->mute?0:(int32_t)(((int64_t)sample24*(int64_t)S->level)/100));'
REMOTE_GAIN_NEW='drum_bus += S->mute?0:(int32_t)((sample24*(int32_t)S->level)/100);'

# Exact bounds: ulaw is [-32124,32124]. |delta| <= 64248.
# abs(delta)*65535+65535 = 4,210,558,215 <= UINT32_MAX.
# During valid play gain = (32767*velocity/127)*pad_level_q8/256;
# velocity<=255, pad_level_q8<=256 => gain<=65792.
# |32124*65792| = 2,113,502,208 <= INT32_MAX.
# After >>9, |sample24|<=4,127,935; master DR<=100,
# so |sample24*DR| <= 412,793,500 <= INT32_MAX.
assert 64248*65535+65535 < 2**32
assert 32124*(32767*255//127) < 2**31
assert ((32124*(32767*255//127)) >> 9)*100 < 2**31

def sha(data:bytes)->str:return hashlib.sha256(data).hexdigest()
def need(yes:bool,msg:str):
    if not yes:raise ValueError('STOP B300: '+msg)
def one(src:str,old:str,new:str,what:str)->str:
    need(src.count(old)==1,what+': source anchor count '+str(src.count(old)))
    return src.replace(old,new,1)

def change_loop(src:str,gain_old:str,gain_new:str)->str:
    for a,b,name in ((INTERP_OLD,INTERP_NEW,'ulaw interpolation'),
                     (FADE_OLD,FADE_NEW,'retrigger fade'),
                     (SAMPLE_OLD,SAMPLE_NEW,'sample gain'),
                     (gain_old,gain_new,'drum mixer level')):
        src=one(src,a,b,name)
    return src

def transform(main:str)->str:
    need(sha(main.encode())==MAIN_SHA,'B288 native main SHA mismatch')
    need('if(next>100)next=100;' in main and
         'bb631_pad_gain_q8[pad]=(uint16_t)(((uint32_t)next*256u+50u)/100u);' in main,
         'verified pad Q8 level bound lost')
    need('static const int16_t BB420_ULAW_DECODE[256]' in main,
         'ulaw decode table absent')
    need('static volatile uint8_t bb53_level[5]' in main,
         'DR mixer level source missing')
    begin=main.index('static int64_t b275_step(b275_drum_job_t *S)')
    end=main.index('void b275_snapshot(void)',begin)
    remote=change_loop(main[begin:end],REMOTE_GAIN_OLD,REMOTE_GAIN_NEW)
    main=main[:begin]+remote+main[end:]
    begin=main.index('static int32_t bb_sample_mix_one(int32_t synth)')
    end=main.index('/* ---------------------------------------------------------------------',begin)
    serial=change_loop(main[begin:end],SERIAL_GAIN_OLD,SERIAL_GAIN_NEW)
    main=main[:begin]+serial+main[end:]
    need(main.count(INTERP_NEW)==2 and main.count(FADE_NEW)==2 and
         main.count(SAMPLE_NEW)==2 and main.count(SERIAL_GAIN_NEW)==1 and
         main.count(REMOTE_GAIN_NEW)==1,
         'unexpected compiled drum loop edit count')
    need('bb212_flip++' in main and 'bb212_late++' in main and
         'b275_snapshot();' in main and 'b275_commit();' in main and
         'if(b275_status==B250_FATAL)b250_audio_fault();' in main,
         'audio counters/worker retirement changed')
    return main

# Host differential test generator: keep the exact original ref_one() and
# generate an independent fast_one() and fast_start() state machine.
def host_test(original:str)->str:
    need(sha(original.encode())==HOST_SHA,'B288 host fixture SHA mismatch')
    ref_a=original.index('static void ref_start(')
    ref_b=original.index('static int64_t ref_one(',ref_a)
    start=original[ref_a:ref_b]
    fast_start=start.replace('ref_start(', 'fast_start(').replace('State *S=&ref;', 'State *S=&fast;')
    need(fast_start!=start,'host fast start generation')
    original=original[:ref_a]+'static State fast;\n'+fast_start+original[ref_a:]
    ref_a=original.index('static int64_t ref_one(')
    ref_b=original.index('typedef struct {',ref_a)
    ref_one=original[ref_a:ref_b]
    fast_one=ref_one.replace('ref_one(void)','fast_one(void)').replace('State *S=&ref;', 'State *S=&fast;').replace('ref_start(pad,','fast_start(pad,')
    fast_one=change_loop(fast_one,SERIAL_GAIN_OLD,
                         'drum_bus += mute?0:(int32_t)((sample24*(int32_t)level)/100);')
    original=original[:ref_a]+fast_one+original[ref_a:]
    a=original.index('static int64_t b275_step(')
    b=original.index('static void snapshot(',a)
    detached=change_loop(original[a:b],REMOTE_GAIN_OLD,REMOTE_GAIN_NEW)
    original=original[:a]+detached+original[b:]
    original=one(original,'State actual=ref;', 'State actual=ref;fast=ref;','host independent state')
    original=one(original,
      'for(unsigned i=0;i<64;i++)(void)ref_one();\n            for(unsigned i=0;i<64;i++)(void)ref_one();',
      'for(unsigned i=0;i<64;i++)assert(fast_one()==ref_one());\n            for(unsigned i=0;i<64;i++)assert(fast_one()==ref_one());',
      'fallback parity')
    original=one(original,
      'for(unsigned i=0;i<64;i++)assert((int64_t)bus[i]==ref_one());\n            assert(!memcmp(&actual,&ref,sizeof ref));',
      'for(unsigned i=0;i<64;i++){int64_t sample=ref_one();assert((int64_t)bus[i]==sample);assert(fast_one()==sample);}\n            assert(!memcmp(&actual,&ref,sizeof ref));\n            assert(!memcmp(&fast,&ref,sizeof ref));',
      'worker and serial sample/state parity')
    original=one(original,'fallback_blocks++;',
       'assert(!memcmp(&fast,&ref,sizeof ref));fallback_blocks++;','fallback state parity')
    return original
