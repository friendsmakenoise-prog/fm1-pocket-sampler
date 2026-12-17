/* B256 offline emulator overlay. Not an installable firmware. */
#include "b250_render.h"
#include "b247_protocol.h"
#define R(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define SYNC() __asm__ volatile("csync" ::: "memory")
#define TIMER R(0x10804u)
#define HELD ((R(0x1eee004u)&0xau)==2u)
#define P33_CON R(0x13e08u)
#define P33_DAT R(0x13e0cu)
extern volatile uint32_t b256_report[32];
#define Q b256_report
extern b247_mb_t b228_mb;
extern uint32_t b228_stack[];
extern uint8_t bb_audio_started;
extern volatile uint8_t fm1__tick_col;
extern uint32_t bb145_t5_running;
extern void bb_audio_stop(void),b251_begin_half(uint32_t);
extern int b251_start_review(void);
extern b250_link *b250_get_link(void);
extern int b254_wrap_fl_read_ram(uint32_t,uint8_t *,uint32_t);
extern uint32_t b254_wrap_fl_jedec_ram(void);
/* Host syntax check uses Apple's Mach-O format; the JieLi link uses ELF.
 * Preserve the exact target section and case word used by the fixture. */
#if defined(__APPLE__) && defined(__MACH__)
#define B256_CASE_SECTION __attribute__((section("__DATA,__b256_case"),used))
#else
#define B256_CASE_SECTION __attribute__((section(".rodata.b256_case"),used))
#endif
const volatile uint32_t b256_case B256_CASE_SECTION=0;
static __attribute__((noinline,noreturn,used)) void b256_done(void){for(;;)SYNC();}
static unsigned retired(void){SYNC();return b228_mb.retired==B247_RETIRED && b228_mb.retired_inv==~B247_RETIRED;}
static unsigned scanner_moves(void){
    uint8_t col=fm1__tick_col;uint32_t t=TIMER;
    for(unsigned i=0;i<2000000u && (uint32_t)(TIMER-t)<240000u;i++){
        SYNC();if(fm1__tick_col!=col)return 1;
    }
    return 0;
}
/* P33 read-only transaction, based on pinned d691ba7 fm1_sys.h.
 * No rail register write opcode, no reset/watchdog changes.
 * Timeout is separate from returned byte, including legitimate FF. */
static unsigned xfer(uint8_t tx,uint8_t *rx){
    P33_DAT=tx;P33_CON|=16u;(void)P33_CON;
    for(unsigned i=0;i<100000u;i++)if(!(P33_CON&2u)){*rx=(uint8_t)P33_DAT;return 1;}
    return 0;
}
static unsigned rail_read(uint8_t addr,uint8_t *rx){
    uint8_t discard;
    if(addr!=6u && addr!=9u)return 0;
    if(P33_CON&0x103u)return 0; /* don't take over a busy/selected bus */
    P33_CON&=~0x100u;P33_CON|=1u;
    unsigned ok=xfer(0x80u,&discard)&&xfer(addr,&discard)&&xfer(0x5eu,rx);
    P33_CON&=~0x101u;return ok;
}
static void snapshot(void){
    uint8_t a=0,b=0,c=0,d=0;unsigned valid=0;
    __asm__ volatile("cli" ::: "memory");
    if(rail_read(6,&a))valid|=1;
    if(rail_read(9,&b))valid|=2;
    if(rail_read(6,&c))valid|=4;
    if(rail_read(9,&d))valid|=8;
    Q[22]=valid;Q[23]=(uint32_t)a|((uint32_t)b<<8)|((uint32_t)c<<16)|((uint32_t)d<<24);
    Q[24]=valid==15u && a==c && b==d;
    Q[25]=R(0x10008u);Q[26]=R(0x1eee004u);
    __asm__ volatile("csync\n\tsti" ::: "memory");
}
static __attribute__((noinline,used)) void b256_read_pair(void){
    uint8_t bytes[32];for(unsigned i=0;i<32;i++)bytes[i]=0x5au;
    __asm__ volatile("cli" ::: "memory");
    Q[10]=fm1__tick_col;Q[12]=R(0x40200u);Q[14]=R(0x5101cu);
    /* Both actual raw read routines execute; no writer bodies can execute.
       Case 2 reverses order to test JEDEC as first active dispatch. */
    if(b256_case==2u){
        Q[9]=2;Q[8]=b254_wrap_fl_jedec_ram();
        Q[9]=1;Q[6]=(uint32_t)b254_wrap_fl_read_ram(0x4000u,bytes,sizeof bytes);
    }else{
        Q[9]=1;Q[6]=(uint32_t)b254_wrap_fl_read_ram(0x4000u,bytes,sizeof bytes);
        Q[9]=2;Q[8]=b254_wrap_fl_jedec_ram();
    }
    Q[13]=R(0x40200u);Q[15]=R(0x5101cu);Q[11]=fm1__tick_col;
    Q[16]=HELD;Q[17]=retired();Q[18]=b250_get_link()==0;
    __asm__ volatile("csync\n\tsti" ::: "memory");
    Q[7]=2166136261u;for(unsigned i=0;i<32;i++)Q[7]=(Q[7]^bytes[i])*16777619u;
    Q[19]=scanner_moves();
}
void __attribute__((noinline,noreturn,used)) b256_run(void){
    for(unsigned i=0;i<32;i++)Q[i]=0;
    Q[0]=0xb256d00du;Q[1]=1;Q[2]=b256_case;Q[3]=bb_audio_started;
    bb_audio_stop();Q[20]=bb145_t5_running;Q[21]=scanner_moves();snapshot();
    if(b256_case){
        Q[4]=b251_start_review();if(!Q[4]||HELD){Q[1]=0xe1;b256_done();}
        b250_link *l=b250_get_link();if(!l){Q[1]=0xe2;b256_done();}
        if(b256_case==3u){
            b228_mb.stop_inv=~1u;SYNC();b228_mb.stop=1;SYNC();
            uint32_t t=TIMER;
            for(unsigned i=0;i<200000u&&(uint32_t)(TIMER-t)<24000u;i++)if(retired())break;
            Q[27]=retired();if(!Q[27]){Q[1]=0xe3;b256_done();}
            b228_mb.retired=0;SYNC();
        }else{
            b251_begin_half(TIMER);Q[5]=(uint32_t)l->submit(l->ctx,b250_input(l->batch));
            if(Q[5]!=1u){Q[1]=0xe4;b256_done();}
        }
    }
    Q[1]=3;b256_read_pair();Q[28]=1;
    if(b256_case)for(unsigned i=0;i<64;i++)if(b228_stack[i]!=0x43314d4bu)Q[28]=0;
    Q[29]=bb_audio_started;Q[30]=b228_mb.seq;Q[31]=b228_mb.ack;
    Q[1]=5;SYNC();b256_done();
}
