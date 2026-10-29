"""Read-only BBX1 0x16/0x17 capabilities for eventual Companion integration.

Build/parse bytes only; no MIDI backend, device I/O, or write approval.
"""
from __future__ import annotations
from dataclasses import dataclass

PREFIX = bytes((0x7D, 0x42, 0x42, 0x02))
OP_A_STATUS, OP_ABC_CAPS = 0x16, 0x17
R_VERIFIED, R_LOCKED, R_CRC = 2, 3, 8


def request(op: int, nonce: int) -> bytes:
    """Return 12-byte manufacturer SysEx *body*, not F0/F7 envelope."""
    if op not in (OP_A_STATUS, OP_ABC_CAPS) or type(nonce) is not int or not 0 <= nonce < 16384:
        raise ValueError('Unsupported read-only opcode or nonce')
    body = bytearray(PREFIX + bytes((op, nonce & 127, nonce >> 7, 0, 0, 0, 0)))
    body.append((127 - (sum(body) & 127)) & 127)
    assert len(body) == 12
    return bytes(body)


def parse_ack(raw: bytes, expected_op: int, expected_nonce: int) -> dict:
    """Reject foreign, stale and corrupted replies. NEVER grant device writes."""
    if not isinstance(raw, bytes) or len(raw) != 15 or expected_op not in (OP_A_STATUS, OP_ABC_CAPS):
        raise ValueError('Bad read-only ACK')
    if (raw[:7] != bytes((0xF0, *PREFIX, 0x60, expected_op)) or
        raw[-1] != 0xF7 or any(x > 127 for x in raw[1:-1]) or
        (sum(raw[1:-1]) & 127) != 127 or raw[9] != 0):
        raise ValueError('Foreign, malformed or corrupt ACK')
    nonce = raw[7] | raw[8] << 7
    if nonce != expected_nonce:
        raise ValueError('Stale/foreign nonce')
    index = raw[10] | raw[11] << 7
    status = raw[12]
    if expected_op == OP_A_STATUS:
        if (index, status) not in ((1, R_VERIFIED), (0, R_CRC)):
            raise ValueError('Unexpected Sample A status')
        return {'sample_a_runtime_crc_ok': bool(index),
                'sample_b_embedded': None, 'sample_c_embedded': None,
                'write_capability': False, 'transfer_enabled': False}
    if index not in (6, 7) or status != R_LOCKED:
        raise ValueError('Unexpected/unapproved ABC status (write remains DISABLED)')
    return {'sample_a_runtime_crc_ok': bool(index & 1),
            'sample_b_embedded': bool(index & 2),
            'sample_c_embedded': bool(index & 4),
            'sample_bc_runtime_crc_verified': False,
            'write_capability': False, 'transfer_enabled': False}
