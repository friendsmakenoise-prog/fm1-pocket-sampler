/* Stage AU experimental host-tested ABC one-copy transaction engine.
 * NOT LINKED INTO FM-1_798 review firmware; no physical NOR approval.
 * Platform must prove precise ownership/permissions and invalidate playback
 * BEFORE the first erase. Manufacturer VM >= 0x93000 is never addressed.
 */
#ifndef BBAU_ONECOPY_TX_H
#define BBAU_ONECOPY_TX_H
#include <stdint.h>
#include "bba_slot.h"
#define BBAU_SLOTS 3u
#define BBAU_OK 0
#define BBAU_LOCKED -1
#define BBAU_BAD -2
#define BBAU_IO -3
#define BBAU_CRC -4
#define BBAU_ORDER -5

typedef struct {
 void *ctx;
 int (*read)(void*,uint32_t,uint8_t*,uint32_t);
 int (*erase4k)(void*,uint32_t);
 int (*program)(void*,uint32_t,const uint8_t*,uint32_t);
 void (*invalidate_playback)(void*,uint8_t); /* required pre-erase */
 void (*validate_playback)(void*,uint8_t);   /* called after verified commit */
 uint8_t owned_by_bboy;       /* must be proven from exact linker/flash owner */
 uint8_t write_authorised;    /* independent firmware compile-time hard gate */
} bbau_io;

typedef struct {
 const bbau_io *io;
 uint32_t expected_crc,actual_crc,offset,base;
 uint8_t cache[BBA_PAGE];
 uint16_t buffered;
 uint8_t active,slot;
} bbau_upload;
uint32_t bbau_crc32(uint32_t crc,const uint8_t *bytes,uint32_t len);
uint32_t bbau_base(uint8_t slot);  /* slot 0=A 1=B 2=C */
int bbau_validate(const bbau_io *io,uint8_t slot);
int bbau_begin(bbau_upload *tx,const bbau_io *io,uint8_t slot,uint32_t len,uint32_t crc,
 int transport_idle,int project_blank,int backup_attested,int explicit_replace_anyway);
int bbau_write(bbau_upload *tx,const uint8_t *chunk,uint32_t n);
int bbau_commit(bbau_upload *tx);
void bbau_abort(bbau_upload *tx);
#endif
