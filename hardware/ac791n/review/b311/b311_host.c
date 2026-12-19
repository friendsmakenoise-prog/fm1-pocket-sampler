/* SPDX-License-Identifier: GPL-3.0-only
 * B311 SOURCE/HOST ONLY. Exact B307 header adapted under fail-closed gate.
 */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "b250_render.h"
#include "b311_budget.h"
static const uint32_t basis=2166136261u;
static unsigned rendered,submitted,joined,retired,digest_notes,allow_calls;
static int policy,mode;
static bb_msfa_voice_t *voices_by_slot[7];
static unsigned render_order[7];
uint8_t bb_msfa_voice_active(const bb_msfa_voice_t *v){(void)v;return 1u;}
void bb_msfa_voice_compute(bb_msfa_voice_t *v,int32_t out[64]){
    unsigned slot=7u;
    for(unsigned i=0;i<7u;i++)if(v==voices_by_slot[i]){slot=i;break;}
    assert(slot<7u && rendered<7u);
    render_order[rendered++]=slot;
    for(unsigned j=0;j<64u;j++)out[j]=(int32_t)((slot+1u)*100u+j);
}
uint32_t b275_input_digest(uint32_t h){return h^0x485533a1u;}
uint32_t b275_output_digest(uint32_t h){return b275_input_digest(h)^0x1445b2c8u;}
void b283_note_digest(void){++digest_notes;}
static int submit(void *ctx,uint32_t digest){
    (void)ctx;
    ++submitted;
    assert(rendered==0u && digest==b275_input_digest(basis));
    if(mode==8)return -1;
    return mode==3?0:1;
}
static int allow_extra(void *ctx,uint32_t wcet){
    (void)ctx;
    ++allow_calls;
    assert(rendered==1u && wcet==4000u);
    b311_budget_view x={1000u,1000u,wcet,1000u,1u,0u};
    if(policy==2)x.cpu1_pending=0;
    if(policy==3)x.job_elapsed_ticks=22000;
    if(policy==4)x.invalid_mailbox=1u;
    if(policy==5)return -1; /* malformed result => no second voice */
    assert(policy>=1 && policy<=5);
    return (int)b311_can_render_extra(&x);
}
static int join(void *ctx,uint32_t *digest){
    (void)ctx;
    ++joined;
    unsigned expected_prejoin=(policy==1||policy==7)?2u:1u;
    assert(rendered==expected_prejoin);
    *digest=b275_output_digest(basis);
    if(mode==4||mode==6)*digest^=1u;
    if(mode==5)return B250_FATAL;
    if(mode==7)return 99;
    return mode==2?B250_QUIESCENT:B250_DONE;
}
static int retire(void *ctx){
    (void)ctx;
    ++retired;
    assert(mode==4||mode==6);
    return mode==6?0:1;
}
static unsigned cases=0;
static void one(int p,int m){
    bb_msfa_voice_t storage[7]={0};
    bb_msfa_voice_t *vv[7];
    int32_t audio[7][64]={{0}},*oo[7];
    b250_batch batch={0};
    b250_link link={0};
    for(unsigned i=0;i<7u;i++){vv[i]=&storage[i];oo[i]=audio[i];voices_by_slot[i]=vv[i];}
    link.ctx=0;link.batch=&batch;link.submit=submit;link.join=join;link.retire=retire;
    if(p>0)link.b311_allow_extra=allow_extra;
    link.b311_second_voice_wcet_ticks=(p==6?0u:4000u);
    policy=p;
    mode=m;
    rendered=submitted=joined=retired=digest_notes=allow_calls=0u;
    int result=b250_render(&link,vv,oo);
    unsigned sent=m!=3 && m!=8;
    unsigned prejoin=p==1&&sent?2u:1u;
    int expected=m==5||m==6||m==7||m==8?B250_FATAL:
                 (m==2||m==3||m==4?B250_QUIESCENT:B250_DONE);
    assert(result==expected);
    assert(submitted==1u);
    assert(allow_calls==((p>0&&p!=6&&sent)?1u:0u));
    assert(joined==(sent?1u:0u));
    assert(retired==((m==4||m==6)?1u:0u));
    assert(digest_notes==((m==4||m==6)?1u:0u));
    unsigned expected_voices=m==8?0u:(m==5||m==6||m==7?prejoin:7u);
    assert(rendered==expected_voices);
    for(unsigned i=0;i<rendered;i++)assert(render_order[i]==i);
    if(expected_voices==7)for(unsigned i=0;i<7u;i++)for(unsigned j=0;j<64u;j++)
        assert(audio[i][j]==(int32_t)((i+1u)*100u+j));
    ++cases;
}
static void test_budget_boundaries(void){
    b311_budget_view v={1000u,2000u,4000u,1000u,1u,0u};
    assert(b311_can_render_extra(&v)==1);
    v.job_elapsed_ticks=19000;
    assert(b311_can_render_extra(&v)==0); /* equality: no spare */
    v.job_elapsed_ticks=18999;
    assert(b311_can_render_extra(&v)==1);
    v.half_elapsed_ticks=115000;
    assert(b311_can_render_extra(&v)==0);
    v.half_elapsed_ticks=114999;
    assert(b311_can_render_extra(&v)==1);
    v.cpu1_pending=0u;
    assert(b311_can_render_extra(&v)==0);
    v.cpu1_pending=1u;v.invalid_mailbox=1u;
    assert(b311_can_render_extra(&v)==0);
    v.invalid_mailbox=0u;v.next_voice_wcet_ticks=0u;
    assert(b311_can_render_extra(&v)==0);
    v.next_voice_wcet_ticks=4000u;v.join_reserve_ticks=0u;
    assert(b311_can_render_extra(&v)==0);
    v.join_reserve_ticks=0xffffffffu;
    assert(b311_can_render_extra(&v)==0);
    assert(b311_can_render_extra(NULL)==0);
    /* Wrap-safe subtraction must be used by eventual native callback. */
    uint32_t now=12u,start=0xfffffff0u;
    assert((uint32_t)(now-start)==28u);
}
static void no_link(void){
    bb_msfa_voice_t voice[7]={0};bb_msfa_voice_t *vv[7];
    int32_t audio[7][64]={{0}},*oo[7];
    for(unsigned i=0;i<7u;i++){vv[i]=&voice[i];oo[i]=audio[i];voices_by_slot[i]=vv[i];}
    rendered=submitted=joined=retired=digest_notes=allow_calls=0;
    assert(b250_render(NULL,vv,oo)==B250_QUIESCENT);
    assert(rendered==7u && submitted==0u && joined==0u);
    for(unsigned i=0;i<7u;i++)for(unsigned j=0;j<64u;j++)
        assert(audio[i][j]==(int32_t)((i+1u)*100u+j));
    ++cases;
}
int main(void){
    test_budget_boundaries();
    for(int p=0;p<=6;p++)for(int m=1;m<=8;m++)one(p,m);
    no_link();
    printf("PASS B311 %u host handoff cases, fail-closed budget, digest and fault routes\n",cases);
    return 0;
}
