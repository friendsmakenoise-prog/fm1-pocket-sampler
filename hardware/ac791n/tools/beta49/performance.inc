/* Beta 4.9 hardware performance mode adapted from desktop SynthPerformance.
 * Four modes, ten chord definitions, four ARP patterns, five divisions,
 * independently scheduled printed ARP tick events. Bounded to two MSFA voices.
 * MIDI pitch is the FM-1 key index 0..26 (maps to 53..79 in the voice core).
 */
#define BB49_NOTES 27u
#define BB49_MASK 0x07FFFFFFu
#define BB49_PRINT_MAX 256u
static const char BB49_MARKER[] __attribute__((used))="FM PERFORMANCE CHORD ARP 951";
static uint8_t bb49_perf_open;
static uint8_t bb49_mode,bb49_chord,bb49_pattern,bb49_rate=1u,bb49_gate=75u;
static uint8_t bb49_user_count=4u;
static int8_t bb49_user_intervals[6]={0,3,7,10,0,0};
static uint32_t bb49_physical,bb49_prev_physical,bb49_newest_serial=1u;
static uint32_t bb49_chord_rec_prev;
static uint32_t bb49_note_serial[BB49_NOTES];
static uint8_t bb49_arp_note=0xFFu,bb49_arp_index,bb49_arp_dir=1u;
static uint32_t bb49_random=0x1f2e3d4cu,bb49_arp_off;
static uint32_t bb49_local_tick,bb49_local_next;
static uint8_t bb49_local_running;
typedef struct { uint16_t tick; uint8_t key,gate; } bb49_print_event_t;
static bb49_print_event_t bb49_print[BB49_PRINT_MAX],bb49_print_undo[BB49_PRINT_MAX];
static uint16_t bb49_print_count,bb49_print_undo_count;
static uint8_t bb49_print_undo_valid;
static const char *const bb49_modes[4]={"POLY","MONO","CHORD","ARP"};
static const char *const bb49_chords[10]={"SINGLE","MAJOR","MINOR","7","MAJ7","MIN7","SUS2","SUS4","OCT","USER"};
static const char *const bb49_patterns[4]={"UP","DOWN","UPDN","RND"};
static const char *const bb49_rates[5]={"1/8","1/16","1/32","1/8T","1/16T"};

static uint32_t bb49_rate_ticks(void)
{
    static const uint8_t divs[5]={48u,24u,12u,32u,16u};
    return divs[bb49_rate%5u];
}
static uint32_t bb49_chord_bits(uint32_t root)
{
    static const uint8_t counts[9]={1u,3u,3u,4u,4u,4u,3u,3u,2u};
    static const int8_t shapes[9][4]={{0,0,0,0},{0,4,7,0},{0,3,7,0},
        {0,4,7,10},{0,4,7,11},{0,3,7,10},{0,2,7,0},
        {0,5,7,0},{0,12,0,0}};
    uint32_t i,result=0u,n,count;
    if(root>=BB49_NOTES)return 0u;
    count=bb49_chord==9u?bb49_user_count:counts[bb49_chord%9u];
    for(i=0u;i<count;i++){
        int32_t pitch=(int32_t)root+(bb49_chord==9u?(int32_t)bb49_user_intervals[i]:(int32_t)shapes[bb49_chord%9u][i]);
        if(pitch>=0 && pitch<(int32_t)BB49_NOTES){n=(uint32_t)pitch;result|=1u<<n;}
    }
    return result;
}
static uint32_t bb49_chord_pool(uint32_t physical)
{
    uint32_t k,result=0u;
    for(k=0u;k<BB49_NOTES;k++)if(physical&(1u<<k))result|=bb49_chord_bits(k);
    return result;
}
static uint32_t bb49_two_lowest(uint32_t mask)
{
    uint32_t k,count=0u,result=0u;
    for(k=0u;k<BB49_NOTES;k++)if(mask&(1u<<k)){
        result|=1u<<k;if(++count==2u)break;
    }
    return result;
}
/* Physical edge serials make MONO last-note priority and key release stable. */
static __attribute__((noinline,used)) uint32_t bb49_perf_map(uint32_t physical)
{
    uint32_t k,new_keys,serial=0u,selected=BB49_NOTES;
    physical&=BB49_MASK;
    new_keys=physical&~bb49_prev_physical;
    for(k=0u;k<BB49_NOTES;k++)if(new_keys&(1u<<k))bb49_note_serial[k]=bb49_newest_serial++;
    bb49_prev_physical=physical;bb49_physical=physical;
    if(bb49_mode==3u)return bb49_arp_note<BB49_NOTES?(1u<<bb49_arp_note):0u;
    if(bb49_mode==0u)return physical; /* proven no-steal allocator chooses voices */
    if(bb49_mode==2u)return bb49_two_lowest(bb49_chord_pool(physical));
    for(k=0u;k<BB49_NOTES;k++)if((physical&(1u<<k))&&bb49_note_serial[k]>=serial){serial=bb49_note_serial[k];selected=k;}
    return selected<BB49_NOTES?1u<<selected:0u;
}
/* Wrapper keeps the inherited single-running-route validator exact. */
static void bb49_stopped_play(uint32_t physical){bb48_drive(physical);}
static void bb49_perf_reset(void)
{
    bb49_arp_note=0xFFu;bb49_arp_index=0u;bb49_arp_dir=1u;
    bb49_arp_off=0u;bb49_local_tick=0u;bb49_local_running=0u;
    bb49_prev_physical=0u;bb49_physical=0u;bb49_chord_rec_prev=0u;
}
static void bb49_capture_chord(uint32_t physical)
{
    uint32_t i,root=BB49_NOTES,count=0u;
    for(i=0u;i<BB49_NOTES;i++)if(physical&(1u<<i)){
        if(root==BB49_NOTES)root=i;
        if(count<6u)bb49_user_intervals[count++]=(int8_t)(i-root);
    }
    if(count<2u)return;
    bb49_user_count=(uint8_t)count;bb49_chord=9u;
}
static uint32_t bb49_random_next(void)
{
    uint32_t x=bb49_random;x^=x<<13;x^=x>>17;x^=x<<5;
    bb49_random=x;return x;
}
static uint32_t bb49_pick_arp(uint32_t pool)
{
    uint32_t keys[BB49_NOTES],count=0u,k,index;
    for(k=0u;k<BB49_NOTES;k++)if(pool&(1u<<k))keys[count++]=k;
    if(!count)return BB49_NOTES;
    if(bb49_pattern==3u)return keys[bb49_random_next()%count];
    if(bb49_pattern==1u){index=count-1u-(bb49_arp_index%count);bb49_arp_index=(uint8_t)((bb49_arp_index+1u)%count);return keys[index];}
    if(bb49_pattern==2u){
        if(bb49_arp_index>=count)bb49_arp_index=(uint8_t)(count-1u);
        index=bb49_arp_index;
        if(count>1u){
            if(bb49_arp_dir){if((uint32_t)bb49_arp_index+1u>=count){bb49_arp_dir=0u;--bb49_arp_index;}else ++bb49_arp_index;}
            else{if(bb49_arp_index==0u){bb49_arp_dir=1u;++bb49_arp_index;}else --bb49_arp_index;}
        }
        return keys[index];
    }
    index=bb49_arp_index%count;bb49_arp_index=(uint8_t)((bb49_arp_index+1u)%count);return keys[index];
}
static void bb49_print_clear(void){bb49_print_count=0u;}
static void bb49_print_capture_undo(void)
{
    uint32_t i;bb49_print_undo_valid=1u;bb49_print_undo_count=bb49_print_count;
    for(i=0u;i<bb49_print_count;i++)bb49_print_undo[i]=bb49_print[i];
}
static void bb49_print_restore_undo(void)
{
    uint32_t i;if(!bb49_print_undo_valid)return;
    bb49_print_count=bb49_print_undo_count;
    for(i=0u;i<bb49_print_count;i++)bb49_print[i]=bb49_print_undo[i];
    bb49_print_undo_valid=0u;
}
static void bb49_print_note(uint32_t tick,uint32_t key,uint32_t rate)
{
    uint32_t i,period=bb440_track_period(BB430_TRACK_FM),gate_ticks;
    if(!period||key>=BB49_NOTES)return;
    tick%=period;gate_ticks=(rate*(uint32_t)bb49_gate)/100u;
    if(!gate_ticks)gate_ticks=1u;
    if(gate_ticks>255u)gate_ticks=255u;
    for(i=0u;i<bb49_print_count;i++)if(bb49_print[i].tick==tick){
        bb49_print[i].key=(uint8_t)key;bb49_print[i].gate=(uint8_t)gate_ticks;return;
    }
    if(bb49_print_count>=BB49_PRINT_MAX)return;
    bb49_print[bb49_print_count].tick=(uint16_t)tick;
    bb49_print[bb49_print_count].key=(uint8_t)key;
    bb49_print[bb49_print_count].gate=(uint8_t)gate_ticks;
    ++bb49_print_count;
}
static void bb49_print_step_clear(uint32_t step)
{
    uint32_t i=0u,j=0u,start=bb440_step_tick(BB430_TRACK_FM,step);
    uint32_t duration=bb440_grid_ticks(bb440_seq_grid[BB430_TRACK_FM]);
    uint32_t period=bb440_track_period(BB430_TRACK_FM);
    if(period==0u)return;
    start%=period;
    for(i=0u;i<bb49_print_count;i++){
        uint32_t local=bb49_print[i].tick,delta=(local+period-start)%period;
        if(delta>=duration)bb49_print[j++]=bb49_print[i];
    }
    bb49_print_count=(uint16_t)j;
}
static void bb49_print_resize(uint32_t old_period,uint32_t new_period,uint32_t doubling)
{
    uint32_t i,j=0u,original=bb49_print_count;
    if(!new_period)return;
    if(doubling){
        if(original>BB49_PRINT_MAX/2u)return;
        for(i=0u;i<original;i++){
            bb49_print[original+i]=bb49_print[i];
            bb49_print[original+i].tick=(uint16_t)((uint32_t)bb49_print[i].tick+old_period);
        }
        bb49_print_count=(uint16_t)(original*2u);
    }else{
        for(i=0u;i<original;i++)if(bb49_print[i].tick<new_period)bb49_print[j++]=bb49_print[i];
        bb49_print_count=(uint16_t)j;
    }
}
/* Desktop print behaviour: live ARP owns its grid while held+recording;
 * stored events resume playback automatically when keys are released. */
static __attribute__((noinline,used)) void bb49_process_tick(uint32_t tick)
{
    uint32_t period,rate=bb49_rate_ticks(),pool,key,i,live_owner=0u,changed=0u;
    if(bb49_mode==3u){
        if(bb49_arp_note<BB49_NOTES && (int32_t)(tick-bb49_arp_off)>=0){bb49_arp_note=0xFFu;changed=1u;}
        pool=bb49_chord_pool(bb49_physical);
        if(rate&&(tick%rate)==0u&&pool){
            key=bb49_pick_arp(pool);
            if(key<BB49_NOTES){
                bb49_arp_note=(uint8_t)key;
                bb49_arp_off=tick+((rate*bb49_gate/100u)?(rate*bb49_gate/100u):1u);
                changed=1u;
                if(bb430_seq_running&&bb440_recording_active&&bb440_record_track==BB430_TRACK_FM){
                    bb49_print_note(tick,key,rate);live_owner=1u;
                }
            }
        }
    }
    if(bb430_seq_running && !bb440_seq_mute[BB430_TRACK_FM]){
        period=bb440_track_period(BB430_TRACK_FM);
        if(period)for(i=0u;i<bb49_print_count;i++)if(bb49_print[i].tick==tick%period){
            key=bb49_print[i].key;if(key>=BB49_NOTES||live_owner)continue;
            /* Re-trigger the same pitch without affecting an unrelated held note. */
            if(bb48_seq_mask&(1u<<key)){bb48_seq_mask&=~(1u<<key);bb48_drive(bb49_physical);}
            bb48_seq_mask|=1u<<key;
            bb48_seq_off_tick[key]=tick+(uint32_t)bb49_print[i].gate;
            changed=1u;
        }
    }
    if(changed)bb48_drive(bb49_physical);
}
static void bb49_service_local(uint32_t now)
{
    uint32_t period,guard=0u,pool;
    if(bb430_seq_running){bb49_local_running=0u;return;}
    if(bb49_mode!=3u){bb49_local_running=0u;return;}
    pool=bb49_chord_pool(bb49_physical);
    if(!pool){bb49_local_running=0u;if(bb49_arp_note<BB49_NOTES){bb49_arp_note=0xFFu;bb48_drive(bb49_physical);}return;}
    period=bb440_ppqn_period_ticks();if(!period)return;
    if(!bb49_local_running){
        bb49_local_running=1u;bb49_local_tick=0u;bb49_local_next=now+period;
        bb49_arp_index=0u;bb49_arp_dir=1u;bb49_process_tick(0u);
    }
    while((int32_t)(now-bb49_local_next)>=0&&guard++<16u){
        ++bb49_local_tick;bb49_local_next+=period;bb49_process_tick(bb49_local_tick);
    }
    if(guard>=16u&&(int32_t)(now-bb49_local_next)>=0)bb49_local_next=now+period;
}
static void bb49_perf_controls(void)
{
    int32_t pre=fm1_in.enc_steps[BB40_ENC_PRESETS],k1=fm1_in.enc_steps[BB40_ENC_K1],
        k2=fm1_in.enc_steps[BB40_ENC_K2],k3=fm1_in.enc_steps[BB40_ENC_K3],k4=fm1_in.enc_steps[BB40_ENC_K4],n;
    uint32_t i;for(i=0u;i<FM1_NENC;i++)fm1_in.enc_steps[i]=0;
    if(k1){n=(int32_t)bb49_mode+k1;while(n<0)n+=4;bb49_mode=(uint8_t)(n%4);bb49_perf_reset();}
    if(k2){n=(int32_t)bb49_chord+k2;while(n<0)n+=10;bb49_chord=(uint8_t)(n%10);}
    if(k3){n=(int32_t)bb49_rate+k3;while(n<0)n+=5;bb49_rate=(uint8_t)(n%5);}
    if(k4){n=(int32_t)bb49_gate+k4*5;if(n<10)n=10;if(n>100)n=100;bb49_gate=(uint8_t)n;}
    if(pre){n=(int32_t)bb49_pattern+pre;while(n<0)n+=4;bb49_pattern=(uint8_t)(n%4);bb49_arp_index=0u;bb49_arp_dir=1u;}
    if(k1||k2||k3||k4||pre)bb430_mark_page();
}
static void bb49_render_perf(uint16_t *px,uint32_t sy)
{
    char gate[4],held[4],count[4];uint32_t i,n=0u;
    for(i=0u;i<BB49_NOTES;i++)if(bb49_physical&(1u<<i))++n;
    bb40_num3(gate,bb49_gate);bb40_num3(held,n);bb40_num3(count,bb49_print_count);
    bb903_rect(px,sy,0u,0u,240u,5u,BB40_PINK);
    bb903_text(px,sy,8u,9u,"SYNTH PERFORMANCE",BB40_PINK,2);
    bb903_text(px,sy,8u,53u,"MODE",BB_DIM,1);bb903_text(px,sy,55u,53u,bb49_modes[bb49_mode],BB_CYAN,2);
    bb903_text(px,sy,8u,83u,"CHORD",BB_DIM,1);bb903_text(px,sy,65u,83u,bb49_chords[bb49_chord],BB_WHITE,2);
    bb903_text(px,sy,8u,113u,"ARP",BB_DIM,1);bb903_text(px,sy,47u,113u,bb49_patterns[bb49_pattern],BB_CYAN,1);
    bb903_text(px,sy,100u,113u,bb49_rates[bb49_rate],BB_WHITE,1);
    bb903_text(px,sy,165u,113u,"GATE",BB_DIM,1);bb903_text(px,sy,202u,113u,gate,BB_WHITE,1);
    bb903_text(px,sy,8u,143u,"HELD",BB_DIM,1);bb903_text(px,sy,51u,143u,held,BB_GREEN,1);
    bb903_text(px,sy,99u,143u,"PRINT",BB_DIM,1);bb903_text(px,sy,151u,143u,count,BB_GREEN,1);
    bb903_text(px,sy,8u,169u,"K1 MODE K2 CHORD K3 RATE",BB_WHITE,1);
    bb903_text(px,sy,8u,185u,"K4 GATE PRESETS ARP PAT",BB_WHITE,1);
    bb903_text(px,sy,8u,201u,"HOLD 2 KEYS + SEL USER",BB_GREEN,1);
    bb903_text(px,sy,8u,220u,"ARP CLOSE - 2 VOICE LIMIT",BB_DIM,1);
}
