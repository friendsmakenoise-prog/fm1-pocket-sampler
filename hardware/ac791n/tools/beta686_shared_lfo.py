"""Beta 6.8.6: independent dual LFO, global two-page UI and real FM/Bass bus-volume destinations.

This first stage intentionally has no pretend cutoff control: cutoff requires a
separately benchmarked filter. Does not alter six-op oscillator code, routing,
sequencer, input scanner, boot or sample assets. Strict fail-closed source patch.
"""
from __future__ import annotations
import beta685_bass_status_refresh as prev
from beta684_bass_perf_led_patch import cdef,replace_function,edit_once

BASE='FM-1_982';PRODUCT='FM-1_983';FEATURE='DUAL SHARED LFO VOLUME ROUTING 983'
BUTTON='static void bb430_handle_buttons(uint32_t notes)'
RENDER='static __attribute__((noinline,used)) void bb903_render_strip(uint32_t strip, uint32_t buf)'
LOOP='static void normal_loop(void)'
AUDIO='static __attribute__((noinline,used)) void bb_fm_render(int32_t *out)'
LED='static void bb430_set_leds(void)'
STATE='static uint8_t bb65_preset,bb65_level=75u,bb65_muted,bb65_record;'

# Source definitions must be inserted ahead of the audio renderer, not inside an IRQ.
RUNTIME=r'''/* Beta 6.8.6 - two independent tempo-sync LFO sources.
 * Destination 0=FM volume, 1=BASS volume. DSP update once per 64-sample
 * audio block, smooth gain per sample, no new voice/oscillator allocations. */
#define BB686_BTN_LFO 5u
#define BB686_NLFO 2u
static const char BB686_MARKER[] __attribute__((used))="DUAL SHARED LFO VOLUME ROUTING 983";
static uint8_t bb686_page,bb686_selected;
static uint8_t bb686_shape[2]={0u,0u},bb686_rate[2]={3u,4u},bb686_depth[2]={0u,0u};
static int8_t bb686_vol[2][2]={{0,0},{0,0}};
static uint32_t bb686_phase[2],bb686_random[2]={0x13579BDFu,0x2468ACE1u};
static int32_t bb686_target[2]={32768,32768},bb686_live[2]={32768,32768};
static int32_t bb686_wave[2];
static uint32_t bb686_increment[2],bb686_cached_bpm;
static uint8_t bb686_cached_rate[2]={255u,255u};
static const int16_t bb686_sine32[32]={
      0,25,49,71,90,106,117,125,127,125,117,106,90,71,49,25,
      0,-25,-49,-71,-90,-106,-117,-125,-127,-125,-117,-106,-90,-71,-49,-25};
static int32_t bb686_waveform(uint32_t n,uint32_t phase)
{
    uint32_t p=phase>>24u;
    if(bb686_shape[n]==0u)return bb686_sine32[(phase>>27u)&31u];
    if(bb686_shape[n]==1u)return p<128u?(int32_t)(p*2u)-127:(int32_t)((255u-p)*2u)-127;
    if(bb686_shape[n]==2u)return (int32_t)p-128;
    if(bb686_shape[n]==3u)return phase&0x80000000u?-127:127;
    return (int32_t)((bb686_random[n]>>24u)&255u)-128;
}
/* 44.1 kHz, 64-sample blocks: increment ~= 2^32 * 64 * BPM / (44100*60).
 * Coefficient 103884 is 3.1 ppm below its exact value 103884.31857...
 * The maximum intermediate, 240 * 8 * 103884 = 199457280, fits uint32_t.
 * Never use a variable 64-bit divide: JieLi pi32v2 does not link __udivdi3. */
static void bb686_update_rate(uint32_t bpm)
{
    static const uint8_t mul[8]={1u,1u,1u,2u,4u,8u,3u,6u};
    uint32_t l;
    if(bpm<40u)bpm=40u;
    if(bpm>240u)bpm=240u;
    if(bb686_cached_bpm==bpm &&
       bb686_cached_rate[0]==bb686_rate[0] &&
       bb686_cached_rate[1]==bb686_rate[1])return;
    bb686_cached_bpm=bpm;
    for(l=0u;l<2u;l++){
        uint32_t r=bb686_rate[l]&7u;
        uint32_t step=bpm*(uint32_t)mul[r]*103884u;
        bb686_cached_rate[l]=(uint8_t)r;
        if(r==0u)step>>=2u;      /* whole note: quarter-frequency */
        else if(r==1u)step>>=1u; /* half note: half-frequency */
        bb686_increment[l]=step;
    }
}
static void bb686_lfo_block(void)
{
    uint32_t l,t;int64_t accum[2]={32768,32768};
    for(l=0u;l<2u;l++){
        uint32_t old=bb686_phase[l];
        bb686_phase[l]+=bb686_increment[l];
        if(bb686_phase[l]<old)bb686_random[l]=bb686_random[l]*1664525u+1013904223u;
        bb686_wave[l]=bb686_waveform(l,bb686_phase[l]);
        if(!bb686_depth[l])continue;
        for(t=0u;t<2u;t++)
            accum[t]+=((int64_t)bb686_wave[l]*bb686_depth[l]*bb686_vol[l][t]*32768LL)/1270000LL;
    }
    for(t=0u;t<2u;t++){
        if(accum[t]<0LL)accum[t]=0LL;
        if(accum[t]>65536LL)accum[t]=65536LL;
        bb686_target[t]=(int32_t)accum[t];
    }
}
static int64_t bb686_gain_sample(int64_t sample,uint32_t track)
{
    int32_t delta=bb686_target[track]-bb686_live[track];
    bb686_live[track]+=delta/32;
    return (sample*(int64_t)bb686_live[track])>>15;
}
'''

UI=r'''static void bb686_render(uint16_t *px,uint32_t sy)
{
    static const char *const waves[5]={"SINE","TRI","SAW","SQUARE","RANDOM"};
    static const char *const rates[8]={"1/1","1/2","1/4","1/8","1/16","1/32","1/8T","1/16T"};
    uint32_t n=bb686_selected;char d[4];
    bb40_num3(d,bb686_depth[n]);
    bb903_rect(px,sy,0,0,240,5,BB40_ORANGE);
    bb903_text(px,sy,8,9,"LFO",BB40_ORANGE,2);
    bb903_text(px,sy,83,12,bb686_page==1u?"EDIT":"ROUTE",BB_WHITE,1);
    bb903_text(px,sy,194,12,n?"B":"A",BB_CYAN,2);
    if(bb686_page==1u){
        bb903_text(px,sy,8,51,"SHAPE",BB_DIM,1);
        bb903_text(px,sy,94,50,waves[bb686_shape[n]],BB_CYAN,2);
        bb903_text(px,sy,8,91,"RATE",BB_DIM,1);
        bb903_text(px,sy,94,91,rates[bb686_rate[n]],BB_WHITE,2);
        bb903_text(px,sy,8,136,"DEPTH",BB_DIM,1);
        bb903_text(px,sy,94,136,d,BB_GREEN,2);
        bb903_text(px,sy,8,181,"SYNC TO GLOBAL BPM",BB_CYAN,1);
        bb903_text(px,sy,8,207,"ALG LFO A/B  PRE SHAPE",BB_WHITE,1);
        bb903_text(px,sy,8,223,"K1 RATE  K2 DEPTH  LFO NEXT",BB_DIM,1);
    }else{
        bb903_text(px,sy,8,47,"DESTINATION",BB_DIM,1);
        bb903_text(px,sy,121,47,"AMOUNT",BB_DIM,1);
        bb903_text(px,sy,8,79,"FM SYNTH VOL",BB_WHITE,1);
        bb903_text(px,sy,136,79,bb686_vol[n][0]<0?"-":"+",BB_CYAN,1);
        bb40_num3(d,(uint32_t)(bb686_vol[n][0]<0?-bb686_vol[n][0]:bb686_vol[n][0]));
        bb903_text(px,sy,151,79,d,BB_WHITE,1);
        bb903_text(px,sy,8,111,"BASS VOL",BB_WHITE,1);
        bb903_text(px,sy,136,111,bb686_vol[n][1]<0?"-":"+",BB_CYAN,1);
        bb40_num3(d,(uint32_t)(bb686_vol[n][1]<0?-bb686_vol[n][1]:bb686_vol[n][1]));
        bb903_text(px,sy,151,111,d,BB_WHITE,1);
        bb903_text(px,sy,8,145,"CUTOFF: AFTER FILTER FX",BB_DIM,1);
        bb903_text(px,sy,8,181,"0 = NO MODULATION",BB_CYAN,1);
        bb903_text(px,sy,8,207,"ALG LFO A/B K1 FM VOL",BB_WHITE,1);
        bb903_text(px,sy,8,223,"K2 BASS VOL  LFO EXIT",BB_DIM,1);
    }
}
static void bb686_controls(void)
{
    int32_t alg=fm1_in.enc_steps[BB40_ENC_ALGORITHM];
    int32_t pre=fm1_in.enc_steps[BB40_ENC_PRESETS];
    int32_t k1=fm1_in.enc_steps[BB40_ENC_K1];
    int32_t k2=fm1_in.enc_steps[BB40_ENC_K2];
    uint32_t e,n;int32_t v;
    for(e=0u;e<FM1_NENC;e++)fm1_in.enc_steps[e]=0;
    if(alg){bb686_selected^=1u;bb430_mark_page();}
    n=bb686_selected;
    if(bb686_page==1u){
        if(pre){v=(int32_t)bb686_shape[n]+pre;while(v<0)v+=5;bb686_shape[n]=(uint8_t)(v%5);bb430_mark_page();}
        if(k1){v=(int32_t)bb686_rate[n]+k1;while(v<0)v+=8;bb686_rate[n]=(uint8_t)(v%8);bb430_mark_page();}
        if(k2){v=(int32_t)bb686_depth[n]+k2*2;if(v<0)v=0;if(v>100)v=100;bb686_depth[n]=(uint8_t)v;bb430_mark_page();}
    }else if(bb686_page==2u){
        if(k1){v=(int32_t)bb686_vol[n][0]+k1*5;if(v<(-100))v=(-100);if(v>100)v=100;bb686_vol[n][0]=(int8_t)v;bb430_mark_page();}
        if(k2){v=(int32_t)bb686_vol[n][1]+k2*5;if(v<(-100))v=(-100);if(v>100)v=100;bb686_vol[n][1]=(int8_t)v;bb430_mark_page();}
    }
}
'''

def patch(src):
    prev.validate(src)
    if PRODUCT in src or FEATURE in src or src.count(BASE)<1:
        raise SystemExit('STOP: Beta686 wrong baseline or duplicate patch')
    orig=src
    # LFO state and functions become visible before the pre-existing FM renderer.
    if src.count(STATE)!=1:raise SystemExit('STOP: Beta686 bass-global insertion anchor missing')
    src=src.replace(STATE,STATE+'\n'+RUNTIME,1)
    a,b,bass=cdef(src,'static void bb65_render(uint16_t *px,uint32_t sy)')
    src=src[:a]+UI+'\n'+src[a:]
    a,b,btn=cdef(src,BUTTON)
    needle='    fm1_in.pressed&=~owned; fm1_in.released&=~owned;'
    add='''    fm1_in.pressed&=~owned; fm1_in.released&=~owned;
    if(p&(1u<<BB686_BTN_LFO)){
        fm1_in.pressed&=~(1u<<BB686_BTN_LFO);
        fm1_in.released&=~(1u<<BB686_BTN_LFO);
        bb686_page=(uint8_t)((bb686_page+1u)%3u);
        bb430_mark_page();return;
    }
    if(bb686_page && (p&(1u<<BB430_BTN_HOME)))bb686_page=0u;
    else if(bb686_page){
        if(p&(1u<<BB430_BTN_PLAY))bb430_seq_toggle();
        return; /* No accidentally editing the underlying instrument. */
    }'''
    btn=edit_once(btn,needle,add,'LFO button/page priority')
    src=replace_function(src,BUTTON,btn,'LFO button map')
    a,b,disp=cdef(src,RENDER)
    disp=edit_once(disp,'    if (bb430_page==BB65_PAGE_BASS) bb65_render(px,sy);',
       '    if(bb686_page) bb686_render(px,sy);\n    else if (bb430_page==BB65_PAGE_BASS) bb65_render(px,sy);',
       'LFO overlay renderer')
    src=replace_function(src,RENDER,disp,'LFO LCD')
    a,b,loop=cdef(src,LOOP)
    loop=edit_once(loop,'        bb65_local_arp(now);',
       '        bb65_local_arp(now);\n        bb686_update_rate(bb430_bpm);',
       'LFO foreground tempo cache')
    loop=edit_once(loop,'        if (bb430_page==BB430_PAGE_HOME) bb430_home_controls();',
       '        if(bb686_page)bb686_controls();\n        else if (bb430_page==BB430_PAGE_HOME) bb430_home_controls();',
       'LFO editor controls')
    src=replace_function(src,LOOP,loop,'LFO controls')
    a,b,led=cdef(src,LED)
    led=edit_once(led,'    bb40_set_leds();',
       '    bb40_set_leds();\n    fm1_led_key(BB686_BTN_LFO,bb686_page!=0u);',
       'LFO button LED')
    src=replace_function(src,LED,led,'LFO LED')
    a,b,audio=cdef(src,AUDIO)
    audio=edit_once(audio,'    for(b=0u;b<BB_HALF_FRAMES/BB_MSFA_N;b++){',
       '    for(b=0u;b<BB_HALF_FRAMES/BB_MSFA_N;b++){\n        bb686_lfo_block();',
       'LFO block clock')
    audio=edit_once(audio,'            int32_t s=bb53_gain_i32((int32_t)sum,3u);',
       '            int32_t s=bb53_gain_i32((int32_t)sum,3u);\n            s=(int32_t)bb686_gain_sample((int64_t)s,0u);',
       'FM modulation bus')
    # Keep the bass voice's own volume, mute and gain stages intact.
    bassold='if(!bb65_muted && bb65_level) together+=((bass*(int64_t)bb65_level)/100)*(int64_t)(1u<<bb65_boost);'
    bassnew='''if(!bb65_muted && bb65_level){
                 int64_t bs=((bass*(int64_t)bb65_level)/100)*(int64_t)(1u<<bb65_boost);
                 together+=bb686_gain_sample(bs,1u);
             }'''
    audio=edit_once(audio,bassold,bassnew,'Bass modulation bus')
    src=replace_function(src,AUDIO,audio,'LFO DSP buses')
    labels=(*prev.LABELS,'BASS SEQ STATUS REFRESH')
    for label in labels:
        old='"'+label+' 982"';new='"'+label+' 983"'
        if src.count(old)!=1:raise SystemExit('STOP: Beta686 inherited marker mismatch '+label)
        src=src.replace(old,new,1)
    src=src.replace(BASE,PRODUCT)
    if BASE in src or PRODUCT not in src:raise SystemExit('STOP: Beta686 identity promotion failed')
    validate(src)
    return src


def validate(src):
    if BASE in src or src.count('"'+FEATURE+'"')!=1 or PRODUCT not in src:
        raise SystemExit('STOP: Beta686 wrong marker or identity')
    for label in (*prev.LABELS,'BASS SEQ STATUS REFRESH'):
        if src.count('"'+label+' 983"')!=1:raise SystemExit('STOP: missing inherited feature '+label)
    for sig in (BUTTON,RENDER,LOOP,LED,AUDIO,'static void bb65_render(uint16_t *px,uint32_t sy)',
         'static void bb65_tick(uint32_t tick)','static void bb65_note_on(uint32_t physical)',
         'static void bb64_input_scan(void)','static __attribute__((noinline,used)) void bb_audio_service(void)'):
        cdef(src,sig)
    btn=cdef(src,BUTTON)[2];audio=cdef(src,AUDIO)[2]
    if btn.count('bb686_page=(uint8_t)((bb686_page+1u)%3u);')!=1:
        raise SystemExit('STOP: no LFO cycle')
    if audio.count('bb686_lfo_block();')!=1 or audio.count('bb686_gain_sample(')!=2:
        raise SystemExit('STOP: LFO audio buses missing')
    if 'bb686_update_rate(bb430_bpm);' not in cdef(src,LOOP)[2]:
        raise SystemExit('STOP: LFO tempo precompute absent from foreground')
    if 'bb686_page)bb686_controls();' not in cdef(src,LOOP)[2]:
        raise SystemExit('STOP: editor controls not connected')
    if 'fm1_led_key(BB686_BTN_LFO,bb686_page!=0u);' not in cdef(src,LED)[2]:
        raise SystemExit('STOP: LFO status LED not connected')
