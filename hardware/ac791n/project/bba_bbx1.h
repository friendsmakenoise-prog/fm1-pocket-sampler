/* Stage AM - BBX1 vendor SysEx body engine, no USB polling in this file. */
#ifndef BBA_BBX1_H
#define BBA_BBX1_H
#include "bba_slot.h"
#define BBA_MAX_FRAME 76u
#define BBA_TIMEOUT_MS 7000u
enum { BBA_R_OK=0,BBA_R_ACCEPT=1,BBA_R_VERIFIED=2,BBA_R_LOCKED=3,
       BBA_R_BUSY=4,BBA_R_BAD=5,BBA_R_SESSION=6,BBA_R_ORDER=7,
       BBA_R_CRC=8,BBA_R_TIMEOUT=9 };
typedef struct { bba_upload upload;uint32_t last_ms;uint16_t nonce;uint8_t started,verified; } bba_bbx1;
typedef struct {uint8_t op,status,slot;uint16_t nonce,index;} bba_reply;
/* Parse BBX1 version 0x02 body (without F0/F7), consume only validated family.
 * Actual firmware USB service must make idle/blank/backup checks authoritative,
 * and carry any host acknowledgements using existing ota_wire_send framing.
 */
int bba_bbx1_receive(bba_bbx1 *s,const bba_flash *io,const uint8_t *p,uint32_t n,
 uint32_t ms,int idle,int blank,int backup,bba_reply *a);
#endif
