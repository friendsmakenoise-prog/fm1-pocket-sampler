"""B214: exact dry-bus fast path, isolated on diagnostic FM833."""
import hashlib
PARENT_SHA="5bd644b6d0e2d4c9ad9107e381ac8cf47dc0e162648ee815655ce71508d7af16"
CANDIDATE_SHA="0232746595e896ba1924d68c15db46f146f71b24ce3969aff5e405c1d2c41b9c"
OLD='''static int64_t bb76_insert_bus(uint32_t channel,int64_t input)
{
    return bb77_delay_tap_bus(channel,bb76_crush_sample(channel,bb75_filter_bus(channel,input)));
}'''
NEW='''/* B214: a block-stable dry bus still updates the original filter pole,
 * crusher peak and hold counter. Never bypass an enabled effect or wet ramp.
 * Shared delay return/ring, compressor, voices and diagnostic timing unchanged. */
static const char BB214_MARK[] __attribute__((used))="B214 EXACT DRY BUS";
static uint32_t bb214_dry_mask;
static void bb214_prepare(void)
{
    uint32_t c,mask=0u;
    for(c=0u;c<6u;c++){
        if(!bb75_enabled[c] && !bb75_wet[c] && !bb162_crush_target[c] &&
           !bb76_wet[c] && !bb74_delay[c])mask|=1u<<c;
    }
    bb214_dry_mask=mask;
}
static int64_t bb76_insert_bus(uint32_t channel,int64_t input)
{
    if(channel<6u && (bb214_dry_mask&(1u<<channel))){
        int32_t sample=input>0x03FFFFFFLL?0x03FFFFFF:
                       (input<(-0x04000000LL)?(-0x04000000):(int32_t)input);
        uint32_t magnitude=sample<0?(uint32_t)(-sample):(uint32_t)sample;
        uint32_t peak=bb761_peak[channel];
        if(magnitude>=peak)peak=magnitude;
        else if(peak){uint32_t drop=peak>>11;peak-=drop?drop:1u;}
        bb75_pole[channel]=sample;
        bb761_peak[channel]=peak;
        bb76_rem[channel]=0u;
        return input;
    }
    return bb77_delay_tap_bus(channel,bb76_crush_sample(channel,bb75_filter_bus(channel,input)));
}'''
def once(s,a,b):
    if s.count(a)!=1:raise RuntimeError('B214 anchor: '+a[:80])
    return s.replace(a,b,1)
def refine(s):
    s=once(s,OLD,NEW)
    return once(s,'        bb76_crush_prepare();\n        bb77_delay_prepare(bb430_bpm);','        bb76_crush_prepare();\n        bb214_prepare();\n        bb77_delay_prepare(bb430_bpm);')
def sha(b):return hashlib.sha256(b).hexdigest()
