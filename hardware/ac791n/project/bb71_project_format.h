/* B-Boy Beta 7.1 -- RAM-only project snapshot format, V1.
 * No device flash I/O, no nonvolatile allocator, no keyboard hooks.
 * All multibyte values in the wire format are explicit little-endian.
 */
#ifndef BB71_PROJECT_FORMAT_H
#define BB71_PROJECT_FORMAT_H
#include <stddef.h>
#include <stdint.h>

#define BB71_FORMAT_VERSION 1u
#define BB71_HEADER_BYTES 56u
#define BB71_MAX_RECORD_BYTES 8192u
#define BB71_MAX_SECTIONS 24u
#define BB71_BANK_SHA_BYTES 32u

#define BB71_SEC_SEQUENCER 1u
#define BB71_SEC_DRUMS 2u
#define BB71_SEC_SAMPLER 3u
#define BB71_SEC_SYNTH 4u
#define BB71_SEC_MIXER_FX 5u
#define BB71_SEC_GLOBAL 6u
#define BB71_SEC_BASS 7u

enum bb71_status {
    BB71_OK=0, BB71_BAD_ARGUMENT=-1, BB71_TOO_LARGE=-2,
    BB71_BAD_RECORD=-3, BB71_BANK_MISMATCH=-4
};

typedef struct bb71_section {
    uint16_t tag;
    const uint8_t *bytes;
    uint16_t length;
} bb71_section;

typedef struct bb71_metadata {
    uint32_t generation;
    uint32_t record_bytes;
    uint16_t section_count;
    uint8_t bank_sha256[BB71_BANK_SHA_BYTES];
} bb71_metadata;

/* Encode the supplied state bytes, NOT audio data. Caller owns buffer.
 * No allocation; no hardware dependencies or I/O; never writes to flash.
 */
int bb71_encode(uint8_t *out, size_t capacity, const uint8_t bank_sha256[32],
                uint32_t generation, const bb71_section *sections,
                size_t section_count, size_t *written);

/* Validates complete record (header, CRC32, TLV framing and bank identity)
 * before exposing section views. A failed decode never returns partial views.
 * expected_bank may be NULL ONLY for offline backup inspection. On actual
 * project recall, ALWAYS require the current installed ROM bank signature.
 */
int bb71_decode(const uint8_t *data, size_t size, const uint8_t *expected_bank,
                bb71_section *views, size_t view_capacity, bb71_metadata *meta);

/* Choose newest valid record from a future 2-record power-loss-safe store.
 * Only a CHOICE algorithm: neither reads nor writes physical flash.
 * index is 0 or 1 on success; not modified on failure.
 */
int bb71_choose_latest(const uint8_t *record0, size_t size0,
                       const uint8_t *record1, size_t size1,
                       const uint8_t expected_bank[32], int *index);

#endif
