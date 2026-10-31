/* Stage BE / FM-1_804. Only B-Boy-owned project journal operations in
 * Sloop native PROJECT0/PROJECT1 area 0x97000..0x9AFFF. The user expressly
 * authorises dropping existing TEST projects in those slots. No write to
 * 0x9B000..0x9EFFF (projects 2/3), 0x9F000 (autosave), 0xA0000..0xDBFFF
 * (sample assets), 0xE0000.. (OTA etc), or boot/app region.
 * Do not use with stock Sloop projects 0/1: different on-flash journal.
 * GPL-3.0-only.
 */
#ifndef STAGEBE_PROJECT_JOURNAL_H
#define STAGEBE_PROJECT_JOURNAL_H
#include <stddef.h>
#include <stdint.h>
#define BBU_SECTOR 4096u
#define BBU_SLOT 8192u
#define BBU_PAYLOAD_OFFSET 256u
#define BBU_MAX_SONG 7616u
#define BBU_BASE 0x00097000u
#define BBU_END (BBU_BASE+4u*BBU_SECTOR)
#define BBU_OK 0
#define BBU_EMPTY 1
#define BBU_LOCKED -1
#define BBU_IO -2
#define BBU_FOREIGN -3
#define BBU_BANK -4
#define BBU_TOO_BIG -5
#define BBU_INVALID -6
#define BBU_STALE -7
typedef int (*bbu_read_fn)(void *,uint32_t,uint8_t*,uint32_t);
typedef int (*bbu_erase_fn)(void *,uint32_t);
typedef int (*bbu_prog_fn)(void *,uint32_t,const uint8_t*,uint32_t);
typedef struct {
 void *ctx;
 int write_approved; /* enabled only in the reviewed Stage BE project adapter */
 bbu_read_fn read;
 bbu_erase_fn erase;
 bbu_prog_fn program;
 uint8_t actual_bank_sha[32];
 uint8_t legacy_bank_sha[32];
} bbu_io;
/* Returns BBP1 or BBP2 bytes, exactly as saved. Never modifies the device. */
int bbu_load(const bbu_io*,uint8_t *song,size_t capacity,size_t *written);
/* Read newest committed generation; returns 1 for empty media. */
int bbu_next_generation(const bbu_io*,uint32_t *next);
/* Previous complete slot is untouched until new slot is committed. If no
 * valid copy exists, BOTH slots must be blank or contain owned interrupted
 * transactions. NO erase of unfamiliar contents, regardless of FF occupancy.
 */
int bbu_save(const bbu_io*,const uint8_t *song,size_t n);
#endif
