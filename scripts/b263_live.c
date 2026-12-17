/* B263 deferred live audio review only. Exact B259 power/consent helpers.
 * Prepare at original screen hook; launch only at foreground user request.
 */
#include <stdint.h>
#include "b250_render.h"
#include "b247_protocol.h"
#include "b259_power.h"
#include "b263_gate.h"
#define R(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define T R(0x10804u)
#define HELD ((R(0x1eee004u)&10u)==2u)
#define SYNC() __asm__ volatile("csync" ::: "memory")
#define P33_CON R(0x13e08u)
#define P33_DAT R(0x13e0cu)
extern volatile uint8_t bb145_t5_running;
extern volatile uint8_t bb_audio_started;
extern volatile uint32_t bb145_irq_in[34]; /* exact 136 B; notes, buttons first */
extern uint16_t bb903_strip[2][3840];
extern void fm1__p33_op(uint32_t,uint32_t,uint8_t);
extern void fm1_input_scan(void);
extern void b254_flash_guard(void);
extern void b250_audio_fault(void) __attribute__((noreturn));
extern int b251_start_review(void),b251_quiet(void);
extern b250_link *b250_get_link(void);
extern b250_batch b251_batch;
extern b247_mb_t b228_mb;
extern volatile uint8_t flash_ok;
extern volatile uint32_t attempted,enabled,failed;
extern void bb_audio_init(void),bb_audio_stop(void),bb_audio_service(void);
extern volatile uint32_t fm1_in[34];
extern volatile uint8_t bb430_page,bb49_perf_open,bb691_open,bb690_open,bb686_page,bb74_fx_active;
extern volatile uint8_t bb430_seq_running,bb440_countin_active,bb440_recording_active,bb66_recording,bb40_manual_armed;
extern volatile uint8_t bb49_local_running;
extern volatile uint32_t bb65_local_active;
extern volatile uint8_t bb199_ding,bb65_active_note;
extern volatile uint8_t bb55_key[6];
extern bb_msfa_voice_t *const bb55_voice[6];
extern bb_msfa_voice_t bb65_voice;
extern int bb40_audio_idle(void);
extern volatile uint16_t bb903_dirty_mask;
extern volatile uint8_t bb903_prepared;
extern void bb903_text(uint16_t *,uint32_t,int32_t,int32_t,const char *,uint16_t,uint32_t);
extern void lcd_blit(uint32_t,const uint16_t *),lcd_sync(void),show_normal(void);
static void feed(void){fm1__p33_op(1u,0x80u,0x40u);}
static void hex(char *s,uint32_t v){for(unsigned i=0;i<8;i++){unsigned d=(v>>(28-4*i))&15u;s[i]=(char)(d<10?'0'+d:'A'+d-10);}s[8]=0;}
static void screen(const char *status,uint32_t count,uint32_t a,uint32_t b){
    char n[9],x[9],y[9];hex(n,count);hex(x,a);hex(y,b);
    for(unsigned k=0;k<15;k++){
        unsigned sy=k*16;uint16_t *px=bb903_strip[0];
        for(unsigned j=0;j<3840;j++)px[j]=0;
        bb903_text(px,sy,8,8,"B-BOY B263",0x07ff,2);
        bb903_text(px,sy,8,36,status,0xffe0,2);
        bb903_text(px,sy,8,68,"RELEASE THEN OCT+",0xffff,1);
        bb903_text(px,sy,8,88,"OCT- SINGLE CORE",0xffff,1);
        bb903_text(px,sy,8,112,"JOBS",0xffff,1);bb903_text(px,sy,108,112,n,0xffff,1);
        bb903_text(px,sy,8,136,"BEFORE",0xffff,1);bb903_text(px,sy,108,136,x,0xffff,1);
        bb903_text(px,sy,8,160,"AFTER",0xffff,1);bb903_text(px,sy,108,160,y,0xffff,1);
        bb903_text(px,sy,8,200,"ARM NOW / START LATER",0x07ff,1);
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
/* Four unused CPU0-owned mailbox padding words, only while CPU1 is held.
 * The original BSS init clears them every boot; start_review clears the
 * entire mailbox before release. No new RAM, no state across resets. */
static volatile uint32_t *gate(void){return b228_mb.pad0;}
static int released(void){
    uint32_t start=T;
    for(unsigned i=0;i<16000u&&(uint32_t)(T-start)<72000000u;i++){
        fm1_input_scan();feed();
        if(!bb145_irq_in[0]&&!bb145_irq_in[1])return 1;
        if(bb145_irq_in[1]&1u)return 0;
    }
    return 0;
}
void __attribute__((noinline,used)) b263_prepare(void){
    if(bb_audio_started||bb145_t5_running||b250_get_link()!=0)b250_audio_fault();
    b254_flash_guard();
    b261_clear(gate());
    if(!flash_ok){show_normal();return;}
    screen("ARM CORE1?",0,0,0);
    if(!consent()){show_normal();return;}
    screen("RELEASE OCT+",0,0,0);
    if(!released()){show_normal();return;}
    screen("POWER CHECK",0,0,0);
    __asm__ volatile("cli" ::: "memory");
    uint8_t before[4],after[4],repeat[4];
    if(!HELD||!snapshot(before))b250_audio_fault();
    if(!b259_power(0,trans,settle,after)||!snapshot(repeat))b250_audio_fault();
    if(pack(after)!=pack(repeat)||!HELD)b250_audio_fault();
    b261_arm(gate(),pack(after));SYNC();
    __asm__ volatile("csync\n\tsti" ::: "memory");
    show_normal();
}
/* pad0[4..6] are unused CPU0-owned mailbox padding. The worker launch
 * clears the full mailbox. Record first successful retirement origin only;
 * do not replace the existing quiet/hold checks or loosen worker deadlines. */
#define REASON (gate()[4])
#define DISPLAYED (gate()[5])
#define DRAWN_ACK (gate()[6])
enum {OFF=0,ARM=1,ON=2,FLASH=3,AUDIO=4,WORK=5,BAD=6,POWER=7,WAIT=8};
int __attribute__((noinline,used)) b263_flash_quiet(void){
    unsigned was=enabled;int ok=b251_quiet();if(was&&ok)REASON=FLASH;return ok;
}
int __attribute__((noinline,used)) b263_audio_quiet(void){
    unsigned was=enabled;int ok=b251_quiet();if(was&&ok)REASON=AUDIO;return ok;
}
static unsigned state(void){
    if(failed)return BAD;
    if(enabled)return ON;
    if(attempted)return REASON==FLASH?FLASH:REASON==AUDIO?AUDIO:WORK;
    if(REASON==POWER)return POWER;
    if(gate()[0])return REASON==WAIT?WAIT:ARM;
    return OFF;
}
static int perf_page(void){return bb430_page==2u&&bb49_perf_open&&!bb691_open&&!bb690_open&&!bb686_page&&!bb74_fx_active;}
static int quiet_music(void){
    if(!bb_audio_started||!bb145_t5_running||!flash_ok||bb430_seq_running||bb440_countin_active||bb440_recording_active||bb66_recording||bb40_manual_armed||bb49_local_running||bb65_local_active||bb199_ding||bb65_active_note!=255u||!bb40_audio_idle()||bb_msfa_voice_active(&bb65_voice))return 0;
    for(unsigned i=0;i<6;i++)if(bb55_key[i]<27u||bb_msfa_voice_active(bb55_voice[i]))return 0;
    return 1;
}
/* Exact foreground hook after atomic input snapshot and before button
 * dispatch. Original audio service always runs. SEL alone without notes
 * captures no chord; consume OCT+ only for the deliberately armed combo.
 * A fresh press is required; busy requests do not consume the boot arm. */
void __attribute__((noinline,used)) b263_poll(void){
    bb_audio_service();
    if(!perf_page())return;
    if(b263_combo(gate()[0]!=0,attempted||enabled||failed,fm1_in[0],fm1_in[1],fm1_in[2])){
        fm1_in[2]&=~2u; /* suppress octave-up action only for this chord */
        if(!quiet_music())REASON=WAIT;
        else{
            uint32_t expected=0;
            int armed=b261_take(gate(),&expected);
            if(armed!=1)b250_audio_fault();
            if(b250_get_link()!=0||!HELD)b250_audio_fault();
            /* Same original audio stop/init routines; no sequencer/project
             * reload. Stop DMA before bounded start with interrupts masked. */
            bb_audio_stop();
            __asm__ volatile("cli" ::: "memory");
            uint8_t after[4];
            if(!HELD)b250_audio_fault();
            if(!snapshot(after)||pack(after)!=expected)REASON=POWER;
            else{
                if(!b251_start_review()||HELD)b250_audio_fault();
                b250_link *l=b250_get_link();
                if(!l||l->batch!=&b251_batch)b250_audio_fault();
            }
            __asm__ volatile("csync\n\tsti" ::: "memory");
            bb_audio_init();
        }
    }
    /* Only refresh footer on state transitions, or once per 256 jobs
     * while transport/notes are idle. Do not invalidate prepared DMA. */
    unsigned current=state();uint32_t ack=b228_mb.ack>>8;
    if(!bb903_prepared&&!bb903_dirty_mask && (DISPLAYED!=current+1u || (current==ON&&!bb430_seq_running&&!fm1_in[0]&&DRAWN_ACK!=ack))){
        DISPLAYED=current+1u;DRAWN_ACK=ack;bb903_dirty_mask|=0x2000u;
    }
}
void __attribute__((noinline,used)) b263_perf(uint16_t *px,uint32_t sy,int32_t x,int32_t y,const char *s,uint16_t color,uint32_t scale){
    bb903_text(px,sy,x,y,s,color,scale);
    if(sy!=208u)return;
    unsigned current=state();
    const char *label=current==ON?"C1 ON":current==ARM?"C1 ARM SEL+OCT+":current==WAIT?"C1 WAIT STOP FIRST":current==FLASH?"C1 RET FLASH":current==AUDIO?"C1 RET AUDIO":current==WORK?"C1 RET WORK":current==BAD?"C1 BAD":current==POWER?"C1 PWR CHECK":"C1 OFF";
    bb903_text(px,sy,8,211,label,current==ON?0x07e0u:0xffe0u,1);
    if(current==ON||current==FLASH||current==AUDIO||current==WORK||current==BAD){char n[9];hex(n,b228_mb.ack);bb903_text(px,sy,105,211,"ACK",0x94b5u,1);bb903_text(px,sy,130,211,n,0xffffu,1);}
}
