"""Stage AW read-only BBX1 Sample A/B/C status contract.

Pure functions: do not connect to MIDI, send packets or grant flash writes.
The actual device is FM-1_793, which DOES NOT implement these Stage AW
queries. Use these only after a suitable future candidate boots safely.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Literal

PREFIX = bytes((0x7D, 0x42, 0x42, 0x02))
QUERY_A = 0x16
QUERY_ABC = 0x17
QUERY_PROGRESS = 0x18
OPS = frozenset((QUERY_A, QUERY_ABC, QUERY_PROGRESS))
SLOTS = ("A", "B", "C")


def checksum7(b: bytes) -> int:
    return (127 - (sum(b) & 127)) & 127


def make_query(op: Literal[0x16, 0x17, 0x18], nonce: int) -> bytes:
    """Return the body for a *read-only* request, not an F0/F7 envelope."""
    if op not in OPS or type(nonce) is not int or not 0 <= nonce < 16384:
        raise ValueError("Read-only query opcode/nonce required")
    body = PREFIX + bytes((op, nonce & 127, nonce >> 7, 0, 0, 0, 0))
    return body + bytes((checksum7(body),))


@dataclass(frozen=True)
class Reply:
    opcode: int
    nonce: int
    current_slot: int
    index: int
    status: int


def parse_reply(raw: bytes, *, nonce: int, op: int) -> Reply:
    """Validate full 15-byte SysEx response. No success state grants permission."""
    if op not in OPS or not 0 <= nonce < 16384:
        raise ValueError("Invalid expected read-only request")
    if not isinstance(raw, bytes) or len(raw) != 15 or raw[:6] != b'\xf0\x7d\x42\x42\x02\x60' or raw[-1] != 0xF7:
        raise ValueError("Wrong response envelope or length")
    if any(b > 127 for b in raw[1:-1]) or (sum(raw[1:-1]) & 127) != 127:
        raise ValueError("Malformed 7-bit reply checksum")
    result = Reply(raw[6], raw[7] | (raw[8] << 7), raw[9], raw[10] | (raw[11] << 7), raw[12])
    if result.opcode != op or result.nonce != nonce:
        raise ValueError("Stale/wrong BBX1 response")
    if (op == QUERY_ABC and (result.current_slot != 0 or result.index > 7)) or (op == QUERY_PROGRESS and (result.current_slot > 3 or result.index > 63)):
        raise ValueError("Invalid ABC status masks")
    if op == QUERY_A and (result.current_slot != 0 or result.index > 1):
        raise ValueError("Invalid A status")
    return result


def summarize(valid: Reply, progress: Reply) -> dict:
    if valid.opcode != QUERY_ABC or progress.opcode != QUERY_PROGRESS or valid.nonce != progress.nonce:
        raise ValueError("Mismatched read-only status replies")
    present = valid.index & 7
    verified = progress.index & 7
    failed = (progress.index >> 3) & 7
    if verified != present or (verified & failed):
        raise ValueError("Contradictory device CRC status")
    pending = 7 & ~(verified | failed)
    result = {}
    for k, slot in enumerate(SLOTS):
        bit = 1 << k
        result[slot] = "valid" if verified & bit else ("invalid" if failed & bit else "checking")
    return {"samples": result, "crc_stage": progress.current_slot,
            "read_only": True, "flash_write_authorised": False,
            "pending_mask": pending, "verified_mask": verified,
            "failed_mask": failed,
            "warning": "Validation reports are NOT permission to overwrite audio."}
