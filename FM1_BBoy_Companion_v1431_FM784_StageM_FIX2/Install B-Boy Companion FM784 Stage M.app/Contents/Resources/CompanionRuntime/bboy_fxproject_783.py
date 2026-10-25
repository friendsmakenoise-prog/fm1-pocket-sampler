"""BBP1 mixer/FX compatibility checks for FM-1_783 Companion project sync.

Pure read-only inspection. FX audio state is already in BBP1 tag 5 on FM-1_783;
never duplicate, translate, truncate, or rebuild the actual project record.
Mirrors BB89 firmware's bb89d_valid_fx bounds from audited FM-1_783 source.
"""
from __future__ import annotations
import struct

LEGACY_MIX_BYTES = 36
FULL_MIX_BYTES = 78
NEW_FX_BYTES = 42
FX_FIRMWARE = 'FM-1_783'
FX_FIRMWARES = ('FM-1_783', 'FM-1_784')  # FM784_STAGE_M_ALLOWLIST_V1
LEGACY_FIRMWARE = tuple('FM-1_%03d' % n for n in range(751, 779))
SUPPORTED_FIRMWARE = LEGACY_FIRMWARE + FX_FIRMWARES


def _signed(value: int) -> int:
    return value if value < 128 else value - 256


def validate_mix(payload: bytes) -> bool:
    """Match the hardware's acceptance bounds for section 5, exactly."""
    if len(payload) == LEGACY_MIX_BYTES:
        return False
    if len(payload) != FULL_MIX_BYTES:
        raise ValueError('Unsupported BBP1 mixer/FX section length: %d bytes' % len(payload))
    v = payload[LEGACY_MIX_BYTES:]
    if len(v) != NEW_FX_BYTES:
        raise ValueError('Truncated FM-1_783 FX payload')
    if any(not -100 <= _signed(x) <= 100 for x in v[0:6]):
        raise ValueError('Invalid FM-1_783 filter values')
    if any(x > 100 for x in v[6:30]):
        raise ValueError('Invalid FM-1_783 FX send/control values')
    if (v[30] > 5 or v[31] > 78 or v[32] > 100 or v[33] > 100 or
            v[34] >= 16 or v[35] > 250 or not 40 <= v[36] <= 250 or v[37] > 1):
        raise ValueError('Invalid FM-1_783 delay/compressor/global FX settings')
    if any(not -100 <= _signed(x) <= 100 for x in v[38:42]):
        raise ValueError('Invalid FM-1_783 LFO-to-filter modulation')
    return True


def inspect_record(data: bytes, tags: list[int]) -> dict:
    """Read only the already-validated BBP1 tag boundaries; never modify bytes."""
    offset = 56
    found = None
    for expected in tags:
        if offset + 4 > len(data):
            raise ValueError('Truncated BBP1 section while inspecting FX')
        tag, size = struct.unpack_from('<HH', data, offset)
        offset += 4
        if tag != expected or offset + size > len(data):
            raise ValueError('BBP1 section offset mismatch while inspecting FX')
        if tag == 5:
            found = data[offset:offset + size]
        offset += size
    if found is None or offset != len(data):
        raise ValueError('BBP1 FX section missing or trailing bytes')
    included = validate_mix(found)
    result = {'fx_included': included, 'fx_section_bytes': len(found),
              'fx_state': 'complete' if included else 'legacy-no-fx'}
    if included:
        extra = found[LEGACY_MIX_BYTES:]
        result.update(delay_feedback_percent=extra[31], delay_mode_index=extra[30])
    return result


def validate_target(firmware: str, parsed: dict) -> None:
    """Run *before* the destructive USB BEGIN command, never after it."""
    if firmware not in SUPPORTED_FIRMWARE:
        raise ValueError('STOP: unaudited FM-1 firmware identity: ' + str(firmware))
    if len(parsed['sections']) == 8 and firmware == 'FM-1_751':
        raise ValueError('STOP: FM-1_751 cannot load 8-section ARP projects')
    if parsed['fx_included'] and firmware not in FX_FIRMWARES:
        raise ValueError('STOP: FX-complete projects require FM-1_783 or FM-1_784; do not downgrade them')
    # Legacy 36-byte projects are accepted by FM-1_783 and have neutral FX reset.
    # FM-1_779..782 are NOT authorized; 782 FX wire support needs its own gate.


def summary(parsed: dict) -> str:
    if parsed['fx_included']:
        return 'FX captured (78-byte mixer section; delay feedback %d%%)' % parsed['delay_feedback_percent']
    return 'Legacy song: FX not captured (36-byte mixer section)'
