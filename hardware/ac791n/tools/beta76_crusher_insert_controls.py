"""FM-1 B-Boy Beta 7.6: six-bus bitcrusher insert, strictly pinned to reviewed 758.

DSP processes each bus once after its independently controlled filter.
0% insert must be mathematically identical to the FM-1_758 signal.
No changes to project format, boot/OTA, USB, samples, or device writes.
"""
from __future__ import annotations
import hashlib
PARENT_SHA='9c4438284de0bd75517bfeffa90826cd30d7c8253862b8d1281fe65a1db3621f'
MARKER='BB76 SIX BUS CRUSH INSERT 759'
def sha(s: str|bytes)->str:
    return hashlib.sha256(s.encode() if isinstance(s,str) else s).hexdigest()

# Each replacement has one exact anchor in the audited, generated FM-1_758 source.
# These are intentionally reversible rather than floating / best-effort regex edits.
REPLACEMENTS=(
('static int64_t bb75_filter_bus(uint32_t channel,int64_t input);\n',
 'static int64_t bb75_filter_bus(uint32_t channel,int64_t input);\n'
 'static int64_t bb76_insert_bus(uint32_t channel,int64_t input);\n'),
('    mix += bb75_filter_bus(4u,drum_bus);\n',
 '    mix += bb76_insert_bus(4u,drum_bus);\n'),
('        mix += bb75_filter_bus(t,bus);\n',
 '        mix += bb76_insert_bus(t,bus);\n'),
("""    return input+((((int64_t)fx-(int64_t)sample)*(int64_t)wet)>>15);
}

/* Main-page ARP key opens the shared-style Bass performance panel. */""",
"""    return input+((((int64_t)fx-(int64_t)sample)*(int64_t)wet)>>15);
}

/* Beta 7.6: FX2 is a per-bus insert, NOT a send. Character (mixer GLO K3)
 * chooses bit resolution and sample-hold duration; FX2 six faders set wet mix.
 * The filter always runs first. No sample buffers, float, dynamic allocation,
 * additional mixer voices, division by runtime values or persistent writes.
 * All processing is bypassed at zero; linear wet ramp avoids harsh switching. */
static const char BB76_MARKER[] __attribute__((used))="BB76 SIX BUS CRUSH INSERT 759";
static int32_t bb76_held[6];
static uint16_t bb76_wet[6];
static uint8_t bb76_rem[6];
static uint8_t bb76_shift=16u,bb76_hold_frames=4u;
static void bb76_crush_prepare(void)
{
    /* Internal 26-bit bus: shift 10..21 gives approximately 16..5 bits.
     * Hold 1..8 output frames gives controllable rate reduction. */
    uint32_t c=(uint32_t)bb74_crush_character;
    if(c>100u)c=100u;
    bb76_shift=(uint8_t)(10u+(c*11u+50u)/100u);
    bb76_hold_frames=(uint8_t)(1u+(c*7u+50u)/100u);
}
static int64_t bb76_crush_sample(uint32_t channel,int64_t input)
{
    uint32_t magnitude,granularity,rounded;
    int32_t sample,target,wet,diff;
    if(channel>=6u)return input;
    target=((int32_t)bb74_crush[channel]*32767)/100;
    wet=(int32_t)bb76_wet[channel];
    if(wet!=target){
        diff=(target-wet)/32;
        if(!diff)diff=target>wet?1:-1;
        wet+=diff;
        bb76_wet[channel]=(uint16_t)wet;
    }
    if(!wet){
        bb76_rem[channel]=0u;
        return input;  /* bit-identical when OFF, including unclipped buses */
    }
    sample=input>0x03FFFFFFLL?0x03FFFFFF:
          (input<(-0x04000000LL)?(-0x04000000):(int32_t)input);
    if(!bb76_rem[channel]){
        magnitude=sample<0?(uint32_t)(-sample):(uint32_t)sample;
        granularity=1u<<bb76_shift;
        rounded=(magnitude+(granularity>>1u))&~(granularity-1u);
        bb76_held[channel]=sample<0?-(int32_t)rounded:(int32_t)rounded;
        bb76_rem[channel]=bb76_hold_frames;
    }
    --bb76_rem[channel];
    return input+((((int64_t)bb76_held[channel]-(int64_t)sample)*(int64_t)wet)>>15);
}
static int64_t bb76_insert_bus(uint32_t channel,int64_t input)
{
    return bb76_crush_sample(channel,bb75_filter_bus(channel,input));
}

/* Main-page ARP key opens the shared-style Bass performance panel. */"""),
('        bb75_filter_prepare();\n',
 '        bb75_filter_prepare();\n        bb76_crush_prepare();\n'),
('            s=(int32_t)bb75_filter_bus(3u,bb686_gain_sample((int64_t)s,0u));\n',
 '            s=(int32_t)bb76_insert_bus(3u,bb686_gain_sample((int64_t)s,0u));\n'),
('              together+=bb75_filter_bus(5u,bass_bus);\n',
 '              together+=bb76_insert_bus(5u,bass_bus);\n'),
("""            "FILTER ACTIVE / OTHER FX PENDING",BB_GREEN,1);""",
"""            (bb74_layer==BB74_CRUSH?"FX2 CRUSH INSERT LIVE":
             "FILTER LIVE / OTHER FX PENDING"),BB_GREEN,1);"""),
)

def patch(source: str)->str:
    if sha(source)!=PARENT_SHA:raise ValueError('STOP: source must exactly match the audited FM-1_758')
    for index,(old,new) in enumerate(REPLACEMENTS):
        matches=source.count(old)
        if matches!=1:raise ValueError(f'STOP: Beta76 patch anchor {index} occurred {matches} times')
        source=source.replace(old,new,1)
    if source.count(MARKER)!=1:raise ValueError('STOP: crusher marker missing/duplicated')
    return source

def shadow(source: str)->str:
    if source.count(MARKER)!=1:raise ValueError('STOP: Beta76 marker missing/duplicated')
    for index,(old,new) in reversed(list(enumerate(REPLACEMENTS))):
        matches=source.count(new)
        if matches!=1:raise ValueError(f'STOP: Beta76 reverse anchor {index} occurred {matches} times')
        source=source.replace(new,old,1)
    if sha(source)!=PARENT_SHA:raise ValueError('STOP: Beta76 reverse differs from audited 758')
    return source
