/* SPDX-License-Identifier: GPL-3.0-only
 * Stage BF — one and ONLY one physical A/B/C sound per slot.
 * Host-tested NOR transaction component; no embedded factory fallback.
 * Device HAL/USB connection NOT authorised by this package.
 */
#ifndef BBOY_STAGEBF_ONECOPY_H
#define BBOY_STAGEBF_ONECOPY_H
#include <stdint.h>
#include <stddef.h>
#define BF_SLOTS 3u
#define BF_AUDIO_BYTES 76800u
#define BF_RATE 14400u
#define BF_HDR_BYTES 1024u
#define BF_SECTOR 4096u
#define BF_SLOT_BYTES (19u*BF_SECTOR)
#define BF_BASE 0xA0000u
#define BF_END (BF_BASE+3u*BF_SLOT_BYTES) /* 0xD9000, leaves D9000..DBFFF untouched */
#define BF_OK 0
#define BF_ERROR -1
#define BF_LOCKED -2
#define BF_CRC -3
#define BF_ORDER -4
#define BF_BUSY -5
#define BF_BLANK -6
#define BF_BAD_SLOT -7
#define BF_NOT_READY -8
#define BF_FILE_VERSION 1u
/* read/program on plain logical flash bytes; NOR bit restrictions enforced by HAL */
typedef struct {
 void *context;
 int write_enabled;
 int (*read)(void*,uint32_t,uint8_t*,uint32_t);
 int (*erase4k)(void*,uint32_t);
 int (*program)(void*,uint32_t,const uint8_t*,uint32_t);
 void (*invalidate_playback)(void*,uint8_t);
} bf_store;
typedef struct {
 bf_store store;
 uint32_t expected_crc, rolling_crc;
 uint16_t nonce, next_chunk;
 uint8_t active, verified, slot;
 uint8_t page[256];
 uint16_t buffered;
} bf_transaction;
uint32_t bf_address(uint8_t slot);
uint32_t bf_crc32(uint32_t running, const uint8_t *data, size_t n);
/* 1 valid, 0 missing/incomplete/damaged. Invalid headers never play. */
int bf_slot_valid(const bf_store *,uint8_t slot,uint32_t *checksum);
/* Existing audio is destroyed on BEGIN. Mac backup or explicit Replace Anyway,
 * blank song, stopped transport and physical user confirmation REQUIRED. */
int bf_start(bf_transaction *,const bf_store *,uint8_t slot,uint16_t nonce,
 uint32_t expected_crc,int song_blank,int idle,int mac_backup_verified,
 int replace_anyway,int user_confirmed);
int bf_chunk(bf_transaction *,uint16_t nonce,uint16_t index,const uint8_t bytes[32]);
int bf_verify(bf_transaction *,uint16_t nonce);
int bf_commit(bf_transaction *,uint16_t nonce);
void bf_cancel(bf_transaction *);
/* Stream actual active NOR sound to Mac without re-scanning all 76,800 bytes
 * for each of the 2,400 packets. Begin verifies stored header+payload once;
 * finish verifies stream CRC against on-flash header. */
typedef struct {
 bf_store store;
 uint32_t expected_crc, rolling_crc;
 uint16_t next_chunk;
 uint8_t slot, active;
} bf_read_session;
int bf_readback_begin(bf_read_session *,const bf_store *,uint8_t slot);
int bf_readback_chunk(bf_read_session *,uint16_t index,uint8_t out[32]);
int bf_readback_finish(bf_read_session *);

#endif
