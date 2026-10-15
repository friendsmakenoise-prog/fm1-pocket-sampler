"""Stage H host-only SPI-NOR two-copy journal transport experiment.

This is NOT an embedded writer, DOES NOT access hardware, and the fixture data
is synthetic (the Stage E BBP1 parser separately checks project semantics).
"""
import binascii
import struct

SECTOR = 4096
PAGE = 256
SLOT = 8192
DATA_CAP = 7936
META = 7936
COMMIT = 8188
GAP = 16384
MAGIC = b'BBJ1'
DONE = b'DONE'

class NorError(ValueError):
    pass

class Flash:
    def __init__(self):
        self.data = bytearray(b'\xff' * GAP)
        self.ops = []

    def clone(self):
        c = Flash()
        c.data[:] = self.data
        return c

    def erase4k(self, off):
        if off % SECTOR or not (0 <= off <= GAP-SECTOR):
            raise NorError('unaligned / outside erased region')
        self.data[off:off+SECTOR] = b'\xff'*SECTOR
        self.ops.append(('erase', off, SECTOR))

    def prog(self, off, payload):
        n = len(payload)
        if not (0 < n <= PAGE and 0 <= off < GAP and off+n <= GAP
                and off//PAGE == (off+n-1)//PAGE):
            raise NorError('page size, alignment or bounds error')
        for i, ch in enumerate(payload):
            old = self.data[off+i]
            if old & ch != ch:
                raise NorError('attempt to set programmed bit from 0 to 1')
        for i, ch in enumerate(payload):
            self.data[off+i] &= ch
        self.ops.append(('prog', off, n))


def crc(data):
    return binascii.crc32(data) & 0xffffffff


def make_steps(target, record, generation):
    """Erase inactive 8 KiB slot; stage 4 KiB-sectored data; commit last.

    Generator yields tuples (command, offset, payload), no I/O. Caller alone
    decides how much of sequence to simulate; never a hardware transport.
    """
    if target not in (0, 1) or not (1 <= len(record) <= DATA_CAP):
        raise NorError('slot / record capacity invalid')
    base = target*SLOT
    for j in range(2):
        yield ('erase', base+j*SECTOR, None)
    for pos in range(0, len(record), PAGE):
        yield ('program', base+pos, record[pos:pos+PAGE])
    meta = bytearray(b'\xff'*PAGE)
    meta[0:16] = MAGIC + struct.pack('<III', len(record), generation & 0xffffffff, crc(record))
    struct.pack_into('<I', meta, 16, crc(meta[:16]))
    # Metadata page MUST be written before commit, and read back first.
    yield ('program', base+META, bytes(meta[:252]))
    yield ('verify', base+META, bytes(meta[:252]))
    # Four bytes at end of last page: commit always last irreversible write.
    yield ('program', base+COMMIT, DONE)


def apply(flash, op):
    kind, off, payload = op
    if kind == 'erase':
        flash.erase4k(off)
    elif kind == 'program':
        flash.prog(off, payload)
    elif kind == 'verify':
        if bytes(flash.data[off:off+len(payload)]) != payload:
            raise NorError('verify mismatch')
    else:
        raise NorError('unknown operation')


def validate(flash, target):
    d = flash.data[target*SLOT:(target+1)*SLOT]
    if d[COMMIT:COMMIT+4] != DONE or d[META:META+4] != MAGIC:
        return None
    size, generation, want_crc, meta_crc = struct.unpack_from('<IIII', d, META+4)
    if not (1 <= size <= DATA_CAP):
        return None
    if crc(d[META:META+16]) != meta_crc or crc(d[:size]) != want_crc:
        return None
    if any(ch != 255 for ch in d[size:META]):
        return None
    if any(ch != 255 for ch in d[META+20:COMMIT]):
        return None
    return generation, bytes(d[:size])


def latest(flash):
    a, b = validate(flash, 0), validate(flash, 1)
    if not a and not b:
        return None
    if not a:
        return 1, b
    if not b:
        return 0, a
    delta = (b[0] - a[0]) & 0xffffffff
    return (1, b) if 0 < delta < 0x80000000 else (0, a)


def run_exhaustive_model():
    """Test write boundary interruptions and NOR invariants; host-only."""
    checks = 0
    current = Flash()
    base_record = bytes((i*17+9) % 256 for i in range(1450))
    for step in make_steps(0, base_record, 10):
        apply(current, step)
    assert latest(current) == (0, (10, base_record))
    checks += 1
    new_record = bytes((i*29+5) % 256 for i in range(DATA_CAP))
    steps = list(make_steps(1, new_record, 11))
    assert steps[-1] == ('program', SLOT+COMMIT, DONE)
    # All complete operation boundaries before the final commit must leave A.
    for cut in range(len(steps)):
        tmp = current.clone()
        for step in steps[:cut]:
            apply(tmp, step)
        assert latest(tmp) == (0, (10, base_record)), ('unexpected winner', cut)
        checks += 1
    # Partial commit marker 1..3 bytes cannot supersede old data.
    tmp = current.clone()
    for step in steps[:-1]:
        apply(tmp, step)
    for amount in range(1, 4):
        part = tmp.clone()
        part.prog(SLOT+COMMIT, DONE[:amount])
        assert latest(part) == (0, (10, base_record))
        checks += 1
    apply(tmp, steps[-1]); assert latest(tmp) == (1, (11, new_record)); checks+=1
    # Degrade any byte of a valid committed payload -> other copy selected.
    for pos in (0, 25, 244, 1100, DATA_CAP-1):
        broken = tmp.clone()
        broken.data[SLOT+pos] ^= 1
        assert latest(broken) == (0, (10, base_record))
        checks += 1
    try:
        list(make_steps(0, bytes(DATA_CAP+1), 12))
    except NorError:
        checks += 1
    else:
        raise AssertionError('oversized write accepted')
    # Page cross, outside gap, misaligned erase, and attempting 0->1 prohibited.
    for operation in (
        lambda: tmp.erase4k(1),
        lambda: tmp.erase4k(GAP),
        lambda: tmp.prog(255, b'\x00\x00'),
        lambda: tmp.prog(GAP, b'\x00'),
        lambda: tmp.prog(SLOT+COMMIT, b'\xff'),
    ):
        try: operation()
        except NorError: checks+=1
        else: raise AssertionError('unsafe primitive accepted')
    return checks
