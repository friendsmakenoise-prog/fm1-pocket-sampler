/* SPDX-License-Identifier: GPL-3.0-only
 * Beta 1.0.1 occupied A/B/C replacement + marked recovery via existing BBX2 0x03.
 * Included AFTER an unchanged Stage BI source with its old service renamed.
 * No new flash allocation, no modification of 0x04 DX7/OTA/BBX1 dispatch.
 * Writes are single-copy and NOT power-cut atomic. Header is committed last.
 */
#include "beta100_abc_policy.c"
#include "beta101_abc_recovery.c"
/* This file is included in the single FM808-derived translation unit.
 * Source declaring bk9_slot_ready may appear later; compatible tentative
 * declaration binds to the same file-local array, not new storage. */
static volatile uint8_t bk9_slot_ready[3];
static int beta101_hal_erase(void *ctx,uint32_t off)
{
    return beta101_erase_and_mark(ctx,off,stagebi_hal_erase,stagebi_hal_prog);
}
static uint8_t beta100_backed_up_on_wire[3];
static void beta100_dismount(void *unused,uint8_t slot)
{
    (void)unused;
    if(slot<3u)bk9_slot_ready[slot]=0u;
}
static __attribute__((noinline,used)) uint32_t stagebi_usb_service(void)
{
    const uint8_t *frame;uint32_t n;uint8_t reply[BG_ACK_MAX],begin[20];
    uint8_t op,slot,lease_begin=0u;size_t len;unsigned i,sum=0u;
    uint16_t wire_nonce=0u;uint32_t begin_crc=0u,now=0u;
    bg_reply ack={0};bg_permission perm={0};bf_store store;int state=B100_IO_ERROR;
    if(!ota_frame_get(&frame,&n))return 0u;
    if(n<4u||frame[0]!=0x7du||frame[1]!=0x42u||
       frame[2]!=0x42u||frame[3]!=0x03u)return 0u;
    op=n>=5u?frame[4]:0u;
    slot=n>=8u?frame[7]:255u;
    wire_nonce=n>=7u?(uint16_t)((frame[5]&127u)|
                ((uint16_t)(frame[6]&127u)<<7u)):0u;
    store=stagebi_store();
    /* FM808's original factory audio cannot be used as a swap fallback.
     * Prevent any active playback from reading NOR during erase/program. */
    store.invalidate_playback=beta100_dismount;
    store.erase4k=beta101_hal_erase;
    perm.idle=flash_ok&&!bb430_seq_running&&!bb40_preview.active&&
         !fm1_in.notes&&bb40_audio_idle()&&bb71_snapshot_allowed(fm1_in.notes);
    if((op==BG_BEGIN||op==B100_BEGIN_BACKUP_REPLACE||
        op==B100_BEGIN_REPLACE_ANYWAY||op==B101_BEGIN_RECOVER) && n==20u && slot<3u && perm.idle){
        uint32_t chord=(1u<<BB430_BTN_HOME)|(1u<<BB430_BTN_SEL);
        state=beta101_slot_state(&store,slot);
        perm.device_confirmed=(bb430_page==BB430_PAGE_HOME)&&
             ((fm1_in.buttons&chord)==chord);
        now=bb_ms();
        begin_crc=(uint32_t)((frame[11]<<4u)|frame[12]) |
              ((uint32_t)((frame[13]<<4u)|frame[14])<<8u) |
              ((uint32_t)((frame[15]<<4u)|frame[16])<<16u) |
              ((uint32_t)((frame[17]<<4u)|frame[18])<<24u);
        if(b170_restore_lease.phase==B170_ARMED){
            lease_begin=(uint8_t)b170_probe(&b170_restore_lease,
                B170_S03,slot,op,begin_crc,now,perm.idle,b170_home());
            perm.device_confirmed=lease_begin;
            if(!lease_begin)b170_revoke(&b170_restore_lease);
        }else if(b170_restore_lease.phase>=B170_PREPARE&&
                 b170_restore_lease.phase<=B170_VERIFIED){
            perm.device_confirmed=0;
        }
        /* No reinterpretation of existing BEGIN: remains EMPTY-ONLY.
         * New opcodes are distinct, checksum-validated Mac choices. */
        perm.new_project=(op==BG_BEGIN && state==B100_EMPTY) ||
             (op==B100_BEGIN_BACKUP_REPLACE && state==B100_OWNED_VALID &&
              beta100_backed_up_on_wire[slot]) ||
             (op==B100_BEGIN_REPLACE_ANYWAY && state==B100_OWNED_VALID) ||
             (op==B101_BEGIN_RECOVER && state==B101_INTERRUPTED);
        perm.mac_confirmed=perm.new_project;
        perm.backup_verified=(op==B100_BEGIN_BACKUP_REPLACE &&
             beta100_backed_up_on_wire[slot]);
        /* Explicit REPLACE ANYWAY may destroy an existing *valid owned* slot
         * only; foreign/corrupt/partial NOR remains forever locked. */
        perm.replace_anyway=(op==BG_BEGIN && state==B100_EMPTY)||
             (op==B100_BEGIN_REPLACE_ANYWAY && state==B100_OWNED_VALID) ||
             (op==B101_BEGIN_RECOVER && state==B101_INTERRUPTED);
    }
    if(op==B100_BEGIN_BACKUP_REPLACE||op==B100_BEGIN_REPLACE_ANYWAY||op==B101_BEGIN_RECOVER){
        /* 0x29/0x2A are never understood by old firmware. Translate only
         * after strictly checking 7-bit framing/checksum and payload size.
         * The response uses the existing BBX2 BEGIN (0x21) opcode. */
        if(n!=20u||slot>=3u){
            ack.op=BG_BEGIN;ack.slot=slot<3u?slot:0u;
            ack.status=BG_INVALID;
        }else{
            for(i=0u;i<20u;i++){begin[i]=frame[i];if(frame[i]>127u)sum=0xffffu;}
            if(sum!=0xffffu){sum=0u;for(i=0u;i<20u;i++)sum+=begin[i];}
            if((sum&127u)!=127u){
                ack.op=BG_BEGIN;ack.slot=slot;ack.status=BG_INVALID;
            }else{
                begin[4]=BG_BEGIN;
                sum=0u;for(i=0u;i<19u;i++)sum+=begin[i];
                begin[19]=(uint8_t)((127u-(sum&127u))&127u);
                (void)bg_receive(&stagebi_usb_receiver,&store,&perm,begin,20u,&ack);
            }
        }
    }else{
        (void)bg_receive(&stagebi_usb_receiver,&store,&perm,frame,n,&ack);
    }
    if(lease_begin&&ack.status==BG_ACCEPT){
        (void)b170_accepted(&b170_restore_lease,B170_S03,
             slot,op,begin_crc,wire_nonce,now);
    }else if(b170_restore_lease.phase==B170_ACTIVE&&
             b170_restore_lease.plan[b170_restore_lease.index].service==B170_S03){
        now=bb_ms();
        if(op==BG_COMMIT)
            b170_observe_commit(&b170_restore_lease,B170_S03,
                wire_nonce,now,ack.status==BG_VERIFIED);
        else if(op==BG_ABORT)b170_revoke(&b170_restore_lease);
        else if(ack.status==BG_ACCEPT||ack.status==BG_VERIFIED)
            b170_activity(&b170_restore_lease,B170_S03,
                wire_nonce,now,perm.idle,b170_home());
        else b170_revoke(&b170_restore_lease);
    }else if(b170_restore_lease.phase==B170_COMMITTED&&
             b170_restore_lease.plan[b170_restore_lease.index].service==B170_S03){
        now=bb_ms();
        if(op==BG_READ_END){
            if(slot!=b170_restore_lease.plan[b170_restore_lease.index].slot)
                b170_revoke(&b170_restore_lease);
            else
                b170_observe_readback(&b170_restore_lease,B170_S03,
                                      now,ack.status==BG_VERIFIED);
        }
        else if(ack.status==BG_ACCEPT)
            b170_activity(&b170_restore_lease,B170_S03,
                b170_restore_lease.write_nonce,now,perm.idle,b170_home());
        else b170_revoke(&b170_restore_lease);
    }
    if(op==BG_READ_END&&slot<3u&&ack.status==BG_VERIFIED)
        beta100_backed_up_on_wire[slot]=1u;
    if((op==BG_BEGIN||op==B100_BEGIN_BACKUP_REPLACE||
        op==B100_BEGIN_REPLACE_ANYWAY||op==B101_BEGIN_RECOVER)&&slot<3u&&ack.status==BG_ACCEPT)
        beta100_backed_up_on_wire[slot]=0u;
    ota_frame_done();
    len=bg_wire_reply(&ack,reply,sizeof(reply));
    if(len)(void)ota_wire_send(reply,(uint32_t)len);
    return 1u;
}
