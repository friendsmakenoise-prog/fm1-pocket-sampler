"""B275 structural source edit of pinned B254 FULL LINK original, REVIEW ONLY.

Copies original loop unchanged except substituting detached state and the exact
actual mixer gain expression. No binary generation, no in-place repository edits.
"""
from pathlib import Path
import hashlib
MAIN_SHA='6c0b1264e54bd97c37b67d7b4b1ccf510b4022263be1a1b1ee9fc485fdb9297f'

def need(ok, msg):
    if not ok:raise ValueError('STOP B275: '+msg)
def once(s, old, new, tag):
    need(s.count(old)==1,tag+': expected one anchor, found '+str(s.count(old)))
    return s.replace(old,new,1)

def edit(main,transport,render):
    need(hashlib.sha256(main.encode()).hexdigest()==MAIN_SHA,'exact B254 source hash')
    origin=main
    # The original B254 source is the canonical arithmetic and branch ordering.
    start=main.index('static int32_t bb_sample_mix_one(int32_t synth)')
    loop_start=main.index('    for (pad = 0; pad < BB_SAMPLE_PAD_COUNT; pad++) {',start)
    loop_end=main.index('    /* The 16 simultaneous drum voices feed one bus/one filter pole. */',loop_start)
    original_loop=main[loop_start:loop_end]
    # Every replacement must have its original expression present.
    detached=original_loop
    swaps={
        'bb_sample_voice[pad]':'S->voice[pad]',
        'BB_SAMPLE_DATA[pad]':'S->data[pad]',
        'BB_SAMPLE_LENGTH[pad]':'S->length[pad]',
        'bb_sample_start_now(pad, v->pending_step_q16)':'b275_start(S,pad,v->pending_step_q16)',
        'bb164_velocity_full_q15[pad]':'S->full[pad]',
        'bb52_pad_velocity[pad]':'S->vel[pad]',
        'bb631_pad_gain_q8[pad]':'S->pad_gain[pad]',
        'bb53_gain_i32(sample24,4u)':'(S->mute?0:(int32_t)(((int64_t)sample24*(int64_t)S->level)/100))',
    }
    for a,b in swaps.items():
        need(a in detached,'missing original expression '+a)
        detached=detached.replace(a,b)
    assert 'bb_sample_start_now(' not in detached
    # All state snapshot inputs are frozen ahead of the mailbox publication.
    insert='''/* B275 review: snapshot before FM dispatch; CPU1 owns only detached state.
 * The 512-byte FM scratch is NOT touched until the FM worker completes all
 * three voices. Only its first 256 bytes hold the 64 int32 drum bus samples.
 * This output is bounded by 16*32124*(32767*255/127)/512 < 2^31.
 * The original live voices are changed ONLY after verified worker completion.
 */
typedef struct {
    bb_sample_voice_t voice[BB_SAMPLE_PAD_COUNT];
    uint8_t vel[BB_SAMPLE_PAD_COUNT],pending[BB_SAMPLE_PAD_COUNT];
    uint32_t full[BB_SAMPLE_PAD_COUNT];
    uint16_t pad_gain[BB_SAMPLE_PAD_COUNT];
    uint32_t length[BB_SAMPLE_PAD_COUNT];
    const uint8_t *data[BB_SAMPLE_PAD_COUNT];
    uint8_t level,mute;
} b275_drum_job_t;
_Static_assert(sizeof(b275_drum_job_t)==580u,"32-bit detached drum job ABI");
static b275_drum_job_t b275_shadow;
static uint8_t b275_parallel,b275_index;
extern b250_batch b251_batch;
_Static_assert(sizeof(((b250_batch *)0)->scratch.bus1)==256u,"drum scratch region");
_Static_assert(sizeof(bb_sample_voice_t)==20u,"drum voice native layout");
static void b275_start(b275_drum_job_t *S,uint32_t pad,uint32_t step_q16)
{
    bb_sample_voice_t *v;
    if(pad>=BB_SAMPLE_PAD_COUNT)return;
    v=&S->voice[pad];
    S->vel[pad]=S->pending[pad];
    S->full[pad]=(32767u*(uint32_t)S->vel[pad])/127u;
    v->phase_q16=0u;v->step_q16=step_q16;
    v->pending_step_q16=step_q16;v->retrigger_rem=0u;
    v->pending=0u;v->active=1u;
}
static int64_t b275_step(b275_drum_job_t *S)
{
    uint32_t pad;
    int64_t drum_bus=0;
@DETACHED_LOOP@
    return drum_bus;
}
void b275_snapshot(void)
{
    unsigned p;
    b275_parallel=b275_index=0;
    for(p=0;p<BB_SAMPLE_PAD_COUNT;p++){
        b275_shadow.voice[p]=bb_sample_voice[p];
        b275_shadow.vel[p]=bb52_pad_velocity[p];
        b275_shadow.pending[p]=bb52_pad_pending_velocity[p];
        b275_shadow.full[p]=bb164_velocity_full_q15[p];
        b275_shadow.pad_gain[p]=bb631_pad_gain_q8[p];
        b275_shadow.data[p]=BB_SAMPLE_DATA[p];
        b275_shadow.length[p]=BB_SAMPLE_LENGTH[p];
    }
    b275_shadow.level=bb53_level[4];b275_shadow.mute=bb53_mute[4];
}
void b275_worker(void)
{
    unsigned i;
    for(i=0;i<64u;i++){
        int64_t bus=b275_step(&b275_shadow);
        /* Rigorous envelope: |bus| <= 16*32124*65791/512 < 2^31. */
        b251_batch.scratch.bus1[i]=(int32_t)bus;
    }
}
static void b275_commit(void)
{
    unsigned p;
    for(p=0;p<BB_SAMPLE_PAD_COUNT;p++){
        bb_sample_voice[p]=b275_shadow.voice[p];
        bb52_pad_velocity[p]=b275_shadow.vel[p];
        bb52_pad_pending_velocity[p]=b275_shadow.pending[p];
        bb164_velocity_full_q15[p]=b275_shadow.full[p];
    }
    b275_parallel=1u;b275_index=0u;
}
uint32_t b275_input_digest(uint32_t h)
{
    /* Snapshot includes pad tables, mixer level, pointers and all voice state.
     * No padding is left uninitialized by resetting b275_shadow before use. */
    return b250_hash(h,&b275_shadow,sizeof b275_shadow);
}
uint32_t b275_output_digest(uint32_t h)
{
    h=b275_input_digest(h);
    return b250_hash(h,b251_batch.scratch.bus1,256u);
}
'''.replace('@DETACHED_LOOP@',detached)
    # Avoid digesting unspecified padding. Init entire snapshot. 'b250_copy'
    # read as 32-bit words, the struct is naturally rounded to four bytes.
    insert=insert.replace('    b275_parallel=b275_index=0;\n    for(p=',
        '    b275_parallel=b275_index=0;\n    {uint8_t *z=(uint8_t *)&b275_shadow;for(p=0;p<sizeof(b275_shadow);p++)z[p]=0u;}\n    for(p=')
    # *b250_hash* pointer points to snapshot with native word alignment.
    # Shared RAM coherency inherited from existing mailbox fences.
    main=main[:start]+('#ifdef B275_REVIEW_DRUM\n'+insert+'#endif\n')+main[start:]
    start=main.index('static int32_t bb_sample_mix_one(int32_t synth)')
    loop_start=main.index('    for (pad = 0; pad < BB_SAMPLE_PAD_COUNT; pad++) {',start)
    loop_end=main.index('    /* The 16 simultaneous drum voices feed one bus/one filter pole. */',loop_start)
    main=main[:loop_start]+'''#ifdef B275_REVIEW_DRUM
    if(b275_parallel){
        if(b275_index>=64u)b250_audio_fault();
        drum_bus=(int64_t)b251_batch.scratch.bus1[b275_index++];
    }else{
#endif
'''+main[loop_start:loop_end]+'''#ifdef B275_REVIEW_DRUM
    }
#endif
'''+main[loop_end:]
    src='''        b250_link *active251=b250_get_link();
        if(active251){
        bb_msfa_voice_t *v250[7]={&bb_voice,&bb47_extra_voice,&bb55_voice3,&bb55_voice4,&bb58_voice5,&bb58_voice6,&bb65_voice};
        int32_t *o250[7]={bb_msfa_block,bb47_extra_block,bb55_block3,bb55_block4,bb58_block5,bb58_block6,bb65_block};
        if(b250_render(active251,v250,o250)==B250_FATAL)b250_audio_fault();
        }else
'''
    replacement='''        b250_link *active251=b250_get_link();
#ifdef B275_REVIEW_DRUM
        b275_parallel=0u;
#endif
        if(active251){
        bb_msfa_voice_t *v250[7]={&bb_voice,&bb47_extra_voice,&bb55_voice3,&bb55_voice4,&bb58_voice5,&bb58_voice6,&bb65_voice};
        int32_t *o250[7]={bb_msfa_block,bb47_extra_block,bb55_block3,bb55_block4,bb58_block5,bb58_block6,bb65_block};
#ifdef B275_REVIEW_DRUM
        b275_snapshot();
        int b275_status=b250_render(active251,v250,o250);
        if(b275_status==B250_FATAL)b250_audio_fault();
        if(b275_status==B250_DONE)b275_commit();
#else
        if(b250_render(active251,v250,o250)==B250_FATAL)b250_audio_fault();
#endif
        }else
'''
    main=once(main,src,replacement,'FM dispatch scope')
    transport=once(transport,
        '    b250_worker(&b251_batch);\n    *result=b250_output(&b251_batch);',
        '''    b250_worker(&b251_batch);
#ifdef B275_REVIEW_DRUM
    b275_worker(); /* FM scratch is dead here; drum result uses bus1[0..63]. */
#endif
    *result=b250_output(&b251_batch);''','CPU1 compute')
    # Hash the snapshot before submission and hash final state and bus after
    # CPU1 finished. This preserves the existing mailbox ABI and the 1 ms cap.
    render=once(render,
        'static inline uint32_t b250_input(const b250_batch *b){return b250_hash(2166136261u,b->voice,sizeof b->voice);}',
        '''#ifdef B275_REVIEW_DRUM
extern void b275_worker(void);
extern uint32_t b275_input_digest(uint32_t h),b275_output_digest(uint32_t h);
#endif
static inline uint32_t b250_input(const b250_batch *b){
    uint32_t h=b250_hash(2166136261u,b->voice,sizeof b->voice);
#ifdef B275_REVIEW_DRUM
    return b275_input_digest(h);
#else
    return h;
#endif
}''','input digest')
    render=once(render,
        'static inline uint32_t b250_output(const b250_batch *b){return b250_hash(b250_input(b),b->out,sizeof b->out);}',
        '''static inline uint32_t b250_output(const b250_batch *b){
    uint32_t h=b250_hash(b250_input(b),b->out,sizeof b->out);
#ifdef B275_REVIEW_DRUM
    return b275_output_digest(h);
#else
    return h;
#endif
}''','output digest')
    need(main.count('b275_worker(void)')==1,'one worker implementation')
    need(main.count('b275_snapshot();')==1,'one snapshot')
    need(main.count('b275_commit();')==1,'one commit')
    need(main.count('b275_index++')==1,'one bus cursor')
    need(origin.count('bb_sample_mix_one(s)')==1,'sample mixer only one call')
    return main,transport,render,original_loop,detached
