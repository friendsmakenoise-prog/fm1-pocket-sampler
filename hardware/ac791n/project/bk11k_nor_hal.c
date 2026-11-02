/* SPDX-License-Identifier: GPL-3.0-only
 * BK11K: physical DX7 bank allocation D9000..DAFFF, exclusively for B-Boy.
 * IMPORTANT: inside stock SLOOP USR3 and OEM VM descriptor. Never use stock
 * SLOOP user-sample operations or presume updater retention. Owner approved
 * B-Boy-only experiment; raw reads are bounded and existing A/B/C untouched.
 * Device write-capable code is NEVER packaged as flashable firmware here.
 */
#define BK11K_BASE 0x000D9000u
#define BK11K_END  0x000DB000u
#if BK11K_BASE != 0x000D9000u || BK11K_END != 0x000DB000u || BK11I_BYTES != 8192u
#error "BK11K storage bounds changed"
#endif
static int bk11k_in(uint32_t addr,uint32_t len) {
 return len!=0u && addr>=BK11K_BASE && addr<BK11K_END && len<=BK11K_END-addr;
}
static int bk11k_raw(void *unused,uint32_t addr,uint8_t *dst,uint32_t n) {
 uint32_t f;int rc;(void)unused;
 if(!flash_ok||!dst||n>256u||!bk11k_in(addr,n))return -1;
 f=irq_save();rc=FL_FAR(fl_read_ram)(addr,dst,n);irq_restore(f);
 fm1_wdt_feed();return rc;
}
/* RAM execution and same SPI0 transaction discipline as the working
 * Stage BI sample provisioner; the flash operation itself cannot execute XIP. */
static RAMFN int bk11k_erase_ram(uint32_t addr,uint32_t *elapsed) {
 fl_saved_t s;int rc;
 if((addr&4095u)||!FL_IN(addr,4096u,BK11K_BASE,BK11K_END))return -1;
 if(fl_enter(&s))return -2;
 fl_wren();
 if(!(fl_rdsr(0x05)&2u))rc=-3;
 else {fl_cs(0);fl_tx(0x20);fl_addr(addr);fl_cs(1);
       fl_inval(addr,4096u);rc=fl_wait_ready(500000u,elapsed);}
 fl_exit(&s);return rc;
}
static RAMFN int bk11k_program_ram(uint32_t addr,const uint8_t *data,uint32_t n,uint32_t *elapsed){
 fl_saved_t s;uint32_t i;int rc;
 if(!data||!n||n>256u||!FL_IN(addr,n,BK11K_BASE,BK11K_END)||((addr&255u)+n)>256u)return -1;
 if(fl_enter(&s))return -2;
 fl_wren();
 if(!(fl_rdsr(0x05)&2u))rc=-3;
 else {fl_cs(0);fl_tx(0x02);fl_addr(addr);
       for(i=0u;i<n;i++)fl_tx(data[i]);fl_cs(1);
       fl_inval(addr,n);rc=fl_wait_ready(10000u,elapsed);}
 fl_exit(&s);return rc;
}
static int bk11k_erase(void *unused,uint32_t addr) {
 uint32_t f,elapsed=0u;int rc;(void)unused;
 if(!flash_ok||!(addr==BK11K_BASE || addr==BK11K_BASE+4096u))return -1;
 f=irq_save();rc=FL_FAR(bk11k_erase_ram)(addr,&elapsed);irq_restore(f);
 fm1_wdt_feed();return rc;
}
static int bk11k_program(void *unused,uint32_t addr,const uint8_t *src,uint32_t n){
 uint32_t f,elapsed=0u;int rc;(void)unused;
 if(!flash_ok||!src||n!=256u||!bk11k_in(addr,n)||(addr&255u))return -1;
 f=irq_save();rc=FL_FAR(bk11k_program_ram)(addr,src,n,&elapsed);irq_restore(f);
 fm1_wdt_feed();return rc;
}
static int bk11k_unmount(void *unused) {
 (void)unused;bk11h_clear();bb54_cached_index=255u;return 0;
}
/* Protect all SLOOP/foreign contents. A valid BK11 header alone is NOT enough:
 * only a completely verified 8KiB image is recognised as owned. During a
 * failed one-copy transfer the instrument falls back to stock voices, but
 * recovery of partial/foreign data requires a separate recovery decision. */
static int bk11k_region_state(void){
 uint8_t page[256];uint32_t i,j;int allff=1;
 const uint8_t *mapped;
 if(!flash_ok)return -1;
 mapped=(const uint8_t *)(uintptr_t)FM1_XIP(BK11K_BASE);
 for(i=0u;i<BK11I_BYTES;i+=256u){
   if(bk11k_raw(0,BK11K_BASE+i,page,256u))return -1;
   for(j=0u;j<256u;j++){
     if(page[j]!=0xffu)allff=0;
     if(page[j]!=mapped[i+j])return -1;
   }
 }
 if(allff)return 0;
 {bk11b_bank checked;
  if(bk11b_bank_validate(mapped,BK11I_BYTES,&checked)==0)return 1;}
 return -1;
}
static bk11i_flash bk11k_flash(void){
 bk11i_flash f={0};
 f.base=BK11K_BASE;
 f.mapped=(const uint8_t *)(uintptr_t)FM1_XIP(BK11K_BASE);
 f.read=bk11k_raw;
 f.erase4k=bk11k_erase;
 f.program=bk11k_program;
 f.invalidate_custom_playback=bk11k_unmount;
 /* This is B-Boy-only, not an assertion of SLOOP/manufacturer ownership. */
 f.owner_certified=flash_ok?1:0;
 return f;
}
/* Called before audio startup; invalid/foreign banks leave stock 50-voice ROM. */
static void bk11k_boot_mount(void){
 bk11b_bank selected;bk11i_flash f;
 if(bk11k_region_state()!=1)return;
 f=bk11k_flash();
 if(bk11b_bank_validate(f.mapped,BK11I_BYTES,&selected)==0)
   (void)bk11h_mount_image(f.mapped,BK11I_BYTES,1);
}
