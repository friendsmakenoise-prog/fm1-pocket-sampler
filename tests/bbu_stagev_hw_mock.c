/* Stage V: exercise REAL experimental journal adapter against 16 KiB memory NOR.
 * No hardware accessed. Compile with clang/ASAN on host. */
#include <assert.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include "../hardware/ac791n/project/bbu_sector_journal.c"
#define FL_IN(off,n,lo,hi) ((uint32_t)(off)>=(uint32_t)(lo) && (uint32_t)(off)<=(uint32_t)(hi) && (uint32_t)(n)<=(uint32_t)(hi)-(uint32_t)(off))
#define FL_FAR(fn) (fn)
#define BBU_HOST_DRIVER 1
static uint8_t mem[BBU_END-BBU_BASE];
static uint8_t flash_ok=1,bb430_seq_running=0;
static uint8_t bb71_bank[32]={0};
static struct {uint32_t notes;} fm1_in={0};
static int bb40_audio_idle(void){return 1;}
static int bb71_snapshot_allowed(uint32_t unused){(void)unused;return 1;}
static uint32_t irq_save(void){return 0;}
static void irq_restore(uint32_t unused){(void)unused;}
static int erased,programmed,reads,fed;
static void fm1_wdt_feed(void){fed++;}
static int ota_fread(uint32_t off,void *dst,uint32_t n){
 assert(FL_IN(off,n,BBU_BASE,BBU_END));memcpy(dst,mem+(off-BBU_BASE),n);reads++;return 0;
}
static int bbu_erase4k_ram(uint32_t off,uint32_t *took){
 assert(FL_IN(off,BBU_SECTOR,BBU_BASE,BBU_END));assert(!(off&0xfffu));
 memset(mem+(off-BBU_BASE),255,BBU_SECTOR);erased++;*took=900;return 0;
}
static int bbu_prog_ram(uint32_t off,const uint8_t*src,uint32_t n,uint32_t *took){
 uint32_t i;assert(FL_IN(off,n,BBU_BASE,BBU_END));assert(n<=256&&n&&((off&255u)+n)<=256);
 for(i=0;i<n;i++){uint8_t prev=mem[off-BBU_BASE+i];assert((prev&src[i])==src[i]);mem[off-BBU_BASE+i]=src[i];}
 programmed++;*took=120;return 0;
}
#include "../hardware/ac791n/project/bbu_flash_adapter.c"
static void record(uint8_t*p,size_t n,uint32_t gen){
 size_t i;memset(p,0,n);memcpy(p,"BBP2",4);p[4]=2;p[6]=56;p[8]=(uint8_t)n;p[9]=(uint8_t)(n>>8);
 for(i=0;i<4;i++)p[12+i]=(uint8_t)(gen>>(8*i));memcpy(p+20,bb71_bank,32);
 for(i=56;i<n;i++)p[i]=(uint8_t)(i*31u+gen);
}
int main(void){uint8_t s[BBU_MAX_SONG],out[BBU_MAX_SONG];size_t got=0;
 memset(mem,255,sizeof(mem));for(int i=0;i<32;i++)bb71_bank[i]=(uint8_t)(i*3);
 uint32_t generation=0;
 bbu_io io=bbu_make_io();assert(bbu_next_generation(&io,&generation)==BBU_OK&&generation==1);
 record(s,7200,1);assert(bbu_device_write(0,s,7200)==7200);assert(erased==2&&programmed>0);
 io=bbu_make_io();assert(bbu_next_generation(&io,&generation)==BBU_OK&&generation==2);
 assert(bbu_device_read(0,out,sizeof(out),&got)==0&&got==7200&&memcmp(s,out,got)==0);
 record(s,7000,2);assert(bbu_device_write(0,s,7000)==7000);
 io=bbu_make_io();assert(bbu_next_generation(&io,&generation)==BBU_OK&&generation==3);
 assert(erased==4&&bbu_device_read(0,out,sizeof(out),&got)==0&&got==7000&&memcmp(s,out,got)==0);
 record(s,7000,3);bb430_seq_running=1;assert(bbu_device_write(0,s,7000)<0&&erased==4);
 bb430_seq_running=0;assert(bbu_hal_erase(0,BBU_BASE-4096u)<0&&erased==4);
 assert(bbu_hal_prog(0,BBU_END-10u,s,32)<0);
 assert(bbu_hal_prog(0,BBU_BASE+255u,s,2)<0);
 assert(fed>0&&reads>0);
 puts("Stage V: experimental adapter bounds, two-copy persistence, transport lock, watchdog PASS");
 return 0;
}
