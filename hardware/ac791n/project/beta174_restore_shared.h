/* B172 — shared restore lease reply observer for 0x03/0x04/0x05.
 * The original physical NOR writer/backup/CRC/readback receivers run FIRST.
 * A reply from the host NEVER grants permission. This helper only observes
 * the ACTUAL protected device receiver's status after processing the frame.
 * B171's original BEGIN CRC and physical consent rules are unchanged.
 * Review-only. Never use to bypass a failed original transfer response.
 */
#ifndef B174_RESTORE_SHARED_H
#define B174_RESTORE_SHARED_H
#include "beta174_begin_shared.h"
#define B172_REPLY_ACCEPT 1u
#define B172_REPLY_VERIFIED 2u
#define B172_EVENT_OTHER 0u
#define B172_EVENT_COMMIT 1u
#define B172_EVENT_ABORT 2u
#define B172_EVENT_READ_END 3u
#define B172_EVENT_DRUM_READ 4u

static __attribute__((noinline,minsize)) void b172_note_reply(
    uint8_t service,uint8_t event,uint8_t reply_flags,uint8_t slot,
    uint16_t wire_nonce,uint32_t now,uint8_t idle,uint8_t home){
    b170_lease*r=&b170_restore_lease;
    if(r->phase==B170_ACTIVE&&r->plan[r->index].service==service){
        if(event==B172_EVENT_COMMIT)
            b170_observe_commit(r,service,wire_nonce,now,
                               (reply_flags&B172_REPLY_VERIFIED)!=0u);
        else if(event==B172_EVENT_ABORT)
            b170_revoke(r);
        else if((reply_flags&B172_REPLY_ACCEPT)||
                (service!=B170_S04&&(reply_flags&B172_REPLY_VERIFIED)))
            b170_activity(r,service,wire_nonce,now,idle,home);
        else b170_revoke(r);
    }else if(r->phase==B170_COMMITTED&&
             r->plan[r->index].service==service){
        if(event==B172_EVENT_READ_END){
            if(service==B170_S03&&slot!=r->plan[r->index].slot)
                b170_revoke(r);
            else b170_observe_readback(
                    r,service,now,(reply_flags&B172_REPLY_VERIFIED)!=0u);
        }else if(reply_flags&B172_REPLY_ACCEPT)
            b170_activity(r,service,r->write_nonce,now,idle,home);
        else b170_revoke(r);
    }else if(r->phase==B170_VERIFIED&&
             r->plan[r->index].service==B170_S05&&service==B170_S05){
        if(event==B172_EVENT_DRUM_READ&&
           (reply_flags&B172_REPLY_ACCEPT))
            b170_drum_read_progress(r,now,idle,home);
        else if(event==B172_EVENT_ABORT)b170_revoke(r);
    }
}
#endif
