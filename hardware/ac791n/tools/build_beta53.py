#!/usr/bin/env python3
"""B-Boy Beta 5.3: curated 16-hit bank / 16 lanes / five-source mixer / mode LEDs.

Runs the hardware-proven 5.2.1 build chain (and its audio/source validators)
BEFORE this narrow overlay. Stock V15 flash repacker and preflight unchanged.
Build candidate on user's Mac with pinned JieLi cross-toolchain; never flash unreviewed.
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, re, subprocess, sys
from pathlib import Path
from types import FunctionType

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
B521=HERE/'build_beta521.py'
if not B521.exists():raise SystemExit('STOP: Beta 5.2.1 source baseline missing')
spec=importlib.util.spec_from_file_location('bboy_beta521_stable',B521)
b521=importlib.util.module_from_spec(spec)
spec.loader.exec_module(b521)
base=b521.base
from beta53.bank53 import KIT, encode_bank
PRODUCT='FM-1_956'
MIN_FREE_APP=16384  # stronger margin than 5.2.1; abort rather than squeeze boot image
BANK_TOTAL_LIMIT=200000
if len(PRODUCT)!=8:raise SystemExit('STOP: invalid eight-byte product identifier')
_encoded53=[]


def once(src,old,new,why):
    n=src.count(old)
    if n!=1:raise SystemExit(f'STOP: Beta53 {why}: expected one anchor, found {n}')
    return src.replace(old,new,1)


def swap_function(src,signature,replacement,why):
    if src.count(signature)!=1:raise SystemExit(f'STOP: Beta53 {why}: non-unique signature')
    a=src.index(signature);o=src.index('{',a+len(signature));b=base._find_matching_brace(src,o)+1
    return src[:a]+replacement.strip()+src[b:]


def edit_function(src,signature,old,new,why):
    if src.count(signature)!=1:raise SystemExit(f'STOP: Beta53 {why}: non-unique signature')
    a=src.index(signature);o=src.index('{',a+len(signature));b=base._find_matching_brace(src,o)+1
    return src[:a]+once(src[a:b],old,new,why)+src[b:]


def replace_array(src,ctype,name,body):
    pattern=rf'static const {re.escape(ctype)} {re.escape(name)}\[[^\]\n]*\]\s*=\s*\{{.*?\n\}};'
    src,n=re.subn(pattern,lambda _:body,src,count=1,flags=re.S)
    if n!=1:raise SystemExit('STOP: Beta53 array missing/ambiguous '+name)
    return src


def formatted_u8(blob):
    return '\n'.join('    '+','.join(str(x) for x in blob[j:j+32])+',' for j in range(0,len(blob),32))


def update_frame_assert(src: str, symbol: str, expected_frames: int, new_frames: int) -> str:
    """Retain the original C static check, but bind it to the actual new array.

    Reject an unknown/duplicated legacy assertion instead of bypassing the
    reference WAV's existing frame-count validation. This is applied only
    after Beta 5.1 has fully validated its original PCM/ULAW arrays.
    """
    pat = (r'_Static_assert\(sizeof\(' + re.escape(symbol) +
           r'\) / sizeof\(' + re.escape(symbol) + r'\[0\]\) == (\d+)u, "' +
           re.escape(symbol) + r' frame count"\);')
    matches = list(re.finditer(pat, src))
    if len(matches) != 1:
        raise SystemExit(f'STOP: Beta53 original frame assertion absent/ambiguous for {symbol}')
    if int(matches[0].group(1)) != expected_frames:
        raise SystemExit(f'STOP: Beta53 original frame assertion changed for {symbol}')
    return src[:matches[0].start()] + (
        f'_Static_assert(sizeof({symbol}) / sizeof({symbol}[0]) == {new_frames}u, '
        f'"{symbol} frame count");'
    ) + src[matches[0].end():]


def swap_bank(src,bank):
    if len(bank)!=16 or sorted(x['pad'] for x in bank)!=list(range(16)):
        raise SystemExit('STOP: bank must have exactly sixteen distinct voice slots')
    total=sum(len(x['coded']) for x in bank)
    if total>BANK_TOTAL_LIMIT or total<120000:
        raise SystemExit(f'STOP: Beta53 compressed bank {total} bytes outside reviewed storage envelope')
    src=once(src,'#define BB_SAMPLE_PAD_COUNT 8u','#define BB_SAMPLE_PAD_COUNT 16u','sample voice count')
    src=once(src,'#define BB430_DRUM_KEY_MASK 0x000000FFu',
             '#define BB430_DRUM_KEY_MASK 0x0000FFFFu','physical 16-key input mask')
    src=once(src,'static const uint8_t BB432_DRUM_KEY_TO_PAD[BB_SAMPLE_PAD_COUNT] __attribute__((used)) = {7u,6u,4u,3u,2u,5u,1u,0u};',
             'static const uint8_t BB432_DRUM_KEY_TO_PAD[BB_SAMPLE_PAD_COUNT] __attribute__((used)) = {7u,6u,4u,3u,2u,5u,1u,0u,8u,9u,10u,11u,12u,13u,14u,15u};',
             'original eight notes preserved / eight added')
    # Old 8 arrays are re-encoded *after* the inherited Beta51 byte-verification.
    for item in bank[:8]:
        symbol=item['symbol']
        signature=re.search(r'static const uint8_t '+re.escape(symbol)+r'\[(\d+)\] = \{',src)
        if not signature or src.count(signature.group(0)) != 1:
            raise SystemExit('STOP: Beta53 legacy drum array length missing/ambiguous '+symbol)
        old_frames=int(signature.group(1))
        new_frames=len(item['coded'])
        block=f"static const uint8_t {symbol}[{new_frames}] = {{\n{formatted_u8(item['coded'])}\n}};"
        src=replace_array(src,'uint8_t',symbol,block)
        src=update_frame_assert(src,symbol,old_frames,new_frames)
    extra='\n'.join(
        f"static const uint8_t {x['symbol']}[{len(x['coded'])}] = {{\n{formatted_u8(x['coded'])}\n}};\n"
        f'_Static_assert(sizeof({x["symbol"]}) / sizeof({x["symbol"]}[0]) == {len(x["coded"])}u, '
        f'"{x["symbol"]} frame count");'
        for x in bank[8:])
    pointer='static const uint8_t *const BB_SAMPLE_DATA[BB_SAMPLE_PAD_COUNT] = {\n'+\
            '\n'.join(f"    {x['symbol']}," for x in bank)+'\n};'
    # Add extra assets immediately before the new 16-pointer table.
    src=once(src,'static const uint8_t *const BB_SAMPLE_DATA[BB_SAMPLE_PAD_COUNT] = {',
             extra+'\n'+pointer.split(' = {')[0]+' = {', 'append eight compressed sample arrays')
    src=replace_array(src,'uint8_t *const','BB_SAMPLE_DATA',pointer)
    lengths='static const uint32_t BB_SAMPLE_LENGTH[BB_SAMPLE_PAD_COUNT] = {\n'+\
            '\n'.join(f"    {len(x['coded'])}u," for x in bank)+'\n};'
    src=replace_array(src,'uint32_t','BB_SAMPLE_LENGTH',lengths)
    names='static const char *const BB_SAMPLE_NAME[BB_SAMPLE_PAD_COUNT] __attribute__((used)) = {\n'+\
          '\n'.join('    "'+x['name']+'",' for x in bank)+'\n};'
    # __attribute__((used)) lives between ] and =, so handle the table explicitly.
    name_pat=r'static const char \*const BB_SAMPLE_NAME\[BB_SAMPLE_PAD_COUNT\] __attribute__\(\(used\)\)\s*=\s*\{.*?\n\};'
    src,n=re.subn(name_pat,lambda _:names,src,count=1,flags=re.S)
    if n!=1:raise SystemExit('STOP: Beta53 drum label table missing')
    rates='static const uint32_t BB53_DRUM_RATE[BB_SAMPLE_PAD_COUNT] = {\n'+\
          '\n'.join(f"    {x['rate']}u," for x in bank)+'\n};'
    src=once(src,'static const uint32_t BB_SAMPLE_LENGTH[BB_SAMPLE_PAD_COUNT] = {',
             rates+'\nstatic const uint32_t BB_SAMPLE_LENGTH[BB_SAMPLE_PAD_COUNT] = {',
             'per-voice sample rate playback metadata')
    # The old bb_sample_from_keys API addresses keys 19..26: *never* shift by
    # 32+ after increasing the physical drum voice count. Drum page uses 0..15.
    src=edit_function(src,'static __attribute__((noinline,used)) void bb_sample_from_keys(uint32_t notes)',
            'for (pad = 0; pad < BB_SAMPLE_PAD_COUNT; pad++)',
            'for (pad = 0; pad < 8u; pad++)',
            'legacy top-eight key bitmask must not overflow uint32')
    src=edit_function(src,'static __attribute__((noinline,used)) void bb_sample_trigger(uint32_t pad)',
            '    step = bb_sample_step_for_tune();',
            '    step = (uint32_t)(((uint64_t)bb_sample_step_for_tune() * (uint64_t)BB53_DRUM_RATE[pad] + 22050u) / 44100u);\n'
            '    if(!step)step=1u;',
            'sample speed compensates for individual WAV resampling rate')
    # Existing muted/octave/FX controls are preserved in their owning pages.
    src=once(src,'#define BB52_PADS 8u','#define BB52_PADS 16u','independent sequencer lanes')
    src=once(src,'{"RIM","SHAKER","CONGA","OHH","CHH","CLAP","SNARE","KICK"}',
             '{"RIM","SHAKER","CONGA","OHH","CHH","CLAP","SNARE","KICK",'
             '"K SUB","S THICK","CHH LOFI","BONGO","CRASH","RIDE","TRI","THUMBS"}',
             '16 independent lane headings')
    return src,total


MIXER_UI=r'''static void bb430_render_mixer(uint16_t *px,uint32_t sy)
{
    const char *n[5]={"A","B","C","FM","DR"};
    uint32_t c,x,y,fill;char value[4];
    bb903_rect(px,sy,0,0,240,5,BB430_BLUE);
    bb903_text(px,sy,8,9,"MIXER / LEVEL",BB430_BLUE,2);
    bb903_text(px,sy,8,30,"K1     K2     K3     K4    SEL",BB_DIM,1);
    for(c=0u;c<5u;c++){
        x=25u+c*44u;
        bb903_text(px,sy,(int32_t)x,51,n[c],bb53_mute[c]?BB_RED:BB_WHITE,1);
        bb903_rect(px,sy,(int32_t)x,74,7,108,BB430_DARK);
        fill=((uint32_t)bb53_level[c]*108u)/100u;
        y=182u-fill;
        bb903_rect(px,sy,(int32_t)x,(int32_t)y,7,(int32_t)fill,
            bb53_mute[c]?BB_DIM:(c==3u?BB40_ORANGE:BB_CYAN));
        bb40_num3(value,bb53_level[c]);
        bb903_text(px,sy,(int32_t)(x-6u),190,value,bb53_mute[c]?BB_RED:BB_WHITE,1);
    }
    bb903_text(px,sy,8,210,"WHITE 1-5: MUTE A B C FM DR",BB_GREEN,1);
    bb903_text(px,sy,8,225,"HOME BACK / MASTER KNOB GLOBAL",BB_DIM,1);
}'''

LED_UI=r'''static void bb430_set_leds(void)
{
    uint32_t k,p;
    bb40_set_leds();
    fm1_led_key(BB430_BTN_HOME,bb430_page==BB430_PAGE_HOME);
    fm1_led_key(BB430_BTN_SEQ,bb430_page==BB430_PAGE_SEQ);
    fm1_led_key(BB430_BTN_PLAY,bb430_seq_running!=0u || bb440_countin_active);
    fm1_led_key(BB430_BTN_REC,bb430_page==BB430_PAGE_SEQ &&
        (bb440_rec_mode!=BB440_REC_OFF || bb440_recording_active));
    fm1_led_key(BB430_BTN_SEL,bb430_page==BB430_PAGE_HOME ||
        (bb430_page==BB430_PAGE_SEQ && (bb440_tools_open || bb440_sel_tracking || bb440_undo_valid)));
    fm1_led_key(BB430_BTN_EDIT,
        (bb430_page==BB430_PAGE_SAMPLER && bb40_edit_mode) ||
        (bb430_page==BB430_PAGE_SYNTH && bb49_perf_open) ||
        (bb430_page==BB430_PAGE_SEQ && bb430_seq_track==BB430_TRACK_FM && bb440_fm_note_edit));
    /* FX is currently a one-shot quantize action, not a latched mode. */
    fm1_led_key(BB430_BTN_FX,0u);
    fm1_led_key(BB440_BTN_ARP,
        (bb430_page==BB430_PAGE_SEQ && bb440_click_on) ||
        (bb430_page==BB430_PAGE_SYNTH && bb49_perf_open));
    fm1_led_key(BB440_BTN_GLO,bb430_page==BB430_PAGE_SEQ &&
        (bb440_tools_open || bb440_countin_bars!=BB440_COUNT_OFF));
    fm1_led_key(BB40_BTN_OCT_DOWN,bb430_page==BB430_PAGE_SEQ &&
        bb440_rec_timing!=BB440_TIMING_QNTZ);
    fm1_led_key(FM1_BTN_OCT_UP,bb430_page==BB430_PAGE_SEQ &&
        (bb430_seq_track==BB430_TRACK_DR ? bb52_mute[bb52_selected_pad] : bb440_seq_mute[bb430_seq_track]));
    for(k=0u;k<BB_SAMPLE_PAD_COUNT;k++){
        p=(uint32_t)BB432_DRUM_KEY_TO_PAD[k];
        if(bb430_page==BB430_PAGE_DRUM ||
           (bb430_page==BB430_PAGE_SEQ && bb430_seq_track==BB430_TRACK_DR)){
            fm1_led_key(14u+k, (p==bb52_selected_pad) && !bb52_mute[p]);
        }else if(bb430_page==BB430_PAGE_MIXER){
            fm1_led_key(14u+k,0u);
        }
    }
    if(bb430_page==BB430_PAGE_MIXER){
        static const uint8_t mute_keys[5]={0u,2u,4u,6u,7u};
        for(k=0u;k<5u;k++)fm1_led_key(14u+mute_keys[k],bb53_mute[k]);
    }
    if(bb430_page==BB430_PAGE_SEQ && bb430_seq_track<3u)
        for(k=24u;k<27u;k++)fm1_led_key(14u+k,k==24u+bb430_seq_track);
}'''

DRUM_UI=r'''static void bb430_render_drum(uint16_t *px,uint32_t sy)
{
    static const char *const sound[16]={
        "KICK 1","SNARE 1","CHH 1","OHH", "CONGA","CLAP","SHAKER","RIM",
        "KICK 2","SNARE 2","CHH 2","BONGO","CRASH","RIDE","TRIANGLE","THUMBS"};
    uint32_t i,p,x,y;
    char number[4];
    bb903_rect(px,sy,0,0,240,5,BB430_GOLD);
    bb903_text(px,sy,8,9,"DRUM BB-01 / 16",BB430_GOLD,2);
    for(i=0u;i<16u;i++){
        p=(uint32_t)BB432_DRUM_KEY_TO_PAD[i];x=(i/8u)*119u+8u;y=48u+(i%8u)*18u;
        bb40_num3(number,i+1u);
        bb903_text(px,sy,(int32_t)x,(int32_t)y,number,BB_DIM,1);
        bb903_text(px,sy,(int32_t)(x+22u),(int32_t)y,sound[i],
            bb52_mute[p]?BB_RED:(p==bb52_selected_pad?BB_CYAN:BB_WHITE),1);
    }
    bb903_text(px,sy,8,203,"KEYS 01-16 = PLAY / SELECT",BB_GREEN,1);
    bb903_text(px,sy,8,222,"SEQ = INDIVIDUAL DRUM LANES",BB_DIM,1);
}'''

MIXER_CONTROL=r'''
static uint32_t bb53_mixer_prev;
static void bb53_mixer_keys(uint32_t notes)
{
    static const uint8_t key[5]={0u,2u,4u,6u,7u};
    uint32_t c,p=notes&~bb53_mixer_prev;
    bb53_mixer_prev=notes;
    for(c=0u;c<5u;c++)if(p&(1u<<key[c])){
        bb53_mute[c]^=1u;
        bb903_mark_full();
    }
}
static void bb53_mixer_controls(void)
{
    static const uint8_t enc[5]={BB40_ENC_K1,BB40_ENC_K2,BB40_ENC_K3,BB40_ENC_K4,BB40_ENC_SELECT};
    uint32_t c,e;int32_t next,delta;
    for(c=0u;c<5u;c++){
        delta=fm1_in.enc_steps[enc[c]];
        if(delta){
            next=(int32_t)bb53_level[c]+delta*2;
            if(next<0)next=0;if(next>100)next=100;
            bb53_level[c]=(uint8_t)next;
            bb903_mark_full();
        }
    }
    for(e=0u;e<FM1_NENC;e++)fm1_in.enc_steps[e]=0;
}
'''


def patch_source(src,bank):
    if src.count('"BBOY STARTUP 955"')!=1 or src.count('"DRUM UI STABLE SELECT 955"')!=1:
        raise SystemExit('STOP: expected intact fully patched Beta521 baseline')
    for prev,new in [
        ('"BBOY STARTUP 955"','"BBOY STARTUP 956"'),
        ('"SEQ DESKTOP PARITY 955"','"SEQ DESKTOP PARITY 956"'),
        ('"FM PERFORMANCE CHORD ARP 955"','"FM PERFORMANCE CHORD ARP 956"'),
        ('"FM VOICE PRIORITY CLEAR 955"','"FM VOICE PRIORITY CLEAR 956"'),
    ]:src=once(src,prev,new,'diagnostic identity')
    ids=src.count('FM-1_955')
    if ids<1:raise SystemExit('STOP: no Beta521 source ID found')
    src=src.replace('FM-1_955','FM-1_956')
    if src.count('FM-1_956')!=ids:raise SystemExit('STOP: identity promotion incomplete')
    src,bank_bytes=swap_bank(src,bank)

    mixer_decl=r'''/* B-Boy Beta 5.3 hardware gain staging: A B C FM DR */
static const char BB53_MIXER_MARKER[] __attribute__((used))="MIXER REAL FIVE BUS 956";
static const char BB53_DRUM_MARKER[] __attribute__((used))="BB01 SIXTEEN DRUMS 956";
static const char BB53_LEDS_MARKER[] __attribute__((used))="MODE STATE LED AUDIT 956";
static void bb53_mixer_keys(uint32_t notes);
static void bb53_mixer_controls(void);
static volatile uint8_t bb53_level[5]={100u,100u,100u,65u,100u};
static uint8_t bb53_mute[5]={0u,0u,0u,0u,0u};
static inline int32_t bb53_gain_i32(int32_t input,uint32_t channel)
{
    return bb53_mute[channel]?0:(int32_t)(((int64_t)input*(int64_t)bb53_level[channel])/100);
}
'''
    # Early enough for synthesizer, sampler and drum mix functions.
    # The drum mixer is EARLIER than the FM audio renderer in the generated C.
    # Place the complete static definition ahead of its FIRST audio-path use.
    anchor='static int32_t bb_sample_mix_one(int32_t synth)'
    src=once(src,anchor,mixer_decl+'\n'+anchor,'early mixer gain declarations')
    # This is the pure synth signal before the drum/ABC summing stages.
    src=once(src,'            s = bb_sample_mix_one(s);',
             '            s = bb53_gain_i32(s,3u);\n            s = bb_sample_mix_one(s);',
             'FM gain immediately before drum mix')
    # In inherited voice renderer, each ABC voice has its own stable track id.
    for expr in ('bb_chop_render_voice(t, &bb_chop_current[t], 32767)',
                 'bb_chop_render_voice(t, &bb_chop_tail[t], g)'):
        src=once(src,expr,'bb53_gain_i32('+expr+',t)','track-specific A/B/C mix gain')
    src=edit_function(src,'static int32_t bb_sample_mix_one(int32_t synth)',
            '        mix += sample24;',
            '        mix += bb53_gain_i32(sample24,4u);',
            'DR channel gain after pad velocity/edge fades')
    # Existing HOME route must not swallow the mixer's five white mute keys.
    route='static void bb430_route_keys(uint32_t notes)'
    src=edit_function(src,route,
        'if (bb430_page==BB430_PAGE_HOME || bb430_page==BB430_PAGE_MIXER)',
        'if (bb430_page==BB430_PAGE_HOME)',
        'separate mixer keys from HOME')
    src=edit_function(src,route,
        '    if (bb430_page==BB430_PAGE_SEQ) { bb430_seq_keys(notes); return; }',
        '    if (bb430_page==BB430_PAGE_MIXER) {\n'
        '        bb53_mixer_keys(notes);\n'
        '        bb430_seq_prev_notes=notes;bb430_drum_prev_notes=notes&BB430_DRUM_KEY_MASK;\n'
        '        bb_chop_prev_notes=notes&BB_CHOP_KEY_MASK;bb40_edit_prev_notes=notes&BB_CHOP_KEY_MASK;\n'
        '        bb_sample_from_keys(0u);bb48_drive(0u);return;\n'
        '    }\n'
        '    if (bb430_page==BB430_PAGE_SEQ) { bb430_seq_keys(notes); return; }',
        'route physical mute keys to mixer')
    src=once(src,'static void bb430_render_mixer(uint16_t *px,uint32_t sy)',
             MIXER_CONTROL+'\nstatic void bb430_render_mixer(uint16_t *px,uint32_t sy)',
             'mixer keyboard and encoder controls')
    src=swap_function(src,'static void bb430_render_mixer(uint16_t *px,uint32_t sy)',
             MIXER_UI,'real five-channel mixer UI')
    src=swap_function(src,'static void bb430_render_drum(uint16_t *px,uint32_t sy)',
             DRUM_UI,'16-sample drum page with real selected pad state')
    src=edit_function(src,'static __attribute__((noinline,used)) void bb430_drum_keys(uint32_t notes)',
         '            bb52_pad_pending_velocity[pad]=127u;bb_sample_trigger(pad);',
         '            bb52_select(pad);bb903_mark_full();\n'
         '            bb52_pad_pending_velocity[pad]=127u;bb_sample_trigger(pad);',
         'DRUM page selects the playing voice and updates selected-key LED')
    # Same encoder path in the inherited normal_loop is shared by pages.
    src=edit_function(src,'static void normal_loop(void)',
         'else if (bb430_page==BB430_PAGE_SEQ) bb430_seq_controls(fm1_in.notes & 0x07FFFFFFu);',
         'else if (bb430_page==BB430_PAGE_SEQ) bb430_seq_controls(fm1_in.notes & 0x07FFFFFFu);\n'
         '        else if (bb430_page==BB430_PAGE_MIXER) bb53_mixer_controls();',
         'mixer encoder dispatch')
    src=swap_function(src,'static void bb430_set_leds(void)',LED_UI,'state-relevant mode LED map')
    # Keep display DMA code from the verified 5.2.1, no wholesale LCD replacement.
    validate_source(src,bank,bank_bytes)
    return src


def validate_source(src,bank,bank_bytes):
    required=(
        '"BBOY STARTUP 956"','"SEQ DESKTOP PARITY 956"',
        '"FM PERFORMANCE CHORD ARP 956"','"FM VOICE PRIORITY CLEAR 956"',
        '"DRUM UI STABLE SELECT 955"','"BB01 SIXTEEN DRUMS 956"',
        '"MIXER REAL FIVE BUS 956"','"MODE STATE LED AUDIT 956"',
        '#define BB_SAMPLE_PAD_COUNT 16u','#define BB52_PADS 16u',
        '#define BB430_DRUM_KEY_MASK 0x0000FFFFu',
        'bb53_gain_i32(s,3u);','bb53_gain_i32(sample24,4u)',
        'bb53_gain_i32(bb_chop_render_voice(t, &bb_chop_current[t], 32767),t)',
        'bb53_gain_i32(bb_chop_render_voice(t, &bb_chop_tail[t], g),t)',
        'bb53_mixer_keys(notes);','bb53_mixer_controls();',
        'static uint8_t bb52_step_armed;','if(bb52_step_armed)bb440_handle_key_event(pad);',
        'bb52_dispatch_tick(tick);','BB53_DRUM_RATE[BB_SAMPLE_PAD_COUNT]',
        '#define BB431_SEQ_ROW3_MASK 0x0060u',
    )
    missing=[x for x in required if x not in src]
    if missing:raise SystemExit('STOP: Beta53 source safety gates: '+repr(missing))
    if src.count('FM-1_956')<1 or 'FM-1_955' in src:
        raise SystemExit('STOP: stale/missing Beta53 ID')
    if src.count('static const char BB53_DRUM_MARKER[]')!=1:
        raise SystemExit('STOP: Beta53 source overlay duplicated')
    if bank_bytes!=sum(len(x['coded']) for x in bank):raise SystemExit('STOP: bank byte accounting')
    if 'for (pad = 0; pad < BB_SAMPLE_PAD_COUNT; pad++) {\n        uint32_t bit = 1u << (BB_SAMPLE_FIRST_KEY + pad)' in src:
        raise SystemExit('STOP: illegal >=32bit legacy sample-key shift survived')
    if src.count('bb53_gain_i32(s,3u)')!=1:raise SystemExit('STOP: FM gain insertion duplicated')
    if not (src.index('static inline int32_t bb53_gain_i32(') <
            src.index('static int32_t bb_sample_mix_one(int32_t synth)') <
            src.index('static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)')):
        raise SystemExit('STOP: Beta53 mixer gain definition is too late for the drum audio path')
    for item in bank:
        sym=item['symbol'];size=len(item['coded'])
        assert_text=(f'_Static_assert(sizeof({sym}) / sizeof({sym}[0]) == {size}u, '
                     f'"{sym} frame count");')
        if src.count(assert_text)!=1:
            raise SystemExit('STOP: Beta53 resampled drum frame assertion missing/duplicated '+sym)
        if src.count(f'static const uint8_t {sym}[{size}] = {{')!=1:
            raise SystemExit('STOP: Beta53 resampled drum array length incorrect '+sym)


_old_materialise=base.SEED['materialise_beta43']
def materialise_beta53():
    hashes=_old_materialise() # exact inherited 5.2.1 checks run first
    global _encoded53
    _encoded53=encode_bank(ROOT)
    path=base.GEN/'bboy_beta43.c'
    changed=patch_source(path.read_text(),_encoded53)
    path.write_text(changed)
    hashes['bboy_beta43.c']=hashlib.sha256(path.read_bytes()).hexdigest()
    for b in _encoded53:hashes[f"bb53_key_{b['key']+1:02d}_ulaw_sha256"]=b['sha256']
    return hashes
base.SEED['materialise_beta43']=materialise_beta53

# Do not patch executable bytecode other than the inherited *single* linked
# product-ID constant; copied from previously hardware-verified builder guard.
_original=base.SEED['build_app']
code=_original.__code__;co=list(code.co_consts)
found=[]
for i,v in enumerate(co):
    if type(v) is bytes and v==b'FM-1_955':found.append((i,None))
    elif type(v) is tuple:found.extend((i,j) for j,e in enumerate(v) if type(e) is bytes and e==b'FM-1_955')
if len(found)!=1 or 'required_markers' not in code.co_varnames:
    raise SystemExit('STOP: Beta521 linked binary identity gate not found exactly once')
i,j=found[0]
if j is None:co[i]=b'FM-1_956'
else:
    x=list(co[i]);x[j]=b'FM-1_956';co[i]=tuple(x)
modified=code.replace(co_consts=tuple(co))
if modified.co_code!=code.co_code or modified.co_names!=code.co_names or modified.co_varnames!=code.co_varnames:
    raise SystemExit('STOP: inherited binary identity guard code changed')
_revised=FunctionType(modified,_original.__globals__,_original.__name__,_original.__defaults__,_original.__closure__)
_revised.__kwdefaults__=_original.__kwdefaults__
base.SEED['build_app']=_revised


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--stock',type=Path,required=True)
    args=ap.parse_args();raw=args.stock.expanduser().resolve().read_bytes()
    if hashlib.sha256(raw).hexdigest()!=base.base.STOCK_SHA256:
        raise SystemExit('STOP: official V15 stock reference hash mismatch')
    b521.b51.b47.b46.factory.validated_voices()
    if base.base.use_docker() and subprocess.run(['docker','info'],capture_output=True).returncode:
        raise SystemExit('STOP: Docker Desktop unavailable')
    app,meta=base.SEED['build_app']();source=(base.GEN/'bboy_beta43.c').read_text()
    if len(_encoded53)!=16:raise SystemExit('STOP: 16-sound bank not encoded')
    validate_source(source,_encoded53,sum(len(x['coded']) for x in _encoded53))
    # Exact distinct payload check -- incoming audio is source-locked by Git blobs.
    for hit in _encoded53:
        if app.count(hit['coded'])!=1:raise SystemExit('STOP: compiled sample missing/duplicated '+hit['file'])
    for item in base.SOURCE_BANK():
        if app.count(item['encoded'])!=1:raise SystemExit('STOP: A/B/C sampler source payload changed '+item['letter'])
    for voice in b521.b51.b47.b46.factory.validated_voices():
        if app.count(voice)!=1:raise SystemExit('STOP: factory FM patch payload changed')
    required=(b'BBOY STARTUP 956',b'SEQ DESKTOP PARITY 956',b'FM PERFORMANCE CHORD ARP 956',
              b'FM VOICE PRIORITY CLEAR 956',b'DRUM INDEPENDENT LANES 954',
              b'DRUM UI STABLE SELECT 955',b'BB01 SIXTEEN DRUMS 956',
              b'MIXER REAL FIVE BUS 956',b'MODE STATE LED AUDIT 956')
    for tag in required:
        if app.count(tag)!=1:raise SystemExit('STOP: linked feature marker missing/duplicated '+repr(tag))
    for tag in (b'BETA 4.3.2 FM-1_956',b'IDENTITY FM-1_956'):
        if app.count(tag)!=1:raise SystemExit('STOP: compiled ID missing/duplicated '+repr(tag))
    if app.count(b'FM-1_956')!=2 or b'FM-1_955' in app or b'usb_update_mode' in app:
        raise SystemExit('STOP: stale or unsafe firmware identity')
    free=base.base.STOCK_APP_SLOT-len(app)
    if free<MIN_FREE_APP:raise SystemExit('STOP: Beta53 exceeds reviewed app-space safety reserve')
    if meta['ram_data_bss']>98304 or meta['ram_text']>24576:raise SystemExit('STOP: hardware RAM resources exceeded')
    package,pkg=base.base.patch_stock_fwsc(raw,app,PRODUCT)
    out=base.BUILD/'FM1_BBoy_Hardware_Beta53.fwsc';out.write_bytes(package)
    pre=subprocess.run([sys.executable,str(base.HW/'tools'/'preflight.py'),str(out)],capture_output=True,text=True,cwd=ROOT)
    (base.BUILD/'Beta53_Preflight.txt').write_text(pre.stdout)
    if pre.returncode:out.unlink(missing_ok=True);raise SystemExit('STOP: protected boot/storage preflight rejected Beta53')
    report=['FM-1 B-BOY BETA 5.3 - BB-01 KIT / MIXER / MODE LEDs','='*64,'',
            f'Candidate: {out}',f'Identity: {PRODUCT}',f'Package SHA256: {pkg["package_sha256"]}',
            f'Package bytes: {len(package)}',f'App bytes: {len(app)} / {base.base.STOCK_APP_SLOT}',
            f'Free app tail: {free}',f'RAM data+bss: {meta["ram_data_bss"]} / 98304',
            f'RAM flash code: {meta["ram_text"]} / 24576',f'Entry point: 0x{meta["entry"]:08X}',
            f'Stock SHA256: {pkg["stock_sha256"]}',f'SLOOP HAL: {meta["sloop_commit"]}',
            f'BB01 user-approved original sound-alike WAVs: {len(_encoded53)} / 16 passed Git blob validation',
            f'BB01 total audio: {sum(len(x["coded"]) for x in _encoded53)} u-law bytes, target 12/16/24 kHz',
            'DRUM: original eight physical-key positions retained; eight more on keys 9-16',
            'SEQUENCER: sixteen independent drum lanes, per-lane 96 PPQN, swing, quantize, mute, undo',
            'MIXER: independent A B C FM DR channel gain and five white-key mutes',
            'MIXER: knob K1=A K2=B K3=C K4=FM SELECT=DR, FM starts at 65%',
            'LEDS: mode-state audit, selected/unmuted drum pad indication, mixer mute indication',
            'LCD: retains hardware-tested Beta 5.2.1 strip DMA path; no new speculative LCD changes',
            'PRESERVED: A/B/C sampler loops, FM factory voices, stock flash geometry and recovery',
            'LIMIT: patterns/settings/audio still not persistent across power-off',
            'NO FLASH until firmware and both reports independently reviewed','', 'KIT DETAILS']
    for x in _encoded53:
        report.append(f"key {x['key']+1:02d} slot {x['pad']:02d}: {x['name']:<9} rate={x['rate']} bytes={len(x['coded'])} sha256={x['sha256']}")
    (base.BUILD/'Beta53_Build_Report.txt').write_text('\n'.join(report)+'\n')
    print(pre.stdout);print('Candidate:',out);print('Upload .fwsc, Beta53_Build_Report.txt, Beta53_Preflight.txt before flashing.')

if __name__=='__main__':main()
