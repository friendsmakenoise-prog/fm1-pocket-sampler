/* Stage AQ: host syntax/ABI/write-lock smoke. This does NOT simulate actual FM-1 NOR. */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <assert.h>
#define RAMFN
#define FL_FAR(f) (f)
#define FL_IN(off,n,lo,hi) ((uint32_t)(off)>=(uint32_t)(lo) && (uint32_t)(off)<=(uint32_t)(hi) && (uint32_t)(n)<=(uint32_t)(hi)-(uint32_t)(off))
typedef struct { unsigned dummy; } fl_saved_t;
static int flash_ok=1,bb430_seq_running=0;
static struct { unsigned active; } bb40_preview;
static struct { unsigned notes; } fm1_in;
static unsigned erases=0,progs=0,acks=0;
static int bb40_audio_idle(void){return 1;}
static uint32_t irq_save(void){return 0;}
static void irq_restore(uint32_t x){(void)x;}
static int fl_enter(fl_saved_t*x){(void)x;return 0;}
static void fl_exit(fl_saved_t*x){(void)x;}
static void fl_wren(void){}
static int fl_rdsr(int x){(void)x;return 2;}
static void fl_cs(int x){(void)x;}
static void fl_tx(uint32_t b){(void)b;}
static void fl_addr(uint32_t a){(void)a;}
static void fl_inval(uint32_t x,uint32_t n){(void)x;(void)n;}
static int fl_wait_ready(uint32_t us,uint32_t *took){(void)us;*took=0;return 0;}
static void fm1_wdt_feed(void){}
static int stageao_xip_read(void *ctx,uint32_t off,uint8_t *dst,uint32_t n){
 (void)ctx;(void)off;memset(dst,0xff,n);return 0;
}
static uint32_t bb_ms(void){return 100u;}
static const uint8_t *frame;static uint32_t frame_len;
static int ota_frame_get(const uint8_t**p,uint32_t *n){
 if(!frame) return 0;
 *p=frame;*n=frame_len;return 1;
}
static void ota_frame_done(void){frame=0;}
static int ota_wire_send(const uint8_t *wire,uint32_t n){
 assert(n==15&&wire[0]==0xf0&&wire[14]==0xf7);acks++;return 0;
}
#include "stageaq_storage_bridge.c"
static uint32_t crc32(const uint8_t *p,uint32_t n){return bba_crc32(0,p,n);}
int main(void){
 uint8_t msg[12]={0x7d,0x42,0x42,0x02,0x10,0,0,0,0,0,0,0};
 uint8_t a[80],b[80],plain[80];uint32_t i,sum=0;
 for(i=0;i<11;i++)sum+=msg[i];
 msg[11]=(uint8_t)((127-(sum&127))&127);
 frame=msg;frame_len=12;
 assert(bbx_receipt_service()==1u && acks==1u);
 assert(stageaq_storage.write_authorised==0u);
 assert(stageaq_erase(0,0x80000u)<0);
 assert(stageaq_program(0,0x80400u,msg,12u)<0);
 assert(erases==0&&progs==0);
 for(i=0;i<80u;i++)plain[i]=(uint8_t)(i+70u);
 stageaq_encode_sfc(0x80405u,plain,a,80u);
 stageaq_encode_sfc(0x80405u,a,b,80u);
 assert(memcmp(plain,b,80u)==0);
 assert(crc32(plain,80u)!=0);
 puts("STAGE AQ HOST C BRIDGE: PASS (BBX1 ACK, permanent write lock, SFC encode symmetry)");
 return 0;
}
