/* STAGE BD PREVIEW ONLY — NOT LINKED INTO FM-1_803.
 * Four candidate project sectors 0x97000..0x9AFFF are occupied/owned by
 * Sloop PROJECT 0/1 A/B slots. NEVER ERASE unless ownership is explicitly
 * migrated, the current full-flash dump is verified, and hardware approval
 * is separately given. This implementation requires external callbacks and
 * the write_approved flag; no physical erase/program adapter is included.
 *
 * B-Boy Stage U, FM-1_788: two 8KiB slots in four intentionally selected
 * 4KiB sectors. Driver callbacks supplied only by the separately reviewed
 * AC791N HAL adapter. No raw calls hidden in this file.
 * Copyright 2026 B-Boy project, hardware firmware GPL-3.0-only.
 */
#ifndef BBBD_PROJECT_JOURNAL_H
#define BBBD_PROJECT_JOURNAL_H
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
 int write_approved; /* must be explicitly enabled AFTER flash-ownership proof */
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
