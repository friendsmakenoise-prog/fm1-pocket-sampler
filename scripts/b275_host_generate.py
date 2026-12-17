"""Generate an independent, deterministic host regression from the original loop.

b275_step is extracted from the exact native C patch, not reimplemented.
The reference loop is the original FM846 mixer loop from the source archive.
"""
from pathlib import Path

def build(host_source,patched_main):
    head=host_source[:host_source.index('static void ref_start(')]
    ref=host_source[host_source.index('static void ref_start('):host_source.index('static void det_start(')]
    p0=patched_main.index('typedef struct {\n    bb_sample_voice_t voice[BB_SAMPLE_PAD_COUNT];')
    p1=patched_main.index('void b275_snapshot(void)',p0)
    worker=patched_main[p0:p1]
    # Remove real-firmware-only globals, static assertions and externs.
    worker=worker.replace('_Static_assert(sizeof(b275_drum_job_t)==580u,"32-bit detached drum job ABI");\nstatic b275_drum_job_t b275_shadow;\nstatic uint8_t b275_parallel,b275_index;\nextern b250_batch b251_batch;\n_Static_assert(sizeof(((b250_batch *)0)->scratch.bus1)==256u,"drum scratch region");\n_Static_assert(sizeof(bb_sample_voice_t)==20u,"drum voice native layout");\n','')
    assert 'static int64_t b275_step' in worker
    # preprocessor aliases reference State's S but expansion for b275 job is equivalent.
    host=head+ref+'\n'+worker+'''
static void snapshot(b275_drum_job_t *j,const State *S){
    memset(j,0,sizeof(*j));
    for(unsigned p=0;p<16;p++){
        j->voice[p]=S->voice[p]; j->vel[p]=S->vel[p]; j->pending[p]=S->pending[p]; j->full[p]=S->full[p];
        j->pad_gain[p]=bb631_pad_gain_q8[p]; j->length[p]=BB_SAMPLE_LENGTH[p]; j->data[p]=BB_SAMPLE_DATA[p];
    }
    j->mute=mute;j->level=level;
}
static void commit(State *S,const b275_drum_job_t *j){
    for(unsigned p=0;p<16;p++){
        S->voice[p]=j->voice[p];S->vel[p]=j->vel[p];S->pending[p]=j->pending[p];S->full[p]=j->full[p];
    }
}
static uint32_t hash(uint32_t h,const void *v,size_t n){
    const uint32_t *w=(const uint32_t*)v;
    assert(n%4==0);
    for(size_t i=0;i<n/4;i++)h=(h^w[i])*16777619u;
    return h;
}
static uint32_t rng=1234567;
static uint32_t rnd(void){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;return rng;}
int main(void){
    unsigned long long count=0, fallback_blocks=0;
    for(unsigned p=0;p<16;p++){
        BB_SAMPLE_DATA[p]=samples[p];for(unsigned j=0;j<512;j++)samples[p][j]=(uint8_t)rnd();
    }
    for(unsigned trial=0;trial<20000;trial++){
        memset(&ref,0,sizeof(ref));level=(uint8_t)(rnd()%101);mute=(uint8_t)(rnd()%9==0);
        for(unsigned p=0;p<16;p++){
            BB_SAMPLE_LENGTH[p]=2+rnd()%511;bb631_pad_gain_q8[p]=(uint16_t)(rnd()%257);
            ref.pending[p]=(uint8_t)rnd();ref_start(p,32768+rnd()%98305);
            ref.voice[p].active=(uint8_t)(rnd()%2);
            ref.voice[p].phase_q16=(rnd()%BB_SAMPLE_LENGTH[p])<<16 | (rnd()&65535);
            ref.voice[p].pending=(uint8_t)(rnd()%2);
            ref.voice[p].retrigger_rem=rnd()%65;
            ref.voice[p].pending_step_q16=32768+rnd()%98305;
            ref.pending[p]=(uint8_t)rnd();
        }
        State actual=ref;
        b275_drum_job_t job;
        snapshot(&job,&actual);
        uint32_t input_digest=hash(2166136261u,&job,sizeof job);
        int32_t bus[64];
        for(unsigned i=0;i<64;i++){
            int64_t value=b275_step(&job);
            assert(value>=INT32_MIN && value<=INT32_MAX);
            bus[i]=(int32_t)value;
            ++count;
        }
        uint32_t output_digest=hash(hash(input_digest,&job,sizeof job),bus,sizeof bus);
        /* A damaged bus cannot pass the final digest. */
        bus[trial&63]^=1;
        assert(hash(hash(input_digest,&job,sizeof job),bus,sizeof bus)!=output_digest);
        bus[trial&63]^=1;
        assert(hash(hash(input_digest,&job,sizeof job),bus,sizeof bus)==output_digest);
        if(trial%7==0){
            /* Timeout/quiet: live state is untouched, CPU0 renders normally. */
            assert(!memcmp(&actual,&ref,sizeof ref));
            for(unsigned i=0;i<64;i++)(void)ref_one();
            for(unsigned i=0;i<64;i++)(void)ref_one();
            fallback_blocks++;
        }else{
            /* Success: copy drum state once, consume prerendered bus. */
            commit(&actual,&job);
            for(unsigned i=0;i<64;i++)assert((int64_t)bus[i]==ref_one());
            assert(!memcmp(&actual,&ref,sizeof ref));
        }
    }
    printf("PASS %llu output samples, 20000 randomized blocks, %llu quiet fallbacks; no state mismatch; job bytes %zu\\n",count,fallback_blocks,sizeof(b275_drum_job_t));
    return 0;
}
'''
    return host
