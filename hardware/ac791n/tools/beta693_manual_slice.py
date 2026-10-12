"""FM-1 Beta 6.9.3: better manual slicing feedback, insert/merge, foreground-safe UI.

Patch AFTER every Beta691 inherited source guard has completed. Source-only:
no MSFA, sampler mixer, seq timing, stock flash, UBOOT or sample data edits.
"""
from __future__ import annotations

BASE='FM-1_988'
PRODUCT='FM-1_990'
FEATURE='MANUAL SLICE FEEDBACK INSERT MERGE 990'
FUNCTIONS={
    'manual_key':'static void bb40_manual_key(uint32_t key)',
    'manual_toggle':'static void bb40_manual_toggle(void)',
    'chop_keys':'static void bb40_chop_keys(uint32_t notes)',
    'buttons':'static void bb430_handle_buttons(uint32_t notes)',
    'wave':'static void bb903_render_wave(uint16_t *px, uint32_t sy)',
    'render_edit':'static void bb903_render_edit(uint16_t *px, uint32_t sy)',
    'ui_service':'static __attribute__((noinline,used)) void bb903_ui_service(uint32_t notes)',
}


def span(src:str,sig:str)->tuple[int,int,str]:
    start=src.find(sig)
    if start<0 or src.find(sig,start+1)>=0:raise ValueError('STOP: ambiguous missing function '+sig)
    opening=src.find('{',start+len(sig))
    if opening<0:raise ValueError('STOP: no function brace '+sig)
    depth=0
    for pos in range(opening,len(src)):
        if src[pos]=='{':depth+=1
        elif src[pos]=='}':
            depth-=1
            if depth==0:return start,pos+1,src[start:pos+1]
    raise ValueError('STOP: unterminated function '+sig)


def replace_fn(src:str,sig:str,new:str)->str:
    a,b,old=span(src,sig)
    if old==new:raise ValueError('STOP: no effect editing '+sig)
    return src[:a]+new+src[b:]


def once(s:str,old:str,new:str,label:str)->str:
    n=s.count(old)
    if n!=1:raise ValueError(f'STOP: {label} anchor count {n}')
    return s.replace(old,new,1)

STATE=r'''/* Beta693: fast manual marker state lives in foreground, not audio IRQ. */
static const char BB693_MARKER[] __attribute__((used))="MANUAL SLICE FEEDBACK INSERT MERGE 990";
static uint8_t bb693_wave_dirty,bb693_status_dirty;
static uint32_t bb693_last_playhead_px=0xFFFFFFFFu,bb693_last_ui_tick;
/* 0=no pending key, 1=OCT-, 2=OCT+. Confirm only on solitary release. */
static uint8_t bb693_oct_pending,bb693_oct_chord;
static void bb693_dirty(uint8_t wave)
{
    bb693_status_dirty=1u;
    if(wave)bb693_wave_dirty=1u;
}
'''

HELPERS=r'''/* Manual cutting keeps contiguous slices, including the unfinished final tail.
 * GLO toggles Link Chops; OCT+ splits and OCT- merges selected with next.
 * Both are stopped-transport / disarmed-only edits to avoid sequencer races.
 * Selection indices >= insert/remove are renumbered: clear or revisit
 * any already-recorded sequence using these chops. */
static void bb693_split(void)
{
    uint32_t i,s,m,a,b;
    if(bb430_seq_running || bb40_manual_armed ||
       bb40_edit_stage!=BB40_STAGE_CHOP)return;
    s=bb40_selected_slice;
    if(s>=bb40_active_slices || bb40_active_slices>=BB_CHOP_COUNT)return;
    a=bb40_slice_start[s];b=bb40_slice_end[s];
    if(b<=a+3u)return;
    m=a+(b-a)/2u;
    for(i=bb40_active_slices;i>s+1u;i--){
        bb40_slice_start[i]=bb40_slice_start[i-1u];
        bb40_slice_end[i]=bb40_slice_end[i-1u];
        bb40_slice_tune[i]=bb40_slice_tune[i-1u];
        bb40_slice_gain_q15[i]=bb40_slice_gain_q15[i-1u];
    }
    bb40_slice_start[s+1u]=m;bb40_slice_end[s+1u]=b;
    bb40_slice_tune[s+1u]=bb40_slice_tune[s];
    bb40_slice_gain_q15[s+1u]=bb40_slice_gain_q15[s];
    bb40_slice_end[s]=m;
    bb40_active_slices++;
    /* An edited equal grid becomes a custom MAN layout; a later master edit
     * must not silently regenerate its original 8/16/24 equal boundaries. */
    if(bb40_chop_mode!=BB40_MODE_MAN)bb40_ui_dirty=1u;
    bb40_chop_mode=BB40_MODE_MAN;
    bb40_selected_slice=(uint8_t)s;
    bb903_focus_end=0u;
    if(bb40_zoom)bb40_wave_cache_valid=0u;
    bb693_dirty(1u);
}
static void bb693_merge(void)
{
    uint32_t i,v,keep;
    if(bb430_seq_running || bb40_manual_armed ||
       bb40_edit_stage!=BB40_STAGE_CHOP)return;
    if(bb40_active_slices<=1u)return;
    keep=bb40_selected_slice;
    if(keep>=bb40_active_slices)return;
    /* Prefer extending the selected chop rightward (double a chop on equal
     * grids); for the last chop, merge it backward instead. */
    if(keep+1u<bb40_active_slices)v=keep+1u;
    else {v=keep;keep--;}
    bb40_slice_end[keep]=bb40_slice_end[v];
    for(i=v;i+1u<bb40_active_slices;i++){
        bb40_slice_start[i]=bb40_slice_start[i+1u];
        bb40_slice_end[i]=bb40_slice_end[i+1u];
        bb40_slice_tune[i]=bb40_slice_tune[i+1u];
        bb40_slice_gain_q15[i]=bb40_slice_gain_q15[i+1u];
    }
    bb40_active_slices--;
    if(bb40_chop_mode!=BB40_MODE_MAN)bb40_ui_dirty=1u;
    bb40_chop_mode=BB40_MODE_MAN;
    bb40_slice_start[bb40_active_slices]=bb40_master_end;
    bb40_slice_end[bb40_active_slices]=bb40_master_end;
    bb40_selected_slice=(uint8_t)keep;
    bb903_focus_end=0u;
    if(bb40_zoom)bb40_wave_cache_valid=0u;
    bb693_dirty(1u);
}
'''

MANUAL_KEY=r'''static void bb40_manual_key(uint32_t key)
{
    uint32_t frame,s;
    if(!bb40_manual_armed || key>=BB_CHOP_COUNT)return;
    if(!bb40_manual_started){
        if(key!=0u)return; /* first hit always triggers the master recording */
        bb40_manual_started=1u;
        bb40_manual_next=1u;
        bb40_active_slices=1u;
        bb40_selected_slice=0u;
        bb40_slice_start[0]=bb40_master_start;
        bb40_slice_end[0]=bb40_master_end;
        bb40_preview_start(bb40_master_start,bb40_master_end,0u,0xFFu);
        bb693_last_playhead_px=0xFFFFFFFFu;
        bb693_dirty(1u);
        return;
    }
    if(key!=bb40_manual_next || !bb40_preview.active)return;
    frame=(uint32_t)(bb40_preview.phase_q16>>16u);
    s=(uint32_t)bb40_active_slices;
    if(!s || s>=BB_CHOP_COUNT || frame<=bb40_slice_start[s-1u]+1u ||
       frame>=bb40_master_end-1u)return;
    bb40_slice_end[s-1u]=frame;
    bb40_slice_start[s]=frame;
    bb40_slice_end[s]=bb40_master_end; /* live tail immediately exists */
    bb40_active_slices=(uint8_t)(s+1u);
    bb40_selected_slice=(uint8_t)s;
    bb40_manual_next=(uint8_t)(key+1u);
    bb693_dirty(1u);
    if(bb40_active_slices==BB_CHOP_COUNT){
        bb40_manual_armed=0u;
        bb40_manual_started=0u;
        bb40_preview_stop();
    }
}'''

MANUAL_TOGGLE=r'''static void bb40_manual_toggle(void)
{
    if(bb40_edit_stage!=BB40_STAGE_CHOP)return;
    if(bb40_chop_mode!=BB40_MODE_MAN)bb40_chop_mode=BB40_MODE_MAN;
    if(bb40_manual_armed){
        bb40_manual_armed=0u;
        bb40_manual_started=0u;
        bb40_manual_next=0u;
        /* A final slice to MASTER END was created with every hit. */
    }else{
        bb40_manual_armed=1u;
        bb40_manual_started=0u;
        bb40_manual_next=0u;
    }
    bb40_preview_stop();
    bb40_edit_prev_notes=fm1_in.notes;
    bb693_last_playhead_px=0xFFFFFFFFu;
    bb693_dirty(1u);
}'''


def patch(src:str)->str:
    # The caller must run Beta691's full source validation first.
    if src.count(BASE)<1 or PRODUCT in src or FEATURE in src:
        raise ValueError('STOP: require pristine Beta691 FM-1_988 source')
    for key,sig in FUNCTIONS.items():span(src,sig)
    if src.count('static uint8_t bb40_displayed_slice;')!=1:
        raise ValueError('STOP: missing marker state insertion point')
    src=once(src,'static uint8_t bb40_displayed_slice;',
             'static uint8_t bb40_displayed_slice;\n'+STATE,'manual slice UI state')
    # Function markers sit late enough that full sampler state and preview helpers
    # exist but before any button/router consumers.
    src=once(src,FUNCTIONS['buttons'],HELPERS+'\n'+FUNCTIONS['buttons'],'manual helper insertion')
    src=replace_fn(src,FUNCTIONS['manual_key'],MANUAL_KEY)
    src=replace_fn(src,FUNCTIONS['manual_toggle'],MANUAL_TOGGLE)

    # Don't rebuild 216 peak columns for every manual chop selection. Zoomed
    # selections still invalidate the cache because view boundaries change.
    a,b,fn=span(src,FUNCTIONS['chop_keys'])
    old='''            bb40_cursor_dirty = 1u;
            bb903_not_before = fm1_ticks() + 2u * 1000u * FM1_TICKS_PER_US;'''
    if old not in fn:
        # Different formatting in historical C is a hard STOP, not a blind edit.
        raise ValueError('STOP: manual chop cursor source anchor changed')
    new='''            if(bb40_chop_mode==BB40_MODE_MAN && !bb40_zoom){
                bb693_dirty(1u); /* same waveform cache; just new marker */
            }else bb40_cursor_dirty=1u;
            bb903_not_before = fm1_ticks() + 2u * 1000u * FM1_TICKS_PER_US;'''
    src=replace_fn(src,FUNCTIONS['chop_keys'],fn.replace(old,new,1))

    # GLO always toggles link in Sampler; OCT+/- split/merge on CHOP in all
    # four slice modes. Remove the inherited OCT- link handler first.
    a,b,fn=span(src,FUNCTIONS['buttons'])
    anchor='    if (bb430_page!=BB430_PAGE_SAMPLER) return;'
    if fn.count(anchor)!=1:raise ValueError('STOP: manual button page guard changed')
    old_link='''    if (fm1_in.pressed&(1u<<BB40_BTN_OCT_DOWN)) {
        fm1_in.pressed&=~(1u<<BB40_BTN_OCT_DOWN); bb40_link_chops^=1u; bb40_ui_dirty=1u;
    }'''
    if fn.count(old_link)!=1:raise ValueError('STOP: original OCT- link toggle missing')
    fn=fn.replace(old_link,'',1)
    new=anchor+'''
    /* Sampler only. SYNTH/BASS octave, SEQ buttons, boot USB recovery remain. */
    if(p&(1u<<BB440_BTN_GLO)){
        fm1_in.pressed&=~(1u<<BB440_BTN_GLO);
        fm1_in.released&=~(1u<<BB440_BTN_GLO);
        bb40_link_chops^=1u;
        bb693_dirty(0u);
    }
    {
        const uint32_t down=1u<<BB40_BTN_OCT_DOWN;
        const uint32_t up=1u<<FM1_BTN_OCT_UP;
        const uint32_t mask=down|up;
        uint32_t held=fm1_in.buttons&mask,edge=p&mask,rel=r&mask;
        fm1_in.pressed&=~mask;fm1_in.released&=~mask;
        /* Cancel structural edits for a simultaneous OCT recovery hold. */
        if(held==mask || edge==mask){
            bb693_oct_chord=1u;bb693_oct_pending=0u;
        }
        if(!bb693_oct_chord && edge &&
           bb40_edit_mode && bb40_edit_stage==BB40_STAGE_CHOP &&
           !bb40_manual_armed && !bb430_seq_running){
            if(edge==down)bb693_oct_pending=1u;
            else if(edge==up)bb693_oct_pending=2u;
        }
        if(rel){
            uint8_t action=bb693_oct_pending;
            bb693_oct_pending=0u;
            if(!bb693_oct_chord &&
               bb40_edit_mode && bb40_edit_stage==BB40_STAGE_CHOP &&
               !bb40_manual_armed && !bb430_seq_running){
                if(action==1u && (rel&down))bb693_merge();
                else if(action==2u && (rel&up))bb693_split();
            }
        }
        if(held==0u)bb693_oct_chord=0u;
        if(!bb40_edit_mode || bb40_edit_stage!=BB40_STAGE_CHOP ||
           bb40_manual_armed || bb430_seq_running)bb693_oct_pending=0u;
    }'''
    src=replace_fn(src,FUNCTIONS['buttons'],fn.replace(anchor,new,1))

    # Show a moving playhead on the already-cached waveform. Updating the
    # 4 waveform strips is limited to 7 Hz and is audio-cooperative.
    a,b,fn=span(src,FUNCTIONS['wave'])
    ix=fn.rfind('\n}')
    if ix<0:raise ValueError('STOP: no waveform closing brace')
    addon='''
    if(bb40_chop_mode==BB40_MODE_MAN && bb40_manual_started && bb40_preview.active){
        uint32_t cursor=(uint32_t)(bb40_preview.phase_q16>>16u);
        uint32_t play_x=bb903_frame_x(cursor,a,b);
        if(play_x!=0xFFFFFFFFu)
            bb903_rect(px,sy,(int32_t)play_x,BB40_WAVE_TOP,2,BB40_WAVE_H,BB_YELLOW);
    }
'''
    src=replace_fn(src,FUNCTIONS['wave'],fn[:ix]+addon+fn[ix:])

    # Keep current sampler editor workflow visible and expose dynamic hit count.
    a,b,fn=span(src,FUNCTIONS['render_edit'])
    old='''        if (bb40_manual_armed) bb903_text(px,sy,8,184,"MAN REC ARMED  S01 START",BB_RED,1);
        else bb903_text(px,sy,8,184,"KEYS 01-24 SELECT PLAY",BB_GREEN,1);'''
    if fn.count(old)!=1:raise ValueError('STOP: manual UI caption changed')
    new='''        if(bb40_manual_armed){
            if(!bb40_manual_started)bb903_text(px,sy,8,184,"MAN REC  TAP S01 START",BB_RED,1);
            else{
                char count[4];
                bb40_num3(count,(uint32_t)bb40_active_slices);
                bb903_text(px,sy,8,184,"SLICES",BB_RED,1);
                bb903_text(px,sy,68,184,count,BB_CYAN,1);
                bb903_text(px,sy,106,184,"NEXT",BB_WHITE,1);
                bb40_num3(count,(uint32_t)bb40_manual_next+1u);
                bb903_text(px,sy,144,184,count,BB_YELLOW,1);
            }
        }else bb903_text(px,sy,8,184,"OCT+ SPLIT  OCT- MERGE",BB_GREEN,1);'''
    src=replace_fn(src,FUNCTIONS['render_edit'],fn.replace(old,new,1))

    a,b,fn=span(src,FUNCTIONS['render_edit'])
    old='bb40_link_chops?"OCT- LINK ON":"OCT- LINK OFF"'
    if fn.count(old)!=1:raise ValueError('STOP: old sampler link caption absent')
    fn=fn.replace(old,'bb40_link_chops?"GLO LINK ON":"GLO LINK OFF"',1)
    src=replace_fn(src,FUNCTIONS['render_edit'],fn)

    # Lightweight dirty-strip logic runs in *existing* cooperative LCD service,
    # before its DMA readiness/deadline checks. No direct display writes on keys.
    a,b,fn=span(src,FUNCTIONS['ui_service'])
    anchor='    if (!bb903_due(now)) return;'
    if fn.count(anchor)!=1:raise ValueError('STOP: cooperative LCD deadline missing')
    addition='''    if(bb430_page==BB430_PAGE_SAMPLER && bb40_edit_mode){
        /* The live counter is in strip 7 and the link caption in strip 8,
         * not just the generic bottommost STATUS strip. */
        if(bb693_status_dirty){bb693_status_dirty=0u;
            bb903_mark((uint16_t)(BB903_STATUS_MASK|(1u<<7u)|(1u<<8u)));}
        if(bb40_chop_mode==BB40_MODE_MAN && bb693_wave_dirty){
            bb693_wave_dirty=0u;bb903_mark(BB903_WAVE_MASK);}
        if(bb40_edit_stage==BB40_STAGE_CHOP && bb40_chop_mode==BB40_MODE_MAN &&
           bb40_manual_started && bb40_preview.active && bb40_wave_cache_valid &&
           (uint32_t)(now-bb693_last_ui_tick)>=140u*1000u*FM1_TICKS_PER_US){
            uint32_t a,b,x;
            bb40_view_range(&a,&b);
            x=bb903_frame_x((uint32_t)(bb40_preview.phase_q16>>16u),a,b);
            if(x!=0xFFFFFFFFu && x!=bb693_last_playhead_px){
                bb693_last_ui_tick=now;bb693_last_playhead_px=x;
                bb903_mark(BB903_WAVE_MASK);
            }
        }
    }
'''
    src=replace_fn(src,FUNCTIONS['ui_service'],fn.replace(anchor,addition+anchor,1))
    # Identity promotion is done separately by Beta693 builder so this
    # module's fixture tests can apply without importing ancestor toolchains.
    validate(src,promoted=False)
    return src


def promote(src:str,labels:tuple[str,...])->str:
    for label in labels:
        old='"'+label+' 988"';new='"'+label+' 990"'
        src=once(src,old,new,'inherited feature stamp '+label)
    # The generated C source has FIVE inherited identity occurrences. Three
    # are source-only legacy/layout text; link-time GC leaves exactly TWO live
    # identity strings in the application. Do not confuse source and ROM gates.
    # This fail-closed source count was previously (incorrectly) set to two.
    n=src.count(BASE)
    if n!=5:raise ValueError('STOP: expected five generated-C firmware IDs, found '+str(n))
    src=src.replace(BASE,PRODUCT)
    validate(src,promoted=True)
    return src


def validate(src:str,promoted:bool)->None:
    if src.count('"'+FEATURE+'"')!=1:raise ValueError('STOP: manual feature marker missing')
    for term in ('bb693_split();','bb693_merge();','bb40_link_chops^=1u;',
                 'bb693_oct_chord=1u;','bb693_last_ui_tick',
                 'bb693_dirty(1u);','bb40_manual_started && bb40_preview.active',
                 'OCT+ SPLIT  OCT- MERGE','GLO LINK ON','bb40_slice_end[s]=bb40_master_end',
                 'bb40_manual_next=(uint8_t)(key+1u);'):
        if term not in src:raise ValueError('STOP: manual editor missing '+term)
    if promoted and (BASE in src or src.count(PRODUCT)!=5):
        raise ValueError('STOP: firmware identity promotion incomplete')
