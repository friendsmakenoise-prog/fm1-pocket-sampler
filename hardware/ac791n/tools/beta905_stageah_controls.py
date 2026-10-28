"""Stage AH / FM-1_793: reversible, READ-ONLY phrase playback indirection.

This establishes a single sampler lookup point for future validated external assets.
It DOES NOT add flash allocation, write APIs, mutable pointers, or activation.
Source is pinned to the exact audited FM-1_792 generated C.
"""
from __future__ import annotations
import hashlib

PARENT_SHA = '5b62713980ce6a32c75002ac406204920affe09bb136df2a010f8ca463f4b307'
MARKER = 'BBAH793'
OLD = '''static inline int32_t bb420_sample_at(uint32_t track, uint32_t idx)
{
    uint8_t code;
    if (idx >= BB_CHOP_BREAK_FRAMES) return 0;
    if (track == 0u) code = BB420_SOURCE_A[idx];
    else if (track == 1u) code = BB420_SOURCE_B[idx];
    else code = BB420_SOURCE_C[idx];
    return (int32_t)BB420_ULAW_DECODE[code];
}
'''
NEW = '''/* BBAH793: read-only per-slot indirection. All addresses remain original ROM.
 * The registry deliberately has NO runtime mutation and NO flash I/O.
 * Future flash-backed playback requires independent allocation / boot CRC audit. */
static const char bbah_route_marker[] __attribute__((used)) = "BBAH793";
typedef struct { const uint8_t *bytes; uint32_t frames; } bbah_phrase_ref;
static const bbah_phrase_ref bbah_rom_phrases[3] __attribute__((used)) = {
    {BB420_SOURCE_A, BB_CHOP_BREAK_FRAMES},
    {BB420_SOURCE_B, BB_CHOP_BREAK_FRAMES},
    {BB420_SOURCE_C, BB_CHOP_BREAK_FRAMES}
};
static inline uint8_t bbah_phrase_code(uint32_t track, uint32_t idx)
{
    const bbah_phrase_ref *ref = &bbah_rom_phrases[track < 2u ? track : 2u];
    return idx < ref->frames ? ref->bytes[idx] : 0xFFu;
}
static inline int32_t bb420_sample_at(uint32_t track, uint32_t idx)
{
    if (idx >= BB_CHOP_BREAK_FRAMES) return 0;
    return (int32_t)BB420_ULAW_DECODE[bbah_phrase_code(track, idx)];
}
'''

def sha(t: str) -> str:
    return hashlib.sha256(t.encode('utf-8')).hexdigest()

def patch_792(s: str) -> str:
    if sha(s) != PARENT_SHA:
        raise ValueError('STOP: Stage AH not the exact independent FM-1_792 source')
    if s.count(OLD) != 1 or 'bbah_phrase_code' in s:
        raise ValueError('STOP: Stage AH source lookup anchor missing or duplicated')
    t = s.replace(OLD, NEW, 1)
    if t.count('BB420_SOURCE_A[BB_CHOP_BREAK_FRAMES]') != 1 or t.count('BB420_SOURCE_C[BB_CHOP_BREAK_FRAMES]') != 1:
        raise ValueError('STOP: phrase data arrays missing')
    if t.count('#define FL_RANGE_OK(') != 1 or t.count('bbx_receipt_service()') != 1:
        raise ValueError('STOP: flash/USB inherited source structure changed')
    return t

def reverse_793(t: str) -> str:
    if t.count(NEW) != 1 or t.count(MARKER) != 2:  # comment and literal string
        raise ValueError('STOP: Stage AH reverse lookup anchor missing or duplicated')
    s = t.replace(NEW, OLD, 1)
    if sha(s) != PARENT_SHA:
        raise ValueError('STOP: Stage AH reverse does not reconstruct FM-1_792')
    return s


def stageaf_extension_hooks(af_module):
    """Re-entrant-safe-in-one-thread wrapper for Stage AF's self-reverse gates.

    Stage AF's patch_791 calls reverse_792 *via its module global*. A derived
    router must not replace that global during AF's internal self-check.
    Build scripts are single-threaded and this helper restores the original
    reverse callback in all paths, including exceptions.
    """
    original_patch = af_module.patch_791
    original_reverse = af_module.reverse_792
    original_voice_link = af_module.stageaf_link_equivalence

    def derived_patch(src):
        saved = af_module.reverse_792
        af_module.reverse_792 = original_reverse
        try:
            parent = original_patch(src)
        finally:
            af_module.reverse_792 = saved
        return patch_792(parent)

    def derived_reverse(src):
        return original_reverse(reverse_793(src))

    def derived_voice_link(app, src, voices):
        # Validate the ACTUAL AH source first (no synthetic source accepted).
        parent = reverse_793(src)
        saved = af_module.reverse_792
        af_module.reverse_792 = original_reverse
        try:
            return original_voice_link(app, parent, voices)
        finally:
            af_module.reverse_792 = saved

    return derived_patch, derived_reverse, derived_voice_link
