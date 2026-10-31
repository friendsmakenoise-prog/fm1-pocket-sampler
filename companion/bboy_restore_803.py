"""Stage BC / FM-1_803: verified BBP1 RAM restore from a COMPLETE .bboybackup.

Restores only the song.bbp1 musical-state record. Audio/firmware in the archive
are AUTHENTICATED but NEVER flashed, sent, or activated by this module.

The instrument's BB72 BEGIN (0x12) invalidates its prior RAM *snapshot*;
COMMIT (0x14) recalls the new song into live RAM. An incomplete send can
leave the previous live song sounding but its snapshot invalid; a COMMIT can
replace an unsaved live song. Consent and a previously verified backup are
mandatory. Post-COMMIT 0x10/0x11 readback must match byte-for-byte.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import hashlib
import secrets
import time
import zipfile
import bboy_ram_backup_803 as backup

IDENTITY = 'FM-1_803'
PREFIX = backup.PREFIX
CHUNK = 32
MAX_BYTES = 7616
INFO, READ, BEGIN, WRITE, COMMIT, ABORT = range(0x10, 0x16)
STATUSES = backup.STATUS


@dataclass(frozen=True)
class RestorePlan:
    file: Path
    archive_sha256: str
    song_sha256: str
    song_bytes: int
    generation: int
    sections: tuple[int, ...]
    bank_sha256: str


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def prepare(path: Path) -> RestorePlan:
    """Verify every archive member and all FM803 original audio before use.

    This is a separate read-only step; the actual restore repeats verification.
    """
    path = Path(path).expanduser()
    if path.suffix != '.bboybackup' or path.is_symlink() or not path.is_file():
        raise ValueError('STOP: choose a regular .bboybackup from FM-1_803')
    meta = backup.verify_archive(path)
    with zipfile.ZipFile(path) as z:
        record = z.read('song.bbp1')
    parsed = backup.parse_bbp1(record)
    if meta.get('firmware_identity') != IDENTITY or meta.get('firmware_sha256') != backup.FIRMWARE_SHA:
        raise ValueError('STOP: backup does not contain the authenticated FM-1_803 firmware')
    if parsed['bank_fingerprint'] != backup.BBP_BANK:
        raise ValueError('STOP: FM-1_803 bank mismatch')
    return RestorePlan(path, _sha(path.read_bytes()), _sha(record), len(record),
                       parsed['generation'], tuple(parsed['sections']), parsed['bank_fingerprint'])


def _confirmed_record(plan: RestorePlan) -> bytes:
    if not isinstance(plan, RestorePlan):
        raise ValueError('STOP: verify a complete archive before sending')
    verified = prepare(plan.file)
    if verified != plan:
        raise ValueError('STOP: backup has changed since verification; nothing sent')
    with zipfile.ZipFile(plan.file) as z:
        record = z.read('song.bbp1')
    if _sha(record) != plan.song_sha256 or len(record) != plan.song_bytes:
        raise ValueError('STOP: project record changed')
    return record


def request(op: int, nonce: int, index: int | None = None, chunk: bytes | None = None) -> bytes:
    if op not in (INFO, BEGIN, WRITE, COMMIT, ABORT) or not 0 <= nonce < 16384:
        raise ValueError('STOP: unexpected restore opcode or nonce')
    body = bytearray(PREFIX + bytes((op, nonce & 127, nonce >> 7)))
    if op in (BEGIN, WRITE):
        if index is None or not 0 <= index < 16384:
            raise ValueError('STOP: missing or invalid BB72 index')
        body.extend((index & 127, index >> 7))
    if op == WRITE:
        if not isinstance(chunk, bytes) or len(chunk) != CHUNK:
            raise ValueError('STOP: BB72 WRITE must contain 32 bytes')
        for byte in chunk:
            body.extend((byte >> 4, byte & 15))
    elif chunk is not None:
        raise ValueError('STOP: unexpected BB72 data')
    body.append((127 - sum(body) % 128) & 127)
    return bytes(body)


def reply(raw: bytes, op: int, nonce: int):
    """Read only a complete, in-session BB72 response; reject malformed data."""
    return backup.parse_reply(raw, op, nonce)


def exchange(rx, tx, mido, op: int, nonce: int, *, index=None, chunk=None,
             timeout=2.0, allow_empty=False):
    data = request(op, nonce, index, chunk)
    for attempt in range(3):
        # Don't discard an ACK that might be valid after a late retry without
        # checking it: firmware tolerates duplicates of most recently written block.
        tuple(rx.iter_pending())
        tx.send(mido.Message('sysex', data=data))
        until = time.monotonic() + timeout
        while time.monotonic() < until:
            for msg in rx.iter_pending():
                if getattr(msg, 'type', None) != 'sysex':
                    continue
                raw = bytes(msg.data)
                if raw[:5] != PREFIX + bytes((op + 0x40,)) or raw[5:7] != bytes((nonce & 127, nonce >> 7)):
                    continue
                status, ack, payload = reply(raw, op, nonce)
                wanted = (index + 1) if op == WRITE else (index if op == BEGIN else None)
                if wanted is not None and status == 0 and ack != wanted:
                    continue
                if status != 0 and not (allow_empty and op == INFO and status == 1):
                    raise RuntimeError('FM-1_803: ' + STATUSES[status] + ' (opcode 0x%02x)' % op)
                return status, ack, payload
            time.sleep(.007)
    raise TimeoutError('STOP: FM-1_803 response timed out at opcode 0x%02x' % op)


def _preflight(inp: str, out: str):
    import bboy_usb
    if not inp or not out:
        raise ValueError('STOP: select FM-1 MIDI IN and OUT in Projects / Sync')
    ports = bboy_usb.list_ports()
    if inp not in ports.inputs or out not in ports.outputs:
        raise ValueError('STOP: selected MIDI ports are unavailable')
    actual = bboy_usb.probe_identity(inp, out, timeout=3.0)
    if actual not in backup.SUPPORTED_IDENTITIES:
        raise ValueError('STOP: only FM-1_803/804 supported; found ' + str(actual))
    return bboy_usb._mido()


def _transfer(rx, tx, mido, record: bytes, progress=None):
    nonce = secrets.randbelow(16384)
    stat, size, bank = exchange(rx, tx, mido, INFO, nonce, allow_empty=True)
    if bank.hex() != backup.BBP_BANK:
        raise ValueError('STOP: device sound-bank fingerprint differs; no BEGIN sent')
    # Firmware may report EMPTY. Don't require an existing snapshot to restore.
    if stat == 0 and not 56 <= size <= MAX_BYTES:
        raise ValueError('STOP: current device snapshot INFO is inconsistent')
    started = False
    committed = False
    try:
        stat, size_ack, _ = exchange(rx, tx, mido, BEGIN, nonce, index=len(record))
        if size_ack != len(record):
            raise ValueError('STOP: device rejected BEGIN size')
        started = True
        chunks = (len(record) + CHUNK - 1) // CHUNK
        for i in range(chunks):
            chunk = record[i * CHUNK:(i + 1) * CHUNK].ljust(CHUNK, b'\0')
            stat, index_ack, _ = exchange(rx, tx, mido, WRITE, nonce, index=i, chunk=chunk)
            if index_ack != i + 1:
                raise ValueError('STOP: out-of-order project WRITE acknowledgement')
            if progress and ((i + 1) % 16 == 0 or i + 1 == chunks):
                progress(min((i + 1) * CHUNK, len(record)), len(record))
        # COMMIT is the first command which recalls this song into live RAM.
        stat, commit_ack, _ = exchange(rx, tx, mido, COMMIT, nonce)
        if commit_ack != chunks:
            raise ValueError('STOP: project COMMIT chunk count mismatch')
        committed = True
    except Exception as err:
        if started and not committed:
            try:
                exchange(rx, tx, mido, ABORT, nonce, timeout=.5)
            except Exception:
                pass
        raise RuntimeError('RESTORE UNCONFIRMED: ' + str(err) +
            '. The existing RAM snapshot may have been invalidated; if COMMIT reached the device, live RAM may have changed. Check the FM-1 before proceeding.') from err
    return chunks


def restore_live(plan: RestorePlan, inp: str, out: str, *, confirmed: bool = False, progress=None) -> dict:
    """Explicit user-confirmed RAM-only restore, then independent USB readback.

    A verified readback proves bytes in RAM; it does not prove individual
    playback/FX settings or permanent storage. Never invokes sample hot swap.
    """
    record = _confirmed_record(plan)
    if not confirmed:
        raise PermissionError('STOP: RAM song replacement requires explicit confirmation')
    mido = _preflight(inp, out)
    with mido.open_input(inp) as rx, mido.open_output(out) as tx:
        tuple(rx.iter_pending())
        chunks = _transfer(rx, tx, mido, record, progress=progress)
    # Do NOT use the upload acknowledgement as proof of persistence or success.
    try:
        returned, metadata = backup.read_live(inp, out)
    except Exception as exc:
        raise RuntimeError('RESTORE COMMITTED BUT READBACK FAILED: device RAM may have changed. '
                           'Do not repeat automatically: ' + str(exc)) from exc
    if returned != record or metadata is None or metadata['record_sha256'] != plan.song_sha256:
        raise RuntimeError('RESTORE COMMITTED BUT VERIFICATION MISMATCH: device RAM may have changed. '
                           'Do not send again automatically.')
    return {'identity': metadata.get('device_identity', IDENTITY), 'bytes': len(record), 'chunks': chunks,
            'generation': metadata['generation'], 'song_sha256': plan.song_sha256,
            'verified_ram_readback': True, 'flash_written': False,
            'audio_or_firmware_uploaded': False,
            'warning': 'RAM restore only; on FM804 press SAVE separately to persist after checking successful standalone SAVE.'}
