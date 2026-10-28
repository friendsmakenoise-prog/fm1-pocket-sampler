/* Stage AM: one-copy phrase slot transaction core; GPL-3.0-only.
 * Hardware NOR adapter MUST only be connected after app/JLFS reservation proof.
 * Does not change OTA range or permit writes to OEM VM.
 */
#ifndef BBA_SLOT_H
#define BBA_SLOT_H
#include <stdint.h>
#define BBA_SLOT_A 0x00080000u
#define BBA_SLOT_END 0x00093000u
#define BBA_SECTOR 4096u
#define BBA_HEADER 1024u
#define BBA_AUDIO 76800u
#define BBA_SAMPLE_RATE 14400u
#define BBA_CODEC_ULAW 1u
#define BBA_PAGE 256u
#define BBA_MAGIC 0x31414D42u /* "BMA1", written LAST */
#define BBA_VERSION 1u
#define BBA_LOCKED (-1)
#define BBA_INVALID (-2)
#define BBA_IOERR (-3)
#define BBA_CRCFAIL (-4)
#define BBA_ORDER (-5)
#define BBA_OK 0
/* Flash offset, not XIP pointer. Platform owns IRQ/SFC/WDT handling. */
typedef struct {
 void *ctx;
 int (*read)(void *,uint32_t,uint8_t *,uint32_t);
 int (*erase4k)(void *,uint32_t);
 int (*program)(void *,uint32_t,const uint8_t *,uint32_t);
 uint8_t owned_by_bboy; /* must be independently established: not derived from FF */
 uint8_t write_authorised; /* independently gated; NEVER set by BBX1 packet */
} bba_flash;
typedef struct {
 const bba_flash *flash;
 uint32_t expected_crc,actual_crc,offset;
 uint8_t cache[256];
 uint16_t buffered;
 uint8_t active,verified;
} bba_upload;
uint32_t bba_crc32(uint32_t crc,const uint8_t *data,uint32_t len);
int bba_validate(const bba_flash *io,uint32_t *length,uint32_t *crc);
int bba_begin(bba_upload *u,const bba_flash *io,uint32_t length,uint32_t crc,
              int transport_stopped,int blank_project,int companion_backup_verified);
int bba_chunk(bba_upload *u,const uint8_t *data,uint32_t len);
int bba_finish(bba_upload *u);
void bba_abort(bba_upload *u);
#endif
