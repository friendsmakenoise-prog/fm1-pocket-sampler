/* B265 automatic musical-action activation, review only. */
#include <stdint.h>
#include "b250_render.h"
#include "b247_protocol.h"
#include "b259_power.h"
#include "b265_policy.h"
#define R(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define T R(0x10804u)
#define HELD ((R(0x1eee004u)&10u)==2u)
#define SYNC() __asm__ volatile("csync" ::: "memory")
#define P33_CON R(0x13e08u)
#define P33_DAT R(0x13e0cu)
extern volatile uint8_t bb145_t5_running;
extern volatile uint8_t bb_audio_started;
extern volatile uint32_t bb145_irq_in[34];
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
extern volatile uint32_t attempted,enabled,failed,inflight,restore_pending,sequence;
extern volatile uint8_t b195_live[],b197_live[],recovery_mode;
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
/* Original BSS clears pad0 each boot; b251_start_review clears it on every
 * launch. Only CPU0 owns these otherwise unused words. */
static volatile uint32_t *gate(void){return b228_mb.pad0;}
#define READY (gate()[0])
#define DISABLED (gate()[1])
#define POWER (gate()[2])
#define POWER_INV (gate()[3])
#define REASON (gate()[4])
#define DISPLAYED (gate()[5])
#define LAUNCHING (gate()[7])
static int retired_clean(void){
    return b265_retired_ok(HELD,enabled,failed,inflight,restore_pending,b228_mb.bad,
                          b228_mb.seq,b228_mb.ack,b228_mb.completed,sequence,
                          b228_mb.retired,b228_mb.retired_inv,b228_mb.result,b228_mb.result_inv);
}
void __attribute__((noinline,used)) b265_prepare(void){
    if(bb_audio_started||bb145_t5_running||b250_get_link()!=0)b250_audio_fault();
    b254_flash_guard();
    for(unsigned i=0;i<8;i++)gate()[i]=0;
    /* Existing boot recovery scan already samples buttons; SEL held through
     * splash explicitly disables automatic activation for this boot. */
    if(!flash_ok||(bb145_irq_in[1]&8u))DISABLED=1;
    show_normal();
}
int __attribute__((noinline,used)) b265_flash_quiet(void){
    unsigned was=enabled;
    int ok=b251_quiet();
    if(was){READY=0;REASON=ok&&retired_clean()?B265_FLASH:B265_WORK;}
    return ok;
}
int __attribute__((noinline,used)) b265_audio_quiet(void){
    unsigned was=enabled;int ok=b251_quiet();
    if(!LAUNCHING&&(was||REASON==B265_FLASH||!attempted)){
        READY=0;DISABLED=1;REASON=B265_AUDIO;
    }
    return ok;
}
static unsigned state(void){
    if(enabled)return B265_ON;
    if(failed)return B265_WORK;
    if(REASON)return REASON;
    if(attempted)return B265_WORK;
    return B265_OFF;
}
static int perf_page(void){return bb430_page==2u&&bb49_perf_open&&!bb691_open&&!bb690_open&&!bb686_page&&!bb74_fx_active;}
static int quiet_music(void){
    if(!bb_audio_started||!bb145_t5_running||!flash_ok||bb430_seq_running||bb440_countin_active||bb440_recording_active||bb66_recording||bb40_manual_armed||bb49_local_running||bb65_local_active||bb199_ding||bb65_active_note!=255u||!bb40_audio_idle()||bb_msfa_voice_active(&bb65_voice))return 0;
    for(unsigned i=0;i<6;i++)if(bb55_key[i]<27u||bb_msfa_voice_active(bb55_voice[i]))return 0;
    return 1;
}
static int writer_active(void){
    /* Exact compiled service_update checks: b195_live+25, b197_live+10. */
    return b195_live[25]||b197_live[10]||recovery_mode;
}
static int read_power(uint32_t *v){
    uint8_t a[4],b[4];
    if(!snapshot(a)||!snapshot(b)||pack(a)!=pack(b))return 0;
    *v=pack(a);return 1;
}
static int power_target(uint32_t v){return (v&0x0c37070fu)==0x0834070fu;}
static void launch(void){
    unsigned restart=attempted!=0;
    uint32_t expected=POWER;
    if(restart&&(!retired_clean()||REASON!=B265_FLASH||POWER_INV!=~expected)){
        DISABLED=1;REASON=B265_WORK;return;
    }
    if(!HELD||b250_get_link()!=0)b250_audio_fault();
    /* Original FM850 idle audio restart, after a new ordinary musical action.
     * Never change rails at boot; no automatic reset loop. */
    LAUNCHING=1;bb_audio_stop();LAUNCHING=0;
    __asm__ volatile("cli" ::: "memory");
    uint32_t current=0;
    if(!HELD)b250_audio_fault();
    int ok=read_power(&current);
    if(ok&&restart)ok=current==expected&&power_target(current)&&retired_clean();
    if(ok&&!restart&&!power_target(current)){
        if((current&0x0000070fu)!=0x0000030bu)ok=0;
        else{
            uint8_t a[4];
            /* Same stock sequence as B259, at a NEW time: audio stopped,
             * Timer5 IRQ masked, CPU1 held. Partial writes fail closed. */
            if(!b259_power(0,trans,settle,a)||!read_power(&current)||current!=pack(a)||!power_target(current))b250_audio_fault();
        }
    }
    if(ok){
        if(restart){if(!retired_clean())b250_audio_fault();attempted=0;}
        if(!b251_start_review()||HELD)b250_audio_fault();
        b250_link *l=b250_get_link();if(!l||l->batch!=&b251_batch)b250_audio_fault();
        POWER=current;POWER_INV=~current;SYNC();
    }else{DISABLED=1;REASON=B265_POWER;}
    __asm__ volatile("csync\n\tsti" ::: "memory");
    bb_audio_init();
}
void __attribute__((noinline,used)) b265_poll(void){
    bb_audio_service();
    if(!enabled&&!DISABLED&&!failed&&(!attempted||REASON==B265_FLASH)){
        /* Require a released input after boot/retirement, and a fresh PLAY
         * edge or a new unmodified synth note. No background retry. */
        if(!fm1_in[0]&&!fm1_in[1])READY=B265_READY;
        unsigned fire=b265_action(READY==B265_READY,fm1_in[0],fm1_in[1],fm1_in[2],fm1_in[4],
                          bb430_page==2u&&!bb691_open&&!bb690_open&&!bb686_page&&!bb74_fx_active);
        if(fire){
            READY=0;
            if(!writer_active()&&quiet_music())launch();
        }
    }
    if(perf_page()&&!bb903_prepared&&!bb903_dirty_mask){
        unsigned current=state();
        if(DISPLAYED!=current+1u){DISPLAYED=current+1u;bb903_dirty_mask|=0x6000u;}
    }
}
/* Replace only four HPEK/F MUS text call sites in original footer. VPEK,
 * CTL/OPS/MIX/TOT, LATE/FLIP and musical controls remain unchanged. */
void __attribute__((noinline,used)) b265_footer(uint16_t *px,uint32_t sy,int32_t x,int32_t y,const char *s,uint16_t color,uint32_t scale){
    (void)y;(void)s;(void)color;(void)scale;
    if(x!=75)return;
    unsigned current=state();
    const char *label=current==B265_ON?"DUAL CORE":current==B265_FLASH?"SINGLE / FLASH":current==B265_WORK?"SINGLE / WORK":current==B265_AUDIO?"SINGLE / AUDIO":current==B265_POWER?"SINGLE / POWER":"SINGLE CORE";
    bb903_text(px,sy,75,220,label,current==B265_ON?0x07e0u:0xffe0u,1);
}
