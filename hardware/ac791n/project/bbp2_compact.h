/* FM-1 B-Boy Stage R: lossless, freestanding, section-aware BBP2 project storage.
 * This is a STORAGE record codec, not an audio codec. Audio stays in sample banks.
 * Legacy BBP1 over USB and .bboyproj files remains unchanged.
 * No heap, standard library, flash, syscfg or device access.
 */
#ifndef BBOY_BBP2_COMPACT_H
#define BBOY_BBP2_COMPACT_H
#include <stddef.h>
#include <stdint.h>
#define BBP2_MAX_BBP1 7616u
#define BBP2_HEADER 56u
#define BBP2_SECTION_HEADER 8u
#define BBP2_MAX_SECTIONS 24u
#define BBP2_MAX_RECORD 8192u
#define BBP2_OK 0
#define BBP2_INVALID -1
#define BBP2_SPACE -2
#define BBP2_BANK -3
#define BBP2_UNSUPPORTED -4
#define BBP2_ALIAS -5
#define BBP2_NOT_SMALLER 1
/* The source BBP1 must pass full format/CRC/section checks. The codec is
 * non-aliasing; output buffers may NOT overlap input. Output may be larger
 * than the input when incompressible; best() falls back to exact BBP1 bytes. */
typedef struct {
 uint16_t tag;
 const uint8_t *bytes;
 uint16_t length;
} bbp2_section;
/* Firmware-friendly direct encoder: builds compact BBP2 from the existing
 * Stage D section buffers WITHOUT first allocating a full BBP1 record.
 * Returns NOT_SMALLER without modifying output if legacy BBP1 would be smaller;
 * caller should then use existing bb71_encode(). The BBP1 source is identical
 * to bb71_encode() for the same bank, generation and sections. */
int bbp2_encode_sections(const bbp2_section *sections,size_t count,
                         const uint8_t bank_sha[32],uint32_t generation,
                         uint8_t*out,size_t capacity,size_t*used);
int bbp2_encode(const uint8_t *bbp1,size_t length,uint8_t *out,size_t capacity,size_t *used);
int bbp2_decode(const uint8_t *compact,size_t length,uint8_t *out,size_t capacity,
                size_t *used,const uint8_t expected_bank[32]);
int bbp2_best(const uint8_t *bbp1,size_t length,uint8_t *out,size_t capacity,size_t *used);
/* Accepts BBP1 bytes unchanged or BBP2 compact bytes. The reconstructed
 * record is byte-for-byte identical to the original authenticated BBP1. */
int bbp2_restore(const uint8_t *record,size_t length,uint8_t *out,size_t capacity,
                 size_t *used,const uint8_t expected_bank[32]);
/* Stage S: decode BBP2 directly into existing Stage D section scratch arrays.
 * No second song-sized output buffer. No musical state is modified here.
 * Scratch data MAY change on failure, but lengths remain zero: caller must
 * never apply or re-encode until BBP2_OK and every exact expected length/tag
 * has been checked. Input must not overlap any scratch destination.
 * For uncompressed BBP1, keep the existing validated BBP1 recall path.
 */
typedef struct {
 uint16_t tag;
 uint8_t *bytes;
 uint16_t capacity;
 uint16_t length; /* output ONLY on complete success */
} bbp2_sink;
int bbp2_decode_to_sections(const uint8_t *compact,size_t compact_size,
                            bbp2_sink *sinks,size_t count,
                            const uint8_t expected_bank[32],
                            size_t *legacy_size,uint32_t *generation);
/* Rehydrate BBP2 INSIDE the original project buffer after decoding all
 * sections into pre-existing scratch. Reuses the firmware's bb71_encode via
 * a tiny caller-side adapter; avoids duplicating legacy encoder code.
 * On failure, the caller MUST mark the record invalid. The original input
 * may have been overwritten only after all compact sections authenticate.
 * Legacy BBP1 stays intact. No live synth/sequencer parameters are modified.
 */
typedef int (*bbp2_legacy_encoder)(uint8_t *record,size_t capacity,
                 const uint8_t bank[32],uint32_t generation,
                 const bbp2_section *sections,size_t count,size_t *written);
int bbp2_rehydrate_inplace(uint8_t *record,size_t stored_size,size_t capacity,
                            bbp2_sink *sinks,size_t count,
                            const uint8_t bank[32],bbp2_legacy_encoder encoder,
                            size_t *recovered_size);
#endif
