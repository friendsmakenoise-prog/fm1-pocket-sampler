/* FM-1 B-Boy Stage Q - logically indexed VM-backed two-copy project store.
 * No physical NOR addresses, raw erases or syscfg linkage in this module.
 * The host must explicitly prove free IDs, capacity, and OTA retention before
 * providing callbacks. Unbound/unknown IDs fail closed.
 */
#ifndef BBVM_STORE_H
#define BBVM_STORE_H
#include <stdint.h>
#include <stddef.h>
#define BBVM_PARTS 8u
#define BBVM_PIECE 952u
#define BBVM_HEAD 64u
#define BBVM_ITEM (BBVM_HEAD+BBVM_PIECE) /* 1016, under 4095-byte VM API limit */
#define BBVM_MAX (BBVM_PARTS*BBVM_PIECE) /* 7616, exactly BBP1 transport cap */
#define BBVM_MAX_ID 59u
#define BBVM_READY_TOKEN 0x51424D56u /* supplied by audited external allocation path */

typedef int (*bbvm_read_fn)(void *,uint16_t id,uint8_t *out,uint16_t cap);
typedef int (*bbvm_write_fn)(void *,uint16_t id,const uint8_t *in,uint16_t len);
typedef int (*bbvm_validate_fn)(const uint8_t*,size_t,const uint8_t[32],void*);
typedef struct {
 void *ctx;
 uint32_t approved; /* must equal BBVM_READY_TOKEN; never set from an erased sector */
 uint16_t ids[2][BBVM_PARTS]; /* explicitly allocated vendor-user VM keys */
 bbvm_read_fn read; bbvm_write_fn write;
} bbvm_io;
enum {BBVM_OK=0, BBVM_EMPTY=1, BBVM_UNBOUND=-1,BBVM_IO=-2,
      BBVM_CLAIM=-3,BBVM_BAD=-4,BBVM_VERIFY=-5,BBVM_FULL=-6};
/* bank_actual: digest of installed A/B/C samples; bank_legacy: current BBP1 header
 * identity retained for backwards-compatible Companion projects. */
int bbvm_load(const bbvm_io*,uint8_t*out,size_t capacity,size_t*written,
              const uint8_t bank_actual[32],const uint8_t bank_legacy[32],
              bbvm_validate_fn validate,void*ctx);
int bbvm_save(const bbvm_io*,const uint8_t*bbp,size_t size,
              const uint8_t bank_actual[32],const uint8_t bank_legacy[32],
              bbvm_validate_fn validate,void*ctx);
#endif
