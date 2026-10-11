"""Beta 6.9.1: six-op EDIT overlay, sparse RAM edits per Synth/Bass preset.

Uses the existing 155-byte MSFA VCED representation; original factory 128x128
packed bank is untouched. Values apply on NEXT note trigger, not live voices.
"""
from __future__ import annotations
import beta690_env as prev
from beta684_bass_perf_led_patch import cdef,replace_function,edit_once

BASE='FM-1_987';PRODUCT='FM-1_988';FEATURE='FM BASS OPERATOR EDIT 988'
FM_START='static __attribute__((noinline,used)) void bb_fm_start_now(uint32_t key)'
FM_POLY='static __attribute__((noinline,used)) void bb47_poly_keys(uint32_t notes)'
BASS_PATCH='static void bb65_patch(uint8_t patch[155])'
INIT='static void bb65_init(void)'
BUTTON=prev.BUTTON;RENDER=prev.RENDER;LOOP=prev.LOOP;LED=prev.LED
BASS_RENDER='static void bb65_render(uint16_t *px,uint32_t sy)'
PROTECTED=(prev.AUDIO,prev.NOTE,prev.STOP,
           'static void bb65_tick(uint32_t tick)',
           'static void bb65_input(uint32_t notes)',
           'static void bb687_print_note(uint32_t key,uint32_t tick,uint32_t rate)',
           'static void bb687_play_tick(uint32_t tick)',
           'static void bb686_lfo_block(void)',
           'static void bb430_seq_toggle(void)',
           'static void bb430_open_seq(uint32_t notes)',
           'static void bb64_input_scan(void)')

# Indices 0..23 are four parameters for six operators in groups of four;
# index 24 algorithm, 25 feedback. 255 denotes unchanged from stock.
# Detune in DX7 VCED is 0..14 (7 neutral); UI displays -7..+7.
CORE=r'''/* B-Boy 6.9.1: sparse in-RAM operator parameter overrides.
 * No factory VMEM mutation and no kernel, heap or flash writes. */
#define BB691_FIELDS 26u
#define BB691_UNSET 255u
#define BB691_EDIT_BTN BB430_BTN_EDIT
static const char BB691_MARKER[] __attribute__((used))="FM BASS OPERATOR EDIT 988";
static uint8_t bb691_fm_edits[128u][BB691_FIELDS];
static uint8_t bb691_bass_edits[10u][BB691_FIELDS];
static uint8_t bb691_fm_dirty[128u];
static uint8_t bb691_open,bb691_bass,bb691_selected; /* selected: OP0..OP5, GLOBAL6 */
static uint8_t bb691_fm_vced[155u];
static void bb691_init(void)
{
    uint32_t i,j;
    for(i=0u;i<128u;i++){
        bb691_fm_dirty[i]=0u;
        for(j=0u;j<BB691_FIELDS;j++)bb691_fm_edits[i][j]=BB691_UNSET;
    }
    for(i=0u;i<10u;i++)for(j=0u;j<BB691_FIELDS;j++)
        bb691_bass_edits[i][j]=BB691_UNSET;
    bb691_open=0u;bb691_bass=0u;bb691_selected=0u;
}
static void bb691_apply(uint8_t patch[155],const uint8_t edits[BB691_FIELDS])
{
    static const uint8_t offset[4]={16u,18u,19u,20u};
    uint32_t op,k;
    for(op=0u;op<6u;op++)for(k=0u;k<4u;k++){
        uint8_t value=edits[op*4u+k];
        if(value!=BB691_UNSET)patch[op*21u+offset[k]]=value;
    }
    if(edits[24u]!=BB691_UNSET)patch[134u]=edits[24u];
    if(edits[25u]!=BB691_UNSET)patch[135u]=edits[25u];
}
static const uint8_t *bb691_fm_voice_data(void)
{
    const uint8_t *p=bb54_voice_data();
    uint32_t i,idx=(uint32_t)bb46_factory_index;
    if(idx>=128u || !bb691_fm_dirty[idx])return p;
    for(i=0u;i<155u;i++)bb691_fm_vced[i]=p[i];
    bb691_apply(bb691_fm_vced,bb691_fm_edits[idx]);
    return bb691_fm_vced;
}
static void bb691_apply_bass(uint8_t patch[155],uint32_t preset)
{
    if(preset<10u)bb691_apply(patch,bb691_bass_edits[preset]);
}
'''

UI=r'''static void bb691_render(uint16_t *px,uint32_t sy)
{
    uint8_t patch[155u];
    uint32_t i,base;
    char value[5],num[4];
    if(bb691_bass)bb65_patch(patch);
    else {
        const uint8_t *src=bb691_fm_voice_data();
        for(i=0u;i<155u;i++)patch[i]=src[i];
    }
    bb903_rect(px,sy,0,0,240,5,BB40_ORANGE);
    bb903_text(px,sy,8,10,"EDIT",BB40_ORANGE,2);
    bb903_text(px,sy,87,14,bb691_bass?"BASS":"SYNTH",BB_CYAN,1);
    if(bb691_selected<6u){
        base=21u*(uint32_t)bb691_selected;
        bb40_num3(num,(uint32_t)bb691_selected+1u);
        bb903_text(px,sy,8,46,"OPERATOR",BB_GREEN,1);
        bb903_text(px,sy,103,46,num,BB_WHITE,2);
        bb40_num3(value,patch[base+16u]);
        bb903_text(px,sy,8,83,"K1 LEVEL",BB_DIM,1);bb903_text(px,sy,160,83,value,BB_WHITE,2);
        bb40_num3(value,patch[base+18u]);
        bb903_text(px,sy,8,112,"K2 COARSE",BB_DIM,1);bb903_text(px,sy,160,112,value,BB_WHITE,2);
        bb40_num3(value,patch[base+19u]);
        bb903_text(px,sy,8,141,"K3 FINE",BB_DIM,1);bb903_text(px,sy,160,141,value,BB_WHITE,2);
        i=patch[base+20u];if(i>14u)i=14u;
        value[0]=i<7u?'-':(i>7u?'+':' ');
        value[1]=(char)('0'+(i<7u?7u-i:i-7u));value[2]=0;
        bb903_text(px,sy,8,170,"K4 DETUNE",BB_DIM,1);bb903_text(px,sy,160,170,value,BB_WHITE,2);
        bb903_text(px,sy,8,197,"SELECT OP1..6 / GLOBAL",BB_CYAN,1);
    }else{
        bb903_text(px,sy,8,46,"GLOBAL FM ROUTING",BB_GREEN,1);
        bb40_num3(value,(uint32_t)patch[134u]+1u);
        bb903_text(px,sy,8,88,"K1 ALGORITHM",BB_DIM,1);bb903_text(px,sy,165,88,value,BB_WHITE,2);
        bb40_num3(value,patch[135u]);
        bb903_text(px,sy,8,127,"K2 FEEDBACK",BB_DIM,1);bb903_text(px,sy,165,127,value,BB_WHITE,2);
        bb903_text(px,sy,8,174,"ALG KNOB / FB 0-7",BB_CYAN,1);
        bb903_text(px,sy,8,197,"SELECT OP1..6 / GLOBAL",BB_CYAN,1);
    }
    bb903_text(px,sy,8,214,"PRESETS: CHOOSE SOUND",BB_WHITE,1);
    bb903_text(px,sy,8,230,"EDIT: RETURN / NEXT NOTE",BB_DIM,1);
}
static void bb691_controls(void)
{
    int32_t d[4],v,alg_delta;uint32_t i,field,idx,maxval,base;
    uint8_t patch[155u],*edits;
    uint32_t changed=0u;
    d[0]=fm1_in.enc_steps[BB40_ENC_K1];
    d[1]=fm1_in.enc_steps[BB40_ENC_K2];
    d[2]=fm1_in.enc_steps[BB40_ENC_K3];
    d[3]=fm1_in.enc_steps[BB40_ENC_K4];
    alg_delta=fm1_in.enc_steps[BB40_ENC_ALGORITHM];
    v=fm1_in.enc_steps[BB40_ENC_SELECT];
    if(v){
        int32_t s=(int32_t)bb691_selected+v;
        while(s<0)s+=7;
        bb691_selected=(uint8_t)(s%7);
        changed=1u;
    }
    v=fm1_in.enc_steps[BB40_ENC_PRESETS];
    if(v){
        if(bb691_bass){
            int32_t s=(int32_t)bb65_preset+v;
            while(s<0)s+=10;
            bb65_preset=(uint8_t)(s%10);
        }else bb_patch_select_steps(v);
        changed=1u;
    }
    for(i=0u;i<FM1_NENC;i++)fm1_in.enc_steps[i]=0;
    if(bb691_bass){
        bb65_patch(patch);
        edits=bb691_bass_edits[bb65_preset];
    }else{
        const uint8_t *p=bb691_fm_voice_data();
        for(i=0u;i<155u;i++)patch[i]=p[i];
        edits=bb691_fm_edits[bb46_factory_index];
    }
    if(alg_delta){
        v=(int32_t)patch[134u]+alg_delta;
        if(v<0)v=0;if(v>31)v=31;
        if((uint8_t)v!=patch[134u]){
            edits[24u]=(uint8_t)v;patch[134u]=(uint8_t)v;
            changed=1u;
            if(!bb691_bass)bb691_fm_dirty[bb46_factory_index]=1u;
        }
    }
    for(i=0u;i<4u;i++)if(d[i]){
        if(bb691_selected==6u){
            if(i>1u)continue;
            field=24u+i;
            idx=134u+i;
            maxval=i?7u:31u;
        }else{
            static const uint8_t offset[4]={16u,18u,19u,20u};
            field=(uint32_t)bb691_selected*4u+i;
            base=(uint32_t)bb691_selected*21u;
            idx=base+offset[i];
            maxval=i==1u?31u:(i==3u?14u:99u);
        }
        v=(int32_t)patch[idx]+d[i];
        if(v<0)v=0;if(v>(int32_t)maxval)v=(int32_t)maxval;
        if((uint8_t)v!=patch[idx]){
            edits[field]=(uint8_t)v;patch[idx]=(uint8_t)v;
            changed=1u;
            if(!bb691_bass)bb691_fm_dirty[bb46_factory_index]=1u;
        }
    }
    if(changed)bb430_mark_page();
}
'''


def patch(src:str)->str:
    prev.validate(src)
    if BASE not in src or PRODUCT in src or FEATURE in src:
        raise SystemExit('STOP: Beta691 requires intact FM-1_987 source')
    original=src
    if src.count(FM_START)!=1:raise SystemExit('STOP: FM voice insertion position ambiguous')
    src=src.replace(FM_START,CORE+'\n'+FM_START,1)
    # FM notes in all six slots get the selected edited VCED at note-on.
    for sig in (FM_START,FM_POLY):
        a,b,fn=cdef(src,sig)
        if fn.count('bb54_voice_data()')!=1:raise SystemExit('STOP: FM voice source route '+sig)
        fn=edit_once(fn,'bb54_voice_data()','bb691_fm_voice_data()', 'FM edited voice '+sig)
        src=replace_function(src,sig,fn,'FM voice uses preset override on next note')
    a,b,fn=cdef(src,BASS_PATCH)
    fn=edit_once(fn,'    default:break;\n    }',
                 '    default:break;\n    }\n    bb691_apply_bass(patch,(uint32_t)bb65_preset);',
                 'Bass per-preset VCED override')
    src=replace_function(src,BASS_PATCH,fn,'Bass patch edits')
    a,b,fn=cdef(src,INIT)
    fn=edit_once(fn,'    bb689_prev_bass_sample=0;bb689_attack_seed=0;bb689_attack_left=0u;',
                 '    bb689_prev_bass_sample=0;bb689_attack_seed=0;bb689_attack_left=0u;\n    bb691_init();',
                 'clear sparse edit RAM at boot')
    src=replace_function(src,INIT,fn,'EDIT RAM init')
    a,_,_=cdef(src,BASS_RENDER)
    src=src[:a]+UI+'\n'+src[a:]
    a,b,fn=cdef(src,BUTTON)
    old='    if(p&(1u<<BB690_BTN_ENV)){' 
    new='''    if(p&(1u<<BB691_EDIT_BTN) &&
       (bb430_page==BB430_PAGE_SYNTH || bb430_page==BB65_PAGE_BASS)){
        fm1_in.pressed&=~(1u<<BB691_EDIT_BTN);
        fm1_in.released&=~(1u<<BB691_EDIT_BTN);
        if(bb691_open)bb691_open=0u;
        else{
            bb691_bass=(uint8_t)(bb430_page==BB65_PAGE_BASS);
            bb691_selected=0u;bb690_open=0u;bb686_page=0u;
            bb691_open=1u;
        }
        bb430_mark_page();return;
    }
    if(p&(1u<<BB690_BTN_ENV) && bb691_open)bb691_open=0u;
    if(p&(1u<<BB686_BTN_LFO) && bb691_open)bb691_open=0u;
    if(bb691_open){
        if(p&(1u<<BB430_BTN_HOME)){bb691_open=0u;bb430_go_home(notes);}
        else if(p&(1u<<BB430_BTN_PLAY))bb430_seq_toggle();
        return; /* sequencer and other instrument edits stay isolated */
    }
    if(p&(1u<<BB690_BTN_ENV)){'''
    fn=edit_once(fn,old,new,'EDIT toggle ahead of ENV/LFO')
    src=replace_function(src,BUTTON,fn,'EDIT nav')
    a,b,fn=cdef(src,RENDER)
    fn=edit_once(fn,'    if(bb690_open) bb690_render(px,sy);',
                 '    if(bb691_open) bb691_render(px,sy);\n    else if(bb690_open) bb690_render(px,sy);','EDIT top UI priority')
    src=replace_function(src,RENDER,fn,'EDIT UI route')
    a,b,fn=cdef(src,LOOP)
    fn=edit_once(fn,'        if(bb690_open)bb690_controls();',
                 '        if(bb691_open)bb691_controls();\n        else if(bb690_open)bb690_controls();',
                 'EDIT knob priority')
    src=replace_function(src,LOOP,fn,'EDIT controls route')
    a,b,fn=cdef(src,LED)
    fn=edit_once(fn,'    fm1_led_key(BB430_BTN_EDIT,\n',
                 '    fm1_led_key(BB430_BTN_EDIT,\n        bb691_open ||\n','EDIT LED active on editor')
    src=replace_function(src,LED,fn,'EDIT LED')
    for label in (*prev.prev.LABELS,'BASS TEN PATCH SOFT ATTACK','SHARED FM BASS ENV ADSR'):
        old='"'+label+' 987"';new='"'+label+' 988"'
        if src.count(old)!=1:raise SystemExit('STOP: missing Beta690 marker '+label)
        src=src.replace(old,new,1)
    n=src.count(BASE)
    if n<1:raise SystemExit('STOP: missing 987 identities')
    src=src.replace(BASE,PRODUCT)
    if src.count(PRODUCT)!=n or BASE in src:raise SystemExit('STOP: incomplete 988 promotion')
    for sig in PROTECTED:
        if sig in original and sig in src and cdef(original,sig)[2]!=cdef(src,sig)[2]:
            raise SystemExit('STOP: protected sequencer/audio function changed '+sig)
    validate(src)
    return src


def validate(src:str)->None:
    if src.count('"'+FEATURE+'"')!=1 or PRODUCT not in src or BASE in src:
        raise SystemExit('STOP: EDIT identity marker missing')
    for label in (*prev.prev.LABELS,'BASS TEN PATCH SOFT ATTACK','SHARED FM BASS ENV ADSR'):
        if src.count('"'+label+' 988"')!=1:raise SystemExit('STOP: EDIT lost inherited marker '+label)
    if src.count('bb691_fm_edits[128u][BB691_FIELDS]')!=1 or src.count('bb691_bass_edits[10u][BB691_FIELDS]')!=1:
        raise SystemExit('STOP: expected per-preset edit tables absent')
    for sig in (FM_START,FM_POLY):
        fn=cdef(src,sig)[2]
        if fn.count('bb691_fm_voice_data()')!=1 or 'bb54_voice_data()' in fn:
            raise SystemExit('STOP: incomplete six-voice FM patch routing '+sig)
    if 'bb691_apply_bass(patch,(uint32_t)bb65_preset);' not in cdef(src,BASS_PATCH)[2]:
        raise SystemExit('STOP: Bass VCED edits not reached')
    if 'bb691_init();' not in cdef(src,INIT)[2]:raise SystemExit('STOP: sparse edit init missing')
    for sig,snippet in ((BUTTON,'BB691_EDIT_BTN'),(RENDER,'bb691_render(px,sy)'),
                        (LOOP,'bb691_controls();'),(LED,'bb691_open ||')):
        if snippet not in cdef(src,sig)[2]:raise SystemExit('STOP: EDIT UI route missing '+sig)
    if src.count('static const uint8_t *bb691_fm_voice_data(void)\n{')!=1:
        raise SystemExit('STOP: edited factory voice accessor ambiguous')
    if 'if(idx>=128u || !bb691_fm_dirty[idx])return p;' not in src:
        raise SystemExit('STOP: original preset bypass removed')
    if 'if(value!=BB691_UNSET)' not in src or 'bb691_apply(patch,bb691_bass_edits[preset])' not in src:
        raise SystemExit('STOP: sparse edit application missing')
