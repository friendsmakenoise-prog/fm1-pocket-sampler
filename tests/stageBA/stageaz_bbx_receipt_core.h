/* SPDX-License-Identifier: GPL-3.0-only */
#ifndef STAGEAZ_BBX_RECEIPT_CORE_H
#define STAGEAZ_BBX_RECEIPT_CORE_H
#include <stdint.h>
#define BBX_RECEIPT_SAMPLE_BYTES 76800u
#define BBX_RECEIPT_CHUNK 32u
#define BBX_RECEIPT_COUNT 2400u
#define BBX_RECEIPT_MAX_FRAME 76u
#define BBX_RECEIPT_TIMEOUT_MS 7000u
/* FM803: A/B/C INBOUND VERIFICATION ONLY. NO flash read/erase/write or activation. */
enum { BBX_R_OK=0, BBX_R_ACCEPT=1, BBX_R_VERIFIED=2, BBX_R_LOCKED=3,
       BBX_R_BUSY=4, BBX_R_BAD=5, BBX_R_SESSION=6, BBX_R_ORDER=7,
       BBX_R_CRC=8, BBX_R_TIMEOUT=9 };
typedef struct {
 uint32_t crc, expected_crc, offset, last_ms;
 uint16_t nonce;
 uint8_t active, verified, slot;
} bbx_receipt_state;
typedef struct { uint8_t op,slot,status;uint16_t nonce,index;uint32_t bytes; } bbx_receipt_ack;
/* Returns 0 when not our protocol, 1 when BBX frame consumed.
 * Input is a SysEx BODY (no F0/F7) from the existing OTA USB FIFO.
 */
int bbx_receipt_receive(bbx_receipt_state *s,const uint8_t *body,uint32_t len,
                        uint32_t now_ms,int idle,bbx_receipt_ack *reply);
#endif
