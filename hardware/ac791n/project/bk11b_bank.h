/* SPDX-License-Identifier: GPL-3.0-only
 * BK11B -- host-tested read-only DX7 Lean50 bank image parser.
 * No NOR addresses, device operations, I/O, or firmware integration.
 */
#ifndef BBOY_BK11B_BANK_H
#define BBOY_BK11B_BANK_H
#include <stddef.h>
#include <stdint.h>
#define BK11B_IMAGE_BYTES 8192u
#define BK11B_VOICE_BYTES 128u
#define BK11B_VCED_BYTES 155u
#define BK11B_PRESETS 128u
#define BK11B_VOICES 50u
/* Pointers refer to an 8KiB immutable image. Caller must keep it stable.
 * Code cannot read from an unassigned NOR address by itself.
 */
typedef struct {
    const uint8_t *image;
    const uint8_t *id_map;
    const uint8_t *voices;
    uint8_t valid;
} bk11b_bank;
/* Fail closed. Validates exact length, format, CRC32, SHA256, padding and 50 unique mappings. */
int bk11b_bank_validate(const uint8_t *image, size_t n, bk11b_bank *bank);
/* Preset ID 1..128; returns 0 for valid voice, -1 for unmapped/invalid.
 * On failure, destination is untouched so firmware can use its ROM fallback.
 */
int bk11b_bank_decode(const bk11b_bank *bank, unsigned preset_id,
                      uint8_t out[BK11B_VCED_BYTES]);
#endif
