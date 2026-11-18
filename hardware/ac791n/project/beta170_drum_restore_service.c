/* SPDX-License-Identifier: GPL-3.0-only
 * Beta126 FM816 experimental drum app-tail 0x05 USB/NOR adapter.
 *
 * This is separately built (NEVER included by existing FM814/FM815).
 * DANGEROUS: app.bin CRC is invalid at intermediate writes. No guarantee
 * the stock bootloader can recover a mid-write power interruption.
 * Requires a reviewed FM816 physical trial and direct owner authorisation.
 * Retains every existing ABC, DX7/Bass and project USB service unchanged.
 */
#include "beta126_drum_wire_core.h"
#if B126_BASE != B124_DRUM_NOR_START || B126_END != B124_DRUM_NOR_END
#error "FM816 drum wire allocation differs from BBD1 mounted app tail"
#endif
static const char b126_link_marker[] __attribute__((used))=
    "B126-FM816-USB05-DRUM-SECTOR-CRC-CHORD-REVIEW";
static b126_receiver b126_live;
static const uint8_t *b126_rom_ptr[B124_PADS];
static uint32_t b126_rom_len[B124_PADS];
static uint16_t b126_app_crc,b126_area_crc;
static uint8_t b126_rom_captured;

/* The ROM pointer table must be saved BEFORE BBD1 boot mount substitutes
 * its 16 per-pad pointers and lengths. Original ROM sounds remain linked. */
static void b126_capture_rom(void){
    unsigned i;
    for(i=0u;i<B124_PADS;i++){
        b126_rom_ptr[i]=BB_SAMPLE_DATA[i];
        b126_rom_len[i]=BB_SAMPLE_LENGTH[i];
    }
    b126_rom_captured=1u;
}
static void b126_drum_unmount(void*unused){
    unsigned i;(void)unused;
    if(!b126_rom_captured)return;
    for(i=0u;i<B124_PADS;i++){
        BB_SAMPLE_DATA[i]=b126_rom_ptr[i];
        BB_SAMPLE_LENGTH[i]=b126_rom_len[i];
    }
    b124_drum_bank_active=0u;
}
/* app_area CRC begins at its app descriptor (0x4020), not at the
 * parent area descriptor (0x4000). The exact included span is
 * app.bin + cfg + 32B app descriptor = 582203B, NOT 582235B. */
#if (0x920dcu + 383u - 0x4020u) != 582203u
#error "FM816 JLFS app_area CRC window changed"
#endif
static uint16_t b126_app_crc_window(uint32_t addr,uint32_t n){
    const volatile uint8_t *p=(const volatile uint8_t*)(uintptr_t)FM1_XIP(addr);
    uint32_t i;unsigned bit;uint16_t c=0u;
    for(i=0u;i<n;i++){
        c=(uint16_t)(c^((uint16_t)p[i]<<8u));
        for(bit=0u;bit<8u;bit++)
            c=(uint16_t)((c<<1u)^((c&0x8000u)?0x1021u:0u));
        if((i&4095u)==4095u)fm1_wdt_feed();
    }
    return c;
}
static int b126_flash_read(void*unused,uint32_t addr,uint8_t*dst,uint32_t n){
    uint32_t f;int rc;(void)unused;
    if(!flash_ok||!dst||!n||n>32u||
       !FL_IN(addr,n,B126_BASE,B126_END))return -1;
    f=irq_save();rc=FL_FAR(fl_read_ram)(addr,dst,n);irq_restore(f);
    fm1_wdt_feed();
    return rc;
}
static RAMFN int b126_erase_ram(uint32_t addr,uint32_t*elapsed){
    fl_saved_t s;int rc;
    if((addr&4095u)||!FL_IN(addr,4096u,B126_BASE,B126_END))return -1;
    if(fl_enter(&s))return -2;
    fl_wren();
    if(!(fl_rdsr(0x05)&2u))rc=-3;
    else{
        fl_cs(0);fl_tx(0x20);fl_addr(addr);fl_cs(1);
        fl_inval(addr,4096u);rc=fl_wait_ready(500000u,elapsed);
    }
    fl_exit(&s);
    return rc;
}
static RAMFN int b126_program_ram(uint32_t addr,const uint8_t*data,
                                   uint32_t n,uint32_t*elapsed){
    fl_saved_t s;uint32_t i;int rc;
    if(!data||n!=32u||!FL_IN(addr,n,B126_BASE,B126_END)||
       (addr&255u)>224u)return -1;
    if(fl_enter(&s))return -2;
    fl_wren();
    if(!(fl_rdsr(0x05)&2u))rc=-3;
    else{
        fl_cs(0);fl_tx(0x02);fl_addr(addr);
        for(i=0u;i<n;i++)fl_tx(data[i]);
        fl_cs(1);fl_inval(addr,n);rc=fl_wait_ready(10000u,elapsed);
    }
    fl_exit(&s);
    return rc;
}
static int b126_flash_erase(void*unused,uint32_t addr){
    uint32_t f,elapsed=0u;int rc;(void)unused;
    if(!flash_ok||(addr&4095u)||!FL_IN(addr,4096u,B126_BASE,B126_END))return -1;
    f=irq_save();rc=FL_FAR(b126_erase_ram)(addr,&elapsed);irq_restore(f);
    fm1_wdt_feed();return rc;
}
static int b126_flash_program(void*unused,uint32_t addr,
                               const uint8_t*src,uint32_t n){
    uint32_t f,elapsed=0u;int rc;(void)unused;
    if(!flash_ok||!src||n!=32u||(addr&31u)||
       !FL_IN(addr,n,B126_BASE,B126_END))return -1;
    f=irq_save();rc=FL_FAR(b126_program_ram)(addr,src,n,&elapsed);
    irq_restore(f);fm1_wdt_feed();return rc;
}
static int b126_current_bank(void*unused,uint32_t expected){
    const uint8_t *image=(const uint8_t*)(uintptr_t)FM1_XIP(B126_BASE);
    b124_drum_image checked;(void)unused;
    if(!flash_ok||!b126_rom_captured||!b124_drum_bank_active||
       !b124_drum_raw_xip_match(B126_BASE) ||
       b124_drum_validate(image,B124_BYTES,&checked)!=0||
       !checked.valid||b124_crc(image,B124_BYTES)!=expected)return -1;
    b126_app_crc=b126_app_crc_window(0x4120u,581564u);
    b126_area_crc=b126_app_crc_window(0x4020u,582203u);
    return 0;
}
static int b126_final_bank(void*unused){
    const uint8_t *image=(const uint8_t*)(uintptr_t)FM1_XIP(B126_BASE);
    b124_drum_image checked;(void)unused;
    if(!flash_ok||!b126_rom_captured ||
       !b124_drum_raw_xip_match(B126_BASE)||
       !b124_drum_raw_xip_match(B126_BASE+4096u)||
       !b124_drum_raw_xip_match(B126_END-32u)||
       b124_drum_validate(image,B124_BYTES,&checked)!=0||
       !checked.valid)return -1;
    if(b126_app_crc_window(0x4120u,581564u)!=b126_app_crc||
       b126_app_crc_window(0x4020u,582203u)!=b126_area_crc)
        return -1;
    b124_drum_boot_mount();
    return b124_drum_bank_active?0:-1;
}
static b126_backend b126_flash(void){
    b126_backend f={0};
    f.ctx=0;f.read=b126_flash_read;f.erase=b126_flash_erase;
    f.program=b126_flash_program;
    f.current_bank=b126_current_bank;f.final_bank=b126_final_bank;
    f.unmount=b126_drum_unmount;
    /* This is a WRITE-CAPABLE REVIEW SOURCE. NO user approval to flash
     * is implied by linking or bundling this code in a FWSC. */
    f.may_write=flash_ok?1u:0u;
    return f;
}
static __attribute__((noinline,used)) uint32_t b126_usb_service(void){
    const uint8_t *frame;uint32_t n;size_t out_len;
    uint8_t out[B126_REPLY_MAX];b126_answer reply;
    b126_backend f;uint8_t idle=0u,confirmed=0u;
    uint8_t lease_begin=0u,op=0u;uint16_t wire_nonce=0u;
    uint32_t old_bank_crc=0u,now=0u;
    if(!ota_frame_get(&frame,&n))return 0u;
    if(n<4u||frame[0]!=0x7du||frame[1]!=0x42u||
       frame[2]!=0x42u||frame[3]!=0x05u)return 0u;
    f=b126_flash();
    idle=flash_ok&&!bb430_seq_running&&!bb40_preview.active&&
         !fm1_in.notes&&bb40_audio_idle()&&bb71_snapshot_allowed(fm1_in.notes);
    op=n>=5u?frame[4]:0u;
    wire_nonce=n>=7u?(uint16_t)((frame[5]&127u)|
                ((uint16_t)(frame[6]&127u)<<7u)):0u;
    now=bb_ms();
    if(idle&&b170_home())confirmed=b170_physical_chord();
    if(op==B126_BEGIN&&n==20u&&frame[7]>=1u&&frame[7]<=16u){
        old_bank_crc=(uint32_t)((frame[11]<<4u)|frame[12]) |
           ((uint32_t)((frame[13]<<4u)|frame[14])<<8u) |
           ((uint32_t)((frame[15]<<4u)|frame[16])<<16u) |
           ((uint32_t)((frame[17]<<4u)|frame[18])<<24u);
        if(b170_restore_lease.phase==B170_ARMED){
            lease_begin=(uint8_t)b170_probe(&b170_restore_lease,
                B170_S05,frame[7],op,old_bank_crc,now,idle,b170_home());
            confirmed=lease_begin;
            if(!lease_begin)b170_revoke(&b170_restore_lease);
        }else if(b170_restore_lease.phase>=B170_PREPARE&&
                 b170_restore_lease.phase<=B170_VERIFIED){
            confirmed=0u; /* no out-of-plan BEGIN in active batch */
        }
    }
    (void)b126_receive(&b126_live,&f,idle,confirmed,frame,(size_t)n,&reply);
    /* Never accept a lease BEGIN merely because the Mac said it was OK:
     * the preexisting bank-CRC/ownership and hardware HAL MUST ACCEPT. */
    if(lease_begin&&reply.status==B126_ACCEPT){
        (void)b170_accepted(&b170_restore_lease,B170_S05,
              frame[7],op,old_bank_crc,wire_nonce,now);
    }else if(b170_restore_lease.phase==B170_ACTIVE &&
             b170_restore_lease.plan[b170_restore_lease.index].service==B170_S05){
        if(op==B126_VERIFY){
            b170_observe_commit(&b170_restore_lease,B170_S05,
                  wire_nonce,now,
                  reply.status==B126_VERIFIED);
        }else if(op==B126_ABORT)b170_revoke(&b170_restore_lease);
        else if(reply.status==B126_ACCEPT||reply.status==B126_VERIFIED)
            b170_activity(&b170_restore_lease,B170_S05,
                  wire_nonce,now,idle,b170_home());
        else b170_revoke(&b170_restore_lease);
    }else if(b170_restore_lease.phase==B170_VERIFIED&&
             b170_restore_lease.plan[b170_restore_lease.index].service==B170_S05){
        /* After BBD1's native verify/remount, the Mac physically
         * reads the bank. Each real 32B READ ACK can refresh the idle
         * deadline, but never a host-declared "still working" flag. */
        if(op==B126_READ&&reply.status==B126_ACCEPT)
            b170_drum_read_progress(&b170_restore_lease,now,idle,b170_home());
        else if(op==B126_ABORT)b170_revoke(&b170_restore_lease);
    }
    ota_frame_done();
    out_len=b126_reply(&reply,out,sizeof(out));
    if(out_len)(void)ota_wire_send(out,(uint32_t)out_len);
    return 1u;
}
