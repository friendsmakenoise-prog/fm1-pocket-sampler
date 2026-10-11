"""Beta 6.8.5 / FM-1_982: immediate Bass-sequencer click/count-in LCD refresh.

The shared bb440_toggle_click()/bb440_cycle_countin() invoke bb431_seq_mark(),
which returns early unless bb430_page==BB430_PAGE_SEQ. The Bass sequencer
has its own BB65_PAGE_BASS_SEQ and misses their dirty LCD mask. Fix only
its two button call sites. Reuse the proven BB440_INFO_MASK LCD strip mask;
no changes to shared click, transport, DSP, LED scan, or sequencer timing.
"""
from __future__ import annotations
import beta684_bass_perf_led_patch as prev

BASE='FM-1_981'
PRODUCT='FM-1_982'
FEATURE='BASS SEQ STATUS REFRESH 982'
BUTTON='static void bb66_buttons(uint32_t p,uint32_t r,uint32_t now)'
LABELS=(*prev.prev.LABELS,'DR PAD NAV','FM CAPTION HIDDEN',
        'ALL SEQ SCREEN PARITY','BASS PERF LED MAP')

COUNT_OLD='if(!bb66_glo_long && !bb66_tools_open)bb440_cycle_countin();'
COUNT_NEW='''if(!bb66_glo_long && !bb66_tools_open){
            bb440_cycle_countin();
            /* Shared helper marks only legacy BB430_PAGE_SEQ. */
            bb903_mark((uint16_t)BB440_INFO_MASK);
        }'''
CLICK_OLD='if(p&(1u<<BB440_BTN_ARP)){bb440_toggle_click();return;}'
CLICK_NEW='''if(p&(1u<<BB440_BTN_ARP)){
        bb440_toggle_click();
        /* Directly refresh Bass status strips y=168..239 (+ top info). */
        bb903_mark((uint16_t)BB440_INFO_MASK);
        return;
    }'''


def patch(src:str)->str:
    prev.validate(src)
    if PRODUCT in src or FEATURE in src or src.count(BASE)<1:
        raise SystemExit('STOP: Beta685 wrong FM-1_981 baseline or duplicate patch')
    original=src
    a,b,button=prev.cdef(src,BUTTON)
    if button.count(COUNT_OLD)!=1 or button.count(CLICK_OLD)!=1:
        raise SystemExit('STOP: Beta685 Bass button click/count-in call sites changed')
    changed=button.replace(COUNT_OLD,COUNT_NEW,1).replace(CLICK_OLD,CLICK_NEW,1)
    if changed.replace(COUNT_NEW,COUNT_OLD,1).replace(CLICK_NEW,CLICK_OLD,1)!=button:
        raise SystemExit('STOP: Beta685 altered Bass button logic unexpectedly')
    src=src[:a]+changed+src[b:]
    a,_,_=prev.cdef(src,BUTTON)
    feature_decl='static const char BB685_STATUS_MARKER[] __attribute__((used))="'+FEATURE+'";\n'
    src=src[:a]+feature_decl+src[a:]
    for label in LABELS:
        old='"'+label+' 981"';new='"'+label+' 982"'
        if src.count(old)!=1 or new in src:
            raise SystemExit('STOP: Beta685 unexpected inherited feature stamp '+label)
        src=src.replace(old,new,1)
    n=src.count(BASE)
    src=src.replace(BASE,PRODUCT)
    if not n or src.count(PRODUCT)!=n or BASE in src:
        raise SystemExit('STOP: Beta685 identity promotion failed')
    # Independently reconstruct complete generated output from FM-1_981.
    # Only Bass button function, one used tag, and identity strings may differ.
    expected=prev.replace_function(original,BUTTON,changed,'authorised Bass status branch')
    a,_,_=prev.cdef(expected,BUTTON)
    expected=expected[:a]+feature_decl+expected[a:]
    for label in LABELS:
        expected=expected.replace('"'+label+' 981"','"'+label+' 982"',1)
    expected=expected.replace(BASE,PRODUCT)
    if src!=expected:raise SystemExit('STOP: Beta685 changed other source regions')
    validate(src)
    return src


def validate(src:str)->None:
    if BASE in src or PRODUCT not in src or src.count('"'+FEATURE+'"')!=1:
        raise SystemExit('STOP: Beta685 incorrect firmware identity or feature marker')
    for label in LABELS:
        if src.count('"'+label+' 982"')!=1:
            raise SystemExit('STOP: Beta685 inherited feature marker missing '+label)
    _,_,button=prev.cdef(src,BUTTON)
    if COUNT_OLD in button or CLICK_OLD in button or \
       button.count('bb903_mark((uint16_t)BB440_INFO_MASK);')!=2:
        raise SystemExit('STOP: Beta685 Bass status refresh not connected twice')
    for token in ('bb440_toggle_click();','bb440_cycle_countin();',
                  'if(bb66_tools_open)return;',
                  'if(p&(1u<<BB430_BTN_FX)){bb66_quantise();return;}'):
        if token not in button:
            raise SystemExit('STOP: Beta685 Bass controls changed '+token)
    for sig in (prev.BASS,prev.CTRL,prev.LED,prev.BTN,prev.SYNTH,prev.HOME):
        prev.cdef(src,sig)
    for sig in ('static void bb440_toggle_click(void)',
                'static void bb440_cycle_countin(void)',
                'static uint16_t bb431_seq_step_mask(uint32_t step)',
                'static void bb65_render_seq(uint16_t *px,uint32_t sy)',
                'static void bb65_tick(uint32_t tick)',
                'static void bb65_note_on(uint32_t physical)',
                'static void bb64_input_scan(void)'):
        prev.cdef(src,sig)
