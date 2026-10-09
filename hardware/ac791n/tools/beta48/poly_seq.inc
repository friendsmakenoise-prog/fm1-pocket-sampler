/* B-Boy hardware 4.8: bounded two-note FM sequencer, 96 PPQN.
 * No heap allocations; reuse Beta 4.7.1's two live MSFA voice slots.
 * Mono diagnostic path remains linked for recovery/reference but is not
 * called for sequenced FM playback.
 */
static const char BB48_SEQ_MARKER[] __attribute__((used)) = "FM TWO NOTE SEQ 949";
#define BB48_NONE 0xFFu
static uint8_t bb48_note2[BB430_SEQ_STEPS];
static uint16_t bb48_gate2[BB430_SEQ_STEPS];
static uint8_t bb48_undo_note2[BB430_SEQ_STEPS];
static uint16_t bb48_undo_gate2[BB430_SEQ_STEPS];
static uint32_t bb48_seq_mask;
static uint32_t bb48_seq_off_tick[27];
static uint32_t bb48_held_physical;
static uint8_t bb48_record_active[2],bb48_record_note[2],bb48_record_step[2],bb48_record_slot[2];
static uint32_t bb48_record_begin[2];

static __attribute__((noinline,used)) void bb48_drive(uint32_t notes)
{
    bb48_held_physical=notes&0x07FFFFFFu;
    bb47_poly_keys(bb48_held_physical | bb48_seq_mask);
}

/* Sequenced note gates are independent by pitch and survive across steps. */
static __attribute__((noinline,used)) void bb48_tick_noteoffs(uint32_t tick)
{
    uint32_t k,old=bb48_seq_mask;
    for(k=0u;k<27u;k++) if ((bb48_seq_mask&(1u<<k)) &&
        (int32_t)(tick-bb48_seq_off_tick[k])>=0) bb48_seq_mask&=~(1u<<k);
    if (old!=bb48_seq_mask) bb48_drive(bb48_held_physical);
}

static __attribute__((noinline,used)) void bb48_step_play(uint32_t step,uint32_t abs_tick)
{
    uint32_t k,n,g,d,keys[2];
    uint16_t gates[2];
    if (step>=BB430_SEQ_STEPS) return;
    keys[0]=(uint32_t)bb430_seq_event[BB430_TRACK_FM][step];
    keys[1]=(uint32_t)bb48_note2[step];
    gates[0]=bb440_fm_gate[step]; gates[1]=bb48_gate2[step];
    for(n=0u;n<2u;n++) {
        k=keys[n]; if(k>=27u || (n==1u && k==keys[0])) continue;
        g=(uint32_t)gates[n]; if(g<10u) g=10u;
        d=(bb440_grid_ticks(bb440_seq_grid[BB430_TRACK_FM])*g+99u)/100u;
        if (!d) d=1u;
        /* A repeated pitch gets a fresh key edge. Existing held OTHER keys
         * cannot be stolen; only released voices are reusable by 4.7.1. */
        if(bb48_seq_mask&(1u<<k)) {
            bb48_seq_mask&=~(1u<<k);
            bb48_drive(bb48_held_physical);
        }
        bb48_seq_off_tick[k]=abs_tick+d;
        bb48_seq_mask|=1u<<k;
    }
    bb48_drive(bb48_held_physical);
}

static void bb48_seq_reset(void)
{
    uint32_t k;
    bb48_seq_mask=0u;
    for(k=0u;k<27u;k++) bb48_seq_off_tick[k]=0u;
    bb48_drive(0u);
}

static void bb48_record_finish(uint32_t idx)
{
    uint32_t step,g,dt,pitch;
    if(idx>=2u || !bb48_record_active[idx])return;
    bb48_record_active[idx]=0u;
    if(!bb440_recording_active || !bb430_seq_running || bb440_record_track!=BB430_TRACK_FM)return;
    step=(uint32_t)bb48_record_step[idx]; pitch=(uint32_t)bb48_record_note[idx];
    if(step>=BB430_SEQ_STEPS)return;
    if(bb48_record_slot[idx]==0u && bb430_seq_event[BB430_TRACK_FM][step]!=pitch)return;
    if(bb48_record_slot[idx]==1u && bb48_note2[step]!=pitch)return;
    dt=bb440_transport_tick-bb48_record_begin[idx];if(!dt)dt=1u;
    g=bb440_grid_ticks(bb440_seq_grid[BB430_TRACK_FM]);
    dt=(dt*100u+g/2u)/g;if(dt<10u)dt=10u;if(dt>6400u)dt=6400u;
    if(bb48_record_slot[idx]==0u)bb440_fm_gate[step]=(uint16_t)dt;
    else bb48_gate2[step]=(uint16_t)dt;
    bb431_seq_mark(BB440_INFO_MASK);
}

static void bb48_record_release(uint32_t physical)
{
    uint32_t i;
    for(i=0u;i<2u;i++)if(bb48_record_active[i] &&
        !(physical&(1u<<bb48_record_note[i]))) bb48_record_finish(i);
}

static __attribute__((noinline,used)) void bb48_record_press(uint32_t note)
{
    uint32_t step,i,slot;
    if(note>=27u || !bb440_recording_active || !bb430_seq_running ||
       bb440_record_track!=BB430_TRACK_FM)return;
    step=(uint32_t)bb440_seq_edit_step[BB430_TRACK_FM];
    if(step>=BB430_SEQ_STEPS)return;
    if(bb430_seq_event[BB430_TRACK_FM][step]==note)slot=0u;
    else if(bb48_note2[step]==note)slot=1u;
    else return; /* no third voice, no orphan recorded event */
    for(i=0u;i<2u;i++)if(bb48_record_active[i] && bb48_record_note[i]==note)bb48_record_finish(i);
    for(i=0u;i<2u;i++)if(!bb48_record_active[i])break;
    if(i>=2u)return;
    bb48_record_active[i]=1u;bb48_record_note[i]=(uint8_t)note;
    bb48_record_step[i]=(uint8_t)step;bb48_record_slot[i]=(uint8_t)slot;
    bb48_record_begin[i]=bb440_transport_tick;
    if(slot==0u)bb440_fm_gate[step]=75u;
    else bb48_gate2[step]=75u;
}

static void bb48_record_cancel(void)
{
    bb48_record_active[0]=0u;bb48_record_active[1]=0u;
}
