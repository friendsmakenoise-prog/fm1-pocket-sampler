/* GPL-3.0-only. Stage BG one-copy protocol engine. NOT a firmware USB hook. */
#ifndef STAGEBG_WIRE_H
#define STAGEBG_WIRE_H
#include <stdint.h>
#include <stddef.h>
#include "stagebf_onecopy.h"
#define BG_PREFIX_0 0x7du
#define BG_PREFIX_1 0x42u
#define BG_PREFIX_2 0x42u
#define BG_PREFIX_3 0x03u /* NEW namespace; Stage AZ 0x02 remains receipt-only */
#define BG_FRAME_MAX 76u
#define BG_ACK_MAX 79u
#define BG_CHUNKS (BF_AUDIO_BYTES/32u)
enum {BG_CAPS=0x20, BG_BEGIN=0x21, BG_DATA=0x22, BG_VERIFY=0x23, BG_COMMIT=0x24,
 BG_ABORT=0x25, BG_READ_BEGIN=0x26, BG_READ=0x27, BG_READ_END=0x28};
enum {BG_OK=0,BG_ACCEPT=1,BG_VERIFIED=2,BG_LOCKED=3,BG_BUSY=4,BG_INVALID=5,
 BG_SESSION=6,BG_ORDER=7,BG_CRC=8,BG_IO=9,BG_MISSING=10};
typedef struct {
 int idle;            /* transport stopped, keys released, audio inactive */
 int new_project;     /* initial phrase replacement restricted to blank project */
 int backup_verified; /* true only after actual on-device audio was downloaded and checked */
 int replace_anyway;  /* explicitly selected owner override */
 int mac_confirmed;   /* interactive desktop confirmation */
 int device_confirmed;/* physically confirmed by user on device; absent = no writing */
} bg_permission;
typedef struct {
 uint8_t op,slot,status,with_audio;
 uint16_t nonce,index;
 uint8_t audio[32];
} bg_reply;
typedef struct {
 bf_transaction upload;
 bf_read_session download;
 uint8_t mode,slot,last_write_valid,last_read_valid,committed;
 uint16_t nonce,last_write_index,last_read_index,committed_nonce;
 uint8_t last_write[32],last_read[32];
} bg_receiver;
/* frame is MIDI SysEx body (without F0/F7). Return 0 if another protocol.
 * Call only with an explicitly provided, bounded HAL adapter. This module
 * never provides hardware flash access or device confirmation itself. */
int bg_receive(bg_receiver *,const bf_store *,const bg_permission *,
               const uint8_t *,size_t,bg_reply *);
/* F0..F7 SysEx ACK; 13-byte for normal, 77-byte for 32-byte read data. */
size_t bg_wire_reply(const bg_reply *,uint8_t *,size_t);
#endif
