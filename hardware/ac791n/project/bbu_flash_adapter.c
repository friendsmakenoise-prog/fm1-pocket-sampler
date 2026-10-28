/* Stage V FM-1_789: explicit experimental B-Boy-only NOR sector adapter.
 * GPL-3.0-only. Adapts bounded fl_erase4k_ram/fl_prog_ram sequences from
 * pinned SLOOP fm1_flash.h, without modifying its OTA-only FL_RANGE_OK.
 * WARNING: 0xA0000..0xA3FFF lies INSIDE the vendor VM partition.
 * This is a controlled experimental allocation for B-Boy firmware only.
 * Do not run stock firmware/updates concurrently with stored B-Boy data.
 */
#ifndef BBU_EXPERIMENTAL_VM_WRITE
#define BBU_EXPERIMENTAL_VM_WRITE 1
#endif
#if BBU_EXPERIMENTAL_VM_WRITE != 1
#error "STOP: Stage V candidate requires explicit experimental-write configuration"
#endif
#if BBU_BASE != 0x000A0000u || BBU_END != 0x000A4000u || BBU_SECTOR != 4096u
#error "STOP: project region changed from precisely audited quartet"
#endif
static const char BBU_789_STORAGE_MARKER[] __attribute__((used))=
 "BB789 EXPERIMENTAL VM PROJECT WRITE WINDOW A0000-A4000 789";
/* Independent flash window: ONLY these RAM functions can erase/program
 * project sectors. The existing updater and fl_erase4k_ram retain original
 * OTA-only permissions and byte-for-byte source checks. No heap/libc/XIP
 * calls with the serial-flash controller disabled. */
#ifndef BBU_HOST_DRIVER
static RAMFN int bbu_erase4k_ram(uint32_t off, uint32_t *took_us)
{
 fl_saved_t s;int rc;
 if ((off & 0xfffu) || !FL_IN(off,4096u,BBU_BASE,BBU_END))return -1;
 if (fl_enter(&s))return -2;
 fl_wren();
 if (!(fl_rdsr(0x05) & 2u))rc=-3;
 else {
  fl_cs(0);fl_tx(0x20);fl_addr(off);fl_cs(1);
  fl_inval(off,4096u);
  rc=fl_wait_ready(500000u,took_us);
 }
 fl_exit(&s);return rc;
}
static RAMFN int bbu_prog_ram(uint32_t off,const uint8_t *src,uint32_t n,uint32_t *took_us)
{
 fl_saved_t s;int rc;uint32_t i;
 if(!src||!n||n>256u||((off&0xffu)+n)>256u||
    !FL_IN(off,n,BBU_BASE,BBU_END))return -1;
 if(fl_enter(&s))return -2;
 fl_wren();
 if(!(fl_rdsr(0x05)&2u))rc=-3;
 else {
  fl_cs(0);fl_tx(0x02);fl_addr(off);
  for(i=0;i<n;i++)fl_tx(src[i]);
  fl_cs(1);fl_inval(off,n);
  rc=fl_wait_ready(10000u,took_us);
 }
 fl_exit(&s);return rc;
}
#endif
static const uint8_t bbu_sample_sha[32]={
 0x98,0xca,0x2c,0x82,0xba,0x5a,0xf4,0xe4,0xe2,0xd2,0x36,0x7a,0x64,0x97,0x6a,0x64,
 0x9b,0xa6,0x2a,0xf2,0xea,0x1b,0x05,0x44,0x8b,0xba,0x62,0x48,0xbb,0xa6,0x2a};
static int bbu_hal_read(void *ctx,uint32_t off,uint8_t *dst,uint32_t n){
 uint32_t irq;int rc;(void)ctx;
 if(!flash_ok||!dst||!n||!FL_IN(off,n,BBU_BASE,BBU_END))return -1;
 irq=irq_save();rc=ota_fread(off,dst,n);irq_restore(irq);
 fm1_wdt_feed();
 return rc;
}
static int bbu_hal_erase(void *ctx,uint32_t off){
 uint32_t irq,took=0;int rc;(void)ctx;
 if(!flash_ok||(off&(BBU_SECTOR-1u))||
   !FL_IN(off,BBU_SECTOR,BBU_BASE,BBU_END))return -1;
 irq=irq_save();rc=FL_FAR(bbu_erase4k_ram)(off,&took);irq_restore(irq);
 fm1_wdt_feed();
 return rc;
}
static int bbu_hal_prog(void *ctx,uint32_t off,const uint8_t *src,uint32_t n){
 uint32_t irq,took=0;int rc;(void)ctx;
 if(!flash_ok||!src||n==0u||n>256u||
   (off&255u)+n>256u||!FL_IN(off,n,BBU_BASE,BBU_END))return -1;
 irq=irq_save();rc=FL_FAR(bbu_prog_ram)(off,src,n,&took);irq_restore(irq);
 fm1_wdt_feed();
 return rc;
}
static bbu_io bbu_make_io(void){
 bbu_io io;unsigned i;
 io.ctx=0;io.write_approved=1;
 io.read=bbu_hal_read;io.erase=bbu_hal_erase;io.program=bbu_hal_prog;
 for(i=0u;i<32u;i++){io.actual_bank_sha[i]=bbu_sample_sha[i];io.legacy_bank_sha[i]=bb71_bank[i];}
 return io;
}
static int bbu_device_read(void *ctx,uint8_t *out,size_t cap,size_t *written){
 bbu_io io;(void)ctx;
 if(!flash_ok||bb430_seq_running||!bb40_audio_idle()||
   !bb71_snapshot_allowed(fm1_in.notes))return -1;
 io=bbu_make_io();return bbu_load(&io,out,cap,written)==BBU_OK?0:-1;
}
static int bbu_device_write(void *ctx,const uint8_t *bytes,size_t n){
 bbu_io io;(void)ctx;
 if(!flash_ok||bb430_seq_running||!bb40_audio_idle()||
   !bb71_snapshot_allowed(fm1_in.notes))return -1;
 io=bbu_make_io();return bbu_save(&io,bytes,n)==BBU_OK?(int)n:-1;
}
