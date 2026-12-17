"""Generate bit-exact insert variants from the pinned B254 source, no DSP tuning."""
import re
DECL='''#include <stdint.h>
#include <stddef.h>
#include "b237_filter.h"
_Static_assert(sizeof(b237_filter)==40 && offsetof(b237_filter,wet)==32 && offsetof(b237_filter,want)==35,"original filter state ABI");
extern uint8_t bb237_res,bb75_enabled[6],bb75_mode[6],bb76_rem[6],bb761_bits,bb76_hold_frames,bb74_delay[6];
extern b237_filter bb237_filter_bank[6];
extern uint16_t bb75_alpha[6],bb75_wet[6],bb751_bass_alpha_live,bb76_wet[6];
extern int32_t bb75_pole[6],bb76_held[6],bb162_crush_target[6],bb77_frame_send;
extern uint32_t bb761_peak[6],bb77_active,bb77_tail;
'''
CLIP='''/* Split high/low words: no 64-bit relational comparisons in the hot clamp. */
static inline int32_t b267_clip(int64_t x,uint32_t limit){
    uint32_t lo=(uint32_t)x,hi=(uint32_t)((uint64_t)x>>32);
    if(hi==0u)return lo>=limit?(int32_t)(limit-1u):(int32_t)lo;
    if(hi==UINT32_MAX)return lo<0u-limit?-(int32_t)limit:(int32_t)lo;
    return (hi&0x80000000u)?-(int32_t)limit:(int32_t)(limit-1u);
}
'''
NAMES=['bb75_filter_bus','bb76_crush_sample','bb77_delay_tap_bus','bb76_insert_bus']
def extract(source,name):
    m=re.search(r'static int64_t '+name+r'\(uint32_t \w+,int64_t \w+\)\s*\{',source)
    if not m:raise ValueError('missing definition '+name)
    i=m.end(); depth=1
    while depth:
        if source[i]=='{':depth+=1
        elif source[i]=='}':depth-=1
        i+=1
    return source[m.start():i]
def generate(source):
    funcs=[extract(source,n) for n in NAMES]
    ref='\n'.join(funcs)
    ref=re.sub(r'\b('+'|'.join(NAMES)+r')\b',r'ref_\1',ref)
    f,c,d,_=funcs
    # Accept the already-clamped sample, retain all original wet/state logic.
    f=f.replace('uint32_t channel,int64_t input)','uint32_t channel,int64_t input,int32_t sample)').replace('int32_t sample,delta,wet,target,fx;','int32_t delta,wet,target,fx;')
    f,n=re.subn(r'sample=input>0x03FFFFFFLL\?0x03FFFFFF:\s*\(input<\(-0x04000000LL\)\?\(-0x04000000\):\(int32_t\)input\);','',f);assert n==1
    c=c.replace('uint32_t channel,int64_t input)','uint32_t channel,int64_t input,int32_t sample)').replace('int32_t sample,target,wet,diff;','int32_t target,wet,diff;')
    c,n=re.subn(r'sample=input>0x03FFFFFFLL\?0x03FFFFFF:\s*\(input<\(-0x04000000LL\)\?\(-0x04000000\):\(int32_t\)input\);','',c);assert n==1
    d,n=re.subn(r'clipped=sample>8388607LL\?8388607:\s*\(sample<\(-8388608LL\)\?\(-8388608\):\(int32_t\)sample\);','clipped=b267_clip(sample,8388608u);',d);assert n==1
    opt=CLIP+'\n'+f+'\n'+c+'\n'+d
    opt=re.sub(r'\b('+'|'.join(NAMES[:3])+r')\b',r'opt_\1',opt)
    opt+='''
/* All six buses use the same exact state update; fully bypassed legacy
 * filter still tracks its pole, crusher still follows its peak, and the
 * delay tap runs even when a tail is active. Never skip wet ramps. */
__attribute__((noinline,used)) int64_t b267_insert(uint32_t channel,int64_t input){
    if(channel>=6u)return input;
    int32_t sample;
    if(!bb237_res){
        sample=b267_clip(input,67108864u);
        if(!bb75_enabled[channel]&&!bb75_wet[channel])bb75_pole[channel]=sample;
        else {input=opt_bb75_filter_bus(channel,input,sample);sample=b267_clip(input,67108864u);}
    }else{
        if(bb237_filter_bank[channel].want||bb237_filter_bank[channel].wet)
            input=opt_bb75_filter_bus(channel,input,0);
        sample=b267_clip(input,67108864u);
    }
    return opt_bb77_delay_tap_bus(channel,opt_bb76_crush_sample(channel,input,sample));
}
'''
    return DECL+opt,DECL+ref+'\nint64_t b267_reference(uint32_t ch,int64_t in){return ref_bb76_insert_bus(ch,in);}\n'
