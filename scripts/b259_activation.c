/* B259 native review only. NO FWSC. Boot-time, manually opted-in test.
 * The existing B254 application remains unchanged outside one startup call.
 */
#include <stdint.h>
#include "b250_render.h"
#include "b247_protocol.h"
#include "b259_power.h"
#define R(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define T R(0x10804u)
#define HELD ((R(0x1eee004u)&10u)==2u)
#define SYNC() __asm__ volatile("csync" ::: "memory")
#define P33_CON R(0x13e08u)
#define P33_DAT R(0x13e0cu)
extern volatile uint32_t bb145_t5_running;
extern volatile uint8_t bb_audio_started;
extern volatile uint32_t bb145_irq_in[34]; /* exact 136 B; notes, buttons first */
extern uint16_t bb903_strip[2][3840];
extern void fm1__p33_op(uint32_t,uint32_t,uint8_t);
extern void fm1_input_scan(void);
extern void b254_flash_guard(void);
extern void b250_audio_fault(void) __attribute__((noreturn));
extern int b251_start_review(void),b251_quiet(void);
extern void b251_begin_half(uint32_t);
extern b250_link *b250_get_link(void);
extern b250_batch b251_batch;
extern b247_mb_t b228_mb;
extern uint32_t b228_stack[];
extern void bb903_text(uint16_t *,uint32_t,int32_t,int32_t,const char *,uint16_t,uint32_t);
extern void lcd_blit(uint32_t,const uint16_t *),lcd_sync(void),show_normal(void);
static void feed(void){fm1__p33_op(1u,0x80u,0x40u);}
static void hex(char *s,uint32_t v){for(unsigned i=0;i<8;i++){unsigned d=(v>>(28-4*i))&15u;s[i]=(char)(d<10?'0'+d:'A'+d-10);}s[8]=0;}
static void screen(const char *status,uint32_t count,uint32_t a,uint32_t b){
    char n[9],x[9],y[9];hex(n,count);hex(x,a);hex(y,b);
    for(unsigned k=0;k<15;k++){
        unsigned sy=k*16;uint16_t *px=bb903_strip[0];
        for(unsigned j=0;j<3840;j++)px[j]=0;
        bb903_text(px,sy,8,8,"B-BOY B259",0x07ff,2);
        bb903_text(px,sy,8,36,status,0xffe0,2);
        bb903_text(px,sy,8,68,"RELEASE THEN OCT+",0xffff,1);
        bb903_text(px,sy,8,88,"OCT- SKIPS TEST",0xffff,1);
        bb903_text(px,sy,8,112,"JOBS",0xffff,1);bb903_text(px,sy,108,112,n,0xffff,1);
        bb903_text(px,sy,8,136,"BEFORE",0xffff,1);bb903_text(px,sy,108,136,x,0xffff,1);
        bb903_text(px,sy,8,160,"AFTER",0xffff,1);bb903_text(px,sy,108,160,y,0xffff,1);
        bb903_text(px,sy,8,200,"BOOT TEST / NO LIVE DSP",0x07ff,1);
        lcd_blit(sy,px);lcd_sync();feed();
    }
}
/* Deliberate NEW key action each boot, after original recovery veto.
 * No automatic start after watchdog/reset or a continuously held key. */
static int consent(void){
    uint32_t start=T,clear=T,pressed=T;unsigned armed=0,holding=0;
    for(unsigned i=0;i<16000u&&(uint32_t)(T-start)<96000000u;i++){
        fm1_input_scan();feed();
        uint32_t buttons=bb145_irq_in[1],notes=bb145_irq_in[0],now=T;
        if(buttons&1u)return 0;
        if(!armed){
            if(buttons||notes)clear=now;
            else if((uint32_t)(now-clear)>=2400000u)armed=1;
        }else if(buttons==2u&&!notes){
            if(!holding){holding=1;pressed=now;}
            if((uint32_t)(now-pressed)>=12000000u)return 1;
        }else holding=0;
    }
    return 0;
}
static int byte_xfer(uint8_t v,uint8_t *out){
    P33_DAT=v;P33_CON|=16u;(void)P33_CON;
    for(unsigned i=0;i<100000u;i++)if(!(P33_CON&2u)){*out=(uint8_t)P33_DAT;return 1;}
    return 0;
}
static int trans(void *unused,unsigned op,unsigned reg,uint8_t d,uint8_t *out){
    (void)unused;uint8_t scratch=0;
    if(!HELD || reg>0xffu || (P33_CON&0x103u))return 0;
    P33_CON&=~0x100u;P33_CON|=1u;
    int ok=byte_xfer((uint8_t)(op<<5),&scratch)&&byte_xfer((uint8_t)reg,&scratch)&&byte_xfer(d,out);
    P33_CON&=~0x101u;return ok;
}
static void settle(void *unused){
    (void)unused;
#ifdef B259_HOST_SYNTAX_ONLY
    /* Host parser only: never used by native compilation. */
    for (volatile unsigned i=0;i<1000u;i++) {}
#else
    int32_t n=-1000;
    __asm__ volatile("goto 2f\n1:\n\tnop\n\t%0 += 1\n2:\n\tif (%0 != 0) goto 1b" : "+r"(n)::"memory");
#endif
}
static uint32_t pack(const uint8_t v[4]){return (uint32_t)v[0]<<24|(uint32_t)v[1]<<16|(uint32_t)v[2]<<8|v[3];}
static int snapshot(uint8_t v[4]){
    return trans(0,4,0,0x5e,&v[0])&&trans(0,4,5,0x5e,&v[1])&&trans(0,4,6,0x5e,&v[2])&&trans(0,4,9,0x5e,&v[3]);
}
static uint8_t pattern(unsigned job,unsigned i){return (uint8_t)(job*73u+i*19u+(i>>3));}
static unsigned jobs(void){
    if(!b251_start_review())b250_audio_fault();
    if(HELD)b250_audio_fault();
    b250_link *l=b250_get_link();
    if(!l||l->batch!=&b251_batch)b250_audio_fault();
    unsigned done=0;
    for(unsigned k=1;k<=64;k++){
        /* Inactive synthetic voices, nontrivial RAM pattern and output
         * canary. Actual worker hashes input, zeros its 192 output words,
         * returns independently predictable result. No live voice state. */
        uint8_t *p=(uint8_t*)l->batch->voice;
        for(unsigned i=0;i<sizeof l->batch->voice;i++)p[i]=pattern(k,i);
        for(unsigned i=0;i<3;i++)l->batch->voice[i].initialised=0;
        for(unsigned i=0;i<3;i++)for(unsigned j=0;j<64;j++)l->batch->out[i][j]=(int32_t)0x5a5aa5a5u;
        uint32_t input=b250_input(l->batch),expected=input,digest=0;
        for(unsigned i=0;i<192;i++)expected*=16777619u;
        b251_begin_half(T);
        if(l->submit(l->ctx,input)!=1)break;
        if(l->join(l->ctx,&digest)!=B250_DONE)break;
        if(digest!=expected||b250_input(l->batch)!=input||b250_output(l->batch)!=expected||b228_mb.ack!=k||b228_mb.completed!=k||b228_mb.bad)break;
        unsigned clean=1;
        for(unsigned i=0;i<3;i++)for(unsigned j=0;j<64;j++)if(l->batch->out[i][j]!=0)clean=0;
        if(!clean)break;
        done++;
    }
    /* Do not resume UI, P33 or normal boot without both retirement and hold. */
    if(!b251_quiet()||!HELD||b250_get_link()!=0)b250_audio_fault();
    for(unsigned i=0;i<64;i++)if(b228_stack[i]!=0x43314d4bu)b250_audio_fault();
    return done;
}
static void wait_result(void){
    uint32_t start=T;
    for(unsigned i=0;i<1200u&&(uint32_t)(T-start)<240000000u;i++){
        uint32_t t=T;unsigned j;
        for(j=0;j<1000000u;j++)if((uint32_t)(T-t)>=240000u)break;
        if(j==1000000u)break;
        feed();
    }
}
void __attribute__((noinline,used)) b259_entry(void){
    if(bb_audio_started||bb145_t5_running||b250_get_link()!=0)b250_audio_fault();
    b254_flash_guard();
    screen("CORE TEST?",0,0,0);
    if(!consent()){show_normal();return;}
    screen("POWER CHECK",0,0,0);
    __asm__ volatile("cli" ::: "memory");
    uint8_t before[4],after[4],repeat[4];
    if(!HELD||!snapshot(before))b250_audio_fault();
    /* Explicit opt-in only. Review against authentic V15 before packaging.
     * A partial or invalid supply sequence is fatal, never release CPU1. */
    if(!b259_power(0,trans,settle,after)||!snapshot(repeat))b250_audio_fault();
    if(pack(after)!=pack(repeat)||!HELD)b250_audio_fault();
    unsigned done=jobs();
    __asm__ volatile("csync\n\tsti" ::: "memory");
    screen(done==64?"CORE TEST PASS":"CORE TEST STOP",done,pack(before),pack(after));
    wait_result();
    show_normal();
}
