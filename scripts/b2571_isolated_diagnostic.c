/* Isolated B257.1 diagnostic ABI shim. All aliases resolve to exact B254. */
#include <stdint.h>
#define B250_REVIEW_PARALLEL 1
#define BB903_STRIP_H 16u
#define BB903_STRIPS 15u
#define FM1_TICKS_PER_US 24u
#define FM1_P33_CON (*(volatile uint32_t *)(uintptr_t)0x13e08u)
extern volatile uint32_t fm1_p33_timeouts,bb145_t5_running;
extern volatile uint8_t bb_audio_started;
extern uint16_t bb903_strip[2][240u*BB903_STRIP_H];
extern uint8_t fm1_p33_read(uint32_t);
extern void fm1__p33_op(uint32_t,uint32_t,uint8_t);
extern void b254_flash_guard(void);
extern void b250_audio_fault(void) __attribute__((noreturn));
extern void *b250_get_link(void);
extern void bb903_text(uint16_t *,uint32_t,int32_t,int32_t,const char *,uint16_t,uint32_t);
extern void lcd_blit(uint32_t,uint32_t,uint32_t,uint32_t,const uint16_t *);
extern void lcd_sync(void),show_normal(void);
static inline uint32_t fm1_ticks(void){return *(volatile uint32_t *)(uintptr_t)0x10804u;}
static inline void fm1_wdt_feed(void){fm1__p33_op(1u,0x80u,0x40u);}
#include "b257_diagnostic.inc"
void __attribute__((noinline,used)) b2571_entry(void)
{
    b257_diagnostic();
    show_normal();
}
