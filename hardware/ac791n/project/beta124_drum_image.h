/* Beta 1.2.4 BBD1 drum image inspector — SOURCE ONLY, NO FLASH WRITER.
 * No absolute NOR addresses, no calls to device HAL or USB, no firmware link.
 * Pure bounded parser for a prepared host-side 56-sector drum fixture.
 */
#ifndef BBOY_B124_DRUM_IMAGE_H
#define BBOY_B124_DRUM_IMAGE_H
#include <stddef.h>
#include <stdint.h>
#define B124_SECTOR 4096u
#define B124_META_SECTORS 2u
#define B124_PADS 16u
#define B124_BYTES 229376u
typedef struct {
    const uint8_t *data;
    uint32_t rate_hz;
    uint32_t length;
    uint32_t capacity;
} b124_drum_slot;
typedef struct {
    b124_drum_slot slot[B124_PADS];
    uint8_t valid;
} b124_drum_image;
int b124_drum_validate(const uint8_t *bytes, size_t count, b124_drum_image *out);
unsigned b124_physical_key_to_voice(unsigned key_one_based);
#endif
