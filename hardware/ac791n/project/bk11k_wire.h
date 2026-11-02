/* SPDX-License-Identifier: GPL-3.0-only
 * BK11J: isolated 0x04 DX7 bank transport. NO hardware flash allocation.
 * Requests are 7D 42 42 04 op nonceLo nonceHi slot indexLo indexHi count
 * [2*count nibble bytes] checksum7.  All frames have 12+2*count bytes.
 */
#ifndef BBOY_BK11K_WIRE_H
#define BBOY_BK11K_WIRE_H
#include <stdint.h>
#include <stddef.h>
#include "bk11i_bank_write.h"
#define BK11J_MAX_RX 76u
#define BK11J_MAX_TX 79u
#define BK11J_CHUNKS 256u
#define BK11J_CHUNK 32u
#define BK11J_CAPS 0x30u
#define BK11J_BEGIN 0x31u
#define BK11J_DATA 0x32u
#define BK11J_VERIFY 0x33u
#define BK11J_ABORT 0x34u
#define BK11J_READ_BEGIN 0x35u
#define BK11J_READ 0x36u
#define BK11J_READ_END 0x37u
#define BK11J_OK 0u
#define BK11J_ACCEPT 1u
#define BK11J_VERIFIED 2u
#define BK11J_LOCKED 3u
#define BK11J_BUSY 4u
#define BK11J_INVALID 5u
#define BK11J_SESSION 6u
#define BK11J_ORDER 7u
#define BK11J_CRC 8u
#define BK11J_IO 9u
#define BK11J_MISSING 10u
typedef struct {
    int idle;
    int device_confirmed; /* only FM-1 physical controls may set this */
    int mac_backup_verified;
    int mac_explicit_replace;
} bk11j_permission;
typedef struct {
    uint8_t op, status, with_data;
    uint16_t nonce, index;
    uint8_t data[BK11J_CHUNK];
} bk11j_reply;
typedef struct {
    bk11i_session writer;
    uint16_t nonce, next_chunk, read_next, read_nonce;
    uint16_t last_chunk;
    uint8_t phase, used, last_valid, read_active;
    uint8_t page[BK11I_PAGE], last_data[BK11J_CHUNK];
    uint32_t read_crc, read_expected;
    bk11i_flash bank;
    uint8_t backup_proven; /* READ_END completed; Mac must ALSO persist readback */
} bk11j_receiver;
/* 0 = unrelated namespace. 1 = recognized and reply initialized.
 * Simulation is enabled only via BK11I_HOST_SIMULATION=1 in host tests.
 * Production BEGIN and READ_BEGIN are unconditionally locked. */
int bk11j_receive(bk11j_receiver*,const bk11i_flash*,const bk11j_permission*,
                  const uint8_t *body,size_t n,bk11j_reply*);
/* Emits a complete F0..F7 response. 0 means insufficient output capacity. */
size_t bk11j_encode_reply(const bk11j_reply*,uint8_t *dst,size_t capacity);
#endif
