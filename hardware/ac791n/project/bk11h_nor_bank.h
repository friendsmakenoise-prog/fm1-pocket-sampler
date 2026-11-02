/* SPDX-License-Identifier: GPL-3.0-only
 * BK11H: read-only, certified-NOR-to-DX7 runtime selector.
 * No physical NOR range approved, no NOR write API.
 */
#ifndef BBOY_BK11H_NOR_BANK_H
#define BBOY_BK11H_NOR_BANK_H
#include <stddef.h>
#include <stdint.h>
#include "bk11b_bank.h"
/* Caller supplies a flash read operation and the equivalent stable, plainly
 * mapped XIP image. Never invoke while the flash is being programmed.
 * owned==1 must reflect a separate hardware ownership/OTA retention audit;
 * an FF scan or this struct itself cannot establish that ownership. */
typedef int (*bk11h_raw_read_fn)(void *ctx,uint32_t address,uint8_t *dst,uint32_t n);
typedef struct {
    void *context;
    bk11h_raw_read_fn read;
    const uint8_t *mapped_image;
    uint32_t base;
    uint32_t end_exclusive;
    int ownership_certified;
} bk11h_readonly_nor;
/* Optional direct-memory mount for host tests; caller warrants immutable bytes. */
int bk11h_mount_image(const uint8_t *image,size_t bytes,int ownership_approved);
/* Read-only NOR mount: raw/XIP agreement and full CRC+SHA+map validated. */
int bk11h_mount_nor(const bk11h_readonly_nor *flash);
void bk11h_clear(void);
int bk11h_decode_voice(unsigned preset_id,uint8_t out[BK11B_VCED_BYTES]);
int bk11h_active(void);
void bk11h_prepare_before_audio(void);
#endif
