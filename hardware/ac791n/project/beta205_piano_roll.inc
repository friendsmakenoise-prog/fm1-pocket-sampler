/* SPDX-License-Identifier: GPL-3.0-only */
/* B205 piano-roll editor; existing note arrays are the only event storage.
 * Include after bass helpers and before the Bass sequencer renderer. */
static const char BB205_MARK[] __attribute__((used))="B205 EDITABLE PIANO ROLL";
static uint8_t bb205_pitch[2]={60u,48u};
static uint8_t bb205_message;
static uint32_t bb205_bass(void){return bb430_page==BB65_PAGE_BASS_SEQ;}
static uint32_t bb205_length(uint32_t bass){return bass?bb65_length:bb440_seq_length[BB430_TRACK_FM];}
static uint32_t bb205_step(uint32_t bass){return bass?bb65_edit_step:bb440_seq_edit_step[BB430_TRACK_FM];}
static uint32_t bb205_grid(uint32_t bass){return bb440_grid_ticks(bass?bb66_grid:bb440_seq_grid[BB430_TRACK_FM]);}
static uint32_t bb205_midi(uint32_t step,uint32_t slot)
{
    uint32_t key=bb60_note_at(step,slot);
    if(key>=27u)return 255u;
    uint32_t m=bb62_seq_midi[slot][step];
    return m?m:bb62_clip_midi(53+(int32_t)key+12*(int32_t)bb61_seq_octave[slot][step]);
}
static uint32_t bb205_slot(uint32_t step,uint32_t pitch)
{
    uint32_t i;
    for(i=0u;i<BB60_SEQ_VOICES;i++)if(bb205_midi(step,i)==pitch)return i;
    return BB60_SEQ_VOICES;
}
static void bb205_set_slot(uint32_t s,uint32_t k,uint32_t note,uint32_t gate,int32_t octave,uint32_t midi)
{
    if(k==0u)bb430_seq_event[BB430_TRACK_FM][s]=(uint8_t)note;
    else if(k==1u)bb48_note2[s]=(uint8_t)note;
    else bb60_note[k-2u][s]=(uint8_t)note;
    bb60_gate_set(s,k,gate);
    bb61_seq_octave[k][s]=(int8_t)octave;
    bb62_seq_midi[k][s]=(uint8_t)midi;
}
/* Remove one chord member, compact slots so the primary event remains valid.
 * Preserve every remaining note's gate, key ID, MIDI pitch and octave. */
static void bb205_remove_fm(uint32_t s,uint32_t slot)
{
    uint32_t k,w=0u;
    for(k=0u;k<BB60_SEQ_VOICES;k++){
        uint32_t note=bb60_note_at(s,k);
        if(k==slot || note>=27u)continue;
        bb205_set_slot(s,w++,note,bb60_gate_at(s,k),bb61_seq_octave[k][s],bb62_seq_midi[k][s]);
    }
    for(;w<BB60_SEQ_VOICES;w++)bb205_set_slot(s,w,BB48_NONE,75u,0,0u);
    if(bb60_note_at(s,0u)>=27u){bb440_seq_free[BB430_TRACK_FM][s]=0u;bb440_seq_raw_tick[BB430_TRACK_FM][s]=0u;}
}
/* Choose an available physical note ID with matching chromatic pitch.
 * Prefer the current octave, then valid alternate octaves; never steal a
 * chord member with the same physical ID. Actual MIDI pitch is saved. */
static int bb205_key_for_pitch(uint32_t s,uint32_t pitch,int32_t *oct)
{
    int32_t pass,o,key;uint32_t i,used=0u;
    for(i=0u;i<BB60_SEQ_VOICES;i++){
        uint32_t k=bb60_note_at(s,i);if(k<27u)used|=1u<<k;
    }
    for(pass=-1;pass<5;pass++){
        o=pass<0?(int32_t)bb61_live_octave:pass-2;
        if(o < -2 || o > 2)continue;
        key=(int32_t)pitch-53-12*o;
        if(key>=0 && key<27 && !(used&(1u<<(uint32_t)key))){*oct=o;return key;}
    }
    return -1;
}
static uint32_t bb205_editable(void)
{
    return !bb430_seq_running && !bb440_countin_active && !bb440_recording_active &&
        !bb66_recording && !bb440_tools_open && !bb66_tools_open;
}
static void bb205_toggle(void)
{
    uint32_t bass=bb205_bass(),s=bb205_step(bass),pitch=bb205_pitch[bass],k;
    if(!bb205_editable()){bb205_message=1u;bb903_mark_full();return;}
    if(s>=bb205_length(bass) || s>=64u)return;
    bb205_message=0u;
    if(bass){
        if(pitch<36u || pitch>62u)return;
        bb66_snapshot();
        if(bb65_pattern[s]==pitch-36u){
            bb65_pattern[s]=BB65_NONE;bb66_gate[s]=75u;bb66_free[s]=0u;bb66_raw[s]=0u;
        }else{
            /* Mono replacement retains an existing note's timing and length. */
            if(bb65_pattern[s]>=27u)bb66_store(pitch-36u,bb66_step_tick(s),s,0u);
            else bb65_pattern[s]=(uint8_t)(pitch-36u);
        }
    }else{
        k=bb205_slot(s,pitch);
        if(k<BB60_SEQ_VOICES){bb440_capture_undo(BB430_TRACK_FM);bb205_remove_fm(s,k);}
        else{
            int32_t oct,key;
            for(k=0u;k<BB60_SEQ_VOICES;k++)if(bb60_note_at(s,k)>=27u)break;
            key=bb205_key_for_pitch(s,pitch,&oct);
            if(k>=BB60_SEQ_VOICES || key<0){bb205_message=2u;bb903_mark_full();return;}
            bb440_capture_undo(BB430_TRACK_FM);
            if(k==0u){
                /* New onset is grid-aligned. Adding to a chord preserves the
                 * common FREE timing and shared step velocity. */
                bb440_seq_free[BB430_TRACK_FM][s]=0u;
                bb440_seq_raw_tick[BB430_TRACK_FM][s]=(uint16_t)bb440_step_tick(BB430_TRACK_FM,s);
                bb440_seq_velocity[BB430_TRACK_FM][s]=bb440_entry_velocity;
            }
            bb205_set_slot(s,k,(uint32_t)key,75u,oct,pitch);
        }
    }
    bb903_mark_full();
}
static int32_t bb205_clamp(int32_t v,int32_t a,int32_t b){return v<a?a:(v>b?b:v);}
static void bb205_controls(void)
{
    uint32_t bass=bb205_bass(),len=bb205_length(bass),s=bb205_step(bass),i;
    int32_t d1=fm1_in.enc_steps[BB40_ENC_K1],d2=fm1_in.enc_steps[BB40_ENC_K2],
        d3=fm1_in.enc_steps[BB40_ENC_K3],d4=fm1_in.enc_steps[BB40_ENC_K4];
    for(i=0u;i<FM1_NENC;i++)fm1_in.enc_steps[i]=0;
    if(!len || len>64u || !(d1||d2||d3||d4))return;
    bb205_message=0u;
    s=(uint32_t)bb205_clamp((int32_t)s+d1,0,(int32_t)len-1);
    if(bass)bb65_edit_step=(uint8_t)s;else bb440_seq_edit_step[BB430_TRACK_FM]=(uint8_t)s;
    bb205_pitch[bass]=(uint8_t)bb205_clamp((int32_t)bb205_pitch[bass]+d2,bass?36:29,bass?62:103);
    uint32_t k=bass?(bb65_pattern[s]==bb205_pitch[bass]-36u?0u:BB60_SEQ_VOICES):bb205_slot(s,bb205_pitch[bass]);
    if((d3 || (!bass&&d4)) && !bb205_editable())bb205_message=1u;
    else if(k<BB60_SEQ_VOICES && (d3||(!bass&&d4))){
        uint32_t g=bass?bb66_gate[s]:bb60_gate_at(s,k);
        int32_t inc=g<200u?5:(g<800u?25:100);
        g=(uint32_t)bb205_clamp((int32_t)g+d3*inc,10,6400);
        if(bass){bb66_snapshot();bb66_gate[s]=(uint16_t)g;}
        else{
            bb440_capture_undo(BB430_TRACK_FM);bb60_gate_set(s,k,g);
            bb440_seq_velocity[BB430_TRACK_FM][s]=(uint8_t)bb205_clamp((int32_t)bb440_seq_velocity[BB430_TRACK_FM][s]+d4*4,1,127);
        }
    }
    if(bass&&d4)bb430_bpm=(uint16_t)bb205_clamp((int32_t)bb430_bpm+d4,40,240);
    bb903_mark_full();
}
/* 16 steps at 12 pixels; 12 visible chromatic rows at 10 pixels.
 * Use actual swung/FREE onsets and nominal gates, including wrap portions.
 * The existing voice/retrigger scheduler remains authoritative. */
static void bb205_bar(uint16_t *px,uint32_t sy,uint32_t pitch,uint32_t low,uint32_t start,
    uint32_t dur,uint32_t period,uint32_t view,uint32_t grid,uint16_t colour)
{
    int32_t y,a,b,n,limit;
    if(pitch<low || pitch>=low+12u || !period || !grid)return;
    y=48+(int32_t)(low+11u-pitch)*10;
    if(y+8<=(int32_t)sy || y>=(int32_t)(sy+BB903_STRIP_H))return;
    if(dur>period)dur=period;if(!dur)dur=1u;
    start%=period;
    if(view>=period)return;
    limit=(int32_t)(period-view);if(limit>(int32_t)(16u*grid))limit=(int32_t)(16u*grid);
    for(n=0;n<2;n++){
        a=(int32_t)start-(int32_t)view-n*(int32_t)period;
        b=a+(int32_t)dur;
        if(b<=0 || a>=limit)continue;
        if(a<0)a=0;if(b>limit)b=limit;
        int32_t x=40+a*12/(int32_t)grid;
        int32_t right=40+(b*12+(int32_t)grid-1)/(int32_t)grid;
        bb903_rect(px,sy,x,y+1,right>x?right-x:1,7,colour);
    }
}
static void bb205_render(uint16_t *px,uint32_t sy)
{
    uint32_t bass=bb205_bass(),len=bb205_length(bass),s=bb205_step(bass),
        grid=bb205_grid(bass),pitch=bb205_pitch[bass],i,j,k,low,first,play,period;
    char n[4],g[5],bpm[4],num[3];
    uint16_t colour=bass?0x07FFu:0xF81Fu;
    if(!len || len>64u || !grid || s>=len)return;
    low=(uint32_t)bb205_clamp((int32_t)pitch-5,bass?36:1,bass?51:116);
    first=(s/16u)*16u;period=len*grid;
    play=bass?bb66_current(bb440_transport_tick):bb430_seq_step;
    bb903_rect(px,sy,0,0,240,4,colour);
    bb903_text(px,sy,8,9,bass?"BASS ROLL":"FM ROLL",colour,2u);
    bb40_num3(bpm,bb430_bpm);bb903_text(px,sy,150,10,bpm,0xFFFFu,1u);
    bb903_text(px,sy,177,10,"BPM",0xFFFFu,1u);
    bb903_text(px,sy,8,28,bb430_seq_running?"PLAY":"STOP",bb430_seq_running?0x07E0u:0xFFFFu,1u);
    bb903_text(px,sy,52,28,"STEP",0xFFFFu,1u);
    bb682_number2(num,s+1u);bb903_text(px,sy,83,28,num,colour,1u);
    bb682_number2(num,len);bb903_text(px,sy,102,28,num,0xFFFFu,1u);
    bb903_text(px,sy,133,28,bass?(bb66_recording?"REC":"MONO"):(bb440_recording_active?"REC":"POLY"),0xFFFFu,1u);
    if(bb430_seq_running && play>=first && play<first+16u)
        bb903_rect(px,sy,40+(int32_t)(play-first)*12,40,12,5,0xF800u);
    if(sy<168u && sy+BB903_STRIP_H>48u){
        for(i=0u;i<12u;i++){
            uint32_t p=low+11u-i,y=48u+i*10u;
            if(y+10u<=sy||y>=sy+BB903_STRIP_H)continue;
            uint32_t pc=p%12u;
            uint32_t black=(pc==1u||pc==3u||pc==6u||pc==8u||pc==10u);
            bb40_num3(n,p);
            bb903_rect(px,sy,8,y,30,9,black?0x2104u:0xC618u);
            bb903_text(px,sy,12,y+1,n,black?0xFFFFu:0x0000u,1u);
            bb903_rect(px,sy,40,y,192,9,black?0x1082u:0x2104u);
            for(j=0u;j<16u;j++){
                if(first+j>=len)bb903_rect(px,sy,40+j*12u,y,12,9,0x0000u);
                bb903_rect(px,sy,40+j*12u,y,1,9,(j%4u)==0u?0x7BEFu:0x3186u);
            }
        }
        for(i=0u;i<len;i++){
            uint32_t at=bass?(bb66_free[i]?bb66_raw[i]%period:bb66_step_tick(i)%period):
              (bb440_seq_free[BB430_TRACK_FM][i]?bb440_seq_raw_tick[BB430_TRACK_FM][i]%period:bb440_step_tick(BB430_TRACK_FM,i)%period);
            if(bass){
                if(bb65_pattern[i]<27u)bb205_bar(px,sy,36u+bb65_pattern[i],low,at,
                  (grid*bb66_gate[i]+99u)/100u,period,first*grid,grid,colour);
            }else for(j=0u;j<BB60_SEQ_VOICES;j++){
                uint32_t p=bb205_midi(i,j);
                if(p<128u)bb205_bar(px,sy,p,low,at,(grid*bb60_gate_at(i,j)+99u)/100u,period,first*grid,grid,colour);
            }
        }
        /* White outline is the edit cursor, never indistinguishable from play. */
        int32_t x=40+(int32_t)(s-first)*12,y=48+(int32_t)(low+11u-pitch)*10;
        bb903_rect(px,sy,x,y,12,1,0xFFFFu);bb903_rect(px,sy,x,y+9,12,1,0xFFFFu);
        bb903_rect(px,sy,x,y,1,10,0xFFFFu);bb903_rect(px,sy,x+11,y,1,10,0xFFFFu);
    }
    k=bass?(bb65_pattern[s]==pitch-36u?0u:BB60_SEQ_VOICES):bb205_slot(s,pitch);
    bb40_num3(n,pitch);bb903_text(px,sy,8,174,"PITCH",colour,1u);bb903_text(px,sy,50,174,n,0xFFFFu,1u);
    bb903_text(px,sy,87,174,"GATE",colour,1u);
    if(k<BB60_SEQ_VOICES){
        bb67_number4(g,bass?bb66_gate[s]:bb60_gate_at(s,k));
        bb903_text(px,sy,120,174,g,0xFFFFu,1u);
    }else bb903_text(px,sy,120,174,"----",0xFFFFu,1u);
    if(!bass){bb40_num3(n,bb440_seq_velocity[BB430_TRACK_FM][s]);bb903_text(px,sy,166,174,"VEL",colour,1u);bb903_text(px,sy,194,174,n,0xFFFFu,1u);}
    bb903_text(px,sy,8,190,bb205_message==1u?"STOP TO EDIT":(bb205_message==2u?"CHORD FULL / KEY CONFLICT":
        ((bass?bb687_count:bb49_print_count)?"ARP EVENTS IN STEP VIEW":"SEL TOGGLE / HOLD UNDO")),bb205_message?0xFFE0u:0xFFFFu,1u);
    bb903_text(px,sy,8,206,bass?"K1 STEP K2 PITCH K3 LEN K4 BPM":"K1 STEP K2 PITCH K3 LEN K4 VEL",colour,1u);
    bb903_text(px,sy,8,222,bass?"EDIT GRID  SEL ADD/REPLACE":"EDIT GRID  SEL ADD/REMOVE",0xFFFFu,1u);
}
