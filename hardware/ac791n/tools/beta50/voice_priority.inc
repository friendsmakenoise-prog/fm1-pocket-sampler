/* Beta 5.0: musical note admission, without a third MSFA voice.
 * The inherited 4.7.1 allocator still performs actual release, fade and
 * retrigger. We only decide which two notes it should see on each update.
 * Physical input protects one held key (prefer the lowest for basslines).
 * Remaining slot(s) follow the most recent note-on, including sequenced
 * retriggers via the existing bb48_drive(0)/bb48_drive(mask) edge handoff.
 */
static const char BB50_MARKER[] __attribute__((used))="FM VOICE PRIORITY CLEAR 952";
static uint32_t bb50_prev_requested;
static uint32_t bb50_note_epoch[27];
static uint32_t bb50_epoch=1u;

static __attribute__((noinline,used)) uint32_t bb50_priority_mask(uint32_t physical,uint32_t sequenced)
{
    uint32_t requested=(physical|sequenced)&0x07FFFFFFu;
    uint32_t starts=requested & ~bb50_prev_requested;
    uint32_t selected=0u,k,protected_key=27u,count=0u,choice,stamp;
    /* Deasserted notes leave the allocator; a later press gets a new age. */
    for(k=0u;k<27u;k++) if(starts&(1u<<k))bb50_note_epoch[k]=++bb50_epoch;
    bb50_prev_requested=requested;
    for(k=0u;k<27u;k++)if(requested&(1u<<k))++count;
    if(count<=2u)return requested;
    /* One physically held key is protected if possible; in CHORD mode the
     * root (lowest generated note) remains anchored under melody playing. */
    for(k=0u;k<27u;k++)if(physical&(1u<<k)){
        protected_key=k;selected|=1u<<k;break;
    }
    /* Most recent remaining note takes the other slot. If there is no
     * physical anchor, take the two most recent sequenced/live events. */
    while(count>0u){
        choice=27u;stamp=0u;
        for(k=0u;k<27u;k++)if((requested&(1u<<k)) && !(selected&(1u<<k))){
            if(choice==27u || bb50_note_epoch[k]>stamp){
                choice=k;stamp=bb50_note_epoch[k];
            }
        }
        if(choice==27u)break;
        selected|=1u<<choice;
        if(protected_key<27u || (selected&(selected-1u)))break;
    }
    return selected;
}
