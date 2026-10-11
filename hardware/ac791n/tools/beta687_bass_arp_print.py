"""Beta6.8.7 / FM-1_984: Synth-style independent Bass ARP print lane.

This is the FULL replacement for the prior uninstalled Beta687 step-print patch.
Parent = unmodified Beta686 FM-1_983. Generated notes are recorded into a
bounded 96-PPQN tick event array (not quantised to Bass step cells).
Normal Bass MONO key-press/release recording and gates remain unchanged.
"""
from __future__ import annotations
import beta686_shared_lfo as prev
from beta684_bass_perf_led_patch import cdef,replace_function,edit_once

BASE='FM-1_983'
PRODUCT='FM-1_984'
FEATURE='BASS ARP TICK PRINT 984'
INPUT='static void bb65_input(uint32_t notes)'
TICK='static void bb65_tick(uint32_t tick)'
SNAP='static void bb66_snapshot(void)'
RESTORE='static void bb66_restore(void)'
CLEAR='static void bb66_clear(void)'
RESIZE='static void bb66_half_double(uint32_t tool)'
BUTTONS='static void bb66_buttons(uint32_t p,uint32_t r,uint32_t now)'
RENDER='static void bb65_render_seq(uint16_t *px,uint32_t sy)'
RECORD='static void bb66_record_key(uint32_t key)'

# Placed before bb66_snapshot; bb66_period, bb66_nearest are already defined.
# Exactly one event per tick, like Synth BB49: 256 events, tick + key + gate.
# Per-note mono Bass still uses its existing bb66_gate[] percent array.
ARP_LANE=r'''/* Beta 6.8.7: dedicated Bass ARP 96-PPQN event lane, Synth-style. */
#define BB687_CAP 256u
static const char BB687_PRINT_MARKER[] __attribute__((used))="BASS ARP TICK PRINT 984";
typedef struct {uint16_t tick;uint8_t key,gate;} bb687_event_t;
static bb687_event_t bb687_ev[BB687_CAP],bb687_undo[BB687_CAP];
static uint16_t bb687_count,bb687_undo_count;
static void bb687_capture(void)
{
    uint32_t i;
    bb687_undo_count=bb687_count;
    for(i=0u;i<bb687_count;i++)bb687_undo[i]=bb687_ev[i];
}
static void bb687_restore(void)
{
    uint32_t i;
    bb687_count=bb687_undo_count;
    for(i=0u;i<bb687_count;i++)bb687_ev[i]=bb687_undo[i];
}
static void bb687_clear(void){bb687_count=0u;}
/* Clear ARP events belonging to the currently selected visible step, too. */
static void bb687_clear_step(uint32_t step)
{
    uint32_t i,j=0u,grid=bb440_grid_ticks(bb66_grid);
    if(!grid || !bb65_length)return;
    /* Same visual cell mapping as the LCD's orange ARP event marks. */
    for(i=0u;i<bb687_count;i++){
        uint32_t cell=(((uint32_t)bb687_ev[i].tick+grid/2u)/grid)%bb65_length;
        if(cell!=step)bb687_ev[j++]=bb687_ev[i];
    }
    bb687_count=(uint16_t)j;
}
/* Half removes events beyond the shorter phrase; double clones exactly one
 * phrase into the second half. The caller rejects over-capacity double. */
static void bb687_resize(uint32_t oldper,uint32_t newper,uint32_t doubling)
{
    uint32_t i,j=0u,oldcount=bb687_count;
    if(!newper)return;
    if(doubling){
        if(oldcount>BB687_CAP/2u)return;
        for(i=0u;i<oldcount;i++){
            bb687_ev[oldcount+i]=bb687_ev[i];
            bb687_ev[oldcount+i].tick=(uint16_t)((uint32_t)bb687_ev[i].tick+oldper);
        }
        bb687_count=(uint16_t)(oldcount*2u);
    }else{
        for(i=0u;i<oldcount;i++)
            if((uint32_t)bb687_ev[i].tick<newper)bb687_ev[j++]=bb687_ev[i];
        bb687_count=(uint16_t)j;
    }
}
static void bb687_print_note(uint32_t key,uint32_t tick,uint32_t rate)
{
    uint32_t i,per,local,duration,grid,cell;
    if(!bb430_seq_running || !bb66_recording || key>=27u)return;
    per=bb66_period();if(!per)return;
    local=tick%per;
    duration=(rate*(uint32_t)bb65_gate+50u)/100u;
    if(!duration)duration=1u;
    if(duration>255u)duration=255u;
    for(i=0u;i<bb687_count;i++)if(bb687_ev[i].tick==local)break;
    if(i>=BB687_CAP)return;
    if(i==bb687_count)bb687_count++;
    bb687_ev[i].tick=(uint16_t)local;
    bb687_ev[i].key=(uint8_t)key;
    bb687_ev[i].gate=(uint8_t)duration;
    /* Only mark affected LCD grid strip, not a costly full-page redraw. */
    grid=bb440_grid_ticks(bb66_grid);
    if(bb430_page==BB65_PAGE_BASS_SEQ && grid && bb65_length){
        cell=((local+grid/2u)/grid)%bb65_length;
        bb903_mark((uint16_t)(bb431_seq_step_mask(cell)|BB440_INFO_MASK));
    }
}
/* True if the tick lane played something. Mono voice ownership is exclusive.
 * Recorded ARP works even when performance ARP has subsequently been disabled. */
static uint32_t bb687_play_tick(uint32_t tick)
{
    uint32_t i,per=bb66_period(),local,key=BB65_NONE,duration=0u;
    if(!per || !bb65_seq_enabled)return 0u;
    local=tick%per;
    for(i=0u;i<bb687_count;i++)if(bb687_ev[i].tick==local){
        key=(uint32_t)bb687_ev[i].key;
        duration=(uint32_t)bb687_ev[i].gate;
    }
    if(key>=27u)return 0u;
    bb65_note_on(key);
    bb65_seq_note=(uint8_t)key;
    bb65_off_tick=tick+(duration?duration:1u);
    return 1u;
}
'''

OLD_INPUT='''    if(bb430_page==BB65_PAGE_BASS_SEQ)
        for(k=0u;k<27u;k++)if(release&(1u<<k))bb66_key_released(k);
    if(bb65_arp && bb430_page!=BB65_PAGE_BASS_SEQ){
        if(!notes && bb65_seq_note==BB65_NONE)bb65_stop_note();
        return;
    }'''
NEW_INPUT='''    if(bb430_page==BB65_PAGE_BASS_SEQ && !bb65_arp)
        for(k=0u;k<27u;k++)if(release&(1u<<k))bb66_key_released(k);
    if(bb65_arp){
        /* WAIT: start on chord, but print the clock-generated note, never
         * the physical first note. Do not record MONO key presses in ARP. */
        if(bb430_page==BB65_PAGE_BASS_SEQ && !bb430_seq_running &&
           !bb440_countin_active && bb66_mode==BB66_WAIT && press){
            bb66_mode=BB66_REC;bb66_begin_take();
        }
        if(!notes && bb65_seq_note==BB65_NONE)bb65_stop_note();
        return;
    }'''
TRANSITION='''    if(bb66_recording && bb66_mode==BB66_REC && tick &&
       (tick%bb66_period())==0u){bb66_mode=BB66_OVR;bb66_mark();}'''
OLD_ARP='''                bb65_note_on(key);bb65_seq_note=(uint8_t)key;
                bb65_off_tick=tick+((rate*(uint32_t)bb65_gate/100u)?
                                      rate*(uint32_t)bb65_gate/100u:1u);'''
NEW_ARP=OLD_ARP+'''
                bb687_print_note(key,tick,rate);'''
OLD_SEQ='''    per=bb66_period();if(!per)return;
    local=tick%per;grid=bb440_grid_ticks(bb66_grid);
    for(s=0u;s<(uint32_t)bb65_length;s++){'''
NEW_SEQ='''    per=bb66_period();if(!per)return;
    /* Same precedence as FM: live held ARP > printed ARP > mono steps. */
    if(bb687_play_tick(tick))return;
    local=tick%per;grid=bb440_grid_ticks(bb66_grid);
    for(s=0u;s<(uint32_t)bb65_length;s++){'''
LABELS=(*prev.prev.LABELS,'BASS SEQ STATUS REFRESH','DUAL SHARED LFO VOLUME ROUTING')

def patch(src:str)->str:
    prev.validate(src)
    if PRODUCT in src or FEATURE in src or src.count(BASE)<1:
        raise SystemExit('STOP: Beta687 requires unmodified Beta686 FM-1_983 source')
    original=src
    a,_,snap=cdef(src,SNAP)
    src=src[:a]+ARP_LANE+'\n'+src[a:]
    # Capture/restore print events together with the mono Bass step metadata.
    a,b,fn=cdef(src,SNAP)
    fn=edit_once(fn,'    bb66_undo_good=1u;','    bb687_capture();\n    bb66_undo_good=1u;','snapshot printed event lane')
    src=replace_function(src,SNAP,fn,'snapshot print+step')
    a,b,fn=cdef(src,RESTORE)
    fn=edit_once(fn,'    bb66_undo_good=0u;bb66_mark();','    bb687_restore();\n    bb66_undo_good=0u;bb66_mark();','restore print+step')
    src=replace_function(src,RESTORE,fn,'restore print+step')
    a,b,fn=cdef(src,CLEAR)
    fn=edit_once(fn,'    bb66_rec_step=BB65_NONE;','    bb66_rec_step=BB65_NONE;\n    bb687_clear();','clear printed event lane')
    src=replace_function(src,CLEAR,fn,'clear print+step')
    a,b,fn=cdef(src,RESIZE)
    fn=edit_once(fn,'        if(len>32u)return;',
                 '        if(len>32u || bb687_count>BB687_CAP/2u)return;',
                 'double refuses event overflow')
    fn=edit_once(fn,'    if(bb65_edit_step>=bb65_length)bb65_edit_step=0u;',
                 '    bb687_resize(oldper,bb66_period(),tool==BB66_DOUBLE);\n'
                 '    if(bb65_edit_step>=bb65_length)bb65_edit_step=0u;',
                 'resize print with steps')
    src=replace_function(src,RESIZE,fn,'resize print+step')
    a,b,fn=cdef(src,BUTTONS)
    fn=edit_once(fn,'                bb66_snapshot();bb65_pattern[bb65_edit_step]=BB65_NONE;',
                 '                bb66_snapshot();bb687_clear_step(bb65_edit_step);\n'
                 '                bb65_pattern[bb65_edit_step]=BB65_NONE;',
                 'SEL clear covers printed ARP')
    src=replace_function(src,BUTTONS,fn,'clear selected arp step')
    a,b,fn=cdef(src,INPUT)
    fn=edit_once(fn,OLD_INPUT,NEW_INPUT,'physical vs generated ARP recording')
    src=replace_function(src,INPUT,fn,'Bass input routing')
    a,b,fn=cdef(src,TICK)
    if fn.count(TRANSITION)!=1 or fn.count(OLD_ARP)!=1 or fn.count(OLD_SEQ)!=1 or fn.count('    if(bb65_arp && bb65_held){')!=1:
        raise SystemExit('STOP: inherited Bass clock routing changed')
    fn=fn.replace(TRANSITION,'',1)
    fn=edit_once(fn,'    if(bb65_arp && bb65_held){',
                 TRANSITION+'\n    if(bb65_arp && bb65_held){',
                 'REC to OVR before live ARP early return')
    fn=edit_once(fn,OLD_ARP,NEW_ARP,'capture played ARP output')
    fn=edit_once(fn,OLD_SEQ,NEW_SEQ,'play standalone printed ARP notes')
    src=replace_function(src,TICK,fn,'tick-accurate Bass ARP lane')
    # Renderer maps printed notes onto nearest visible step cells; important
    # because event timing is *not* quantised to that 64-step grid.
    a,b,fn=cdef(src,RENDER)
    fn=edit_once(fn,'    uint32_t r,c,s,x,y,playing=bb430_seq_running;',
          '    uint32_t r,c,s,x,y,playing=bb430_seq_running;\n'
          '    uint32_t ai,grid=bb440_grid_ticks(bb66_grid);\n'
          '    uint8_t arp_cells[BB65_STEPS]={0};\n'
          '    char arpcount[4];', 'local ARP display cache')
    fn=edit_once(fn,'    bb40_num3(bpm,bb430_bpm);bb40_num3(len,bb65_length);',
          '    if(grid && bb65_length)for(ai=0u;ai<bb687_count;ai++){\n'
          '        uint32_t slot=(((uint32_t)bb687_ev[ai].tick+grid/2u)/grid)%bb65_length;\n'
          '        arp_cells[slot]=1u;\n'
          '    }\n'
          '    bb40_num3(arpcount,bb687_count);\n'
          '    bb40_num3(bpm,bb430_bpm);bb40_num3(len,bb65_length);',
          'show tick-lane data on step page')
    fn=edit_once(fn,'        if(s==bb65_edit_step){bb903_rect(px,sy,x,y,11,1,BB_CYAN);',
          '        if(arp_cells[s])bb903_rect(px,sy,x+3u,y+6u,5u,5u,BB40_ORANGE);\n'
          '        if(s==bb65_edit_step){bb903_rect(px,sy,x,y,11,1,BB_CYAN);',
          'orange ARP event markers')
    fn=edit_once(fn,'        bb903_text(px,sy,151,174,bb65_seq_enabled?"LIVE":"MUTE",\n                   bb65_seq_enabled?BB_GREEN:BB_RED,1);',
          '        bb903_text(px,sy,151,174,bb65_seq_enabled?"LIVE":"MUTE",\n                   bb65_seq_enabled?BB_GREEN:BB_RED,1);\n'
          '        bb903_text(px,sy,192,174,"ARP",BB_DIM,1);\n'
          '        bb903_text(px,sy,211,174,arpcount,BB_YELLOW,1);',
          'ARP count beside LIVE state')
    src=replace_function(src,RENDER,fn,'print indicators on Bass step grid')
    for label in LABELS:
        old='"'+label+' 983"';new='"'+label+' 984"'
        if src.count(old)!=1 or new in src:
            raise SystemExit('STOP: inherited feature stamp mismatch '+label)
        src=src.replace(old,new,1)
    n=src.count(BASE)
    if not n:raise SystemExit('STOP: no inherited FM-1_983 identity')
    src=src.replace(BASE,PRODUCT)
    if src.count(PRODUCT)!=n or BASE in src:
        raise SystemExit('STOP: unsafe 984 identity promotion')
    validate(src)
    # Explicitly assert that the proven MONO press/release note lengths, FM
    # transport, LFO/audio render and HAL scanner were not changed.
    for sig in (RECORD,'static void bb66_key_released(uint32_t key)',
                'static void bb66_record_key(uint32_t key)',
                prev.BUTTON,prev.LOOP,prev.LED,prev.AUDIO,
                'static void bb64_input_scan(void)',
                'static void bb686_lfo_block(void)'):
        if cdef(original,sig)[2]!=cdef(src,sig)[2]:
            raise SystemExit('STOP: independent runtime changed '+sig)
    return src


def validate(src:str)->None:
    if BASE in src or src.count('"'+FEATURE+'"')!=1 or PRODUCT not in src:
        raise SystemExit('STOP: Beta687 identity or print marker invalid')
    for label in LABELS:
        if src.count('"'+label+' 984"')!=1:
            raise SystemExit('STOP: inherited feature marker '+label)
    _,_,snap=cdef(src,SNAP);_,_,restore=cdef(src,RESTORE)
    _,_,clear=cdef(src,CLEAR);_,_,resize=cdef(src,RESIZE)
    _,_,tick=cdef(src,TICK);_,_,inp=cdef(src,INPUT)
    _,_,buttons=cdef(src,BUTTONS);_,_,render=cdef(src,RENDER)
    required={
       SNAP:'bb687_capture();',RESTORE:'bb687_restore();',
       CLEAR:'bb687_clear();',RESIZE:'bb687_resize(oldper,bb66_period(),tool==BB66_DOUBLE);',
       BUTTONS:'bb687_clear_step(bb65_edit_step);',
       TICK:'bb687_print_note(key,tick,rate);',
       RENDER:'arp_cells[s]'
    }
    for sig,fragment in required.items():
        if fragment not in cdef(src,sig)[2]:raise SystemExit('STOP: missing '+sig+' '+fragment)
    if tick.index(TRANSITION)>tick.index('    if(bb65_arp && bb65_held){'):
        raise SystemExit('STOP: REC->OVR after ARP return')
    if 'bb687_play_tick(tick)' not in tick or NEW_INPUT not in inp:
        raise SystemExit('STOP: printed ARP playback or WAIT unavailable')
    if 'bb66_record_key(k);' not in inp or 'bb66_key_released(k);' not in inp:
        raise SystemExit('STOP: mono held note length recorder removed')
    if 'bb687_count>BB687_CAP/2u' not in resize:
        raise SystemExit('STOP: doubling beyond bounded event capacity')
    if 'bb687_clear_step' not in buttons or 'bb687_count' not in render:
        raise SystemExit('STOP: visible printed event edit unavailable')
