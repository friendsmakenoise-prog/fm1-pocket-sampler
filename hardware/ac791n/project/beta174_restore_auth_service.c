/* SPDX-License-Identifier: GPL-3.0-only
 * B170: additive 0x06 RESTORE LEASE USB service, device-enforced.
 * Must be included before new 0x03/0x04/0x05 hardware adapters.
 * ONLY a physical HOME+SELECT chord on HOME can arm a frozen plan.
 * No manifest frame, status request or host flag can arm by itself.
 */
#include "beta174_restore_lease_core.h"
static b170_lease b170_restore_lease;
static const char b170_restore_marker[] __attribute__((used))=
    "B174-USB06-MINSIZE-RESTORE-LEASE-REVIEW";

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
#include "beta174_restore_shared.h"
/* Same nibble encoding as existing USB03/04/05 replies.
 * Frame is SysEx body, already without F0/F7.
 * [7]=item number or START planned count, [8,9]=0,
 * [10]=payload bytes, [11..]=nibble encoded, final 7bit checksum.
 */
static __attribute__((noinline,used,minsize)) uint32_t b170_usb_service(void){
    const uint8_t*frame;
    uint32_t n,now;
    unsigned i,sum=0u,replysum=0u;
    uint8_t op,slot,count,decoded[12],status=B170_INVALID;
    uint8_t out[15];
    uint16_t nonce,index;
    if(!ota_frame_get(&frame,&n))return 0u;
    if(n<4u||frame[0]!=0x7du||frame[1]!=0x42u||
       frame[2]!=0x42u||frame[3]!=0x06u)return 0u;
    now=bb_ms();
    if(n>=12u&&n<=36u){
        op=frame[4];nonce=(uint16_t)(frame[5]&127u)|
                            ((uint16_t)(frame[6]&127u)<<7u);
        slot=frame[7];index=(uint16_t)frame[8]|((uint16_t)frame[9]<<7u);
        count=frame[10];
        if(count<=12u&&n==12u+(uint32_t)count*2u){
            for(i=0u;i<n;i++){
                if(frame[i]>127u){sum=0xffffu;break;}
                sum+=frame[i];
            }
            if(sum!=0xffffu&&(sum&127u)==127u){
                status=B170_INVALID;
                for(i=0u;i<count;i++){
                    if(frame[11u+2u*i]>15u||frame[12u+2u*i]>15u)break;
                    decoded[i]=(uint8_t)((frame[11u+2u*i]<<4u)|
                                           frame[12u+2u*i]);
                }
                if(i==count&&index==0u){
                    /* No implicit physical writes, and no trust in
                     * caller-supplied "already approved" flags. */
                    if(op==B170_CAPS&&count==0u)
                        status=B170_OK;
                    else if(op==B170_STATUS&&count==0u){
                        /* STATUS reports ACTUAL lease timeout, not
                         * cached host-reported progress. */
                        (void)b170_expired(&b170_restore_lease,now);
                        status=B170_OK;
                    }
                    else if(op==B170_START&&count==4u)
                        status=b170_start(&b170_restore_lease,nonce,slot,
                             b170_u32(decoded),now,b170_idle());
                    else if(op==B170_ITEM&&count==12u)
                        status=b170_append(&b170_restore_lease,nonce,slot,
                             decoded,now,b170_idle());
                    else if(op==B170_ARM&&count==0u&&slot==0u)
                        status=b170_arm(&b170_restore_lease,nonce,now,
                             b170_idle(),b170_home(),b170_physical_chord());
                    else if(op==B170_NEXT&&count==4u&&slot==0u)
                        status=b170_next(&b170_restore_lease,nonce,
                             b170_u32(decoded),now,b170_idle(),b170_home());
                    else if(op==B170_ABORT&&count==0u&&slot==0u){
                        b170_revoke(&b170_restore_lease);
                        status=B170_ACCEPT;
                    }
                }
            }
        }
    }
    /* Never leak uninitialised stack bytes to MIDI; malformed framing
     * is consumed only in OUR own 0x06 namespace, with INVALID status. */
    if(n<12u){op=0u;nonce=0u;slot=0u;}
    else{op=frame[4];nonce=(uint16_t)(frame[5]&127u)|
                                  ((uint16_t)(frame[6]&127u)<<7u);}
    out[0]=0xf0u;out[1]=0x7du;out[2]=0x42u;out[3]=0x42u;
    out[4]=0x06u;out[5]=0x60u;out[6]=op;
    out[7]=(uint8_t)(nonce&127u);
    out[8]=(uint8_t)((nonce>>7u)&127u);
    out[9]=b170_restore_lease.phase;
    out[10]=b170_restore_lease.index;
    out[11]=b170_restore_lease.count;
    out[12]=status;
    for(i=1u;i<13u;i++)replysum+=out[i];
    out[13]=(uint8_t)((127u-(replysum&127u))&127u);
    out[14]=0xf7u;
    ota_frame_done();
    (void)ota_wire_send(out,15u);
    return 1u;
}
