"""BBX1 next-generation asset transfer wire contract: offline implementation.

FM-1_790 does NOT implement this protocol. Nothing in this module opens MIDI,
updates firmware, erases NOR, or sends a SysEx packet. A future, separately
verified firmware must advertise BBX1 support before any hardware write path
is enabled. The companion's legacy project-sync protocol 0x01 is untouched.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import struct
import tempfile
import zlib

PREFIX = bytes((0x7D, 0x42, 0x42, 0x02))  # separate from project PREFIX ...0x01
MAGIC = 'BBX1-OFFLINE-STAGING-V1'
RATE = 14400
SLOT_SIZE = 76800
CHUNK = 32
MAX_PACKET = 4 + 1 + 2 + 1 + 2 + 1 + 2 * CHUNK + 1
OP_CAPS, OP_BEGIN, OP_DATA, OP_VERIFY, OP_ACTIVATE, OP_ABORT = range(0x10, 0x16)
OP_SET = frozenset(range(0x10, 0x16))
SLOTS = 'ABC'
BEGIN_LENGTH = 27  # size:u32, CRC32:u32, SHA256-prefix:16, rate:u16, codec:u8


def crc7(blob: bytes) -> int:
    return (127 - (sum(blob) & 127)) & 127


def make_packet(op: int, nonce: int, slot: str, index: int = 0, data: bytes = b'') -> bytes:
    """Construct, but NEVER transmit, a 7-bit-safe BBX1 SysEx *body*."""
    if op not in OP_SET or not isinstance(nonce, int) or not 0 <= nonce < 16384:
        raise ValueError('Unsupported asset operation or nonce')
    if slot not in SLOTS or not isinstance(index, int) or not 0 <= index < 16384:
        raise ValueError('Unsupported asset slot or index')
    if not isinstance(data, bytes) or len(data) > CHUNK:
        raise ValueError('Asset data must be 0..32 bytes')
    if ((op == OP_BEGIN and len(data) != BEGIN_LENGTH) or
        (op == OP_DATA and not data) or
        (op not in (OP_BEGIN, OP_DATA) and data)):
        raise ValueError('Unexpected BBX1 control/audio payload shape')
    body = bytearray(PREFIX + bytes((op, nonce & 127, nonce >> 7,
                                     SLOTS.index(slot), index & 127, index >> 7,
                                     len(data))))
    for b in data:
        body.extend((b >> 4, b & 15))
    body.append(crc7(body))
    assert len(body) <= MAX_PACKET and all(x < 128 for x in body)
    return bytes(body)


def parse_packet(body: bytes) -> tuple[int, int, str, int, bytes]:
    if (not isinstance(body, bytes) or len(body) < 12 or len(body) > MAX_PACKET or
        body[:4] != PREFIX or any(x > 127 for x in body) or
        (sum(body) & 127) != 127):
        raise ValueError('Malformed/foreign/stale BBX1 packet')
    op = body[4]; nonce = body[5] | (body[6] << 7)
    slot_idx = body[7]; index = body[8] | (body[9] << 7); count = body[10]
    if op not in OP_SET or slot_idx >= len(SLOTS) or count > CHUNK or len(body) != 12 + 2*count:
        raise ValueError('Invalid packet shape or length')
    if ((op == OP_BEGIN and count != BEGIN_LENGTH) or
        (op == OP_DATA and count == 0) or
        (op not in (OP_BEGIN, OP_DATA) and count != 0)):
        raise ValueError('Unexpected BBX1 payload')
    nibs = body[11:-1]
    if any(b > 15 for b in nibs):
        raise ValueError('Corrupted sample nibble')
    payload = bytes((nibs[i] << 4) | nibs[i+1] for i in range(0,len(nibs),2))
    return op,nonce,SLOTS[slot_idx],index,payload


def begin_header(data: bytes) -> bytes:
    if not isinstance(data,bytes) or len(data) != SLOT_SIZE:
        raise ValueError('Current fixed reference slot only: 76,800 bytes')
    return (struct.pack('<II', len(data), zlib.crc32(data)&0xffffffff) +
            hashlib.sha256(data).digest()[:16] + struct.pack('<HB',RATE,1))


def inspect_begin_header(blob:bytes) -> tuple[int,int,bytes,int,int]:
    if not isinstance(blob,bytes) or len(blob)!=BEGIN_LENGTH:
        raise ValueError('Bad begin header')
    length, crc=struct.unpack_from('<II',blob)
    rate,codec=struct.unpack_from('<HB',blob,24)
    if length != SLOT_SIZE or rate != RATE or codec != 1:
        raise ValueError('Unsupported BBX1 bank format')
    return length,crc,blob[8:24],rate,codec


def plan_slot(slot: str, data: bytes, nonce: int = 1) -> dict:
    """Build the future on-wire chunks OFFLINE; physical writes NOT enabled."""
    if slot not in SLOTS or not isinstance(data, bytes) or len(data) != SLOT_SIZE:
        raise ValueError('Current hardware reference slots require exactly 76,800 u-law bytes')
    packets = tuple(make_packet(OP_DATA, nonce,slot,i,data[i*CHUNK:(i+1)*CHUNK])
                    for i in range((len(data)+CHUNK-1)//CHUNK))
    header=make_packet(OP_BEGIN,nonce,slot,0,begin_header(data))
    return dict(slot=slot, protocol='BBX1', length=len(data), begin_packet=header, packets=packets,
                verify_packet=make_packet(OP_VERIFY,nonce,slot),
                activate_packet=make_packet(OP_ACTIVATE,nonce,slot),
                abort_packet=make_packet(OP_ABORT,nonce,slot),
                chunks=len(packets), sha256=hashlib.sha256(data).hexdigest(),
                crc32=f'{zlib.crc32(data):08x}', live_transmission_enabled=False)


def assert_firmware_support(firmware: str, advertised: bool = False):
    """Never mistake old identity responses for a BBX1 capability response."""
    if firmware in ('FM-1_785', 'FM-1_790') or not advertised:
        raise RuntimeError('FM-1 firmware has not advertised an audited BBX1 asset writer. No send permitted.')
    # No deployed firmware presently qualifies: explicit software activation is
    # required in a future release after a physical storage audit.
    raise RuntimeError('BBX1 writer remains disabled pending hardware allocation and review.')


def _slot_file(directory: Path, slot: str) -> dict | None:
    source = directory / f'{slot}.ulaw'; meta = directory / f'{slot}.json'
    if not source.exists() and not meta.exists():
        return None
    if not source.is_file() or not meta.is_file() or source.is_symlink() or meta.is_symlink():
        raise ValueError(f'Slot {slot} missing matching audio/metadata')
    raw = source.read_bytes()
    md = json.loads(meta.read_text(encoding='utf-8'))
    digest = hashlib.sha256(raw).hexdigest()
    if len(raw) != SLOT_SIZE or md.get('slot') != slot or md.get('sha256') != digest:
        raise ValueError(f'Slot {slot} corrupt or unexpected 76,800-byte sample')
    return {'slot':slot,'bytes':len(raw),'seconds':len(raw)/RATE,
            'sha256':digest,'crc32':f'{zlib.crc32(raw):08x}',
            'source':str(md.get('source','prepared audio'))[:120]}


def staged_manifest(directory: Path) -> dict:
    """Read ONLY; verify each prepared file and return manifest; partial sets allowed."""
    directory = Path(directory).expanduser()
    if not directory.is_dir():
        raise ValueError('Prepared-sample folder does not exist')
    slots={slot:_slot_file(directory,slot) for slot in SLOTS}
    present=[slot for slot in SLOTS if slots[slot] is not None]
    bank_sha=None
    if len(present)==3:
        bank_sha=hashlib.sha256(b''.join((directory/f'{slot}.ulaw').read_bytes() for slot in SLOTS)).hexdigest()
    return {'format':MAGIC,'firmware_target':'FM-1_790 (read-only; BBX1 unsupported)',
            'transfer_enabled':False,'sample_rate_hz':RATE,'encoding':'G.711 u-law mono',
            'slot_size_bytes':SLOT_SIZE,'staged_slots':present,'slots':slots,
            'complete_bank_sha256':bank_sha,
            'warning':'STAGING ONLY: FM-1_790 has no BBX1 sample writer. No device flash write is performed.'}


def export_manifest(directory: Path) -> Path:
    directory=Path(directory).expanduser()
    info=staged_manifest(directory)
    out=directory/'BBOY_Crate_Staged_Samples.bbcrate.json'
    blob=(json.dumps(info,indent=2,sort_keys=True)+'\n').encode('utf-8')
    tmp=None
    try:
        with tempfile.NamedTemporaryFile(prefix='.bbcrate-',dir=directory,delete=False) as fd:
            tmp=Path(fd.name);fd.write(blob);fd.flush();os.fsync(fd.fileno())
        os.replace(tmp,out)
    finally:
        if tmp is not None:tmp.unlink(missing_ok=True)
    return out
