"""Beta 6.8.9 / FM-1_986: 10 Bass sounds and bounded 128-sample note-edge crossfade.

Preserves six established Bass patches and all other audio/transport/UI behavior.
The *new* presets are un-auditioned until user hardware tests them.
"""
from __future__ import annotations
import beta688_fm_gain as prev
from beta684_bass_perf_led_patch import cdef,replace_function,edit_once

BASE='FM-1_985'
PRODUCT='FM-1_986'
FEATURE='BASS TEN PATCH SOFT ATTACK 986'
COUNT=10
PATCH='static void bb65_patch(uint8_t patch[155])'
NOTE='static void bb65_note_on(uint32_t physical)'
INIT='static void bb65_init(void)'
CTRL='static void bb65_controls(void)'
AUDIO='static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)'
# Renderer comes before Bass helpers in linked generated C (C11 ordering).
SOFT_ATTACK_DECL='static inline int32_t bb689_bass_soft_attack(int32_t raw);'
SOFT_ATTACK_DEF='static inline int32_t bb689_bass_soft_attack(int32_t raw)\n{'
NAMES_OLD='''static const char *const bb65_names[6]={
 "ROUND","BOOM BAP","RUBBER","REESE","ACID BITE","DX SLAP"};'''
NAMES_NEW='''#define BB689_PRESET_COUNT 10u
static const char BB689_FEATURE_MARKER[] __attribute__((used))="BASS TEN PATCH SOFT ATTACK 986";
static const char *const bb65_names[BB689_PRESET_COUNT]={
 "ROUND","BOOM BAP","RUBBER","REESE","ACID BITE","DX SLAP",
 "PUNCH 808","WOOD BASS","FM GROWL","GARAGE REED"};'''

# Existing six switch cases are untouched. Add four distinct 6-operator timbres.
# All patches retain op5 as a sustained root, within the proven 0..99 VCED
# parameter bounds; op0->op1 modulates only for algorithm 31 (index 30).
EXTRA_CASES='''    case 6u: /* PUNCH 808: defined upper attack over a sustained round root */
        patch[4u*21u+16u]=76u;patch[4u*21u+18u]=2u;
        patch[4u*21u+5u]=39u;patch[4u*21u+6u]=12u;
        patch[3u*21u+16u]=34u;patch[3u*21u+18u]=3u;
        patch[3u*21u+5u]=25u;patch[3u*21u+6u]=0u;break;
    case 7u: /* WOOD BASS: woody short midrange body with a sustained low root */
        patch[4u*21u+16u]=64u;patch[4u*21u+18u]=3u;
        patch[4u*21u+1u]=34u;patch[4u*21u+5u]=30u;
        patch[4u*21u+6u]=0u;
        patch[3u*21u+16u]=39u;patch[3u*21u+18u]=2u;
        patch[3u*21u+5u]=47u;patch[3u*21u+6u]=10u;break;
    case 8u: /* FM GROWL: high-index op0 -> op1 FM plus constant low root */
        patch[134]=30u;
        patch[1u*21u+16u]=88u;patch[1u*21u+18u]=1u;
        patch[0u*21u+16u]=90u;patch[0u*21u+18u]=3u;
        patch[0u*21u+5u]=66u;patch[0u*21u+6u]=38u;
        patch[4u*21u+16u]=33u;patch[4u*21u+18u]=2u;break;
    case 9u: /* GARAGE REED: nasal FM edge, steady low end, lively 3rd */
        patch[134]=30u;
        patch[1u*21u+16u]=74u;patch[1u*21u+18u]=1u;
        patch[0u*21u+16u]=49u;patch[0u*21u+18u]=2u;
        patch[0u*21u+5u]=54u;patch[0u*21u+6u]=27u;
        patch[4u*21u+16u]=57u;patch[4u*21u+18u]=3u;
        patch[3u*21u+16u]=25u;patch[3u*21u+18u]=5u;break;
'''

# The renderer's bass signal is scaled by other existing mixer stages AFTER
# this transient treatment; we never modify the MSFA FM synthesis kernel.
# 128 samples at 44.1kHz = 2.90ms. At first sample preserve exactly previous
# Bass output; then gradually blend into the new voice. Right shift by seven
# avoids a new libgcc 64-bit division dependency on JieLi.
DEC_CLICK=r'''/* B-Boy Bass note-edge de-click: bounded 128-sample retrigger crossfade.
 * One mono bus only; no additional MSFA voice, no filter, no heap allocation. */
#define BB689_ATTACK_FRAMES 128u
static int32_t bb689_prev_bass_sample,bb689_attack_seed;
static uint8_t bb689_attack_left;
static void bb689_begin_bass_note(void)
{
    bb689_attack_seed=bb689_prev_bass_sample;
    bb689_attack_left=BB689_ATTACK_FRAMES;
}
static inline int32_t bb689_bass_soft_attack(int32_t raw)
{
    uint32_t left=(uint32_t)bb689_attack_left;
    int64_t sample=(int64_t)raw;
    if(left){
        sample=(sample*(int64_t)(BB689_ATTACK_FRAMES-left)+
               (int64_t)bb689_attack_seed*(int64_t)left)>>7;
        bb689_attack_left=(uint8_t)(left-1u);
    }
    bb689_prev_bass_sample=(int32_t)sample;
    return (int32_t)sample;
}
'''

LABELS=(*prev.LABELS,'FM MIX HEADROOM 6DB CURVE')
PRESERVE=(
    'static void bb65_tick(uint32_t tick)',
    'static void bb65_input(uint32_t notes)',
    'static void bb65_stop_note(void)',
    'static void bb66_record_key(uint32_t key)',
    'static void bb66_key_released(uint32_t key)',
    'static void bb687_print_note(uint32_t key,uint32_t tick,uint32_t rate)',
    'static void bb687_play_tick(uint32_t tick)',
    'static void bb686_lfo_block(void)',
    'static void bb686_controls(void)',
    'static void bb686_render(uint16_t *px,uint32_t sy)',
    'static void bb430_handle_buttons(uint32_t notes)',
    'static void bb430_set_leds(void)',
    'static void normal_loop(void)',
    'static void bb65_render_seq(uint16_t *px,uint32_t sy)',
    'static inline int32_t bb688_fm_level(int32_t sample)',
)


def patch(src: str)->str:
    prev.validate(src)
    if PRODUCT in src or FEATURE in src or BASE not in src:
        raise SystemExit('STOP: Beta689 expects unmodified FM-1_985 generated source')
    original=src
    if src.count(NAMES_OLD)!=1:
        raise SystemExit('STOP: Bass six-preset name bank changed')
    src=src.replace(NAMES_OLD,NAMES_NEW,1)
    a,b,fn=cdef(src,PATCH)
    switch='    default:break;'
    if fn.count(switch)!=1 or fn.count('case 5u:')!=1 or fn.count('case 6u:')!=0:
        raise SystemExit('STOP: Bass patch switch layout changed')
    fn=edit_once(fn,switch,EXTRA_CASES+switch,'four add-on six-op timbres')
    src=replace_function(src,PATCH,fn,'extend patch bank')
    a,b,fn=cdef(src,CTRL)
    old='if(pre){v=(int32_t)bb65_preset+pre;while(v<0)v+=6;bb65_preset=(uint8_t)(v%6);bb430_mark_page();}'
    new='if(pre){v=(int32_t)bb65_preset+pre;while(v<0)v+=(int32_t)BB689_PRESET_COUNT;bb65_preset=(uint8_t)(v%(int32_t)BB689_PRESET_COUNT);bb430_mark_page();}'
    fn=edit_once(fn,old,new,'Bass main preset encoder wraps through ten')
    src=replace_function(src,CTRL,fn,'Bass preset selection')
    # Defined before bb65_note_on, and all referenced state is local to Bass.
    a,_,_=cdef(src,NOTE)
    src=src[:a]+DEC_CLICK+'\n'+src[a:]
    a,b,fn=cdef(src,NOTE)
    fn=edit_once(fn,'    bb_msfa_voice_init(&bb65_voice,patch,(uint8_t)(36u+physical),100u);',
         '    bb689_begin_bass_note();\n    bb_msfa_voice_init(&bb65_voice,patch,(uint8_t)(36u+physical),100u);',
         'Bass retrigger blends from prior output sample')
    src=replace_function(src,NOTE,fn,'Bass note trigger')
    a,b,fn=cdef(src,INIT)
    fn=edit_once(fn,'    bb65_diag_triggers=0u;bb65_diag_key=BB65_NONE;',
         '    bb65_diag_triggers=0u;bb65_diag_key=BB65_NONE;\n'
         '    bb689_prev_bass_sample=0;bb689_attack_seed=0;bb689_attack_left=0u;',
         'reset Bass attack at boot')
    src=replace_function(src,INIT,fn,'Bass initialisation')
    a,b,fn=cdef(src,AUDIO)
    old='int64_t bass=(int64_t)(bb65_block[i]>>BB_MSFA_OUTPUT_SHIFT);'
    new='int64_t bass=(int64_t)bb689_bass_soft_attack((int32_t)(bb65_block[i]>>BB_MSFA_OUTPUT_SHIFT));'
    fn=edit_once(fn,old,new,'soft Bass output before level/LFO/mix')
    src=replace_function(src,AUDIO,fn,'Bass mixer envelope')
    # Full Bass helper is defined later, ahead of bb65_note_on; the FM
    # renderer is earlier. Declare the static inline function before use.
    if src.count(AUDIO)!=1 or SOFT_ATTACK_DECL in src:
        raise SystemExit('STOP: soft attack renderer declaration placement ambiguous')
    src=src.replace(AUDIO,SOFT_ATTACK_DECL+'\n'+AUDIO,1)
    for label in LABELS:
        was='"'+label+' 985"';now='"'+label+' 986"'
        if src.count(was)!=1 or now in src:
            raise SystemExit('STOP: Beta689 inherited marker nonunique/missing '+label)
        src=src.replace(was,now,1)
    n=src.count(BASE)
    if n<1:raise SystemExit('STOP: Beta689 old identity absent')
    src=src.replace(BASE,PRODUCT)
    if src.count(PRODUCT)!=n or BASE in src:
        raise SystemExit('STOP: Beta689 firmware identity promotion failed')
    for sig in PRESERVE:
        if sig in original and sig in src and cdef(original,sig)[2]!=cdef(src,sig)[2]:
            raise SystemExit('STOP: unrelated source function changed '+sig)
    # Check that the only permitted changes to established Bass note_on &
    # renderer functions are the *exact* new point of invocation.
    if cdef(src,NOTE)[2].replace('    bb689_begin_bass_note();\n','',1)!=cdef(original,NOTE)[2]:
        raise SystemExit('STOP: unrelated Bass voice note-on changed')
    if cdef(src,AUDIO)[2].replace(new,old,1)!=cdef(original,AUDIO)[2]:
        raise SystemExit('STOP: FM renderer altered beyond Bass de-click hook')
    validate(src)
    return src


def validate(src: str)->None:
    if BASE in src or PRODUCT not in src or src.count('"'+FEATURE+'"')!=1:
        raise SystemExit('STOP: Beta689 identity/marker missing')
    for label in LABELS:
        if src.count('"'+label+' 986"')!=1:
            raise SystemExit('STOP: Beta689 inherited feature missing '+label)
    if src.count('static const char *const bb65_names[BB689_PRESET_COUNT]')!=1:
        raise SystemExit('STOP: ten Bass labels absent')
    if src.count('BB689_PRESET_COUNT 10u')!=1:
        raise SystemExit('STOP: Bass preset count incorrect')
    note=cdef(src,NOTE)[2];patch_fn=cdef(src,PATCH)[2];ctl=cdef(src,CTRL)[2]
    if note.count('bb689_begin_bass_note();')!=1:
        raise SystemExit('STOP: attack hook missing from note on')
    if patch_fn.count('case 6u:')!=1 or patch_fn.count('case 7u:')!=1 or patch_fn.count('case 8u:')!=1 or patch_fn.count('case 9u:')!=1:
        raise SystemExit('STOP: missing new Bass preset case')
    if ctl.count('v%(int32_t)BB689_PRESET_COUNT')!=1:
        raise SystemExit('STOP: main Bass preset encoder wrap missing')
    audio=cdef(src,AUDIO)[2]
    if audio.count('bb689_bass_soft_attack(')!=1:
        raise SystemExit('STOP: only Bass bus should use soft attack')
    if src.count(SOFT_ATTACK_DECL)!=1 or src.count(SOFT_ATTACK_DEF)!=1:
        raise SystemExit('STOP: Bass soft attack static inline declaration/definition missing')
    if not src.index(SOFT_ATTACK_DECL)<src.index(AUDIO):
        raise SystemExit('STOP: Bass attack helper called before declaration')
    if audio.count('bb688_fm_level((int32_t)sum)')!=1 or 'bb686_gain_sample((int64_t)s,0u)' not in audio:
        raise SystemExit('STOP: FM headroom or FM LFO changed')
    if 'bb686_gain_sample(bs,1u)' not in audio:
        raise SystemExit('STOP: Bass LFO route missing')
    if src.count('bb_msfa_voice_compute(&bb65_voice,bb65_block)')!=1:
        raise SystemExit('STOP: unexpected Bass 6-op DSP changes')
    if 'bb689_attack_left=0u;' not in cdef(src,INIT)[2]:
        raise SystemExit('STOP: Bass attack reset missing')
    if 'bb689_attack_left=(uint8_t)(left-1u);' not in src:
        raise SystemExit('STOP: attack countdown missing')
    if 'BB689_ATTACK_FRAMES 128u' not in src or '>>7;' not in DEC_CLICK:
        raise SystemExit('STOP: bounded 128-sample shift fade missing')
