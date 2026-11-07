/* HOST ONLY: emulate raw NOR/XIP to exercise real FM813 boot mount C.
 * No device HAL linked. No M-UPGRADE, fl_erase or program operation.
 */
#include <stdint.h>
#include <string.h>
#include <stddef.h>
#define BB_SAMPLE_PAD_COUNT 16u

static uint8_t simulated_flash[229376u];
static const uint8_t original_silent_rom[16]={1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16};
static const uint8_t *BB_SAMPLE_DATA[16];
static uint32_t BB_SAMPLE_LENGTH[16];
static uint8_t flash_ok=1u;
static uint8_t fake_bad_raw_read=0u;
static uint8_t fake_encoded_raw=0u;

static unsigned wdt_feed_count;
static void fm1_wdt_feed(void){wdt_feed_count++;}
static uint32_t irq_save(void){return 0u;}
static void irq_restore(uint32_t x){(void)x;}
static int fl_read_ram(uint32_t off,uint8_t *dst,uint32_t n){
    if(off<0x5a000u||off+n>0x92000u||!dst)return -1;
    memcpy(dst,simulated_flash+(off-0x5a000u),n);
    if(fake_encoded_raw){
        uint32_t seed=(0x980fu^((off-0x4000u)>>2u))&0xffffu;
        uint32_t i;
        for(i=0u;i<n;i++){
            dst[i]^=(uint8_t)(seed&255u);
            seed=((seed<<1u)^((seed&0x8000u)?0x1021u:0u))&0xffffu;
        }
    }
    if(fake_bad_raw_read && n)dst[0]^=0x11u;
    return 0;
}
#define FL_FAR(x) x
#define FM1_XIP(off) ((uintptr_t)(simulated_flash+((off)-0x5a000u)))
#include "beta124_app_drum_bridge.c"

void b124_host_reset(const uint8_t *bank,size_t n){
    unsigned i;
    memset(simulated_flash,0xff,sizeof(simulated_flash));
    if(bank&&n==sizeof(simulated_flash))
        memcpy(simulated_flash,bank,n);
    for(i=0u;i<16u;i++){
        BB_SAMPLE_DATA[i]=original_silent_rom+i;
        BB_SAMPLE_LENGTH[i]=1u;
    }
    flash_ok=1u;
    fake_bad_raw_read=0u;
    fake_encoded_raw=0u;
    wdt_feed_count=0u;
    b124_drum_bank_active=0u;
}
void b124_host_set_flash_ok(unsigned ok){flash_ok=ok?1u:0u;}
void b124_host_set_bad_raw(unsigned bad){fake_bad_raw_read=bad?1u:0u;}
void b124_host_set_encoded_raw(unsigned encoded){fake_encoded_raw=encoded?1u:0u;}
unsigned b124_host_wdt_feeds(void){return wdt_feed_count;}
int b124_host_mount(void){
    b124_drum_boot_mount();
    return (int)b124_drum_bank_active;
}
unsigned b124_host_length(unsigned voice){
    return voice<16u?BB_SAMPLE_LENGTH[voice]:0u;
}
unsigned b124_host_first_byte(unsigned voice){
    return voice<16u?BB_SAMPLE_DATA[voice][0]:0u;
}
unsigned b124_host_is_rom(unsigned voice){
    return voice<16u&&BB_SAMPLE_DATA[voice]==original_silent_rom+voice;
}
