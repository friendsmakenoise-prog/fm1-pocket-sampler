/* SPDX-License-Identifier: GPL-3.0-only
 * B170: additive 0x06 RESTORE LEASE USB service, device-enforced.
 * Must be included before new 0x03/0x04/0x05 hardware adapters.
 * ONLY a physical HOME+SELECT chord on HOME can arm a frozen plan.
 * No manifest frame, status request or host flag can arm by itself.
 */
#include "beta171_restore_lease_core.h"
static b170_lease b170_restore_lease;
static const char b170_restore_marker[] __attribute__((used))=
    "B173-USB06-RESTORE-LEASE-COMPACT-REVIEW";

static uint8_t b170_idle(void){
    return flash_ok&&!bb430_seq_running&&!bb40_preview.active&&
           !fm1_in.notes&&bb40_audio_idle()&&
           bb71_snapshot_allowed(fm1_in.notes);
}
static uint8_t b170_home(void){
    return bb430_page==BB430_PAGE_HOME;
}
static uint8_t b170_physical_chord(void){
    const uint32_t keys=(1u<<BB430_BTN_HOME)|(1u<<BB430_BTN_SEL);
    return ((fm1_in.buttons&keys)==keys);
}
#include "beta172_restore_shared.h"
/* Same nibble encoding as existing USB03/04/05 replies.
 * Frame is SysEx body, already without F0/F7.
 * [7]=item number or START planned count, [8,9]=0,
 * [10]=payload bytes, [11..]=nibble encoded, final 7bit checksum.
 */
static __attribute__((noinline,used)) uint32_t b170_usb_service(void){
    const uint8_t*frame;
    uint32_t n,now;
    unsigned i,sum=0u;
    uint8_t op=0u,slot=0u,count=0u,status=B170_INVALID;
    uint8_t decoded[12],out[15];
    uint16_t nonce=0u;
    if(!ota_frame_get(&frame,&n))return 0u;
    if(n<4u||frame[0]!=0x7du||frame[1]!=0x42u||
       frame[2]!=0x42u||frame[3]!=0x06u)return 0u;
    now=bb_ms();
    /* Original B170 intentionally echoes the operation and nonce when
     * an invalid 0x06 frame still includes its 12-byte header.
     * Short packets must echo zeroes, not uninitialised stack data. */
    if(n>=12u){
        op=frame[4];
        nonce=(uint16_t)(frame[5]&127u)|
              ((uint16_t)(frame[6]&127u)<<7u);
        slot=frame[7];
        count=frame[10];
    }
    if(n>=12u&&n<=36u&&count<=12u&&
       n==12u+(uint32_t)count*2u&&
       frame[8]==0u&&frame[9]==0u){
        /* SysEx body is seven-bit clean and checksum validated exactly as
         * B170; malformed and oversized packets never reach any action. */
        for(i=0u;i<n;i++){
            if(frame[i]>127u)break;
            sum+=frame[i];
        }
        if(i==n&&(sum&127u)==127u){
            for(i=0u;i<count;i++){
                uint8_t hi=frame[11u+2u*i],lo=frame[12u+2u*i];
                if(hi>15u||lo>15u)break;
                decoded[i]=(uint8_t)((hi<<4u)|lo);
            }
            if(i==count){
                switch(op){
                case B170_CAPS:
                case B170_STATUS:
                    if(count==0u){
                        if(op==B170_STATUS)
                            (void)b170_expired(&b170_restore_lease,now);
                        status=B170_OK;
                    }
                    break;
                case B170_START:
                    if(count==4u)
                        status=b170_start(&b170_restore_lease,nonce,slot,
                            b170_u32(decoded),now,b170_idle());
                    break;
                case B170_ITEM:
                    if(count==12u)
                        status=b170_append(&b170_restore_lease,nonce,slot,
                            decoded,now,b170_idle());
                    break;
                case B170_ARM:
                    if(count==0u&&slot==0u)
                        status=b170_arm(&b170_restore_lease,nonce,now,
                            b170_idle(),b170_home(),b170_physical_chord());
                    break;
                case B170_NEXT:
                    if(count==4u&&slot==0u)
                        status=b170_next(&b170_restore_lease,nonce,
                            b170_u32(decoded),now,b170_idle(),b170_home());
                    break;
                case B170_ABORT:
                    if(count==0u&&slot==0u){
                        b170_revoke(&b170_restore_lease);
                        status=B170_ACCEPT;
                    }
                    break;
                default:break;
                }
            }
        }
    }
    /* Preserve exact 15-byte reply, status, nonce, cursor, physical
     * ownership and 7-bit checksum as the original USB06 receiver. */
    out[0]=0xf0u;out[1]=0x7du;out[2]=0x42u;out[3]=0x42u;
    out[4]=0x06u;out[5]=0x60u;out[6]=op;
    out[7]=(uint8_t)(nonce&127u);
    out[8]=(uint8_t)((nonce>>7u)&127u);
    out[9]=b170_restore_lease.phase;
    out[10]=b170_restore_lease.index;
    out[11]=b170_restore_lease.count;
    out[12]=status;
    sum=0u;
    for(i=1u;i<13u;i++)sum+=out[i];
    out[13]=(uint8_t)((127u-(sum&127u))&127u);
    out[14]=0xf7u;
    ota_frame_done();
    (void)ota_wire_send(out,15u);
    return 1u;
}
