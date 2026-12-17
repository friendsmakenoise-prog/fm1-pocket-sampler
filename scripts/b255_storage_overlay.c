/* Emulator-only B255 test overlay. Never link into installable firmware. */
#include "b250_render.h"
#include "b247_protocol.h"
#define R(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define SYNC() __asm__ volatile("csync" ::: "memory")
#define TIMER R(0x10804u)
#define HELD ((R(0x1eee004u)&0xau)==2u)
extern volatile uint32_t b255_report[32];
#define Q b255_report
extern b247_mb_t b228_mb;
extern uint32_t b228_stack[];
extern uint8_t bb_audio_started;
extern void bb_audio_stop(void),b251_begin_half(uint32_t);
extern int b251_start_review(void);
extern b250_link *b250_get_link(void);
extern void b255_restart(void) __attribute__((noreturn));
#define ERASE(n) extern int b254_wrap_##n(uint32_t,uint32_t *)
#define PROG(n) extern int b254_wrap_##n(uint32_t,const uint8_t *,uint32_t,uint32_t *)
ERASE(fl_erase4k_ram); ERASE(stagebi_erase_ram); ERASE(b126_erase_ram); ERASE(bk11k_erase_ram); ERASE(stagebe_erase4k_ram);
PROG(fl_prog_ram); PROG(stagebi_prog_ram); PROG(b126_program_ram); PROG(bk11k_program_ram); PROG(stagebe_prog_ram);
const volatile uint32_t b255_case __attribute__((section(".rodata.b255_case"),used))=0;
static __attribute__((noinline,noreturn,used)) void b255_done(void){for(;;)SYNC();}
static unsigned retired(void){SYNC();return b228_mb.retired==B247_RETIRED && b228_mb.retired_inv==~B247_RETIRED;}
static __attribute__((noinline)) void dispatch_all(void){
    uint32_t elapsed=0;uint8_t byte=0;
    /* Invalid real flash addresses/lengths as additional protection. Actual
       erase/program entry instructions are stubbed in the emulator load image. */
#define CHECK(i,expr) do{Q[20]=(i)+1u;int rc=(expr);if(rc==18)Q[8]|=1u<<(i);if(HELD)Q[9]|=1u<<(i);}while(0)
    CHECK(0,b254_wrap_fl_erase4k_ram(0,&elapsed));
    CHECK(1,b254_wrap_fl_prog_ram(0,&byte,0,&elapsed));
    CHECK(2,b254_wrap_stagebi_erase_ram(0,&elapsed));
    CHECK(3,b254_wrap_stagebi_prog_ram(0,&byte,0,&elapsed));
    CHECK(4,b254_wrap_b126_erase_ram(0,&elapsed));
    CHECK(5,b254_wrap_b126_program_ram(0,&byte,0,&elapsed));
    CHECK(6,b254_wrap_bk11k_erase_ram(0,&elapsed));
    CHECK(7,b254_wrap_bk11k_program_ram(0,&byte,0,&elapsed));
    CHECK(8,b254_wrap_stagebe_erase4k_ram(0,&elapsed));
    CHECK(9,b254_wrap_stagebe_prog_ram(0,&byte,0,&elapsed));
#undef CHECK
}
void __attribute__((noinline,noreturn,used)) b255_run(void){
    if(b255_case==3u && Q[0]==0xb255d00du && Q[1]==7u){
        Q[15]=1;Q[16]=b228_mb.nonce;Q[17]=bb_audio_started;Q[18]=HELD;
        Q[19]=b250_get_link()==0;Q[1]=8;SYNC();b255_done();
    }
    for(unsigned i=0;i<32;i++)Q[i]=0;
    Q[0]=0xb255d00du;Q[1]=1;Q[2]=b255_case;Q[3]=bb_audio_started;Q[21]=HELD;
    bb_audio_stop();
    if(b255_case){
        Q[4]=b251_start_review();Q[5]=HELD;
        if(!Q[4] || Q[5]){Q[1]=0xe1;b255_done();}
        b250_link *link=b250_get_link();if(!link){Q[1]=0xe2;b255_done();}
        if(b255_case==1u){
            /* Publish an actual detached batch. Guard must retire even with
               a job outstanding; no result is committed into live voices. */
            b251_begin_half(TIMER);Q[6]=(uint32_t)link->submit(link->ctx,b250_input(link->batch));
            if(Q[6]!=1u){Q[1]=0xe3;b255_done();}
        }else if(b255_case==2u){
            b228_mb.stop_inv=~1u;SYNC();b228_mb.stop=1;SYNC();
            uint32_t t=TIMER;
            for(unsigned i=0;i<200000u && (uint32_t)(TIMER-t)<24000u;i++)if(retired())break;
            Q[7]=retired();if(!Q[7]){Q[1]=0xe4;b255_done();}
            b228_mb.retired=0;SYNC(); /* Remove evidence after actual park. */
        }else if(b255_case==3u){
            Q[22]=b228_mb.nonce;Q[1]=7;SYNC();b255_restart();
        }
    }
    Q[1]=3;dispatch_all();Q[1]=4;
    Q[10]=retired();Q[11]=b250_get_link()==0;Q[12]=1;
    if(b255_case)for(unsigned i=0;i<64;i++)if(b228_stack[i]!=0x43314d4bu)Q[12]=0;
    Q[13]=b228_mb.seq;Q[14]=b228_mb.ack;Q[23]=bb_audio_started;Q[1]=5;SYNC();b255_done();
}
