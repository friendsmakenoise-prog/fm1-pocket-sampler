"""Beta6.9.0: shared context ENV editor with per-voice Synth, per-preset Bass macro ADSR.

No MSFA operator kernel or voice allocator edits; volume-envelope layer on the
seven existing synthesis buses. Release is limited by native FM operator tails.
"""
from __future__ import annotations
import beta689_bass_bank as prev
from beta684_bass_perf_led_patch import cdef,replace_function,edit_once

BASE='FM-1_986'; PRODUCT='FM-1_987'; FEATURE='SHARED FM BASS ENV ADSR 987'
STATE='static uint8_t bb65_preset,bb65_level=75u,bb65_muted,bb65_record;'
NOTE='static void bb65_note_on(uint32_t physical)'
STOP='static void bb65_stop_note(void)'
AUDIO='static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)'
BUTTON='static void bb430_handle_buttons(uint32_t notes)'
RENDER='static __attribute__((noinline,used)) void bb903_render_strip(uint32_t strip, uint32_t buf)'
LOOP='static void normal_loop(void)'
LED='static void bb430_set_leds(void)'
BASS_INIT='static void bb65_init(void)'
FM_KEYS='static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes)'
PRESERVE=(
    'static void bb65_tick(uint32_t tick)',
    'static void bb65_input(uint32_t notes)',
    'static void bb65_patch(uint8_t patch[155])',
    'static void bb66_record_key(uint32_t key)',
    'static void bb66_key_released(uint32_t key)',
    'static void bb687_print_note(uint32_t key,uint32_t tick,uint32_t rate)',
    'static void bb687_play_tick(uint32_t tick)',
    'static void bb686_lfo_block(void)',
    'static void bb686_controls(void)',
    'static void bb686_render(uint16_t *px,uint32_t sy)',
    'static void bb688_fm_level(int32_t sample)',
    'static void bb65_render_seq(uint16_t *px,uint32_t sy)',
    'static void bb430_seq_toggle(void)',
    'static __attribute__((noinline,used)) void bb440_dispatch_tick(uint32_t tick)',
    'static void bb64_input_scan(void)',
)

RUNTIME=r'''/* Beta 6.9.0 shared macro envelope. Seven independent voice gain ramps;
 * native 6-op operator envelopes/presets remain untouched. 64-frame control
 * step at 44.1kHz; 32-bit divisions occur only at envelope stage boundaries.
 * Long release cannot exceed underlying 6-op release: documented limitation. */
#define BB690_BTN_ENV 4u
#define BB690_VOICES 7u
#define BB690_PEAK 32768u
#define BB690_ATTACK 1u
#define BB690_DECAY 2u
#define BB690_SUSTAIN 3u
#define BB690_RELEASE 4u
#define BB690_OFF 0u
static const char BB690_MARKER[] __attribute__((used))="SHARED FM BASS ENV ADSR 987";
static uint8_t bb690_open,bb690_target; /* target 0=Synth, 1=Bass */
static uint8_t bb690_fm_adsr[4]={0u,0u,100u,0u};
static uint8_t bb690_bass_adsr[10][4]={
    {0u,0u,100u,0u},{0u,0u,100u,0u},{0u,0u,100u,0u},{0u,0u,100u,0u},
    {0u,0u,100u,0u},{0u,0u,100u,0u},{0u,0u,100u,0u},{0u,0u,100u,0u},
    {0u,0u,100u,0u},{0u,0u,100u,0u}};
typedef struct {
    uint16_t level,goal,delta,remain;
    uint8_t stage,bypass,sustain;
    uint8_t release,attack,decay;
} bb690_env_t;
static bb690_env_t bb690_voice[BB690_VOICES];
static uint8_t bb690_prev_key[6]={255u,255u,255u,255u,255u,255u};
/* Note duration is expressed in control blocks: ms * 44.1k / 64k.
 * Max 2000ms => 1379 blocks; fits uint16_t and 32-bit arithmetic. */
static uint16_t bb690_blocks(uint32_t ms)
{
    uint32_t n=(ms*441u+639u)/640u;
    return (uint16_t)(n?n:1u);
}
static void bb690_ramp(uint32_t index,uint16_t goal,uint16_t blocks,uint8_t stage)
{
    bb690_env_t *e=&bb690_voice[index];
    uint32_t d=e->level>goal?e->level-goal:goal-e->level;
    e->stage=stage;e->goal=goal;e->remain=blocks;
    e->delta=(uint16_t)((d+blocks-1u)/blocks);
    if(!e->delta && d)e->delta=1u;
}
static void bb690_note_on(uint32_t index)
{
    bb690_env_t *e;const uint8_t *a;
    if(index>=BB690_VOICES)return;
    e=&bb690_voice[index];
    a=index==6u?bb690_bass_adsr[bb65_preset]:bb690_fm_adsr;
    e->attack=a[0];e->decay=a[1];e->sustain=a[2];e->release=a[3];
    e->bypass=(uint8_t)(!a[0]&&!a[1]&&a[2]==100u&&!a[3]);
    if(e->bypass){e->stage=BB690_SUSTAIN;e->level=BB690_PEAK;return;}
    if(!e->attack){e->level=BB690_PEAK;
        if(!e->decay){e->stage=BB690_SUSTAIN;e->level=(uint16_t)((uint32_t)e->sustain*BB690_PEAK/100u);}
        else bb690_ramp(index,(uint16_t)((uint32_t)e->sustain*BB690_PEAK/100u),bb690_blocks((uint32_t)e->decay*10u),BB690_DECAY);
    }else{
        e->level=0u;bb690_ramp(index,BB690_PEAK,bb690_blocks((uint32_t)e->attack*10u),BB690_ATTACK);
    }
}
static void bb690_note_off(uint32_t index)
{
    bb690_env_t *e;
    if(index>=BB690_VOICES)return;
    e=&bb690_voice[index];
    if(e->bypass)return; /* identical factory note release at neutral settings */
    /* Even REL=0 has a 3ms de-click, except neutral-bypass factory voices. */
    bb690_ramp(index,0u,bb690_blocks(e->release?(uint32_t)e->release*20u:3u),BB690_RELEASE);
}
static void bb690_tick_voice(uint32_t index)
{
    bb690_env_t *e=&bb690_voice[index];
    uint32_t d,goal;
    if(e->bypass || e->stage==BB690_OFF || e->stage==BB690_SUSTAIN)return;
    goal=e->goal;
    if(e->level<goal){d=(uint32_t)e->level+e->delta;e->level=(uint16_t)(d>=goal?goal:d);}
    else if(e->level>goal){d=e->level>e->delta?e->level-e->delta:0u;e->level=(uint16_t)(d<=goal?goal:d);}
    if(e->remain)--e->remain;
    if(!e->remain || e->level==goal){
        e->level=(uint16_t)goal;
        if(e->stage==BB690_ATTACK){
            if(!e->decay){e->stage=BB690_SUSTAIN;e->level=(uint16_t)((uint32_t)e->sustain*BB690_PEAK/100u);}
            else bb690_ramp(index,(uint16_t)((uint32_t)e->sustain*BB690_PEAK/100u),bb690_blocks((uint32_t)e->decay*10u),BB690_DECAY);
        }else if(e->stage==BB690_DECAY)e->stage=BB690_SUSTAIN;
        else if(e->stage==BB690_RELEASE)e->stage=BB690_OFF;
    }
}
static void bb690_fm_voice_sync(void)
{
    uint32_t j;uint8_t key;
    for(j=0u;j<6u;j++){
        key=bb55_key[j];
        if(key==bb690_prev_key[j])continue;
        if(key<27u)bb690_note_on(j);
        else bb690_note_off(j);
        bb690_prev_key[j]=key;
    }
}
static inline int32_t bb690_apply(int32_t raw,uint32_t index)
{
    bb690_env_t *e=&bb690_voice[index];
    if(e->bypass)return raw;
    return (int32_t)(((int64_t)raw*e->level)>>15);
}
'''

UI=r'''static void bb690_render(uint16_t *px,uint32_t sy)
{
    const uint8_t *p=bb690_target?bb690_bass_adsr[bb65_preset]:bb690_fm_adsr;
    char a[4],d[4],s[4],r[4];
    bb40_num3(a,(uint32_t)p[0]*10u/10u);
    bb40_num3(d,(uint32_t)p[1]*10u/10u);
    bb40_num3(s,p[2]);bb40_num3(r,p[3]);
    bb903_rect(px,sy,0,0,240,5,BB40_ORANGE);
    bb903_text(px,sy,8,9,"ENV",BB40_ORANGE,2);
    bb903_text(px,sy,88,12,bb690_target?"BASS":"SYNTH",BB_CYAN,1);
    bb903_text(px,sy,8,42,"AMP ENVELOPE",BB_GREEN,1);
    bb903_text(px,sy,8,78,"ATTACK",BB_DIM,1);bb903_text(px,sy,119,78,a,BB_WHITE,2);
    bb903_text(px,sy,8,108,"DECAY",BB_DIM,1);bb903_text(px,sy,119,108,d,BB_WHITE,2);
    bb903_text(px,sy,8,138,"SUSTAIN",BB_DIM,1);bb903_text(px,sy,119,138,s,BB_WHITE,2);
    bb903_text(px,sy,8,168,"RELEASE",BB_DIM,1);bb903_text(px,sy,119,168,r,BB_WHITE,2);
    bb903_text(px,sy,8,192,"A/D: X10ms  R: X20ms",BB_CYAN,1);
    bb903_text(px,sy,8,209,"K1 ATT K2 DEC K3 SUS",BB_WHITE,1);
    bb903_text(px,sy,8,225,"K4 REL   ENV RETURN",BB_DIM,1);
}
static void bb690_controls(void)
{
    uint8_t *p=bb690_target?bb690_bass_adsr[bb65_preset]:bb690_fm_adsr;
    int32_t k[4]={fm1_in.enc_steps[BB40_ENC_K1],fm1_in.enc_steps[BB40_ENC_K2],
                  fm1_in.enc_steps[BB40_ENC_K3],fm1_in.enc_steps[BB40_ENC_K4]};
    uint32_t i,e;int32_t v,changed=0;
    for(e=0u;e<FM1_NENC;e++)fm1_in.enc_steps[e]=0;
    for(i=0u;i<4u;i++)if(k[i]){
        v=(int32_t)p[i]+k[i];if(v<0)v=0;if(v>100)v=100;
        if((uint8_t)v!=p[i]){p[i]=(uint8_t)v;changed=1;}
    }
    if(changed)bb430_mark_page();
}
'''

# The six synth voices are independently ramped after their MSFA blocks but
# before their sum (not on the mixed FM bus: preserve polyphony). Bass: before
# bass fader + LFO; other sources remain exactly as built in FM-1_986.
FM_OLD='int64_t v=(int64_t)raw[j];'
FM_NEW='int64_t v=(int64_t)bb690_apply(raw[j],j);'
LAST_OLD='bb55_last_sample[j]=raw[j];'
LAST_NEW='bb55_last_sample[j]=bb690_voice[j].bypass?raw[j]:(int32_t)v;'
BASS_OLD='int64_t bass=(int64_t)bb689_bass_soft_attack((int32_t)(bb65_block[i]>>BB_MSFA_OUTPUT_SHIFT));'
BASS_NEW='int64_t bass=(int64_t)bb690_apply(bb689_bass_soft_attack((int32_t)(bb65_block[i]>>BB_MSFA_OUTPUT_SHIFT)),6u);'


def patch(src:str)->str:
    prev.validate(src)
    if BASE not in src or PRODUCT in src or FEATURE in src:raise SystemExit('STOP: Beta690 requires FM-1_986')
    original=src
    if src.count(STATE)!=1:raise SystemExit('STOP: Beta690 bass-global insertion anchor changed')
    src=src.replace(STATE,STATE+'\n'+RUNTIME,1)
    # The ENV UI is defined before the Bass renderer, which is defined late.
    a,_,_=cdef(src,'static void bb65_render(uint16_t *px,uint32_t sy)')
    src=src[:a]+UI+'\n'+src[a:]
    a,b,fn=cdef(src,NOTE)
    fn=edit_once(fn,'    bb65_active_note=(uint8_t)physical;',
        '    bb65_active_note=(uint8_t)physical;\n    bb690_note_on(6u);','Bass note-on ENV edge')
    src=replace_function(src,NOTE,fn,'Bass attack envelope')
    a,b,fn=cdef(src,STOP)
    fn=edit_once(fn,'    bb65_active_note=BB65_NONE;',
       '    bb65_active_note=BB65_NONE;\n    bb690_note_off(6u);','Bass release envelope')
    src=replace_function(src,STOP,fn,'Bass release envelope')
    a,b,fn=cdef(src,BASS_INIT)
    fn=edit_once(fn,'    bb689_prev_bass_sample=0;bb689_attack_seed=0;bb689_attack_left=0u;',
        '    bb689_prev_bass_sample=0;bb689_attack_seed=0;bb689_attack_left=0u;\n'
        '    {uint32_t z;for(z=0u;z<BB690_VOICES;z++){bb690_voice[z].bypass=1u;bb690_voice[z].level=BB690_PEAK;}}',
        'ENV default neutral init')
    src=replace_function(src,BASS_INIT,fn,'ENV init')
    a,b,fn=cdef(src,AUDIO)
    fn=edit_once(fn,'    for(b=0u;b<BB_HALF_FRAMES/BB_MSFA_N;b++){',
        '    for(b=0u;b<BB_HALF_FRAMES/BB_MSFA_N;b++){\n'
        '        bb690_fm_voice_sync();\n'
        '        for(j=0u;j<BB690_VOICES;j++)bb690_tick_voice(j);',
        'per-voice ADSR clock once per 64 frames')
    fn=edit_once(fn,FM_OLD,FM_NEW,'six FM voice envelope application')
    fn=edit_once(fn,LAST_OLD,LAST_NEW,'FM retrigger preserves enveloped output tail')
    fn=edit_once(fn,BASS_OLD,BASS_NEW,'Bass ENV before mixer')
    src=replace_function(src,AUDIO,fn,'per-voice ADSR buses')
    a,b,fn=cdef(src,BUTTON)
    needle='    fm1_in.pressed&=~owned; fm1_in.released&=~owned;'
    new=needle+'''
    if(p&(1u<<BB690_BTN_ENV)){
        fm1_in.pressed&=~(1u<<BB690_BTN_ENV);fm1_in.released&=~(1u<<BB690_BTN_ENV);
        if(bb690_open){bb690_open=0u;bb430_mark_page();return;}
        if(bb430_page==BB65_PAGE_BASS || bb430_page==BB65_PAGE_BASS_SEQ)
            bb690_target=1u;
        else if(bb430_page==BB430_PAGE_SYNTH ||
             (bb430_page==BB430_PAGE_SEQ && bb430_seq_track==BB430_TRACK_FM))
            bb690_target=0u;
        else return; /* avoid editing the wrong instrument */
        bb686_page=0u;bb690_open=1u;bb430_mark_page();return;
    }
    if(bb690_open){
        if(p&(1u<<BB430_BTN_HOME)){bb690_open=0u;bb430_go_home(notes);}
        else if(p&(1u<<BB430_BTN_PLAY))bb430_seq_toggle();
        return; /* no page/recording edits while envelope panel is open */
    }'''
    fn=edit_once(fn,needle,new,'ENV priority before LFO')
    # Opening LFO should close ENV; since ENV sees its own button edge before LFO, harmless.
    src=replace_function(src,BUTTON,fn,'ENV navigation')
    a,b,fn=cdef(src,RENDER)
    fn=edit_once(fn,'    if(bb686_page) bb686_render(px,sy);',
         '    if(bb690_open) bb690_render(px,sy);\n    else if(bb686_page) bb686_render(px,sy);',
         'ENV overrides LFO display')
    src=replace_function(src,RENDER,fn,'ENV display')
    a,b,fn=cdef(src,LOOP)
    fn=edit_once(fn,'        if(bb686_page)bb686_controls();',
        '        if(bb690_open)bb690_controls();\n        else if(bb686_page)bb686_controls();',
        'ENV knob priority')
    src=replace_function(src,LOOP,fn,'ENV encoder dispatch')
    a,b,fn=cdef(src,LED)
    fn=edit_once(fn,'    fm1_led_key(BB686_BTN_LFO,bb686_page!=0u);',
        '    fm1_led_key(BB686_BTN_LFO,bb686_page!=0u);\n'
        '    fm1_led_key(BB690_BTN_ENV,bb690_open!=0u);',
        'ENV LED')
    src=replace_function(src,LED,fn,'ENV LED')
    for label in (*prev.LABELS,'BASS TEN PATCH SOFT ATTACK'):
        old='"'+label+' 986"';new='"'+label+' 987"'
        if src.count(old)!=1:raise SystemExit('STOP: missing inherited marker '+label)
        src=src.replace(old,new,1)
    n=src.count(BASE)
    if not n:raise SystemExit('STOP: no Beta689 identities')
    src=src.replace(BASE,PRODUCT)
    if src.count(PRODUCT)!=n or BASE in src:raise SystemExit('STOP: Beta690 identity mismatch')
    # No FM note allocator modification, no other audio bus changes.
    for sig in PRESERVE:
        if sig in original and sig in src and cdef(original,sig)[2]!=cdef(src,sig)[2]:
            raise SystemExit('STOP: unrelated source changed '+sig)
    for sig in (NOTE,STOP,AUDIO,BASS_INIT,BUTTON,RENDER,LOOP,LED):
        if cdef(original,sig)[2]==cdef(src,sig)[2]:raise SystemExit('STOP: failed to install '+sig)
    validate(src)
    return src


def validate(src:str)->None:
    if BASE in src or PRODUCT not in src or src.count('"'+FEATURE+'"')!=1:
        raise SystemExit('STOP: Beta690 identity/ENV marker')
    for label in (*prev.LABELS,'BASS TEN PATCH SOFT ATTACK'):
        if src.count('"'+label+' 987"')!=1:raise SystemExit('STOP: missing '+label)
    audio=cdef(src,AUDIO)[2]
    for x in (FM_NEW,LAST_NEW,BASS_NEW,'bb690_fm_voice_sync();',
              'bb690_tick_voice(j);','bb688_fm_level((int32_t)sum)',
              'bb686_gain_sample(bs,1u)',
              's=bb_sample_mix_one(s);','s=bb440_click_mix_one(s);',
              's=bb_chop_mix_one(s);','s=bb40_preview_mix_one(s);'):
        if audio.count(x)!=1:raise SystemExit('STOP: FM/Bass ENV DSP or source missing '+x)
    if FM_OLD in audio or LAST_OLD in audio or BASS_OLD in audio:raise SystemExit('STOP: stale raw voice path')
    if 'bb690_note_on(6u);' not in cdef(src,NOTE)[2]:raise SystemExit('STOP: Bass ENV note-on')
    if 'bb690_note_off(6u);' not in cdef(src,STOP)[2]:raise SystemExit('STOP: Bass ENV keyup')
    for sig,call in ((BUTTON,'BB690_BTN_ENV'),(RENDER,'bb690_render(px,sy)'),
             (LOOP,'bb690_controls();'),(LED,'fm1_led_key(BB690_BTN_ENV,bb690_open!=0u);')):
        if call not in cdef(src,sig)[2]:raise SystemExit('STOP: ENV UI path missing '+sig)
    if src.count('#define BB690_BTN_ENV 4u')!=1:raise SystemExit('STOP: ENV physical key map')
    if 'BB690_VOICES 7u' not in src or 'bb690_bass_adsr[10][4]' not in src:
        raise SystemExit('STOP: incorrect channel/preset ADSR array')
    if 'bb690_voice[z].bypass=1u;' not in cdef(src,BASS_INIT)[2]:
        raise SystemExit('STOP: neutral default not initialized')
    # Reject edits to six-op MSFA generator, IRQ, sample import, recovery.
    if src.count('bb_msfa_voice_compute(&bb65_voice,bb65_block)')!=1:
        raise SystemExit('STOP: Bass generator changed')
