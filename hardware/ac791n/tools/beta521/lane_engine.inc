/* B-BOY 5.2: one clock, eight independently timed and editable drum lanes.
 * The inherited drum audio, FM, sampler and recovery drivers are unchanged.
 * Every lane stores sorted 96-PPQN ticks, not a shared on/off step mask. */
#define BB52_PADS 8u
#define BB52_MAX_EVENTS 128u
#define BB52_TICKS_BAR 384u
static const char BB52_LANE_MARKER[] __attribute__((used)) = "DRUM INDEPENDENT LANES 954";
static const char BB52_UI_MARKER[] __attribute__((used)) = "DRUM KEY SELECTS LANE 954";
static const char *const bb52_pad_labels[BB52_PADS] =
    {"RIM","SHAKER","CONGA","OHH","CHH","CLAP","SNARE","KICK"};
typedef struct { uint16_t tick; uint8_t vel; uint8_t reserved; } bb52_event_t;
static bb52_event_t bb52_hits[BB52_PADS][BB52_MAX_EVENTS];
static bb52_event_t bb52_undo_hits[BB52_PADS][BB52_MAX_EVENTS];
static uint8_t bb52_count[BB52_PADS], bb52_undo_count[BB52_PADS];
static uint8_t bb52_grid[BB52_PADS],bb52_swing[BB52_PADS];
static uint8_t bb52_undo_grid[BB52_PADS],bb52_undo_swing[BB52_PADS];
static uint8_t bb52_edit_step[BB52_PADS], bb52_undo_edit_step[BB52_PADS];
static uint8_t bb52_mute[BB52_PADS];
static uint8_t bb52_bars,bb52_undo_bars,bb52_selected_pad;
static uint8_t bb52_step_armed; /* stopped DR SEQ: first tap selects, next tap writes */
static const char BB521_UI_MARKER[] __attribute__((used)) = "DRUM UI STABLE SELECT 955";

static uint32_t bb52_period(void){return (uint32_t)bb52_bars*BB52_TICKS_BAR;}
static uint32_t bb52_unit(uint32_t pad){return bb440_grid_ticks((uint32_t)bb52_grid[pad]);}
static uint32_t bb52_steps(uint32_t pad){
    uint32_t n=bb52_period()/bb52_unit(pad);
    return n>BB52_MAX_EVENTS?BB52_MAX_EVENTS:n;
}
static uint32_t bb52_step_tick(uint32_t pad,uint32_t step){
    uint32_t unit=bb52_unit(pad),tick=step*unit;
    if ((step&1u) && bb52_grid[pad]<=BB440_GRID_32 && bb52_swing[pad]>50u)
        tick+=(2u*unit*((uint32_t)bb52_swing[pad]-50u)+50u)/100u;
    return tick%bb52_period();
}
static uint32_t bb52_nearest_step(uint32_t pad,uint32_t tick,uint32_t swung){
    uint32_t s,best=0u,dist=0xFFFFFFFFu,n=bb52_steps(pad),p=bb52_period();
    tick%=p;
    for(s=0u;s<n;s++){
        uint32_t at=swung?bb52_step_tick(pad,s):s*bb52_unit(pad);
        uint32_t d=bb440_circ_dist(at,tick,p);
        if (d<dist){dist=d;best=s;}
    }
    return best;
}
static uint32_t bb52_current_step(uint32_t pad,uint32_t tick){
    uint32_t s,best=0u,bestt=0u,n=bb52_steps(pad),local=tick%bb52_period();
    for(s=0u;s<n;s++){
        uint32_t at=bb52_step_tick(pad,s);
        if(at<=local && at>=bestt){bestt=at;best=s;}
    }
    return best;
}
static void bb52_init(void){
    uint32_t p;
    bb52_bars=1u;bb52_selected_pad=7u;bb440_drum_selected_pad=7u;
    bb52_step_armed=0u;
    for(p=0u;p<BB52_PADS;p++){
        bb52_count[p]=0u;bb52_grid[p]=BB440_GRID_16;bb52_swing[p]=50u;
        bb52_edit_step[p]=0u;bb52_mute[p]=0u;bb52_pad_velocity[p]=127u;bb52_pad_pending_velocity[p]=127u;
    }
}
static void bb52_select(uint32_t pad){
    if(pad>=BB52_PADS)return;
    if(bb52_selected_pad!=pad){
        bb52_selected_pad=(uint8_t)pad;bb440_drum_selected_pad=(uint8_t)pad;
        bb52_step_armed=0u;
        /* A prepared strip for the previous lane must not be sent after switching. */
        bb903_prepared=0u;
        bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));
    }
}
static void bb52_clear_all(void){uint32_t p;for(p=0u;p<BB52_PADS;p++)bb52_count[p]=0u;}
static void bb52_snapshot(void){
    uint32_t p,i;
    bb52_undo_bars=bb52_bars;
    for(p=0u;p<BB52_PADS;p++){
        bb52_undo_count[p]=bb52_count[p];bb52_undo_grid[p]=bb52_grid[p];
        bb52_undo_swing[p]=bb52_swing[p];bb52_undo_edit_step[p]=bb52_edit_step[p];
        for(i=0u;i<bb52_count[p];i++)bb52_undo_hits[p][i]=bb52_hits[p][i];
    }
}
static void bb52_restore(void){
    uint32_t p,i;bb52_bars=bb52_undo_bars;
    for(p=0u;p<BB52_PADS;p++){
        bb52_count[p]=bb52_undo_count[p];bb52_grid[p]=bb52_undo_grid[p];
        bb52_swing[p]=bb52_undo_swing[p];bb52_edit_step[p]=bb52_undo_edit_step[p];
        for(i=0u;i<bb52_count[p];i++)bb52_hits[p][i]=bb52_undo_hits[p][i];
    }
}
static uint32_t bb52_insert(uint32_t pad,uint32_t tick,uint32_t vel){
    uint32_t i,j,n;
    if(pad>=BB52_PADS)return 0u;
    tick%=bb52_period();n=bb52_count[pad];
    if(vel<1u)vel=1u;if(vel>127u)vel=127u;
    for(i=0u;i<n && (uint32_t)bb52_hits[pad][i].tick<tick;i++);
    if(i<n && bb52_hits[pad][i].tick==tick){bb52_hits[pad][i].vel=(uint8_t)vel;return 1u;}
    if(n>=BB52_MAX_EVENTS)return 0u;
    for(j=n;j>i;j--)bb52_hits[pad][j]=bb52_hits[pad][j-1u];
    bb52_hits[pad][i].tick=(uint16_t)tick;bb52_hits[pad][i].vel=(uint8_t)vel;
    bb52_hits[pad][i].reserved=0u;bb52_count[pad]=(uint8_t)(n+1u);
    return 1u;
}
static void bb52_erase_step(uint32_t pad,uint32_t step){
    uint32_t i=0u,j,n=bb52_count[pad],begin=step*bb52_unit(pad),end=begin+bb52_unit(pad);
    for(j=0u;j<n;j++){
        uint32_t at=bb52_hits[pad][j].tick;
        if(at<begin || at>=end)bb52_hits[pad][i++]=bb52_hits[pad][j];
    }
    bb52_count[pad]=(uint8_t)i;
}
static uint32_t bb52_count_step(uint32_t pad,uint32_t step){
    uint32_t j,n=0u,begin=step*bb52_unit(pad),end=begin+bb52_unit(pad);
    for(j=0u;j<bb52_count[pad];j++)if(bb52_hits[pad][j].tick>=begin && bb52_hits[pad][j].tick<end)n++;
    return n;
}
static void bb52_record_event(uint32_t pad,uint32_t tick){
    uint32_t mode=bb440_rec_timing,step,write_tick,period=bb52_period();
    if(pad>=BB52_PADS)return;
    tick%=period;
    if(mode==BB440_TIMING_QNTZ){
        step=bb52_nearest_step(pad,tick,1u);write_tick=bb52_step_tick(pad,step);
    }else if(mode==BB440_TIMING_FREE){
        step=bb52_nearest_step(pad,tick,0u);write_tick=tick;
    }else{
        step=bb52_current_step(pad,tick);write_tick=bb52_step_tick(pad,step);
    }
    bb52_edit_step[pad]=(uint8_t)step;
    (void)bb52_insert(pad,write_tick,bb440_entry_velocity);
    bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));
}
static void bb52_step_entry(uint32_t pad){
    uint32_t step;
    if(pad>=BB52_PADS)return;
    step=bb52_edit_step[pad];if(step>=bb52_steps(pad))step=0u;
    bb440_capture_undo(BB430_TRACK_DR);
    bb52_erase_step(pad,step);
    (void)bb52_insert(pad,bb52_step_tick(pad,step),bb440_entry_velocity);
    bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));
}
static void bb52_quantize(void){
    bb52_event_t before[BB52_MAX_EVENTS];
    uint32_t p=bb52_selected_pad,i,n=bb52_count[p];
    bb440_capture_undo(BB430_TRACK_DR);
    for(i=0u;i<n;i++)before[i]=bb52_hits[p][i];
    bb52_count[p]=0u;
    for(i=0u;i<n;i++){
        uint32_t step=bb52_nearest_step(p,before[i].tick,1u);
        (void)bb52_insert(p,bb52_step_tick(p,step),before[i].vel);
    }
    bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));
}
static void bb52_half_double(uint32_t tool){
    uint32_t p,i,oldperiod=bb52_period();
    if(tool==BB440_TOOL_HALF){
        if(bb52_bars<2u || (bb52_bars&1u))return;
        bb440_capture_undo(BB430_TRACK_DR);bb52_bars=(uint8_t)(bb52_bars/2u);
        for(p=0u;p<BB52_PADS;p++){
            uint32_t j=0u,n=bb52_count[p];
            for(i=0u;i<n;i++)if(bb52_hits[p][i].tick<bb52_period())bb52_hits[p][j++]=bb52_hits[p][i];
            bb52_count[p]=(uint8_t)j;
        }
    }else{
        if(bb52_bars>2u)return;
        for(p=0u;p<BB52_PADS;p++)if(bb52_count[p]>BB52_MAX_EVENTS/2u)return;
        bb440_capture_undo(BB430_TRACK_DR);
        for(p=0u;p<BB52_PADS;p++){
            uint32_t n=bb52_count[p];
            for(i=0u;i<n;i++){
                bb52_hits[p][n+i]=bb52_hits[p][i];
                bb52_hits[p][n+i].tick=(uint16_t)(bb52_hits[p][i].tick+oldperiod);
            }
            bb52_count[p]=(uint8_t)(n*2u);
        }
        bb52_bars=(uint8_t)(bb52_bars*2u);
    }
    for(p=0u;p<BB52_PADS;p++)if(bb52_edit_step[p]>=bb52_steps(p))bb52_edit_step[p]=0u;
    bb440_tools_open=0u;bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));
}
static void bb52_dispatch_tick(uint32_t tick){
    uint32_t p,i,local=tick%bb52_period();
    if(bb440_seq_mute[BB430_TRACK_DR])return;
    for(p=0u;p<BB52_PADS;p++){
        if(bb52_mute[p])continue;
        for(i=0u;i<bb52_count[p];i++){
            uint32_t at=bb52_hits[p][i].tick;
            if(at>local)break;
            if(at==local){bb52_pad_pending_velocity[p]=bb52_hits[p][i].vel;bb_sample_trigger(p);}
        }
    }
}
static void bb52_render(uint16_t *px,uint32_t sy){
    uint32_t r,c,i,p=bb52_selected_pad,edit=bb52_edit_step[p];
    uint32_t play=bb430_seq_running?bb52_current_step(p,bb440_transport_tick):0u;
    uint32_t start=((bb430_seq_running?play:edit)/64u)*64u;
    uint32_t len=bb52_steps(p),unit=bb52_unit(p);
    uint32_t cells[2]={0u,0u};
    char bpm[4],bars[4],sw[4],vel[4],hits[4];
    uint16_t rec=bb440_rec_mode!=BB440_REC_OFF?BB_RED:BB_DIM;
    /* Build occupancy for this 64-cell page ONCE rather than scan 128 events
     * for EACH cell in EACH of ten independently-rendered LCD strips. */
    for(i=0u;i<bb52_count[p];i++){
        uint32_t at=(uint32_t)bb52_hits[p][i].tick/unit;
        if(at>=start && at<start+64u){
            uint32_t offset=at-start;
            cells[offset>>5]|=1u<<(offset&31u);
        }
    }
    bb40_num3(bpm,bb430_bpm);bb40_num3(bars,bb52_bars);
    bb40_num3(sw,bb52_swing[p]);bb40_num3(vel,bb440_entry_velocity);
    bb40_num3(hits,bb52_count[p]);
    bb903_rect(px,sy,0,0,240,5,BB_GREEN);
    bb903_text(px,sy,8,9,"SEQ DR",BB_GREEN,2);
    bb903_text(px,sy,90,12,bb52_pad_labels[p],BB_CYAN,1);
    bb903_text(px,sy,155,12,bpm,BB_WHITE,1);
    bb903_text(px,sy,185,12,bb430_seq_running?"PLAY":"STOP",BB_YELLOW,1);
    bb903_text(px,sy,215,12,bb440_rec_label(),rec,1);
    if(sy<168u && sy+BB903_STRIP_H>44u){
        for(r=0u;r<4u;r++)for(c=0u;c<16u;c++){
            uint32_t x=8u+c*14u,y=44u+r*31u,local=r*16u+c;
            uint32_t step=start+local,hit=(cells[local>>5]>>(local&31u))&1u;
            if(step>=len){bb903_rect(px,sy,x,y,11,16,BB430_DARK);continue;}
            if(bb430_seq_running && step==play)bb903_rect(px,sy,x,y,11,16,BB_YELLOW);
            else if(hit)bb903_rect(px,sy,x,y,11,16,BB_GREEN);
            else{bb903_rect(px,sy,x,y,11,1,BB_DIM);bb903_rect(px,sy,x,y+15u,11,1,BB_DIM);}
            if(step==edit){bb903_rect(px,sy,x,y,11,1,BB_CYAN);bb903_rect(px,sy,x,y+15u,11,1,BB_CYAN);}
            if((c&3u)==0u)bb903_rect(px,sy,x,y+17u,11,2,BB40_ORANGE);
        }
    }
    if(bb440_tools_open){
        bb903_text(px,sy,8,174,"DRUM TOOLS",BB40_ORANGE,1);
        bb903_text(px,sy,90,174,bb440_tool==BB440_TOOL_HALF?"HALF":"DOUBLE",BB_YELLOW,1);
        bb903_text(px,sy,8,198,"SELECT TO CHOOSE / SEL EXEC",BB_WHITE,1);
        bb903_text(px,sy,8,220,"HOLD SEL UNDO",BB_DIM,1);
    }else{
        bb903_text(px,sy,8,174,bb440_grid_label(bb52_grid[p]),BB_CYAN,1);
        bb903_text(px,sy,50,174,"SW",BB_DIM,1);bb903_text(px,sy,68,174,sw,BB_WHITE,1);
        bb903_text(px,sy,94,174,"BAR",BB_DIM,1);bb903_text(px,sy,123,174,bars,BB_WHITE,1);
        bb903_text(px,sy,158,174,bb52_mute[p]?"MUTE":"LIVE",bb52_mute[p]?BB_RED:BB_GREEN,1);
        bb903_text(px,sy,8,190,"HITS",BB_DIM,1);bb903_text(px,sy,44,190,hits,BB_WHITE,1);
        bb903_text(px,sy,83,190,"CLICK",BB_DIM,1);
        bb903_text(px,sy,123,190,bb440_click_on?"ON":"OFF",BB_WHITE,1);
        bb903_text(px,sy,168,190,bb440_timing_label(),BB_CYAN,1);
        bb903_text(px,sy,8,206,"VEL",BB_DIM,1);bb903_text(px,sy,36,206,vel,BB_WHITE,1);
        bb903_text(px,sy,76,206,(!bb430_seq_running && bb440_rec_mode==BB440_REC_OFF)
            ?(bb52_step_armed?"KEY ADD HIT":"KEY SELECT")
            :"KEY REC / SELECT",BB_GREEN,1);
        bb903_text(px,sy,8,222,"K1 BAR K2 STEP K3 BPM K4 VEL",BB_DIM,1);
    }
}
