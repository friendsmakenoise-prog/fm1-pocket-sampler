/* B288 host-only regression for B288's ACTUAL generated b250_render.h.
 * The JieLi render worker is mocked; this proves sequencing/fallback ABI,
 * not audio equivalence or physical deadlines. Never link in firmware.
 */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "b250_render.h"

static unsigned rendered, joined, submitted, retired, digest_notes;
static uint32_t first_render_slot;
static unsigned mode;
static const uint32_t basis=2166136261u;

uint8_t bb_msfa_voice_active(const bb_msfa_voice_t *v){(void)v;return 1;}
void bb_msfa_voice_compute(bb_msfa_voice_t *v,int32_t out[64]){
    (void)v;
    if(!rendered)first_render_slot=0u;
    ++rendered;
    for(unsigned j=0;j<64u;j++)out[j]=(int32_t)(rendered*100u+j);
}
uint32_t b275_input_digest(uint32_t h){return h^0x485533a1u;}
uint32_t b275_output_digest(uint32_t h){return b275_input_digest(h)^0x1445b2c8u;}
void b283_note_digest(void){++digest_notes;}
static int submit(void *ctx,uint32_t digest){
    (void)ctx;
    ++submitted;
    assert(rendered==0u);
    assert(digest==b275_input_digest(basis));
    return mode==3u?0:1;
}
static int join(void *ctx,uint32_t *digest){
    (void)ctx;
    ++joined;
    /* This is the critical architectural gate: the join must occur before
       CPU0 has spent an entire synth frame rendering all seven voices. */
    assert(rendered==1u);
    *digest=b275_output_digest(basis);
    if(mode==4u)*digest^=1u;
    if(mode==5u)return B250_FATAL;
    return mode==2u?B250_QUIESCENT:B250_DONE;
}
static int retire(void *ctx){
    (void)ctx;
    ++retired;
    assert(rendered==1u);
    return 1;
}
static void test(unsigned setting,int expected,unsigned expected_join,
                 unsigned expected_retire,unsigned expected_digest){
    bb_msfa_voice_t voice[7]={0};
    bb_msfa_voice_t *voices[7];
    int32_t audio[7][64]={0},*out[7];
    b250_batch batch={0};
    b250_link link={0};
    for(unsigned i=0;i<7u;i++){voices[i]=&voice[i];out[i]=audio[i];}
    link.ctx=0;link.batch=&batch;link.submit=submit;link.join=join;link.retire=retire;
    mode=setting;
    rendered=joined=submitted=retired=digest_notes=0u;first_render_slot=0xffffffffu;
    int result=b250_render(&link,voices,out);
    assert(result==expected);
    assert(submitted==1u);
    assert(joined==expected_join);
    assert(retired==expected_retire);
    assert(digest_notes==expected_digest);
    assert(rendered==(setting==5u?1u:7u));
    assert(first_render_slot==0u);
    if(setting!=5u)for(unsigned i=0;i<7u;i++)for(unsigned j=0;j<64u;j++)
        assert(audio[i][j]==(int32_t)((i+1u)*100u+j));
}
int main(void){
    test(1u,B250_DONE,1u,0u,0u);
    test(2u,B250_QUIESCENT,1u,0u,0u);
    test(3u,B250_QUIESCENT,0u,0u,0u);
    test(4u,B250_QUIESCENT,1u,1u,1u);
    test(5u,B250_FATAL,1u,0u,0u);
    puts("PASS B288 host handoff: DONE/QUIESCENT/NO_JOB/DIGEST/FATAL; seven local voices; join before final six");
    return 0;
}
