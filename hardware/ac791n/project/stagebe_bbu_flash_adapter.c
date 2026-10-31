/* Stage BE FM-1_804: native-project-area B-Boy A/B journal adapter.
 * Derived from proven FM-1_793 Stage V fl_enter/fl_exit project-only driver;
 * Stage BD journal now lives in 0x97000..0x9AFFF, never old A0000 VM audio.
 * Explicit owner decision: native Sloop project slots 0/1 are given to the
 * B-Boy journal. This does not convert their existing Sloop-format projects;
 * foreign data is refused by the journal, never silently erased.
 * Erases/programs restricted to BBU_BASE..BBU_END by BOTH RAM driver and
 * host-side callbacks. All other flash and OTA driver ranges are unchanged.
 * GPL-3.0-only.
 */
#ifndef BBU_STAGEBE_AUTHORISE_PROJECT0_1
#define BBU_STAGEBE_AUTHORISE_PROJECT0_1 1
#endif
#if BBU_STAGEBE_AUTHORISE_PROJECT0_1 != 1
#error "STOP: Stage BE project0/1 owner decision not enabled"
#endif
#if BBU_BASE != 0x00097000u || BBU_END != 0x0009B000u || BBU_SECTOR != 4096u
#error "STOP: Stage BE project-only NOR write window changed"
#endif
static const char STAGEBE_PERSIST_MARK[] __attribute__((used)) =
 "STAGEBE804-PROJECT0_1-SAVE-97000-9B000";
#ifndef BBU_HOST_DRIVER
static RAMFN int stagebe_erase4k_ram(uint32_t off, uint32_t *took_us)
{
 fl_saved_t s;int rc;
 if((off&0xfffu)||!FL_IN(off,4096u,BBU_BASE,BBU_END))return -1;
 if(fl_enter(&s))return -2;
 fl_wren();
 if(!(fl_rdsr(0x05)&2u))rc=-3;
 else{
  fl_cs(0);fl_tx(0x20);fl_addr(off);fl_cs(1);
  fl_inval(off,4096u);
  rc=fl_wait_ready(500000u,took_us);
 }
 fl_exit(&s);return rc;
}
static RAMFN int stagebe_prog_ram(uint32_t off,const uint8_t *src,uint32_t n,uint32_t *took_us)
{
 fl_saved_t s;int rc;uint32_t i;
 if(!src||!n||n>256u||((off&0xffu)+n)>256u||
    !FL_IN(off,n,BBU_BASE,BBU_END))return -1;
 if(fl_enter(&s))return -2;
 fl_wren();
 if(!(fl_rdsr(0x05)&2u))rc=-3;
 else{
  fl_cs(0);fl_tx(0x02);fl_addr(off);
  for(i=0;i<n;i++)fl_tx(src[i]);
  fl_cs(1);fl_inval(off,n);
  rc=fl_wait_ready(10000u,took_us);
 }
 fl_exit(&s);return rc;
}
#endif
/* Exact original FM-1_793/803 A/B/C embedded-bank SHA. No sound changes. */
static const uint8_t stagebe_sample_sha[32]={
 0x98,0xca,0x2c,0x82,0xba,0x5a,0xf4,0xe4,0xe2,0xd2,0x36,0x7a,0x64,0x97,0x6a,0x64,
 0x9b,0xa6,0x2a,0xf2,0xea,0x1b,0x05,0x44,0x8b,0xba,0x62,0x48,0xbb,0xa6,0x2a};
static int bbu_hal_read(void *ctx,uint32_t off,uint8_t *dst,uint32_t n){
 uint32_t irq;int rc;(void)ctx;
 if(!flash_ok||!dst||!n||!FL_IN(off,n,BBU_BASE,BBU_END))return -1;
 irq=irq_save();rc=ota_fread(off,dst,n);irq_restore(irq);
 fm1_wdt_feed();return rc;
}
static int bbu_hal_erase(void *ctx,uint32_t off){
 uint32_t irq,took=0;int rc;(void)ctx;
 if(!flash_ok||(off&(BBU_SECTOR-1u))||
   !FL_IN(off,BBU_SECTOR,BBU_BASE,BBU_END))return -1;
 irq=irq_save();rc=FL_FAR(stagebe_erase4k_ram)(off,&took);irq_restore(irq);
 fm1_wdt_feed();return rc;
}
static int bbu_hal_prog(void *ctx,uint32_t off,const uint8_t *src,uint32_t n){
 uint32_t irq,took=0;int rc;(void)ctx;
 if(!flash_ok||!src||n==0u||n>256u||
   (off&255u)+n>256u||!FL_IN(off,n,BBU_BASE,BBU_END))return -1;
 irq=irq_save();rc=FL_FAR(stagebe_prog_ram)(off,src,n,&took);irq_restore(irq);
 fm1_wdt_feed();return rc;
}
static bbu_io bbu_make_io(void){
 bbu_io io;unsigned i;io.ctx=0;io.write_approved=1u;
 io.read=bbu_hal_read;io.erase=bbu_hal_erase;io.program=bbu_hal_prog;
 for(i=0u;i<32u;i++){
  io.actual_bank_sha[i]=stagebe_sample_sha[i];
  io.legacy_bank_sha[i]=bb71_bank[i];
 }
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
