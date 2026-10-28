/* B-Boy BBX Sample A transaction prototype. GPL-3.0-compatible.
 * HOST TEST / REVIEW SOURCE ONLY. NOT LINKED INTO FM-1_791.
 * No ROM sample changes; hardware flash writes must not be enabled without
 * independent OEM VM ownership and app resource review.
 */
#ifndef BBX_SAMPLE_A_SHADOW_H
#define BBX_SAMPLE_A_SHADOW_H
#include <stddef.h>
#include <stdint.h>
#define BBX_A_LO 0x000A4000u
#define BBX_A_HI 0x000CA000u
#define BBX_A_SLOT_BYTES 0x13000u   /* 19 x 4096 = 77824 */
#define BBX_A_PAYLOAD_OFF 256u
#define BBX_A_SAMPLE_BYTES 76800u
#define BBX_A_SECTOR 4096u
#define BBX_A_CHUNK 32u
#define BBX_A_MAGIC 0x31415842u /* BXA1 in little-endian */
#define BBX_A_HDR_LEN 32u
#define BBX_A_HARDWARE_WRITES_ENABLED 0u
#if BBX_A_HARDWARE_WRITES_ENABLED != 0u
#error "STOP: Stage AB prototype must not permit real FM-1 hardware writes"
#endif

typedef int (*bbx_a_read_fn)(void*,uint32_t,uint8_t*,uint32_t);
typedef int (*bbx_a_erase_fn)(void*,uint32_t);
typedef int (*bbx_a_prog_fn)(void*,uint32_t,const uint8_t*,uint32_t);
typedef struct {void*ctx;bbx_a_read_fn read;bbx_a_erase_fn erase;bbx_a_prog_fn program;} bbx_a_io;
typedef struct {uint32_t base,seq,crc;} bbx_a_saved;
typedef struct {bbx_a_io io; uint32_t base,seq,expected_crc,running_crc,offset;
  uint8_t active,failed,started;} bbx_a_txn;
enum { BBX_A_OK=0,BBX_A_NONE=-1,BBX_A_INPUT=-2,BBX_A_IO=-3,BBX_A_CORRUPT=-4,BBX_A_ORDER=-5,BBX_A_ABORTED=-6, BBX_A_FOREIGN=-7};
uint32_t bbx_a_crc32(uint32_t crc,const uint8_t*data,uint32_t n);
int bbx_a_scan(const bbx_a_io*io,bbx_a_saved*out);
/* Read-only API: caller uses its immutable ROM A if result is nonzero. */
int bbx_a_read_byte(const bbx_a_io*io,const bbx_a_saved*active,uint32_t frame,uint8_t*code);
int bbx_a_begin(bbx_a_txn*t,const bbx_a_io*io,uint32_t expected_crc);
int bbx_a_feed(bbx_a_txn*t,uint32_t offset,const uint8_t*bytes,uint32_t n);
int bbx_a_finish(bbx_a_txn*t);
void bbx_a_abort(bbx_a_txn*t);
#endif
