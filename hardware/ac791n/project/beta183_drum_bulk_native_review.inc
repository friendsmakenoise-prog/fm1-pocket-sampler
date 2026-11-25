/* SPDX-License-Identifier: GPL-3.0-only
 * Beta183 NONFLASHABLE FM821 successor, native USB service integration.
 *
 * This is deliberately a .inc not part of ANY existing FM821 build. It
 * can only be included in a separately verified generated native source
 * after the existing B174/B126 drum service and b170_idle() are defined.
 *
 * MUST ALSO insert b183_usb_service() BEFORE existing b126_usb_service()
 * in the native USB dispatch, without changing any old 0x05 handler.
 *
 * B183's 271-byte FULL USB-MIDI Tx message is UNPROVEN on owner hardware.
 * The current B126 out buffer only has 79B. Prove OTA Tx fragmentation
 * and USB endpoint limits with actual linked firmware/host instrumentation
 * BEFORE enabling B183_NATIVE_TX_271_AUDITED and any flash/build.
 */
#ifndef B183_NATIVE_TX_271_AUDITED
#error "B183 STOP: 271-byte OTA/USB-MIDI Tx path has NOT been proven"
#endif
#ifndef B183_EXISTING_B126_HAL_AUDITED
#error "B183 STOP: original B126 32-byte flash read and b170_idle not audited"
#endif
#include "beta183_drum_bulk_read_core.h"
#if B183_BASE != B126_BASE || B183_END != B126_END
#error "B183 BBD1 physical ownership drift"
#endif
#if B183_BLOCK != (4u*B126_CHUNK)
#error "B183 NOR read must use exactly four original 32B reads"
#endif

static int b183_flash_read_original_32x4(
    void *unused,uint32_t addr,uint8_t *dst,uint32_t n){
    uint32_t part;
    (void)unused;
    if(!flash_ok||!dst||n!=B183_BLOCK||
       addr<B183_BASE||addr+B183_BLOCK>B183_END||
       (addr&(B183_BLOCK-1u))!=0u){
        return -1;
    }
    /* The original B126 reader already guards flash_ok, IRQ, watchdog,
       RAM-resident NOR code, and the *32-byte* legacy read constraints.
       We reuse that exact stable function rather than issuing new HAL I/O. */
    for(part=0u;part<B183_BLOCK/B126_CHUNK;part++){
        if(b126_flash_read(0,addr+part*B126_CHUNK,
                          dst+part*B126_CHUNK,B126_CHUNK)!=0){
            return -1;
        }
    }
    return 0;
}

static __attribute__((noinline,used,minsize)) uint32_t b183_usb_service(void){
    const uint8_t *frame;
    uint32_t n;
    size_t out_len;
    /* Stack-only, never malloc, no static writable 128/271B buffers. */
    uint8_t out[B183_READ_REPLY];
    b183_answer answer;
    b183_read_backend reader;
    uint8_t idle;
    if(!ota_frame_get(&frame,&n))return 0u;
    if(n<4u||frame[0]!=0x7du||frame[1]!=0x42u||
       frame[2]!=0x42u||frame[3]!=0x07u)return 0u;
    reader.read=b183_flash_read_original_32x4;
    reader.ctx=0;
    idle=b170_idle();
    (void)b183_receive(&reader,idle,flash_ok,frame,(size_t)n,&answer);
    ota_frame_done();
    out_len=b183_reply(&answer,out,sizeof(out));
    if(out_len)(void)ota_wire_send(out,(uint32_t)out_len);
    return 1u;
}

/* Separate native integration must prove:
   1. USB dispatcher calls b183_usb_service() before b126_usb_service().
   2. Native USB Tx queues/sends the entire 271-byte response via SysEx.
   3. Audio, LED timing, flash IRQ guard, free RAM >= 3072 bytes, and
      BBD1 bank gap >= 4096 bytes remain within original B176 gates.
   4. Existing 0x05, 0x03, 0x04 restore/READ/lease code byte exact.
   5. FM821 bootloader recovery route genuinely supports this user's unit.
   Until all five are proven: DO NOT BUILD FLASHABLE FWSC / DO NOT FLASH. */
