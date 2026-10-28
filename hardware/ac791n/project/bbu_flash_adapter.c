/* Stage U FM-1_788: target-specific A/B sector journal transport.
 * GPL-3.0-only hardware linkage: reuses pinned SLOOP fm1_flash.h HAL.
 * THIS REVIEW BUILD NEVER ENABLES PHYSICAL WRITES: volatile gate starts 0,
 * no runtime code assigns 1, and a compile-time enabling flag is forbidden.
 * No writes to 0x93000..A0000, A4000..E9000, OTA, boot, BTIF, or USR.
 */
#ifndef BBU_ENABLE_FLASH_WRITES
#define BBU_ENABLE_FLASH_WRITES 0
#endif
#if BBU_ENABLE_FLASH_WRITES
#error "STOP: Stage U is review-only; cannot authorise hardware writes without sector ownership and firmware retention audit"
#endif
static const char BBU_788_STORAGE_MARKER[] __attribute__((used))=
 "BB788 TWO SLOT PROJECT STORE DRY LOCK 788";
static volatile uint8_t bbu_write_enabled=0u; /* no setter in this firmware */
static const uint8_t bbu_sample_sha[32]={
 0x98,0xca,0x2c,0x82,0xba,0x5a,0xf4,0xe4,0xe2,0xd2,0x36,0x7a,0x64,0x97,0x6a,0x64,
 0x9b,0xa6,0x2a,0xf2,0xea,0x1b,0x05,0x44,0x8b,0xba,0x62,0x48,0xbb,0xa6,0x2a};
static int bbu_hal_read(void *ctx,uint32_t off,uint8_t *dst,uint32_t n){
 uint32_t irq;int rc;(void)ctx;
 if(!flash_ok||!FL_IN(off,n,BBU_BASE,BBU_END))return -1;
 irq=irq_save();rc=ota_fread(off,dst,n);irq_restore(irq);
 return rc;
}
static int bbu_hal_erase(void *ctx,uint32_t off){
 uint32_t irq,took=0;int rc;(void)ctx;
 if(!bbu_write_enabled||!flash_ok||(off&(BBU_SECTOR-1u))||
   !FL_IN(off,BBU_SECTOR,BBU_BASE,BBU_END))return -1;
 irq=irq_save();rc=FL_FAR(fl_erase4k_ram)(off,&took);irq_restore(irq);
 return rc;
}
static int bbu_hal_prog(void *ctx,uint32_t off,const uint8_t *src,uint32_t n){
 uint32_t irq,took=0;int rc;(void)ctx;
 if(!bbu_write_enabled||!flash_ok||n==0u||n>256u||
   (off&255u)+n>256u||!FL_IN(off,n,BBU_BASE,BBU_END))return -1;
 irq=irq_save();rc=FL_FAR(fl_prog_ram)(off,src,n,&took);irq_restore(irq);
 return rc;
}
static bbu_io bbu_make_io(void){
 bbu_io io;unsigned i;
 io.ctx=0;io.write_approved=bbu_write_enabled!=0u;
 io.read=bbu_hal_read;io.erase=bbu_hal_erase;io.program=bbu_hal_prog;
 for(i=0u;i<32u;i++){io.actual_bank_sha[i]=bbu_sample_sha[i];io.legacy_bank_sha[i]=bb71_bank[i];}
 return io;
}
/* Stage T signature, installed only after marker and address guards link. */
static int bbu_device_read(void *ctx,uint8_t *out,size_t cap,size_t *written){
 bbu_io io;(void)ctx;
 if(!flash_ok||bb430_seq_running||!bb40_audio_idle())return -1;
 io=bbu_make_io();return bbu_load(&io,out,cap,written)==BBU_OK?0:-1;
}
static int bbu_device_write(void *ctx,const uint8_t *bytes,size_t n){
 bbu_io io;(void)ctx;
 if(!bbu_write_enabled||!flash_ok||bb430_seq_running||!bb40_audio_idle()||
   !bb71_snapshot_allowed(fm1_in.notes))return -1;
 io=bbu_make_io();return bbu_save(&io,bytes,n)==BBU_OK?(int)n:-1;
}
