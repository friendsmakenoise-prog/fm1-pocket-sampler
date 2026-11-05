"""FM812-only extended DX7 0x04 wire facade.

The exact proven FM811 MIDI packet codec is preserved in
bboy_dx7_wire_legacy.py; only bank DATA VALIDATION changes, accepting
legacy BK11 (DX7 only) and new BK11+BBS1 (DX7 + ten Bass VCED voices).
Never install this facade into the original FM811 Companion.
"""
from __future__ import annotations
from pathlib import Path
import struct
from bboy_dx7_wire_legacy import *  # noqa: legacy 0x04 frame codec is unchanged


def inspect_bank(raw):
    from bboy_beta123_bass_bank import inspect_bank as inspect
    result=inspect(raw)
    return {
        'bytes':SIZE, 'image_sha256':result['image_sha256'],
        'voice_slots':50, 'mapped_positions':50,
        'upload_chunks':CHUNKS, 'crc32':f'{crc(raw):08x}',
        'bass_voices':result['bass_voices'], 'bank_format':result['format'],
    }


def read_bank(path):
    p=Path(path).expanduser()
    if not p.is_file() or p.is_symlink() or p.stat().st_size!=SIZE:
        raise BankError('missing/symlinked/non-8192-byte FM812 bank: '+str(p))
    raw=p.read_bytes()
    inspect_bank(raw)
    return raw


def planned_frames(raw,nonce):
    """Preserve existing 0x04 frame sequence; no new USB opcodes."""
    inspect_bank(raw)
    yield packet(CAPS,nonce)
    yield packet(BEGIN,nonce,payload=struct.pack('<I',crc(raw)))
    for i in range(CHUNKS):
        yield packet(DATA,nonce,index=i,payload=raw[i*CHUNK:(i+1)*CHUNK])
    yield packet(VERIFY,nonce)
    yield packet(READ_BEGIN,nonce)
    for i in range(CHUNKS):
        yield packet(READ,nonce,index=i)
    yield packet(READ_END,nonce)
