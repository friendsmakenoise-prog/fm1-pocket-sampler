"""FM-1_981 -- Bass MONO/ARP performance panel and page-aware LED indications.

Patch only selected UI/encoder/button/render functions of known-good FM-1_980.
No DSP, voice generator, timing, USB, LED scan/dwell, or sample-bank changes.
"""
from __future__ import annotations
import re
import beta683_seq_parity_patch as prev

BASE='FM-1_980'
PRODUCT='FM-1_981'
MARKER='BASS PERF LED MAP 981'
BASS='static void bb65_render(uint16_t *px,uint32_t sy)'
CTRL='static void bb65_controls(void)'
BTN='static void bb430_handle_buttons(uint32_t notes)'
LED='static void bb430_set_leds(void)'
SYNTH='static void bb430_render_synth(uint16_t *px,uint32_t sy)'
HOME='static __attribute__((noinline,used)) void bb430_go_home(uint32_t notes)'


def cdef(src,sig):
    """Find a single *definition*, permitting a single C forward prototype."""
    pat=r'(?m)^[ \t]*'+re.escape(sig)+r'\s*\{'
    ms=list(re.finditer(pat,src))
    if len(ms)!=1:raise SystemExit(f'STOP: Beta684 expected one definition {sig}, got {len(ms)}')
    start=src.index(sig,ms[0].start());opening=src.index('{',ms[0].start())
    depth=1;pos=opening+1
    while pos<len(src) and depth:
        if src[pos]=='{':depth+=1
        elif src[pos]=='}':depth-=1
        pos+=1
    if depth:raise SystemExit('STOP: Beta684 unbalanced '+sig)
    return start,pos,src[start:pos]


def replace_function(src,sig,fn,why):
    a,b,old=cdef(src,sig)
    if not fn.startswith(sig):raise SystemExit('STOP: Beta684 invalid replacement '+why)
    return src[:a]+fn+src[b:]


def edit_once(fn,old,new,why):
    n=fn.count(old)
    if n!=1:raise SystemExit(f'STOP: Beta684 {why} expected once, got {n}')
    return fn.replace(old,new,1)

PERF_RENDER='''/* Bass performance overlay: no new voices and no note/DSP code. */
static void bb684_render_perf(uint16_t *px,uint32_t sy)
{
    char bpm[4],lev[4],gate[4];
    bb40_num3(bpm,bb430_bpm);
    bb40_num3(lev,bb65_level);bb40_num3(gate,bb65_gate);
    bb903_rect(px,sy,0,0,240,5,BB_GREEN);
    bb903_text(px,sy,8,9,"BASS PERF",BB_GREEN,2);
    bb903_text(px,sy,159,12,bb65_arp?"ARP":"MONO",BB_CYAN,1);
    bb903_text(px,sy,8,48,"MODE",BB_DIM,1);
    bb903_text(px,sy,70,46,bb65_arp?"ARP":"MONO",BB_WHITE,2);
    if(bb65_arp){
        bb903_text(px,sy,8,88,"DIRECTION",BB_DIM,1);
        bb903_text(px,sy,105,88,bb65_arp==1u?"UP":"DOWN",BB_GREEN,1);
        bb903_text(px,sy,8,111,"RATE",BB_DIM,1);
        bb903_text(px,sy,105,111,bb65_arp_rate==0u?"1/32":
                   (bb65_arp_rate==1u?"1/16":"1/8"),BB_GREEN,1);
    }else{
        bb903_text(px,sy,8,88,"KEYBOARD",BB_DIM,1);
        bb903_text(px,sy,105,88,"MONOPHONIC",BB_GREEN,1);
        bb903_text(px,sy,8,111,"BPM",BB_DIM,1);
        bb903_text(px,sy,105,111,bpm,BB_WHITE,1);
    }
    bb903_text(px,sy,8,135,"SEQ GATE",BB_DIM,1);
    bb903_text(px,sy,105,135,gate,BB_WHITE,1);
    bb903_text(px,sy,8,158,"LEVEL",BB_DIM,1);
    bb903_text(px,sy,105,158,lev,BB_WHITE,1);
    bb903_text(px,sy,8,184,"ALG MODE",BB_CYAN,1);
    bb903_text(px,sy,99,184,bb65_arp?"PRE DIRECTION":"PRE --",BB_CYAN,1);
    bb903_text(px,sy,8,205,bb65_arp?
               "K1 VOL K2 GATE K3 RATE":"K1 VOL K2 GATE K3 BPM",BB_WHITE,1);
    bb903_text(px,sy,8,222,"K4 GAIN   ARP BACK   SEQ PATTERN",BB_DIM,1);
}'''

STATE_OLD='static uint8_t bb65_preset,bb65_level=75u,bb65_muted,bb65_record;'
STATE_NEW=STATE_OLD+'\n/* Main-page ARP key opens the shared-style Bass performance panel. */\nstatic uint8_t bb684_perf_open;\nstatic uint8_t bb684_last_direction=1u;'

OLD_CONTROLS='''        if(pre){v=(int32_t)bb65_preset+pre;while(v<0)v+=6;bb65_preset=(uint8_t)(v%6);bb430_mark_page();}
        if(alg){v=(int32_t)bb65_arp+alg;while(v<0)v+=3;bb65_arp=(uint8_t)(v%3);bb65_local_active=0u;bb65_stop_note();bb430_mark_page();}
        if(k1){v=(int32_t)bb65_level+k1*2;if(v<0)v=0;if(v>100)v=100;bb65_level=(uint8_t)v;bb430_mark_page();}
        if(k2){v=(int32_t)bb65_gate+k2*5;if(v<10)v=10;if(v>100)v=100;bb65_gate=(uint8_t)v;bb430_mark_page();}
        if(k3){v=(int32_t)bb65_arp_rate+k3;while(v<0)v+=3;bb65_arp_rate=(uint8_t)(v%3);bb430_mark_page();}
        if(k4){v=(int32_t)bb65_boost+k4;if(v<0)v=0;if(v>3)v=3;bb65_boost=(uint8_t)v;bb430_mark_page();}'''
NEW_CONTROLS='''        if(bb684_perf_open){
            /* Mode and direction are independent of the selected sound. */
            if(alg){
                if(bb65_arp){bb684_last_direction=bb65_arp;bb65_arp=0u;}
                else bb65_arp=bb684_last_direction;
                bb65_local_active=0u;bb65_stop_note();bb430_mark_page();
            }
            if(pre && bb65_arp){
                bb65_arp=bb65_arp==1u?2u:1u;
                bb684_last_direction=bb65_arp;
                bb65_local_active=0u;bb430_mark_page();
            }
            if(k1){v=(int32_t)bb65_level+k1*2;if(v<0)v=0;if(v>100)v=100;bb65_level=(uint8_t)v;bb430_mark_page();}
            if(k2){v=(int32_t)bb65_gate+k2*5;if(v<10)v=10;if(v>100)v=100;bb65_gate=(uint8_t)v;bb430_mark_page();}
            if(k3){
                if(bb65_arp){v=(int32_t)bb65_arp_rate+k3;while(v<0)v+=3;bb65_arp_rate=(uint8_t)(v%3);}
                else {v=(int32_t)bb430_bpm+k3;if(v<40)v=40;if(v>240)v=240;bb430_bpm=(uint16_t)v;}
                bb430_mark_page();
            }
            if(k4){v=(int32_t)bb65_boost+k4;if(v<0)v=0;if(v>3)v=3;bb65_boost=(uint8_t)v;bb430_mark_page();}
        }else{
            /* Main Bass page browses the bank and adjusts output only. */
            if(pre){v=(int32_t)bb65_preset+pre;while(v<0)v+=6;bb65_preset=(uint8_t)(v%6);bb430_mark_page();}
            if(k1){v=(int32_t)bb65_level+k1*2;if(v<0)v=0;if(v>100)v=100;bb65_level=(uint8_t)v;bb430_mark_page();}
            if(k4){v=(int32_t)bb65_boost+k4;if(v<0)v=0;if(v>3)v=3;bb65_boost=(uint8_t)v;bb430_mark_page();}
        }'''

BUTTON_ADD='''        if(bb430_page==BB65_PAGE_BASS && (p&(1u<<BB440_BTN_ARP))){
            fm1_in.pressed&=~(1u<<BB440_BTN_ARP);
            bb684_perf_open^=1u;bb430_mark_page();return;
        }
'''


def patch(src):
    prev.validate(src)
    if MARKER in src or PRODUCT in src or src.count(BASE)<1:
        raise SystemExit('STOP: Beta684 wrong baseline or duplicate patch')
    original=src
    if src.count(STATE_OLD)!=1:raise SystemExit('STOP: Beta684 Bass state anchor unexpected')
    src=src.replace(STATE_OLD,STATE_NEW,1)
    # One legacy on-screen engineering message; do not remove the still-needed
    # Beta4.7.1 retrigger algorithm or its link-time feature marker.
    a,b,synth=cdef(src,SYNTH)
    synth=edit_once(synth,'"2-VOICE RETRIGGER 4.7.1"','"FM SYNTH"','historical synth caption')
    src=replace_function(src,SYNTH,synth,'Synth caption')
    a,b,bass=cdef(src,BASS)
    bass=edit_once(bass,'{\n','{\n    if(bb684_perf_open){bb684_render_perf(px,sy);return;}\n', 'Bass panel render dispatch')
    bass=edit_once(bass,'"PRE PRESET / ALG ARP TYPE"','"PRE PRESET / ARP EDIT"','main-page ARP legend')
    bass=edit_once(bass,'"K1 VOL K2 GATE K3 RATE K4 GAIN"','"K1 VOL K4 GAIN  SEQ PATTERN"','main-page knob legend')
    src=src[:a]+'static const char BB684_FEATURE_MARKER[] __attribute__((used))="'+MARKER+'";\n'+PERF_RENDER+'\n'+bass+src[b:]
    a,b,ctl=cdef(src,CTRL)
    ctl=edit_once(ctl,OLD_CONTROLS,NEW_CONTROLS,'Bass encoder mode routing')
    src=replace_function(src,CTRL,ctl,'Bass controls')
    a,b,btn=cdef(src,BTN)
    anchor='''    if (bb430_page==BB65_PAGE_BASS || bb430_page==BB65_PAGE_BASS_SEQ){
        if(p&(1u<<BB430_BTN_SEQ)){bb430_open_seq(notes);return;}'''
    btn=edit_once(btn,anchor,
        '''    if (bb430_page==BB65_PAGE_BASS || bb430_page==BB65_PAGE_BASS_SEQ){
'''+BUTTON_ADD+'''        if(p&(1u<<BB430_BTN_SEQ)){bb430_open_seq(notes);return;}''',
        'Bass ARP button dispatch')
    src=replace_function(src,BTN,btn,'Bass button')
    a,b,home=cdef(src,HOME)
    home=edit_once(home,'bb65_stop_note();bb65_held=0u;bb65_prev_held=notes;',
        'bb684_perf_open=0u;bb65_stop_note();bb65_held=0u;bb65_prev_held=notes;',
        'close Bass panel on Home')
    src=replace_function(src,HOME,home,'Home navigation')
    a,b,led=cdef(src,LED)
    edits=[
        ('fm1_led_key(BB430_BTN_SEQ,bb430_page==BB430_PAGE_SEQ);',
         'fm1_led_key(BB430_BTN_SEQ,bb430_page==BB430_PAGE_SEQ || bb430_page==BB65_PAGE_BASS_SEQ);'),
        ('''fm1_led_key(BB430_BTN_REC,bb430_page==BB430_PAGE_SEQ &&
        (bb440_rec_mode!=BB440_REC_OFF || bb440_recording_active));''',
         '''fm1_led_key(BB430_BTN_REC,(bb430_page==BB430_PAGE_SEQ &&
        (bb440_rec_mode!=BB440_REC_OFF || bb440_recording_active)) ||
        (bb430_page==BB65_PAGE_BASS_SEQ &&
        (bb66_mode!=BB66_OFF || bb66_recording || bb66_countin_armed)));'''),
        ('''fm1_led_key(BB430_BTN_SEL,bb430_page==BB430_PAGE_HOME ||
        (bb430_page==BB430_PAGE_SEQ && (bb440_tools_open || bb440_sel_tracking || bb440_undo_valid)));''',
         '''fm1_led_key(BB430_BTN_SEL,bb430_page==BB430_PAGE_HOME ||
        (bb430_page==BB430_PAGE_SEQ && (bb440_tools_open || bb440_sel_tracking || bb440_undo_valid)) ||
        (bb430_page==BB65_PAGE_BASS_SEQ && (bb66_tools_open || bb66_sel_tracking || bb66_undo_good)));'''),
        ('''(bb430_page==BB430_PAGE_SYNTH && bb49_perf_open));''',
         '''(bb430_page==BB430_PAGE_SYNTH && bb49_perf_open) ||
        (bb430_page==BB65_PAGE_BASS && bb684_perf_open));'''),
        ('''fm1_led_key(BB440_BTN_GLO,bb430_page==BB430_PAGE_SEQ &&
        (bb440_tools_open || bb440_countin_bars!=BB440_COUNT_OFF));''',
         '''fm1_led_key(BB440_BTN_GLO,(bb430_page==BB430_PAGE_SEQ &&
        (bb440_tools_open || bb440_countin_bars!=BB440_COUNT_OFF)) ||
        (bb430_page==BB65_PAGE_BASS_SEQ &&
        (bb66_tools_open || bb440_countin_bars!=BB440_COUNT_OFF)));'''),
        ('''fm1_led_key(BB40_BTN_OCT_DOWN,bb430_page==BB430_PAGE_SEQ &&
        bb440_rec_timing!=BB440_TIMING_QNTZ);''',
         '''fm1_led_key(BB40_BTN_OCT_DOWN,(bb430_page==BB430_PAGE_SEQ &&
        bb440_rec_timing!=BB440_TIMING_QNTZ) ||
        (bb430_page==BB65_PAGE_BASS_SEQ && bb66_timing!=BB440_TIMING_QNTZ));'''),
        ('''fm1_led_key(FM1_BTN_OCT_UP,bb430_page==BB430_PAGE_SEQ &&
        (bb430_seq_track==BB430_TRACK_DR ? bb52_mute[bb52_selected_pad] : bb440_seq_mute[bb430_seq_track]));''',
         '''fm1_led_key(FM1_BTN_OCT_UP,(bb430_page==BB430_PAGE_SEQ &&
        (bb430_seq_track==BB430_TRACK_DR ? bb52_mute[bb52_selected_pad] : bb440_seq_mute[bb430_seq_track])) ||
        (bb430_page==BB65_PAGE_BASS_SEQ && !bb65_seq_enabled));'''),
        ('''for(k=0u;k<5u;k++)fm1_led_key(14u+mute_keys[k],bb53_mute[k]);''',
         '''for(k=0u;k<5u;k++)fm1_led_key(14u+mute_keys[k],bb53_mute[k]);
        fm1_led_key(14u+9u,bb65_muted); /* sixth Mixer bus: Bass */'''),
    ]
    for old,new in edits:led=edit_once(led,old,new,'stateful LED mapping')
    # The FX control is a momentary quantise action; no false latched LED.
    if led.count('fm1_led_key(BB430_BTN_FX,0u);')!=1:
        raise SystemExit('STOP: Beta684 FX momentary indicator altered')
    src=replace_function(src,LED,led,'LED status map')
    # Protect all inherited page/voice markers; promote only feature strings.
    labels=(*prev.LABELS,'DR PAD NAV','FM CAPTION HIDDEN','ALL SEQ SCREEN PARITY')
    for label in labels:
        old='"'+label+' 980"';new='"'+label+' 981"'
        if src.count(old)!=1 or new in src:
            raise SystemExit('STOP: Beta684 expected inherited marker '+label)
        src=src.replace(old,new,1)
    n=src.count(BASE);src=src.replace(BASE,PRODUCT)
    if not n or src.count(PRODUCT)!=n or BASE in src:
        raise SystemExit('STOP: Beta684 product identity mismatch')
    # Reconstruct the *complete* output from the original: replace only six
    # authorised functions, add exactly one helper/marker and one Bass state,
    # and promote the known identity labels. Every other byte is protected.
    expected=original.replace(STATE_OLD,STATE_NEW,1)
    for sig in (SYNTH,BASS,CTRL,BTN,HOME,LED):
        newfn=cdef(src,sig)[2]
        expected=replace_function(expected,sig,newfn,'scope verification')
    before=cdef(expected,BASS)[0]
    prefix='static const char BB684_FEATURE_MARKER[] __attribute__((used))="'+MARKER+'";\n'+PERF_RENDER+'\n'
    expected=expected[:before]+prefix+expected[before:]
    for label in labels:
        expected=expected.replace('"'+label+' 980"','"'+label+' 981"',1)
    expected=expected.replace(BASE,PRODUCT)
    if expected!=src:
        raise SystemExit('STOP: Beta684 modified source outside authorised UI/LED scope')
    validate(src)
    return src


def validate(src):
    if BASE in src or src.count('"'+MARKER+'"')!=1 or PRODUCT not in src:
        raise SystemExit('STOP: Beta684 wrong identity/marker')
    for label in (*prev.LABELS,'DR PAD NAV','FM CAPTION HIDDEN','ALL SEQ SCREEN PARITY'):
        if src.count('"'+label+' 981"')!=1:raise SystemExit('STOP: Beta684 lost inherited marker '+label)
    for sig in (BASS,CTRL,BTN,LED,SYNTH,HOME):cdef(src,sig)
    _,_,led=cdef(src,LED)
    _,_,btn=cdef(src,BTN)
    _,_,ctl=cdef(src,CTRL)
    _,_,bass=cdef(src,BASS)
    for x in ('BB65_PAGE_BASS_SEQ','bb66_mode!=BB66_OFF','bb66_sel_tracking',
       'bb66_timing!=BB440_TIMING_QNTZ','!bb65_seq_enabled','14u+9u,bb65_muted',
       'bb684_perf_open','bb49_perf_open'):
        if x not in led:raise SystemExit('STOP: Beta684 missing LED route '+x)
    if 'bb684_perf_open^=1u' not in btn or 'if(bb684_perf_open)' not in bass:
        raise SystemExit('STOP: Beta684 Bass panel not wired')
    if 'bb684_last_direction' not in ctl or 'bb65_preset+pre' not in ctl:
        raise SystemExit('STOP: Beta684 preset/performance mode decoupling absent')
    _,_,synth=cdef(src,SYNTH)
    if '"2-VOICE RETRIGGER 4.7.1"' in synth or '"FM SYNTH"' not in synth:
        raise SystemExit('STOP: Beta684 legacy synth display still visible')
    if '"FM RETRIGGER 9471"' not in src:
        raise SystemExit('STOP: Beta684 historical retrigger code marker removed')
    for sig in ('static void bb64_input_scan(void)',
                'static __attribute__((noinline,used)) void bb_audio_service(void)',
                'static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)'):
        cdef(src,sig)
