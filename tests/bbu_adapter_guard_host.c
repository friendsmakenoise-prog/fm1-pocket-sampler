/* Host compile-and-run test for FM-1_788 HAL adapter. This replaces actual
 * NOR primitives with mocks and proves the review build cannot invoke them. */
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include "../hardware/ac791n/project/bbu_sector_journal.c"
#define FL_IN(off,n,lo,hi) ((uint32_t)(off)>=(uint32_t)(lo) && (uint32_t)(off)<=(uint32_t)(hi) && (uint32_t)(n)<=(uint32_t)(hi)-(uint32_t)(off))
#define FL_FAR(fn) (fn)
static uint8_t flash_ok=1u,bb430_seq_running=0u;
static const uint8_t bb71_bank[32]={0xd8,0xed,0x3e};
static struct {uint32_t notes;} fm1_in={0};
static int bb40_audio_idle(void){return 1;}
static uint32_t irq_save(void){return 0u;}
static void irq_restore(uint32_t x){(void)x;}
static int bb71_snapshot_allowed(uint32_t x){(void)x;return 1;}
static int read_calls,erase_calls,prog_calls;
static int ota_fread(uint32_t off,void*dst,uint32_t n){(void)off;(void)dst;(void)n;read_calls++;return -1;}
static int fl_erase4k_ram(uint32_t off,uint32_t*spent){(void)off;(void)spent;erase_calls++;return -1;}
static int fl_prog_ram(uint32_t off,const uint8_t*src,uint32_t n,uint32_t*spent){(void)off;(void)src;(void)n;(void)spent;prog_calls++;return -1;}
#include "../hardware/ac791n/project/bbu_flash_adapter.c"
int main(void){
 unsigned char song[64]={0};size_t got=1;int rc;
 rc=bbu_device_write(NULL,song,sizeof(song));
 if(rc!=-1||erase_calls||prog_calls){fprintf(stderr,"WRITE LOCK FAILURE\n");return 1;}
 rc=bbu_hal_erase(NULL,BBU_BASE);if(rc!=-1||erase_calls)return 2;
 rc=bbu_hal_prog(NULL,BBU_BASE,song,64u);if(rc!=-1||prog_calls)return 3;
 rc=bbu_device_read(NULL,song,sizeof(song),&got);
 if(rc!=-1||read_calls==0||erase_calls||prog_calls)return 4;
 puts("Stage U: HAL write lock + bounded callback integration PASS");return 0;
}
