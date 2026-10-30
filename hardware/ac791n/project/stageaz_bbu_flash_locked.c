/* Stage AZ / FM-1_803: all legacy 0xA0000..0xA3FFF project flash
 * erase/program callbacks are absent. OEM VM remains manufacturer-owned.
 * Read-only legacy recovery is retained; no NOR save can succeed.
 * SPDX-License-Identifier: GPL-3.0-only
 */
static const char STAGEAZ_NOR_LOCK[] __attribute__((used)) =
 "STAGEAZ803-NO-OEM-VM-WRITES";
static const uint8_t stageaz_legacy_project_sha[32]={
 0x98,0xca,0x2c,0x82,0xba,0x5a,0xf4,0xe4,0xe2,0xd2,0x36,0x7a,0x64,0x97,0x6a,0x64,
 0x9b,0xa6,0x2a,0xf2,0xea,0x1b,0x05,0x44,0x8b,0xba,0x62,0x48,0xbb,0xa6,0x2a};
static int bbu_hal_read(void *ctx,uint32_t off,uint8_t *dst,uint32_t n){
 uint32_t irq;int rc;(void)ctx;
 if(!flash_ok||!dst||!n||!FL_IN(off,n,BBU_BASE,BBU_END))return -1;
 irq=irq_save();rc=ota_fread(off,dst,n);irq_restore(irq);
 fm1_wdt_feed();
 return rc;
}
static int bbu_hal_erase(void *ctx,uint32_t off){(void)ctx;(void)off;return -1;}
static int bbu_hal_prog(void *ctx,uint32_t off,const uint8_t *src,uint32_t n){
 (void)ctx;(void)off;(void)src;(void)n;return -1;
}
static bbu_io bbu_make_io(void){
 bbu_io io;uint32_t i;io.ctx=0;io.write_approved=0u;
 io.read=bbu_hal_read;io.erase=bbu_hal_erase;io.program=bbu_hal_prog;
 for(i=0u;i<32u;i++){io.actual_bank_sha[i]=stageaz_legacy_project_sha[i];io.legacy_bank_sha[i]=bb71_bank[i];}
 return io;
}
static int bbu_device_read(void *ctx,uint8_t *out,size_t cap,size_t *written){
 bbu_io io;(void)ctx;if(!flash_ok||bb430_seq_running||!bb40_audio_idle()||!bb71_snapshot_allowed(fm1_in.notes))return -1;
 io=bbu_make_io();return bbu_load(&io,out,cap,written)==BBU_OK?0:-1;
}
static int bbu_device_write(void *ctx,const uint8_t *bytes,size_t n){
 (void)ctx;(void)bytes;(void)n;return -1;
}
