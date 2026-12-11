/* SPDX-License-Identifier: GPL-3.0-only */
/* Zero = legacy one grid step. Nonzero = absolute PPQN duration. */
#define BB209_GATE_MAX 6144u
#define BB209_GATE_BYTES (4u+2u*BB410_TRACKS*BB430_SEQ_STEPS)
static const char BB209_MARK[] __attribute__((used))="B209 RECORDED SLICE GATES";
static uint16_t bb209_gate[BB410_TRACKS][BB430_SEQ_STEPS];
static uint16_t bb209_undo_gate[BB430_SEQ_STEPS];
static uint32_t bb209_begin_tick;
static uint8_t bb209_pending,bb209_track,bb209_step,bb209_key;
static void bb209_finish(uint32_t tick)
{
    uint32_t dt;
    if(!bb209_pending)return;
    bb209_pending=0u;
    if(bb430_seq_event[bb209_track][bb209_step]!=bb209_key)return;
    dt=tick-bb209_begin_tick;
    if(!dt)dt=1u;if(dt>BB209_GATE_MAX)dt=BB209_GATE_MAX;
    bb209_gate[bb209_track][bb209_step]=(uint16_t)dt;
    bb431_seq_mark(BB440_INFO_MASK);
}
static void bb209_store(uint32_t track,uint32_t step,uint32_t key)
{
    if(track>=BB410_TRACKS)return;
    bb209_finish(bb440_transport_tick);
    bb209_gate[track][step]=0u;
    if(key<BB_CHOP_COUNT && bb430_seq_running && bb440_recording_active &&
       bb440_record_track==track && (bb203_modes[track][key]&BB203_GATE)){
        bb209_track=(uint8_t)track;bb209_step=(uint8_t)step;bb209_key=(uint8_t)key;
        bb209_begin_tick=bb440_transport_tick;bb209_pending=1u;
    }
}
static void bb209_poll(uint32_t notes)
{
    if(bb209_pending && (!bb430_seq_running || !bb440_recording_active ||
        bb440_record_track!=bb209_track || bb430_page!=BB430_PAGE_SEQ ||
        bb430_seq_return_page!=BB430_PAGE_SAMPLER || bb430_seq_track!=bb209_track ||
        bb410_active_track!=bb209_track || !(notes&(1u<<bb209_key))))
        bb209_finish(bb440_transport_tick);
}
static uint32_t bb209_duration(uint32_t track,uint32_t step)
{
    uint32_t d=bb209_gate[track][step];
    return d?d:bb440_grid_ticks(bb440_seq_grid[track]);
}
static int bb209_gate_valid(const uint8_t *p,size_t n)
{
    size_t i;
    if(!n)return 1;
    if(!p||n!=BB209_GATE_BYTES||p[0]!='S'||p[1]!='G'||p[2]!='0'||p[3]!='1')return 0;
    for(i=4u;i<n;i+=2u)if(((uint32_t)p[i]|((uint32_t)p[i+1u]<<8u))>BB209_GATE_MAX)return 0;
    return 1;
}
static int bb209_gate_pack(uint8_t *p)
{
    uint32_t t,s,i=4u,any=0u;
    for(t=0u;t<BB410_TRACKS;t++)for(s=0u;s<BB430_SEQ_STEPS;s++){
        uint32_t d=bb209_gate[t][s];if(d>BB209_GATE_MAX)return -1;any|=d;
    }
    if(!any)return 0;
    p[0]='S';p[1]='G';p[2]='0';p[3]='1';
    for(t=0u;t<BB410_TRACKS;t++)for(s=0u;s<BB430_SEQ_STEPS;s++){
        uint32_t d=bb209_gate[t][s];p[i++]=(uint8_t)d;p[i++]=(uint8_t)(d>>8u);
    }
    return (int)i;
}
static void bb209_gate_load(const uint8_t *p,size_t n)
{
    uint32_t t,s,i=4u;
    if(!bb209_gate_valid(p,n))return;
    bb209_pending=0u;
    for(t=0u;t<BB410_TRACKS;t++)for(s=0u;s<BB430_SEQ_STEPS;s++){
        bb209_gate[t][s]=n?(uint16_t)((uint32_t)p[i]|((uint32_t)p[i+1u]<<8u)):0u;i+=2u;
    }
}
