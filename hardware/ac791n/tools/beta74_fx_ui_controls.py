"""Beta 7.4 phase 1 UI-only proposal: pinned, reversible FM-1_754 source patch.

There is deliberately NO DSP, audio repeat, sample reverse, project persistence,
or new firmware flash-writing support here. Review and compile first.
"""
from __future__ import annotations
import hashlib

PARENT_SHA = 'bcd0ac3de878a1598cf44ceefc55e6c7c611d298b8899672ca76164422a480f3'
MARKER = 'BB74 MIXER FX UI FOUNDATION 755'

# Replacement inputs are exact original substrings: do not silently patch an
# unrecognised version, and keep a reversible source shadow for the audit.
REPLACEMENTS: list[tuple[str, str]] = []

def change(old: str, new: str):
    REPLACEMENTS.append((old, new))

change('static void bb53_mixer_controls(void);', '''static void bb53_mixer_controls(void);
/* Beta 7.4 UI foundation: controller state only. DSP follows after RAM audit.
 * Whole-keybed performance layout: lower white keys=mutes, highest whites=repeat.
 * FX quick-return retains the instrument and overlay that opened it. */
static const char BB74_MARKER[] __attribute__((used))="BB74 MIXER FX UI FOUNDATION 755";
#define BB74_LEVEL 0u
#define BB74_FILTER 1u
#define BB74_COMP 2u
#define BB74_DUCK 3u
#define BB74_DELAY 4u
#define BB74_CRUSH 5u
#define BB74_MASTER 6u
static uint8_t bb74_layer=BB74_LEVEL,bb74_last_strip=BB74_LEVEL;
static uint8_t bb74_fx_active,bb74_fx_return_page,bb74_fx_return_layer;
static uint8_t bb74_return_env,bb74_return_lfo,bb74_return_edit;
static uint8_t bb74_repeat_div; /* 0=off, 1..4=1/4..1/32, display only. */
static int8_t bb74_filter[6];
static uint8_t bb74_comp[6],bb74_duck[6],bb74_delay[6],bb74_crush[6];
static uint8_t bb74_delay_mode=2u,bb74_feedback=32u,bb74_crush_character=62u;
static uint8_t bb74_master_comp,bb74_duck_source;
static uint8_t bb74_duck_attack=10u,bb74_duck_release=120u;
static void bb74_fx_press(uint32_t notes);
''')

change('    bb430_leave_sampler_performance();\n    bb430_page=BB430_PAGE_HOME;\n', '''    bb430_leave_sampler_performance();
    bb74_fx_active=0u;bb74_repeat_div=0u;
    bb430_page=BB430_PAGE_HOME;
''')

change('''    }else if(bb430_home_sel==4u){
        bb430_leave_sampler_performance();bb430_page=BB430_PAGE_MIXER;
''', '''    }else if(bb430_home_sel==4u){
        bb430_leave_sampler_performance();bb74_fx_active=0u;
        bb74_layer=BB74_LEVEL;bb430_page=BB430_PAGE_MIXER;
''')

change('''    fm1_in.pressed&=~owned; fm1_in.released&=~owned;
    if(p&(1u<<BB691_EDIT_BTN) &&
''', '''    fm1_in.pressed&=~owned; fm1_in.released&=~owned;
    /* Performance FX can be opened from any non-HOME/non-SEQ working page.
     * On SEQ, the existing FX=APPLY-Q action remains protected. */
    if((p&(1u<<BB430_BTN_FX)) &&
       bb430_page!=BB430_PAGE_HOME && bb430_page!=BB430_PAGE_SEQ &&
       bb430_page!=BB65_PAGE_BASS_SEQ){
        bb74_fx_press(notes);return;
    }
    if(p&(1u<<BB691_EDIT_BTN) &&
''')

change('''    if (bb430_page==BB430_PAGE_HOME) {
        bb71_home_rec_controls(p,r,now,notes);
        if (p&(1u<<BB430_BTN_SEL)) bb430_enter_home_selection(notes);
        return;
    }

    if(bb430_page==BB430_PAGE_SYNTH){
''', '''    if (bb430_page==BB430_PAGE_HOME) {
        bb71_home_rec_controls(p,r,now,notes);
        if (p&(1u<<BB430_BTN_SEL)) bb430_enter_home_selection(notes);
        return;
    }
    if(bb430_page==BB430_PAGE_MIXER){
        if(p&(1u<<BB430_BTN_EDIT)){
            bb74_fx_active=0u;
            bb74_layer=(uint8_t)(bb74_layer>=BB74_DUCK?BB74_LEVEL:bb74_layer+1u);
            bb74_last_strip=bb74_layer;bb430_mark_page();return;
        }
        if(p&(1u<<BB440_BTN_GLO)){
            fm1_in.pressed&=~(1u<<BB440_BTN_GLO);
            fm1_in.released&=~(1u<<BB440_BTN_GLO);
            bb74_fx_active=0u;
            if(bb74_layer==BB74_MASTER)bb74_layer=bb74_last_strip;
            else{bb74_last_strip=bb74_layer;bb74_layer=BB74_MASTER;}
            bb430_mark_page();return;
        }
    }

    if(bb430_page==BB430_PAGE_SYNTH){
''')

mixer_old='''static uint32_t bb53_mixer_prev;
static void bb53_mixer_keys(uint32_t notes)
{
    static const uint8_t key[5]={0u,2u,4u,6u,7u};
    uint32_t c,p=notes&~bb53_mixer_prev;
    bb53_mixer_prev=notes;
    if(p&(1u<<9u)){bb65_muted^=1u;bb903_mark_full();}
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
    delta=fm1_in.enc_steps[BB40_ENC_ALGORITHM];
    if(delta){
        next=(int32_t)bb65_level+delta*2;
        if(next<0)next=0;if(next>100)next=100;
        bb65_level=(uint8_t)next;bb903_mark_full();
    }
    for(e=0u;e<FM1_NENC;e++)fm1_in.enc_steps[e]=0;
}

static void bb430_render_mixer(uint16_t *px,uint32_t sy)
{
    const char *name[6]={"A","B","C","FM","DR","BS"};
    uint32_t c,x,y,fill,level;
    char value[4];
    bb903_rect(px,sy,0,0,240,5,BB430_BLUE);
    bb903_text(px,sy,8,9,"MIXER / 6 CHANNELS",BB430_BLUE,2);
    bb903_text(px,sy,8,30,"K1   K2   K3   K4   SEL  ALG",BB_DIM,1);
    for(c=0u;c<6u;c++){
        x=13u+c*39u;
        level=c==5u?bb65_level:(uint32_t)bb53_level[c];
        bb903_text(px,sy,(int32_t)x,51,name[c],
            (c==5u?bb65_muted:bb53_mute[c])?BB_RED:BB_WHITE,1);
        bb903_rect(px,sy,(int32_t)x,74,7,108,BB430_DARK);
        fill=level*108u/100u;y=182u-fill;
        bb903_rect(px,sy,(int32_t)x,(int32_t)y,7,(int32_t)fill,
            (c==5u?bb65_muted:bb53_mute[c])?BB_DIM:
            (c==5u?BB_GREEN:(c==3u?BB40_ORANGE:BB_CYAN)));
        bb40_num3(value,level);
        bb903_text(px,sy,(int32_t)(x-5u),190,value,
            (c==5u?bb65_muted:bb53_mute[c])?BB_RED:BB_WHITE,1);
    }
    bb903_text(px,sy,8,210,"WHITE 1-6: MUTE A B C FM DR BS",BB_GREEN,1);
    bb903_text(px,sy,8,225,"HOME BACK / MASTER KNOB GLOBAL",BB_DIM,1);
}
'''

mixer_new='''/* Beta 7.4 Phase 1 UI only. Effects are intentionally silent placeholders.
 * No audio buffers, signal-routing, DSP, project writes or transport changes. */
static uint32_t bb53_mixer_prev;
static void bb74_fx_press(uint32_t notes)
{
    if(!bb74_fx_active){
        bb74_fx_active=1u;bb74_fx_return_page=bb430_page;
        bb74_fx_return_layer=bb74_layer;
        bb74_return_env=bb690_open;bb74_return_lfo=bb686_page;
        bb74_return_edit=bb691_open;
        bb690_open=0u;bb686_page=0u;bb691_open=0u;
        bb430_page=BB430_PAGE_MIXER;bb74_layer=BB74_DELAY;
    }else if(bb74_layer==BB74_DELAY)bb74_layer=BB74_CRUSH;
    else{
        bb74_fx_active=0u;bb74_repeat_div=0u;
        bb430_page=bb74_fx_return_page;bb74_layer=bb74_fx_return_layer;
        bb690_open=bb74_return_env;bb686_page=bb74_return_lfo;
        bb691_open=bb74_return_edit;
    }
    bb430_silence_input_edges(notes);bb53_mixer_prev=notes;
    bb430_mark_page();
}
static void bb53_mixer_keys(uint32_t notes)
{
    static const uint8_t mute_key[5]={0u,2u,4u,6u,7u};
    static const uint8_t repeat_key[4]={21u,23u,24u,26u};
    uint32_t c,p=notes&~bb53_mixer_prev;
    uint8_t held=0u;
    bb53_mixer_prev=notes;
    if(p&(1u<<9u)){bb65_muted^=1u;bb903_mark_full();}
    for(c=0u;c<5u;c++)if(p&(1u<<mute_key[c])){
        bb53_mute[c]^=1u;bb903_mark_full();
    }
    for(c=0u;c<4u;c++)if(notes&(1u<<repeat_key[c]))held=(uint8_t)(c+1u);
    if(bb74_repeat_div!=held){
        bb74_repeat_div=held;bb903_mark_full();
    }
}
static void bb53_mixer_controls(void)
{
    static const uint8_t enc[6]={BB40_ENC_K1,BB40_ENC_K2,BB40_ENC_K3,
                                 BB40_ENC_K4,BB40_ENC_SELECT,BB40_ENC_ALGORITHM};
    uint32_t c,e;int32_t next,delta;
    if(bb74_layer==BB74_MASTER){
        /* No redraw unless a controller actually changed. */
        for(e=0u;e<FM1_NENC;e++)if(fm1_in.enc_steps[e]){bb903_mark_full();break;}
        delta=fm1_in.enc_steps[BB40_ENC_K1];
        if(delta)bb74_delay_mode=(uint8_t)(((int32_t)bb74_delay_mode+(delta>0?1:5))%6);
        delta=fm1_in.enc_steps[BB40_ENC_K2];
        if(delta){next=(int32_t)bb74_feedback+delta*2;
            if(next<0)next=0;
            if(next>88)next=88;
            bb74_feedback=(uint8_t)next;}
        delta=fm1_in.enc_steps[BB40_ENC_K3];
        if(delta){next=(int32_t)bb74_crush_character+delta*2;
            if(next<0)next=0;
            if(next>100)next=100;
            bb74_crush_character=(uint8_t)next;}
        delta=fm1_in.enc_steps[BB40_ENC_K4];
        if(delta){next=(int32_t)bb74_master_comp+delta*2;
            if(next<0)next=0;
            if(next>100)next=100;
            bb74_master_comp=(uint8_t)next;}
        delta=fm1_in.enc_steps[BB40_ENC_PRESETS];
        if(delta){next=(int32_t)bb74_duck_attack+delta*2;
            if(next<0)next=0;
            if(next>250)next=250;
            bb74_duck_attack=(uint8_t)next;}
        delta=fm1_in.enc_steps[BB40_ENC_ALGORITHM];
        if(delta){next=(int32_t)bb74_duck_release+delta*5;
            if(next<40)next=40;
            if(next>250)next=250;
            bb74_duck_release=(uint8_t)next;}
    }else{
        for(c=0u;c<6u;c++){
            delta=fm1_in.enc_steps[enc[c]];
            if(!delta)continue;
            if(bb74_layer==BB74_LEVEL){
                next=(int32_t)(c==5u?bb65_level:bb53_level[c])+delta*2;
                if(next<0)next=0;
            if(next>100)next=100;
                if(c==5u)bb65_level=(uint8_t)next;
                else bb53_level[c]=(uint8_t)next;
            }else if(bb74_layer==BB74_FILTER){
                next=(int32_t)bb74_filter[c]+delta*5;
                if(next< -100)next= -100;
                if(next>100)next=100;
                bb74_filter[c]=(int8_t)next;
            }else{
                uint8_t *slot=bb74_layer==BB74_COMP?&bb74_comp[c]:
                    bb74_layer==BB74_DUCK?&bb74_duck[c]:
                    bb74_layer==BB74_DELAY?&bb74_delay[c]:&bb74_crush[c];
                next=(int32_t)*slot+delta*5;
                if(next<0)next=0;
            if(next>100)next=100;
                *slot=(uint8_t)next;
            }
            bb903_mark_full();
        }
        if(bb74_layer==BB74_DUCK){
            delta=fm1_in.enc_steps[BB40_ENC_PRESETS];
            if(delta){next=(int32_t)bb74_duck_source+(delta>0?1:15);
                bb74_duck_source=(uint8_t)(next%16);bb903_mark_full();}
        }
    }
    for(e=0u;e<FM1_NENC;e++)fm1_in.enc_steps[e]=0;
}

static void bb430_render_mixer(uint16_t *px,uint32_t sy)
{
    static const char *name[6]={"A","B","C","FM","DR","BS"};
    static const char *layer_name[7]={"LEVEL","FILTER","COMP","DUCK","FX1 DELAY","FX2 CRUSH","FX MASTER"};
    static const char *rates[5]={"OFF","1/4","1/8","1/16","1/32"};
    uint32_t c,x,y,fill,level;char value[4];
    bb903_rect(px,sy,0,0,240,5,BB430_BLUE);
    bb903_text(px,sy,8,9,"MIXER",BB430_BLUE,2);
    bb903_text(px,sy,77,16,layer_name[bb74_layer],BB40_ORANGE,1);
    if(bb74_layer==BB74_MASTER){
        bb903_text(px,sy,8,46,"K1 DELAY MODE",BB_CYAN,1);
        bb40_num3(value,bb74_delay_mode);bb903_text(px,sy,169,46,value,BB_WHITE,1);
        bb903_text(px,sy,8,68,"K2 FEEDBACK",BB_CYAN,1);
        bb40_num3(value,bb74_feedback);bb903_text(px,sy,169,68,value,BB_WHITE,1);
        bb903_text(px,sy,8,90,"K3 CRUSH CHAR",BB_CYAN,1);
        bb40_num3(value,bb74_crush_character);bb903_text(px,sy,169,90,value,BB_WHITE,1);
        bb903_text(px,sy,8,112,"K4 MASTER COMP",BB_CYAN,1);
        bb40_num3(value,bb74_master_comp);bb903_text(px,sy,169,112,value,BB_WHITE,1);
        bb903_text(px,sy,8,138,"PRE DUCK ATTACK",BB_DIM,1);
        bb40_num3(value,bb74_duck_attack);bb903_text(px,sy,169,138,value,BB_WHITE,1);
        bb903_text(px,sy,8,158,"ALG DUCK RELEASE",BB_DIM,1);
        bb40_num3(value,bb74_duck_release);bb903_text(px,sy,169,158,value,BB_WHITE,1);
    }else{
        bb903_text(px,sy,8,33,"K1   K2   K3   K4   SEL  ALG",BB_DIM,1);
        for(c=0u;c<6u;c++){
            x=13u+c*39u;
            level=bb74_layer==BB74_LEVEL?(c==5u?bb65_level:(uint32_t)bb53_level[c]):
                  bb74_layer==BB74_FILTER?(uint32_t)((int32_t)bb74_filter[c]+100):
                  bb74_layer==BB74_COMP?bb74_comp[c]:
                  bb74_layer==BB74_DUCK?bb74_duck[c]:
                  bb74_layer==BB74_DELAY?bb74_delay[c]:bb74_crush[c];
            bb903_text(px,sy,(int32_t)x,51,name[c],
                (c==5u?bb65_muted:bb53_mute[c])?BB_RED:BB_WHITE,1);
            bb903_rect(px,sy,(int32_t)x,74,7,108,BB430_DARK);
            fill=level*108u/(bb74_layer==BB74_FILTER?200u:100u);y=182u-fill;
            bb903_rect(px,sy,(int32_t)x,(int32_t)y,7,(int32_t)fill,
                (c==5u?bb65_muted:bb53_mute[c])?BB_DIM:
                (c==5u?BB_GREEN:(c==3u?BB40_ORANGE:BB_CYAN)));
            bb40_num3(value,bb74_layer==BB74_FILTER?
                (uint32_t)(bb74_filter[c]<0?-bb74_filter[c]:bb74_filter[c]):level);
            bb903_text(px,sy,(int32_t)(x-5u),190,value,BB_WHITE,1);
        }
    }
    if(bb74_repeat_div){
        bb903_text(px,sy,8,209,"REPEAT",BB_YELLOW,1);
        bb903_text(px,sy,85,209,rates[bb74_repeat_div],BB_YELLOW,1);
    }else bb903_text(px,sy,8,209,"LO MUTES / HI REPEAT KEYS",BB_GREEN,1);
    bb903_text(px,sy,8,225,"UI TEST ONLY - FX DSP INACTIVE",BB_RED,1);
}
'''
change(mixer_old,mixer_new)

change('''    /* FX is currently a one-shot quantize action, not a latched mode. */
    fm1_led_key(BB430_BTN_FX,0u);
''','''    /* FX retains APPLY-Q in SEQ; quick FX pages light the hardware button. */
    fm1_led_key(BB430_BTN_FX,bb430_page==BB430_PAGE_MIXER &&
               (bb74_layer==BB74_DELAY || bb74_layer==BB74_CRUSH));
''')

change('''    if(bb430_page==BB430_PAGE_MIXER){
        static const uint8_t mute_keys[5]={0u,2u,4u,6u,7u};
        for(k=0u;k<5u;k++)fm1_led_key(14u+mute_keys[k],bb53_mute[k]);
        fm1_led_key(14u+9u,bb65_muted); /* sixth Mixer bus: Bass */
    }
''','''    if(bb430_page==BB430_PAGE_MIXER){
        static const uint8_t mute_keys[5]={0u,2u,4u,6u,7u};
        static const uint8_t repeat_keys[4]={21u,23u,24u,26u};
        for(k=0u;k<5u;k++)fm1_led_key(14u+mute_keys[k],bb53_mute[k]);
        fm1_led_key(14u+9u,bb65_muted); /* sixth Mixer bus: Bass */
        for(k=0u;k<4u;k++)fm1_led_key(14u+repeat_keys[k],bb74_repeat_div==(k+1u));
    }
''')

change('''    fm1_led_key(BB440_BTN_GLO,(bb430_page==BB430_PAGE_SEQ &&
''','''    fm1_led_key(BB440_BTN_GLO,(bb430_page==BB430_PAGE_MIXER && bb74_layer==BB74_MASTER) ||
        (bb430_page==BB430_PAGE_SEQ &&
''')

change('''    fm1_led_key(BB430_BTN_EDIT,
        bb691_open ||
''','''    fm1_led_key(BB430_BTN_EDIT,
        (bb430_page==BB430_PAGE_MIXER && bb74_layer>=BB74_FILTER && bb74_layer<=BB74_DUCK) ||
        bb691_open ||
''')


def sha(value: str | bytes)->str:
    return hashlib.sha256(value if isinstance(value,bytes) else value.encode()).hexdigest()


def patch(source: str)->str:
    if sha(source)!=PARENT_SHA:
        raise ValueError('STOP: not independently audited FM-1_754 source')
    updated=source
    for old,new in REPLACEMENTS:
        count=updated.count(old)
        if count!=1:raise ValueError('STOP: patch anchor unexpected count '+str(count)+' '+repr(old[:80]))
        updated=updated.replace(old,new,1)
    if updated.count(MARKER)!=1:raise ValueError('STOP: marker not unique')
    return updated


def shadow(source: str)->str:
    updated=source
    for old,new in reversed(REPLACEMENTS):
        if updated.count(new)!=1:raise ValueError('STOP: cannot reverse Beta74 UI patch')
        updated=updated.replace(new,old,1)
    if sha(updated)!=PARENT_SHA:raise ValueError('STOP: reverse-source SHA mismatch')
    return updated
