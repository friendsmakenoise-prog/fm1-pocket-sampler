
static uint32_t bb440_ppqn_period_ticks(void)
{
    uint32_t us;
    if (bb430_bpm<40u) bb430_bpm=40u;
    if (bb430_bpm>240u) bb430_bpm=240u;
    us=60000000u/((uint32_t)bb430_bpm*96u);
    if (!us) us=1u;
    return us*FM1_TICKS_PER_US;
}

static uint32_t bb440_grid_ticks(uint32_t grid)
{
    static const uint8_t v[BB440_GRID_COUNT]={48u,24u,12u,32u,16u};
    return v[grid<BB440_GRID_COUNT?grid:BB440_GRID_16];
}

static const char *bb440_grid_label(uint32_t grid)
{
    static const char *const v[BB440_GRID_COUNT]={"1/8","1/16","1/32","1/8T","1/16T"};
    return v[grid<BB440_GRID_COUNT?grid:BB440_GRID_16];
}

static const char *bb440_rec_label(void)
{
    static const char *const v[4]={"OFF","REC","OVR","WAIT"};
    return v[bb440_rec_mode<4u?bb440_rec_mode:0u];
}

static const char *bb440_timing_label(void)
{
    static const char *const v[3]={"FREE","CURR","QNTZ"};
    return v[bb440_rec_timing<3u?bb440_rec_timing:BB440_TIMING_QNTZ];
}

static const char *bb440_click_label(void)
{
    static const char *const v[5]={"1/4","1/8","1/16","1/8T","1/16T"};
    return v[bb440_click_div<5u?bb440_click_div:BB440_CLICK_EIGHTH];
}

static const char *bb440_count_label(void)
{
    static const char *const v[3]={"OFF","1BAR","2BAR"};
    return v[bb440_countin_bars<3u?bb440_countin_bars:0u];
}

static uint32_t bb440_click_ticks(void)
{
    static const uint8_t v[5]={96u,48u,24u,32u,16u};
    return v[bb440_click_div<5u?bb440_click_div:BB440_CLICK_EIGHTH];
}

static uint32_t bb440_track_period(uint32_t track)
{
    uint32_t len=track<BB430_SEQ_TRACKS?(uint32_t)bb440_seq_length[track]:1u;
    if (!len) len=1u;
    return len*bb440_grid_ticks(track<BB430_SEQ_TRACKS?bb440_seq_grid[track]:BB440_GRID_16);
}

static uint32_t bb440_swing_delay(uint32_t track,uint32_t step)
{
    uint32_t grid,g,pct;
    if (track>=BB430_SEQ_TRACKS || !(step&1u)) return 0u;
    grid=(uint32_t)bb440_seq_grid[track];
    if (grid>BB440_GRID_32) return 0u;
    pct=(uint32_t)bb440_seq_swing[track];
    if (pct<=50u) return 0u;
    g=bb440_grid_ticks(grid);
    return (2u*g*(pct-50u)+50u)/100u;
}

static uint32_t bb440_step_tick(uint32_t track,uint32_t step)
{
    return step*bb440_grid_ticks(bb440_seq_grid[track])+bb440_swing_delay(track,step);
}

static uint32_t bb440_circ_dist(uint32_t a,uint32_t b,uint32_t period)
{
    uint32_t d;
    if (!period) return 0u;
    a%=period; b%=period; d=a>b?a-b:b-a;
    return d>period-d?period-d:d;
}

static uint32_t bb440_nearest_grid_step(uint32_t track,uint32_t tick)
{
    uint32_t s,len,period,best=0u,dist,bestd=0xFFFFFFFFu;
    if (track>=BB430_SEQ_TRACKS) return 0u;
    len=(uint32_t)bb440_seq_length[track]; if (!len) len=1u;
    period=bb440_track_period(track); tick%=period;
    for (s=0u;s<len;s++) {
        dist=bb440_circ_dist(tick,bb440_step_tick(track,s)%period,period);
        if (dist<bestd) { bestd=dist; best=s; }
    }
    return best;
}

static uint32_t bb440_nearest_straight_step(uint32_t track,uint32_t tick)
{
    uint32_t s,len,period,g,best=0u,dist,bestd=0xFFFFFFFFu;
    if (track>=BB430_SEQ_TRACKS) return 0u;
    len=(uint32_t)bb440_seq_length[track]; if (!len) len=1u;
    period=bb440_track_period(track); tick%=period; g=bb440_grid_ticks(bb440_seq_grid[track]);
    for (s=0u;s<len;s++) {
        dist=bb440_circ_dist(tick,s*g,period);
        if (dist<bestd) { bestd=dist; best=s; }
    }
    return best;
}

static uint32_t bb440_current_step(uint32_t track,uint32_t tick)
{
    uint32_t s,len,period,local,best=0u,bestt=0u,t;
    if (track>=BB430_SEQ_TRACKS) return 0u;
    len=(uint32_t)bb440_seq_length[track]; if (!len) len=1u;
    period=bb440_track_period(track); local=tick%period;
    for (s=0u;s<len;s++) {
        t=bb440_step_tick(track,s)%period;
        if (t<=local && t>=bestt) { bestt=t; best=s; }
    }
    return best;
}

static int bb440_event_active(uint32_t track,uint32_t step)
{
    if (track>=BB430_SEQ_TRACKS || step>=BB430_SEQ_STEPS) return 0;
    if (track==BB430_TRACK_DR) return bb430_seq_event[track][step]!=0u;
    return bb430_seq_event[track][step]!=BB430_EVENT_EMPTY;
}

static void bb440_clear_track(uint32_t track)
{
    uint32_t s;
    if (track>=BB430_SEQ_TRACKS) return;
    for (s=0u;s<BB430_SEQ_STEPS;s++) {
        bb430_seq_event[track][s]=(uint8_t)(track==BB430_TRACK_DR?0u:BB430_EVENT_EMPTY);
        bb440_seq_velocity[track][s]=bb440_entry_velocity;
        bb440_seq_free[track][s]=0u;
        bb440_seq_raw_tick[track][s]=0u;
        if (track==BB430_TRACK_FM) bb440_fm_gate[s]=75u;
    }
}

static void bb440_capture_undo(uint32_t track)
{
    uint32_t s;
    if (track>=BB430_SEQ_TRACKS) return;
    bb440_undo_valid=1u; bb440_undo_track=(uint8_t)track;
    bb440_undo_length=bb440_seq_length[track]; bb440_undo_grid=bb440_seq_grid[track];
    bb440_undo_swing=bb440_seq_swing[track]; bb440_undo_edit_step=bb440_seq_edit_step[track];
    for (s=0u;s<BB430_SEQ_STEPS;s++) {
        bb440_undo_event[s]=bb430_seq_event[track][s];
        bb440_undo_velocity[s]=bb440_seq_velocity[track][s];
        bb440_undo_free[s]=bb440_seq_free[track][s];
        bb440_undo_raw[s]=bb440_seq_raw_tick[track][s];
        bb440_undo_fm_gate[s]=track==BB430_TRACK_FM?bb440_fm_gate[s]:75u;
    }
}

static __attribute__((noinline,used)) void bb440_undo(void)
{
    uint32_t s,t=(uint32_t)bb440_undo_track;
    if (!bb440_undo_valid || bb440_recording_active || bb440_countin_active || t>=BB430_SEQ_TRACKS) return;
    bb440_seq_length[t]=bb440_undo_length; bb440_seq_grid[t]=bb440_undo_grid;
    bb440_seq_swing[t]=bb440_undo_swing; bb440_seq_edit_step[t]=bb440_undo_edit_step;
    for (s=0u;s<BB430_SEQ_STEPS;s++) {
        bb430_seq_event[t][s]=bb440_undo_event[s];
        bb440_seq_velocity[t][s]=bb440_undo_velocity[s];
        bb440_seq_free[t][s]=bb440_undo_free[s];
        bb440_seq_raw_tick[t][s]=bb440_undo_raw[s];
        if (t==BB430_TRACK_FM) bb440_fm_gate[s]=bb440_undo_fm_gate[s];
    }
    bb440_undo_valid=0u;
    if (bb430_page==BB430_PAGE_SEQ) bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));
}

static void bb440_click_fire(uint32_t accent)
{
    bb440_click_scale=(uint16_t)(accent?6500u:4200u);
    bb440_click_rem=(uint16_t)(accent?112u:72u);
}

static __attribute__((noinline,used)) int32_t bb440_click_mix_one(int32_t input)
{
    int64_t mix=input;
    uint32_t rem=(uint32_t)bb440_click_rem;
    if (rem) {
        int32_t sign=((rem>>2)&1u)?1:-1;
        int32_t amp=(int32_t)(rem*(uint32_t)bb440_click_scale);
        mix+=(int64_t)sign*(int64_t)amp;
        bb440_click_rem=(uint16_t)(rem-1u);
    }
    if (mix>0x03FFFFFF) mix=0x03FFFFFF;
    if (mix<-0x04000000) mix=-0x04000000;
    return (int32_t)mix;
}

static void bb430_seq_noteoff_fm(void)
{
    if (bb430_fm_gate_key<27u) bb_fm_note_off_key((uint32_t)bb430_fm_gate_key);
    bb430_fm_gate_key=0xFFu; bb440_fm_noteoff_active=0u;
}

static __attribute__((noinline,used)) void bb430_seq_trigger_sampler(uint32_t track,uint32_t chop,uint32_t velocity)
{
    uint32_t start,end,step,gain;
    int32_t semi;
    const bb410_track_state_t *d;
    if (track>=BB410_TRACKS || chop>=BB_CHOP_COUNT) return;
    if (track==(uint32_t)bb410_active_track) {
        start=bb40_chop_start(chop); end=bb40_chop_end(chop);
        step=bb40_chop_step(chop); gain=bb40_chop_gain(chop);
    } else {
        d=&bb410_track_state[track];
        start=d->slice_start[chop]; end=d->slice_end[chop];
        semi=(int32_t)bb_sample_tune+(int32_t)d->track_tune+(int32_t)d->slice_tune[chop];
        step=bb40_step_from_semitones(semi);
        gain=bb40_gain_mul(d->track_gain_q15,d->slice_gain_q15[chop]);
    }
    if (end<=start || end>BB_CHOP_BREAK_FRAMES) return;
    if (velocity<1u) velocity=1u; if (velocity>127u) velocity=127u;
    gain=(uint32_t)(((uint64_t)gain*(uint64_t)velocity)/127u);
    if (bb_chop_current[track].active) {
        bb_chop_tail[track]=bb_chop_current[track];
        bb_chop_tail_fade[track]=BB_CHOP_CROSSFADE;
    }
    bb_chop_current[track].phase_q16=(uint64_t)start<<16;
    bb_chop_current[track].end_q16=(uint64_t)end<<16;
    bb_chop_current[track].step_q16=step;
    bb_chop_current[track].gain_q15=gain;
    bb_chop_current[track].age=0u;
    bb_chop_current[track].active=1u;
}

static void bb440_dispatch_event(uint32_t track,uint32_t step,uint32_t abs_tick)
{
    uint8_t ev; uint32_t p,gate,dur;
    if (track>=BB430_SEQ_TRACKS || step>=BB430_SEQ_STEPS || bb440_seq_mute[track]) return;
    ev=bb430_seq_event[track][step];
    if (track<BB410_TRACKS) {
        if (ev<BB_CHOP_COUNT) bb430_seq_trigger_sampler(track,(uint32_t)ev,(uint32_t)bb440_seq_velocity[track][step]);
    } else if (track==BB430_TRACK_FM) {
        if (ev<27u) {
            bb430_seq_noteoff_fm();
            bb_fm_note_on((uint32_t)ev); bb430_fm_gate_key=ev;
            gate=(uint32_t)bb440_fm_gate[step]; if (gate<10u) gate=10u;
            dur=(bb440_grid_ticks(bb440_seq_grid[track])*gate+99u)/100u; if (!dur) dur=1u;
            bb440_fm_noteoff_tick=abs_tick+dur; bb440_fm_noteoff_active=1u;
        }
    } else if (track==BB430_TRACK_DR) {
        if (ev) for (p=0u;p<BB_SAMPLE_PAD_COUNT;p++) if (ev&(1u<<p)) bb_sample_trigger(p);
    }
}

static __attribute__((noinline,used)) void bb440_dispatch_tick(uint32_t tick)
{
    uint32_t t,s,len,period,local,target,old,newstep,ct=bb440_click_ticks();
    if (bb440_fm_noteoff_active && (int32_t)(tick-bb440_fm_noteoff_tick)>=0) bb430_seq_noteoff_fm();
    if (bb440_click_on && ct && (tick%ct)==0u) bb440_click_fire((tick%384u)==0u);

    for (t=0u;t<BB430_SEQ_TRACKS;t++) {
        if (bb440_seq_mute[t]) continue;
        len=(uint32_t)bb440_seq_length[t]; if (!len) len=1u;
        period=bb440_track_period(t); local=tick%period;
        for (s=0u;s<len;s++) {
            if (!bb440_event_active(t,s)) continue;
            target=bb440_seq_free[t][s]?(uint32_t)(bb440_seq_raw_tick[t][s]%period):bb440_step_tick(t,s)%period;
            if (target==local) bb440_dispatch_event(t,s,tick);
        }
    }

    old=(uint32_t)bb430_seq_step;
    newstep=bb440_current_step((uint32_t)bb430_seq_track,tick);
    bb430_seq_step=(uint8_t)newstep;
    if (newstep!=old) bb431_seq_mark_steps(old,newstep);

    if (bb440_recording_active && bb440_record_track<BB430_SEQ_TRACKS && bb440_rec_mode==BB440_REC_REC) {
        period=bb440_track_period((uint32_t)bb440_record_track);
        if (tick && period && (tick%period)==0u) {
            bb440_rec_mode=BB440_REC_OVR;
            bb431_seq_mark(BB440_INFO_MASK);
        }
    }
}

static __attribute__((noinline,used)) void bb430_seq_start(void)
{
    uint32_t now=fm1_ticks();
    bb430_seq_running=1u; bb430_seq_step=0u; bb440_transport_tick=0u;
    bb440_dispatch_tick(0u);
    bb440_clock_next_tick=now+bb440_ppqn_period_ticks();
    if (bb430_page==BB430_PAGE_SEQ) bb431_seq_mark((uint16_t)(BB431_SEQ_HEADER_MASK|bb431_seq_step_mask(0u)|BB440_INFO_MASK));
    else if (bb430_page==BB430_PAGE_HOME) { bb903_mark(BB431_SEQ_HEADER_MASK); bb903_not_before=fm1_ticks()+2u*1000u*FM1_TICKS_PER_US; }
}

static __attribute__((noinline,used)) void bb430_seq_stop(void)
{
    uint32_t old=(uint32_t)bb430_seq_step;
    bb430_seq_running=0u; bb430_seq_step=0u; bb440_transport_tick=0u;
    bb440_countin_active=0u; bb440_recording_active=0u; bb440_record_track=0xFFu; bb440_armed_track=0xFFu;
    bb440_rec_mode=BB440_REC_OFF; bb430_seq_record=0u; bb440_click_rem=0u;
    bb430_seq_noteoff_fm();
    if (bb430_page==BB430_PAGE_SEQ) bb431_seq_mark((uint16_t)(BB431_SEQ_HEADER_MASK|bb431_seq_step_mask(old)|bb431_seq_step_mask(0u)|BB440_INFO_MASK));
    else if (bb430_page==BB430_PAGE_HOME) { bb903_mark(BB431_SEQ_HEADER_MASK); bb903_not_before=fm1_ticks()+2u*1000u*FM1_TICKS_PER_US; }
}

static void bb440_begin_take(uint32_t now)
{
    uint32_t track=bb440_armed_track<BB430_SEQ_TRACKS?(uint32_t)bb440_armed_track:(uint32_t)bb430_seq_track;
    if (track>=BB430_SEQ_TRACKS) return;
    bb440_capture_undo(track);
    if (bb440_rec_mode==BB440_REC_REC) bb440_clear_track(track);
    bb440_recording_active=1u; bb440_record_track=(uint8_t)track; bb440_armed_track=(uint8_t)track; bb430_seq_record=1u;
    bb430_seq_running=1u; bb430_seq_step=0u; bb440_transport_tick=0u;
    bb440_dispatch_tick(0u);
    bb440_clock_next_tick=now+bb440_ppqn_period_ticks();
    bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));
}

static void bb440_start_countin(void)
{
    uint32_t now=fm1_ticks();
    bb440_armed_track=bb430_seq_track;
    bb440_countin_active=1u; bb440_countin_tick=0u;
    bb440_countin_total=(uint32_t)bb440_countin_bars*384u;
    bb440_clock_next_tick=now+bb440_ppqn_period_ticks();
    bb440_click_fire(1u);
    bb431_seq_mark(BB440_INFO_MASK);
}

static void bb430_seq_toggle(void)
{
    if (bb430_seq_running || bb440_countin_active) { bb430_seq_stop(); return; }
    if (bb440_rec_mode==BB440_REC_WAIT) { bb431_seq_mark(BB440_INFO_MASK); return; }
    if (bb440_rec_mode==BB440_REC_REC || bb440_rec_mode==BB440_REC_OVR) {
        if (bb440_countin_bars) bb440_start_countin();
        else bb440_begin_take(fm1_ticks());
        return;
    }
    bb430_seq_start();
}

static __attribute__((noinline,used)) void bb430_seq_service(uint32_t now)
{
    uint32_t guard=0u,period=bb440_ppqn_period_ticks(),ct=bb440_click_ticks();
    if (bb440_countin_active) {
        while ((int32_t)(now-bb440_clock_next_tick)>=0 && guard<24u) {
            bb440_countin_tick++;
            if (ct && (bb440_countin_tick%ct)==0u) bb440_click_fire((bb440_countin_tick%384u)==0u);
            bb440_clock_next_tick+=period; guard++;
            if (bb440_countin_tick>=bb440_countin_total) {
                bb440_countin_active=0u; bb440_begin_take(now); return;
            }
        }
        if (guard>=24u && (int32_t)(now-bb440_clock_next_tick)>=0) bb440_clock_next_tick=now+period;
        return;
    }
    if (!bb430_seq_running) return;
    while ((int32_t)(now-bb440_clock_next_tick)>=0 && guard<24u) {
        bb440_transport_tick++;
        bb440_dispatch_tick(bb440_transport_tick);
        bb440_clock_next_tick+=period; guard++;
    }
    if (guard>=24u && (int32_t)(now-bb440_clock_next_tick)>=0) bb440_clock_next_tick=now+period;
}

static uint32_t bb440_record_target_step(uint32_t track,uint32_t local)
{
    uint32_t g,len;
    if (bb440_rec_timing==BB440_TIMING_QNTZ) return bb440_nearest_grid_step(track,local);
    if (bb440_rec_timing==BB440_TIMING_FREE) return bb440_nearest_straight_step(track,local);
    len=(uint32_t)bb440_seq_length[track]; if (!len) len=1u;
    g=bb440_grid_ticks(bb440_seq_grid[track]);
    return (local/g)%len;
}

static void bb440_store_event(uint32_t track,uint32_t step,uint32_t event,uint32_t local,uint32_t free_timing)
{
    if (track>=BB430_SEQ_TRACKS || step>=BB430_SEQ_STEPS) return;
    if (track==BB430_TRACK_DR) {
        if (event<BB_SAMPLE_PAD_COUNT) bb430_seq_event[track][step]|=(uint8_t)(1u<<event);
    } else {
        bb430_seq_event[track][step]=(uint8_t)event;
    }
    bb440_seq_velocity[track][step]=bb440_entry_velocity;
    bb440_seq_free[track][step]=(uint8_t)(free_timing!=0u);
    bb440_seq_raw_tick[track][step]=(uint16_t)local;
    if (track==BB430_TRACK_FM && bb440_fm_gate[step]<10u) bb440_fm_gate[step]=75u;
    bb440_seq_edit_step[track]=(uint8_t)step;
    bb431_seq_mark(bb431_seq_step_mask(step));
}

static void bb430_record_event(uint32_t event)
{
    uint32_t track=(uint32_t)bb430_seq_track,period,local,step,free_timing=0u;
    if (!bb440_recording_active || !bb430_seq_running || bb440_record_track!=track) return;
    period=bb440_track_period(track); local=bb440_transport_tick%period;
    step=bb440_record_target_step(track,local);
    if (bb440_rec_timing==BB440_TIMING_FREE) free_timing=1u;
    bb440_store_event(track,step,event,local,free_timing);
}

static void bb440_step_entry(uint32_t event)
{
    uint32_t track=(uint32_t)bb430_seq_track,step;
    if (track>=BB430_SEQ_TRACKS) return;
    step=(uint32_t)bb440_seq_edit_step[track];
    if (step>=(uint32_t)bb440_seq_length[track]) step=0u;
    bb440_capture_undo(track);
    bb440_store_event(track,step,event,bb440_step_tick(track,step),0u);
}

static void bb440_handle_key_event(uint32_t event)
{
    uint32_t track=(uint32_t)bb430_seq_track;
    if (bb440_countin_active) return;
    if (!bb430_seq_running && bb440_rec_mode==BB440_REC_WAIT) {
        bb440_capture_undo(track); bb440_clear_track(track);
        bb440_rec_mode=BB440_REC_REC; bb440_recording_active=1u; bb440_record_track=(uint8_t)track; bb440_armed_track=(uint8_t)track; bb430_seq_record=1u;
        bb430_seq_running=1u; bb430_seq_step=0u; bb440_transport_tick=0u;
        bb440_dispatch_tick(0u); bb440_clock_next_tick=fm1_ticks()+bb440_ppqn_period_ticks();
        bb440_store_event(track,0u,event,0u,0u);
        bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));
        return;
    }
    if (bb430_seq_running && bb440_recording_active && bb440_record_track==track) {
        bb430_record_event(event); return;
    }
    if (!bb430_seq_running && bb440_rec_mode==BB440_REC_OFF) bb440_step_entry(event);
}

static __attribute__((noinline,used)) void bb431_seq_clear_current(void)
{
    uint32_t track=(uint32_t)bb430_seq_track,step;
    if (track>=BB430_SEQ_TRACKS || bb440_recording_active || bb440_countin_active) return;
    step=(uint32_t)bb440_seq_edit_step[track]; if (step>=BB430_SEQ_STEPS) step=0u;
    bb440_capture_undo(track);
    if (track==BB430_TRACK_DR) bb430_seq_event[track][step]&=(uint8_t)~(1u<<bb440_drum_selected_pad);
    else bb430_seq_event[track][step]=BB430_EVENT_EMPTY;
    bb440_seq_free[track][step]=0u; bb440_seq_raw_tick[track][step]=0u;
    bb431_seq_mark(bb431_seq_step_mask(step));
}

static __attribute__((noinline,used)) void bb440_quantize_current(void)
{
    uint8_t ev[BB430_SEQ_STEPS],vel[BB430_SEQ_STEPS],fr[BB430_SEQ_STEPS];
    uint16_t raw[BB430_SEQ_STEPS],gate[BB430_SEQ_STEPS],best[BB430_SEQ_STEPS];
    uint32_t s,t=(uint32_t)bb430_seq_track,len,period,target,d;
    if (t>=BB430_SEQ_TRACKS || bb440_recording_active || bb440_countin_active) return;
    bb440_capture_undo(t); len=(uint32_t)bb440_seq_length[t]; period=bb440_track_period(t);
    for (s=0u;s<BB430_SEQ_STEPS;s++) {
        ev[s]=(uint8_t)(t==BB430_TRACK_DR?0u:BB430_EVENT_EMPTY);
        vel[s]=bb440_entry_velocity; fr[s]=0u; raw[s]=0u; gate[s]=75u; best[s]=0xFFFFu;
    }
    for (s=0u;s<len;s++) if (bb440_event_active(t,s)) {
        uint32_t actual=bb440_seq_free[t][s]?(uint32_t)(bb440_seq_raw_tick[t][s]%period):bb440_step_tick(t,s)%period;
        target=bb440_nearest_grid_step(t,actual);
        d=bb440_circ_dist(actual,bb440_step_tick(t,target)%period,period);
        if (t==BB430_TRACK_DR) {
            ev[target]|=bb430_seq_event[t][s];
            if (d<best[target]) { vel[target]=bb440_seq_velocity[t][s]; best[target]=(uint16_t)d; }
        } else if (d<best[target]) {
            ev[target]=bb430_seq_event[t][s]; vel[target]=bb440_seq_velocity[t][s];
            gate[target]=t==BB430_TRACK_FM?bb440_fm_gate[s]:75u; best[target]=(uint16_t)d;
        }
    }
    for (s=0u;s<BB430_SEQ_STEPS;s++) {
        bb430_seq_event[t][s]=ev[s]; bb440_seq_velocity[t][s]=vel[s];
        bb440_seq_free[t][s]=fr[s]; bb440_seq_raw_tick[t][s]=raw[s];
        if (t==BB430_TRACK_FM) bb440_fm_gate[s]=gate[s];
    }
    bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));
}

static void bb440_half_double(uint32_t tool)
{
    uint32_t t=(uint32_t)bb430_seq_track,s,len,oldperiod;
    if (t>=BB430_SEQ_TRACKS || bb440_recording_active || bb440_countin_active) return;
    len=(uint32_t)bb440_seq_length[t];
    if (tool==BB440_TOOL_HALF) {
        if (len<=1u || (len&1u)) return;
        bb440_capture_undo(t); len>>=1; bb440_seq_length[t]=(uint8_t)len;
        for (s=len;s<BB430_SEQ_STEPS;s++) {
            bb430_seq_event[t][s]=(uint8_t)(t==BB430_TRACK_DR?0u:BB430_EVENT_EMPTY);
            bb440_seq_free[t][s]=0u; bb440_seq_raw_tick[t][s]=0u;
        }
    } else {
        if (len>32u) return;
        bb440_capture_undo(t); oldperiod=bb440_track_period(t);
        for (s=0u;s<len;s++) {
            bb430_seq_event[t][len+s]=bb430_seq_event[t][s];
            bb440_seq_velocity[t][len+s]=bb440_seq_velocity[t][s];
            bb440_seq_free[t][len+s]=bb440_seq_free[t][s];
            bb440_seq_raw_tick[t][len+s]=(uint16_t)(bb440_seq_raw_tick[t][s]+(bb440_seq_free[t][s]?oldperiod:0u));
            if (t==BB430_TRACK_FM) bb440_fm_gate[len+s]=bb440_fm_gate[s];
        }
        bb440_seq_length[t]=(uint8_t)(len*2u);
    }
    if (bb440_seq_edit_step[t]>=bb440_seq_length[t]) bb440_seq_edit_step[t]=(uint8_t)(bb440_seq_length[t]-1u);
    bb440_tools_open=0u; bb431_seq_mark((uint16_t)(BB430_SEQ_GRID_MASK|BB440_INFO_MASK));
}

static void bb440_cycle_rec_mode(void)
{
    uint32_t t=(uint32_t)bb430_seq_track;
    if (bb440_countin_active) { bb430_seq_stop(); return; }
    if (bb430_seq_running) {
        if (bb440_recording_active) {
            bb440_recording_active=0u; bb440_record_track=0xFFu; bb440_armed_track=0xFFu; bb440_rec_mode=BB440_REC_OFF; bb430_seq_record=0u;
        } else {
            bb440_capture_undo(t); bb440_rec_mode=BB440_REC_OVR; bb440_recording_active=1u; bb440_record_track=(uint8_t)t; bb440_armed_track=(uint8_t)t; bb430_seq_record=1u;
        }
    } else {
        bb440_rec_mode=(uint8_t)((bb440_rec_mode+1u)&3u);
        bb440_armed_track=bb440_rec_mode==BB440_REC_OFF?0xFFu:(uint8_t)t;
        bb430_seq_record=(uint8_t)(bb440_rec_mode!=BB440_REC_OFF);
    }
    bb431_seq_mark(BB440_INFO_MASK);
}

static void bb440_cycle_timing(void)
{
    bb440_rec_timing=(uint8_t)((bb440_rec_timing+1u)%3u); bb431_seq_mark(BB440_INFO_MASK);
}

static void bb440_toggle_mute(void)
{
    uint32_t t=(uint32_t)bb430_seq_track;
    if (t<BB430_SEQ_TRACKS) { bb440_seq_mute[t]^=1u; bb431_seq_mark(BB440_INFO_MASK); }
}

static void bb440_cycle_countin(void)
{
    bb440_countin_bars=(uint8_t)((bb440_countin_bars+1u)%3u); bb431_seq_mark(BB440_INFO_MASK);
}

static void bb440_toggle_click(void)
{
    bb440_click_on^=1u; if (!bb440_click_on) bb440_click_rem=0u; bb431_seq_mark(BB440_INFO_MASK);
}

static void bb440_fm_gate_nudge(int32_t delta)
{
    uint32_t s=(uint32_t)bb440_seq_edit_step[BB430_TRACK_FM]; int32_t g,inc;
    if (!delta || s>=BB430_SEQ_STEPS || !bb440_event_active(BB430_TRACK_FM,s)) return;
    g=(int32_t)bb440_fm_gate[s]; inc=g<200?5:(g<800?25:100);
    g+=delta*inc; if (g<10) g=10; if (g>6400) g=6400; bb440_fm_gate[s]=(uint16_t)g;
    bb431_seq_mark(BB440_INFO_MASK);
}

static void bb440_fm_event_cursor(int32_t delta)
{
    int32_t s=(int32_t)bb440_seq_edit_step[BB430_TRACK_FM],n; uint32_t i;
    if (!delta) return;
    for (i=0u;i<BB430_SEQ_STEPS;i++) {
        n=s+(delta>0?1:-1); if (n<0) n=BB430_SEQ_STEPS-1; if (n>=BB430_SEQ_STEPS) n=0; s=n;
        if (bb440_event_active(BB430_TRACK_FM,(uint32_t)s)) { bb440_seq_edit_step[BB430_TRACK_FM]=(uint8_t)s; break; }
    }
    bb431_seq_mark(BB430_SEQ_GRID_MASK);
}

static void bb430_seq_keys(uint32_t notes)
{
    uint32_t pressed=notes&~bb430_seq_prev_notes,k,oldtrack=(uint32_t)bb430_seq_track;
    if (bb430_seq_return_page==BB430_PAGE_SAMPLER) {
        bb410_track_keys(notes); bb430_seq_track=bb410_active_track;
        if (oldtrack!=(uint32_t)bb430_seq_track && !bb430_seq_running && !bb440_countin_active) {
            bb440_rec_mode=BB440_REC_OFF; bb440_armed_track=0xFFu; bb430_seq_record=0u;
        }
        for (k=0u;k<BB_CHOP_COUNT;k++) if (pressed&(1u<<k)) {
            bb430_seq_trigger_sampler((uint32_t)bb430_seq_track,k,127u);
            bb440_handle_key_event(k); break;
        }
        bb_sample_from_keys(0u); bb_fm_from_keys(0u);
    } else if (bb430_seq_track==BB430_TRACK_FM) {
        bb_sample_from_keys(0u); bb_fm_from_keys(notes);
        for (k=0u;k<27u;k++) if (pressed&(1u<<k)) { bb440_handle_key_event(k); break; }
    } else {
        uint32_t pad;
        bb_sample_from_keys(0u); bb_fm_from_keys(0u);
        for (k=0u;k<BB_SAMPLE_PAD_COUNT;k++) if (pressed&(1u<<k)) {
            pad=(uint32_t)BB432_DRUM_KEY_TO_PAD[k]; bb440_drum_selected_pad=(uint8_t)pad;
            bb_sample_trigger(pad); bb440_handle_key_event(pad);
        }
    }
    bb430_seq_prev_notes=notes;
}
