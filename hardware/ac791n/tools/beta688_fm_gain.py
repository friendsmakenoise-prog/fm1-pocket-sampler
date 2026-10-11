"""Beta6.8.8 / FM-1_985: FM-only -6 dB output ceiling + finer low-level mixer taper.

Replaces only the FM bus level operation, directly before the existing dual-LFO
modulation stage; A/B/C, Bass, drums and the shared mixer level function remain
identical. Does not change operator synthesis, clipping limit, or master gain.
"""
from __future__ import annotations
import beta687_bass_arp_print as previous
from beta684_bass_perf_led_patch import cdef, replace_function, edit_once

BASE='FM-1_984'
PRODUCT='FM-1_985'
FEATURE='FM MIX HEADROOM 6DB CURVE 985'
AUDIO='static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)'
HELPER='static inline int32_t bb688_fm_level(int32_t sample)'
EXISTING='            int32_t s=bb53_gain_i32((int32_t)sum,3u);'
REPLACEMENT='            int32_t s=bb688_fm_level((int32_t)sum);'
# Q15 output gain from 0 to 0.5, with a squared fader taper.
# A 0..100 control maps to exactly 0..16384 (unity would be 32768).
# Each entry is rounded once at build time; NO per-sample division.
LEVELS=tuple((16384*i*i+5000)//10000 for i in range(101))
LUT=','.join(str(v)+'u' for v in LEVELS)
RUNTIME='''/* Beta6.8.8 -- FM mix bus trim only. 0..100 mixer control remains,
 * but a squared response gives musical resolution for hot FM patches.
 * 100 is 50% amplitude (-6.02 dB). Look-up removes division from audio IRQ.
 * FM-only, after MSFA voice sum clipping and before shared LFO stage. */
static const char BB688_FM_GAIN_MARKER[] __attribute__((used))="FM MIX HEADROOM 6DB CURVE 985";
static const uint16_t bb688_fm_curve_q15[101]={
    '''+LUT+'''
};
static inline int32_t bb688_fm_level(int32_t sample)
{
    uint32_t level=(uint32_t)bb53_level[3u];
    if(level>100u)level=100u;
    if(bb53_mute[3u])return 0;
    /* Existing FM renderer clamps 'sum' to signed 24-bit before this call.
     * Integer multiply is widened then shifted; never needs __udivdi3. */
    return (int32_t)(((int64_t)sample*(int64_t)bb688_fm_curve_q15[level])/32768LL);
}
'''
LABELS=(*previous.LABELS, 'BASS ARP TICK PRINT')
PRESERVE=(
  'static void bb65_tick(uint32_t tick)',
  'static void bb65_input(uint32_t notes)',
  'static void bb65_note_on(uint32_t physical)',
  'static void bb686_lfo_block(void)',
  'static void bb430_handle_buttons(uint32_t notes)',
  'static void bb430_set_leds(void)',
  'static void normal_loop(void)',
  'static void bb65_render_seq(uint16_t *px,uint32_t sy)',
  'static void bb687_print_note(uint32_t key,uint32_t tick,uint32_t rate)',
  'static inline int32_t bb53_gain_i32(int32_t input,uint32_t channel)',
)

def patch(src:str)->str:
    previous.validate(src)
    if PRODUCT in src or FEATURE in src or BASE not in src:
        raise SystemExit('STOP: Beta688 requires clean Beta687 FM-1_984 baseline')
    original=src
    a,b,audio=cdef(src,AUDIO)
    if audio.count(EXISTING)!=1 or audio.count('s=(int32_t)bb686_gain_sample((int64_t)s,0u);')!=1:
        raise SystemExit('STOP: FM mixer/LFO audio anchor missing')
    if 'if(sum>0x7FFFFFLL)sum=0x7FFFFFLL;' not in audio or 'if(sum<(-0x800000LL))sum=-0x800000LL;' not in audio:
        raise SystemExit('STOP: FM sample boundary clip changed')
    # The current patched firmware's DSP is not rewritten, except one output
    # gain expression. Crucially, Bass and other instrument buses are intact.
    audio=edit_once(audio,EXISTING,REPLACEMENT,'FM fader headroom point')
    src=replace_function(src,AUDIO,audio,'FM bus fader only')
    if src.count(AUDIO)!=1:raise SystemExit('STOP: FM audio function duplicated')
    src=src.replace(AUDIO,RUNTIME+'\n'+AUDIO,1)
    for label in LABELS:
        old='"'+label+' 984"';new='"'+label+' 985"'
        if src.count(old)!=1 or new in src:
            raise SystemExit('STOP: Beta688 feature identity missing/nonunique: '+label)
        src=src.replace(old,new,1)
    n=src.count(BASE)
    if not n:raise SystemExit('STOP: Beta688 inherited firmware identities absent')
    src=src.replace(BASE,PRODUCT)
    if src.count(PRODUCT)!=n or BASE in src:raise SystemExit('STOP: Beta688 identity promotion failed')
    for sig in PRESERVE:
        # Some inherited samples use 'static inline' in this symbol. Only
        # validate present source definitions, not prototypes.
        if sig in original and sig in src:
            if cdef(original,sig)[2]!=cdef(src,sig)[2]:
                raise SystemExit('STOP: Beta688 changed unrelated runtime '+sig)
    if cdef(src,AUDIO)[2].replace(REPLACEMENT,EXISTING,1)!=cdef(original,AUDIO)[2]:
        raise SystemExit('STOP: Beta688 modified unrelated FM renderer code')
    validate(src)
    return src

def validate(src:str)->None:
    if BASE in src or src.count('"'+FEATURE+'"')!=1 or PRODUCT not in src:
        raise SystemExit('STOP: Beta688 identity/marker missing')
    for label in LABELS:
        if src.count('"'+label+' 985"')!=1:
            raise SystemExit('STOP: Beta688 retained feature absent '+label)
    if src.count('static inline int32_t bb688_fm_level(int32_t sample)')!=1:
        raise SystemExit('STOP: Beta688 FM only helper count')
    audio=cdef(src,AUDIO)[2]
    if audio.count(REPLACEMENT)!=1 or EXISTING in audio:
        raise SystemExit('STOP: FM mixer trim not connected')
    if 's=(int32_t)bb686_gain_sample((int64_t)s,0u);' not in audio:
        raise SystemExit('STOP: existing FM LFO route disconnected')
    if audio.index(REPLACEMENT)>audio.index('s=(int32_t)bb686_gain_sample((int64_t)s,0u);'):
        raise SystemExit('STOP: FM trim placed after LFO')
    if src.count('bb53_gain_i32((int32_t)sum,3u)')!=0:
        raise SystemExit('STOP: retained legacy FM bus gain still active')
    if len(LEVELS)!=101 or LEVELS[0]!=0 or LEVELS[-1]!=16384:
        raise SystemExit('STOP: bad FM taper endpoints')
