/* SPDX-License-Identifier: GPL-3.0-only
 * Emulator-only overlay on exact B252 ELF. Never link into a firmware package.
 * Actual transport callbacks and mixer execute; test-only fault injection. */
#include "b250_render.h"
#include "b247_protocol.h"
#define R(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define SYNC() __asm__ volatile("csync" ::: "memory")
#define TIMER R(0x10804u)
extern volatile uint32_t b253_report[32];
#define Q b253_report
extern b247_mb_t b228_mb;
extern uint32_t b228_stack[];
extern bb_msfa_voice_t bb_voice,bb47_extra_voice,bb55_voice3,bb55_voice4,bb58_voice5,bb58_voice6,bb65_voice;
extern uint8_t bb55_key[6],bb_audio_started;
extern uint32_t bb_master_q12;
extern int32_t bb_abuf[1024];
extern void bb_fm_render(int32_t *),bb_audio_stop(void),bb690_note_on(uint32_t),b251_begin_half(uint32_t);
extern int b251_start_review(void);
extern b250_link *b250_get_link(void);
extern void b250_audio_fault(void) __attribute__((noreturn));
const volatile uint32_t b253_case __attribute__((section(".rodata.b253_case"),used))=0;
static __attribute__((noinline,noreturn,used)) void b253_done(void){for(;;)SYNC();}
static int test_submit(void *ctx,uint32_t digest){
    b250_link *old=ctx;
    if((b253_case==3u || b253_case==4u) && !Q[7]){
        /* Park the real worker before publication: guaranteed missing job ACK.
         * Case 4 also removes the retirement evidence, not the actual hold. */
        b228_mb.stop_inv=~1u;SYNC();b228_mb.stop=1u;SYNC();
        uint32_t t=TIMER;
        for(unsigned i=0;i<200000u && (uint32_t)(TIMER-t)<24000u;i++){
            SYNC();if(b228_mb.retired==B247_RETIRED && b228_mb.retired_inv==~B247_RETIRED)break;
        }
        Q[7]=(b228_mb.retired==B247_RETIRED && b228_mb.retired_inv==~B247_RETIRED);
        if(!Q[7]){Q[1]=0xe1u;b250_audio_fault();}
        if(b253_case==4u){b228_mb.retired=0;SYNC();}
    }
    return old->submit(old->ctx,digest);
}
static int test_join(void *ctx,uint32_t *digest){
    b250_link *old=ctx;
    int status=old->join(old->ctx,digest);
    Q[10]++;Q[11]=(uint32_t)status;
    if(b253_case==2u && status==B250_DONE && Q[10]==1u)*digest^=1u;
    return status;
}
static int test_retire(void *ctx){b250_link *old=ctx;return old->retire(old->ctx);}
void __attribute__((noinline,noreturn,used)) b253_run(void){
    for(unsigned i=0;i<32;i++)Q[i]=0;
    Q[0]=0xb253d00du;Q[1]=1;Q[2]=b253_case;Q[16]=bb_audio_started;
    bb_audio_stop(); /* real application stop path, before worker activation */
    bb_msfa_voice_t *v[7]={&bb_voice,&bb47_extra_voice,&bb55_voice3,&bb55_voice4,&bb58_voice5,&bb58_voice6,&bb65_voice};
    uint8_t patch[155];
    for(unsigned i=0;i<155;i++)patch[i]=0;
    for(unsigned i=0;i<6;i++){
        unsigned k=21u*i;
        for(unsigned j=0;j<4;j++)patch[k+j]=99u;
        patch[k+4]=99;patch[k+5]=99;patch[k+6]=99;
        patch[k+16]=80;patch[k+18]=1;patch[k+20]=7;
    }
    patch[134]=31;
    for(unsigned i=0;i<7;i++){
        bb_msfa_voice_init(v[i],patch,(uint8_t)(i==6u?36u:60u+i),100u);
        Q[4]+=bb_msfa_voice_active(v[i])!=0;
        if(i<6u)bb55_key[i]=(uint8_t)i;
    }
    bb690_note_on(6);bb_master_q12=4096;
    b250_link original;
    if(b253_case){
        Q[3]=b251_start_review();
        if(!Q[3]){Q[1]=0xe2u;b253_done();}
        b250_link *link=b250_get_link();
        if(!link){Q[1]=0xe3u;b253_done();}
        original=*link;
        link->ctx=&original;link->submit=test_submit;link->join=test_join;link->retire=test_retire;
    }
    Q[1]=3; b251_begin_half(TIMER);
    bb_fm_render(bb_abuf); /* original 256-frame stereo render and mixer */
    Q[1]=4;
    Q[5]=b250_hash(2166136261u,bb_abuf,512u*4u);
    uint32_t state=2166136261u;
    for(unsigned i=0;i<7;i++)state=b250_hash(state,v[i],sizeof *v[i]);
    Q[6]=state;
    for(unsigned i=0;i<512;i++)Q[12]+=bb_abuf[i]!=0;
    Q[8]=b228_mb.seq;Q[9]=b228_mb.ack;
    bb_audio_stop(); /* same quiescence entry as recovery/OTA */
    Q[13]=b228_mb.retired==B247_RETIRED && b228_mb.retired_inv==~B247_RETIRED;
    Q[14]=(R(0x1eee004u)&0xau)==2u;
    Q[15]=1;
    if(b253_case)for(unsigned i=0;i<64;i++)if(b228_stack[i]!=0x43314d4bu)Q[15]=0;
    Q[17]=bb_audio_started;Q[18]=b250_get_link()==0;Q[1]=5;SYNC();b253_done();
}
