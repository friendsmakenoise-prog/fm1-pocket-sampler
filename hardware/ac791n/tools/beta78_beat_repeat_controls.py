"""Beta 7.8 / FM-1_763: reversible, pinned beat-repeat DSP patch.

Shares the 3072-byte delay ring, never allocates a second audio ring. While
held, capture a fresh tempo-length mono phrase, then repeat it. FX1 tails are
not concurrent with repeat. Source-level validation only; not flash approval.
"""
from __future__ import annotations
import hashlib

PARENT_SHA = '5d42040471f6af0810902b8390e7265f434717166602798c7f8d1080e1c1d634'
MARKER = 'BB78 UPPER KEY AUDIO REPEAT 763'

REPEAT_DSP = r'''/* Beta 7.8: upper right four white keys perform momentary audio repeat.
 * Uses the EXISTING shared FX1 ring, without a second audio buffer.
 * Deliberate compromise: while the key is held, FX1 delay is suspended and
 * its circulating tail is discarded. Capture ONE new rhythmic slice first;
 * playback then loops that slice until key-up. Transport never rewinds.
 * Sample rate adjusts downwards for long divisions to fit the 3072-byte ring.
 */
/* Keep the inherited page identity in scope for the early audio callback.
 * Its original declarations are hoisted, not duplicated. The same numeric
 * page identifier and the same single global are retained. */
#define BB430_PAGE_MIXER 4u
static uint8_t bb430_page;
static const char BB78_MARKER[] __attribute__((used))="BB78 UPPER KEY AUDIO REPEAT 763";
#define BB78_XFADE 64u
static uint8_t bb78_state; /* 0 normal, 1 capture, 2 loop, 3 release fade */
static uint8_t bb78_mode,bb78_decim,bb78_phase,bb78_ramp;
static uint16_t bb78_frames,bb78_written,bb78_from,bb78_play_frames,bb78_read;
static int64_t bb78_acc;
static int32_t bb78_held;

static uint32_t bb78_audio_frames(uint32_t bpm,uint8_t division)
{
    uint32_t q;
    if(bpm<40u)bpm=40u;
    if(bpm>240u)bpm=240u;
    q=2646000u/bpm; /* 44,100 frames * 60 / BPM, exact quarter length */
    if(division<1u)division=1u;
    if(division>4u)division=4u;
    return q>>(division-1u);
}
static uint16_t bb78_length(uint32_t audio_frames,uint8_t decim)
{
    uint32_t n=(audio_frames+(uint32_t)decim/2u)/(uint32_t)decim;
    if(n<8u)n=8u;
    if(n>=BB77_RING)n=BB77_RING-1u;
    return (uint16_t)n;
}
static void bb78_start(uint8_t division,uint32_t bpm)
{
    uint32_t n=bb78_audio_frames(bpm,division);
    uint32_t decim=(n+BB77_RING-2u)/(BB77_RING-1u);
    if(decim<BB77_DECIM)decim=BB77_DECIM; /* retain FX1's native fidelity */
    if(decim>255u)decim=255u;
    bb78_mode=division;
    bb78_decim=(uint8_t)decim;
    bb78_frames=bb78_length(n,bb78_decim);
    bb78_written=0u;bb78_from=0u;bb78_read=0u;
    bb78_play_frames=bb78_frames;
    bb78_phase=0u;bb78_ramp=0u;bb78_acc=0;bb78_held=0;
    bb78_state=1u;
    bb77_active=0u;bb77_tail=0u;bb77_frame_send=0;
    bb77_sum=0;bb77_wet_hold=0;
}
static void bb78_select(uint8_t division,uint32_t bpm)
{
    uint16_t n;
    if(bb78_mode==division)return;
    if(bb78_state==2u){
        /* Shorter divisions reuse the *end* of the original captured slice.
         * Switching to a longer division recaptures a fresh full phrase. */
        n=bb78_length(bb78_audio_frames(bpm,division),bb78_decim);
        if(n<=bb78_written){
            bb78_mode=division;
            bb78_from=(uint16_t)(bb78_written-n);
            bb78_play_frames=n;bb78_read=0u;bb78_phase=0u;
            bb78_ramp=0u;
            return;
        }
    }
    bb78_start(division,bpm);
}
static void bb78_finish(void)
{
    uint32_t i;
    /* Prevent cached beat audio from resurfacing as an old delay tail. */
    for(i=0u;i<BB77_RING;i++)bb77_ring[i]=0u;
    bb77_active=0u;bb77_tail=0u;bb77_frame_send=0;
    bb77_sum=0;bb77_wet_hold=0;bb77_phase=0u;bb77_pos=0u;
    bb78_state=0u;bb78_mode=0u;bb78_phase=0u;
}
static int64_t bb78_output_mix(int64_t dry)
{
    uint8_t wanted=(uint8_t)(bb430_page==BB430_PAGE_MIXER?bb74_repeat_div:0u);
    int64_t out;
    int32_t raw;
    if(wanted>4u)wanted=0u;
    if(wanted)bb78_select(wanted,bb430_bpm);
    else if(bb78_mode){bb78_mode=0u;bb78_state=3u;bb78_ramp=BB78_XFADE;}
    if(bb78_state==0u)return bb77_delay_mix(dry);
    if(bb78_state==1u){
        /* First subdivision passes through live, until a usable loop exists. */
        bb78_acc+=dry;
        if(++bb78_phase>=bb78_decim){
            bb78_phase=0u;
            /* Audio arrives as a signed 32-bit mix. Even with the full
             * 255-frame decimation, (acc >> 8) fits signed 32 bits:
             * 255 * INT32_MAX / 256 < INT32_MAX. Divide AFTER the shift
             * to avoid pi32v2's unavailable 64-bit __divdi3 helper.
             * Difference from the 64-bit formula is at most 1 PCM LSB. */
            raw=((int32_t)(bb78_acc>>8u))/(int32_t)bb78_decim;
            bb78_acc=0;
            if(raw>32635)raw=32635;
            if(raw<(-32635))raw=(-32635);
            bb77_ring[bb78_written++]=(uint8_t)(bb77_ulaw_encode(raw)^0xFFu);
            if(bb78_written>=bb78_frames){
                bb78_state=2u;bb78_from=0u;bb78_play_frames=bb78_written;
                bb78_read=0u;bb78_phase=0u;bb78_ramp=0u;
            }
        }
        return dry;
    }
    if(bb78_state==2u){
        if(bb78_phase==0u){
            bb78_held=bb77_ulaw_decode((uint8_t)(bb77_ring[bb78_from+bb78_read]^0xFFu))*256;
            if(++bb78_read>=bb78_play_frames)bb78_read=0u;
        }
        if(++bb78_phase>=bb78_decim)bb78_phase=0u;
        out=(int64_t)bb78_held;
        if(bb78_ramp<BB78_XFADE){
            out=dry+(((out-dry)*(int64_t)bb78_ramp)>>6u);
            bb78_ramp++;
        }
        return out;
    }
    /* Release: 64-sample crossfade to the uninterrupted live sequencer. */
    out=dry+((((int64_t)bb78_held-dry)*(int64_t)bb78_ramp)>>6u);
    if(bb78_ramp)bb78_ramp--;
    if(!bb78_ramp)bb78_finish();
    return out;
}
'''

CHANGES = (
    ('#define BB430_PAGE_MIXER 4u\n',
     '/* BB430_PAGE_MIXER hoisted above BB78 audio callback */\n'),
    ('static uint8_t bb430_page;\nstatic uint8_t bb430_home_sel;',
     '/* bb430_page hoisted above BB78 audio callback */\nstatic uint8_t bb430_home_sel;'),
    ('static int64_t bb76_insert_bus(uint32_t channel,int64_t input)\n{\n',
     REPEAT_DSP+'\nstatic int64_t bb76_insert_bus(uint32_t channel,int64_t input)\n{\n'),
    ('{int64_t echoed=bb77_delay_mix((int64_t)s);',
     '{int64_t echoed=bb78_output_mix((int64_t)s);'),
    ('static uint8_t bb74_repeat_div; /* 0=off, 1..4=1/4..1/32, display only. */',
     'static uint8_t bb74_repeat_div; /* 0=off, 1..4=1/4..1/32, audible momentary repeat. */\nstatic uint32_t bb78_repeat_latched; /* only post-navigation key-downs trigger repeat */\nstatic uint32_t bb53_mixer_prev;'),
    ('static uint32_t bb53_mixer_prev;\nstatic void bb74_fx_press(uint32_t notes)\n{',
     'static void bb74_fx_press(uint32_t notes)\n{'),
    ('    bb430_leave_sampler_performance();\n    bb74_fx_active=0u;bb74_repeat_div=0u;\n    bb430_page=BB430_PAGE_HOME;',
     '    bb430_leave_sampler_performance();\n    bb74_fx_active=0u;bb74_repeat_div=0u;bb78_repeat_latched=0u;\n    bb430_page=BB430_PAGE_HOME;'),
    ('        bb74_layer=BB74_LEVEL;bb430_page=BB430_PAGE_MIXER;',
     '        bb74_layer=BB74_LEVEL;bb430_page=BB430_PAGE_MIXER;\n        bb78_repeat_latched=0u;bb53_mixer_prev=notes;'),
    ('    bb430_silence_input_edges(notes);bb53_mixer_prev=notes;\n    bb430_mark_page();',
     '    bb78_repeat_latched=0u;\n    bb430_silence_input_edges(notes);bb53_mixer_prev=notes;\n    bb430_mark_page();'),
    ('    bb53_mixer_prev=notes;\n    if(p&(1u<<9u))',
     '    bb53_mixer_prev=notes;\n    /* Key presses already held before mixer navigation must not trigger FX. */\n    bb78_repeat_latched=(bb78_repeat_latched&notes)|\n        (p&((1u<<21u)|(1u<<23u)|(1u<<24u)|(1u<<26u)));\n    if(p&(1u<<9u))'),
    ('for(c=0u;c<4u;c++)if(notes&(1u<<repeat_key[c]))held=(uint8_t)(c+1u);',
     'for(c=0u;c<4u;c++)if(bb78_repeat_latched&(1u<<repeat_key[c]))held=(uint8_t)(c+1u);'),
)

def sha(src):
    return hashlib.sha256(src.encode('utf-8') if isinstance(src,str) else src).hexdigest()

def patch(parent):
    if sha(parent)!=PARENT_SHA:raise ValueError('STOP: source is not exact independently audited FM-1_762')
    out=parent
    for i,(old,new) in enumerate(CHANGES):
        if out.count(old)!=1:raise ValueError('STOP: ambiguous repeat source anchor '+str(i))
        out=out.replace(old,new,1)
    if out.count(MARKER)!=1:raise ValueError('STOP: repeat marker is not unique')
    return out

def shadow(source):
    if source.count(MARKER)!=1:raise ValueError('STOP: missing beat repeat marker')
    out=source
    for i,(old,new) in reversed(list(enumerate(CHANGES))):
        if out.count(new)!=1:raise ValueError('STOP: cannot reverse repeat change '+str(i))
        out=out.replace(new,old,1)
    if sha(out)!=PARENT_SHA:raise ValueError('STOP: reverse comparison to FM-1_762 failed')
    return out
