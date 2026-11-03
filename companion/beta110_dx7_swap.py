"""B-BOY Beta 1.1.0: FM-1_811 live DX7 8-KiB NOR bank client.

Strictly opt-in. Existing FM808/FM810 are rejected before sending any MIDI.
Backs up an occupied bank twice, stores a verified local copy BEFORE erase,
uses 0x04 SysEx and byte-exact physical readback after VERIFY.

No firmware updater or device erase is directly accessible in this module;
BEGIN is the only on-device destructive operation and requires HOME+SELECT.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import secrets
import sys
import time
import zlib

IDENTITY = 'FM-1_811'
BACKUPS = Path.home() / 'Documents/FM1 B-Boy/Beta1.1.0_DX7_Backups'

class Stop(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise Stop(message)


def _wire_and_usb():
    import bboy_dx7_wire as wire
    import bboy_usb as usb
    require(wire.PFX == b'\x7d\x42\x42\x04' and wire.SIZE == 8192 and
            wire.CHUNKS == 256 and wire.CHUNK == 32,
            'DX7 0x04 wire contract changed; refusing transfer')
    return wire, usb


def inspect_file(filename: Path):
    import bboy_dx7_wire as wire
    return wire.inspect_bank(wire.read_bank(Path(filename).expanduser()))


def _reply_body_to_full(raw, wire):
    """mido strips F0/F7; bk11j_wire replies include both bytes."""
    require(isinstance(raw, bytes) and len(raw) in (13, 77), 'unexpected DX7 response size')
    require(raw[:5] == wire.PFX + b'\x60', 'foreign DX7 reply')
    return b'\xf0' + raw + b'\xf7'


def _exchange(rx, tx, mido, wire, op, nonce, *, index=0, payload=b'',
              timeout=3.0, retry=False, missing_ok=False):
    frame = wire.packet(op, nonce, index=index, payload=payload)
    attempts = 2 if retry else 1
    for attempt in range(attempts):
        # Stale replies for THIS transaction must not be accepted.
        if attempt == 0:
            tuple(rx.iter_pending())
        tx.send(mido.Message('sysex', data=frame))
        until = time.monotonic() + timeout
        while time.monotonic() < until:
            for message in rx.iter_pending():
                if getattr(message, 'type', None) != 'sysex':
                    continue
                raw = bytes(message.data)
                if not raw.startswith(wire.PFX + b'\x60'):
                    continue  # Other service's ACK, not our transfer.
                # Ignore stale session/index ACKs, reject corrupt matching replies.
                if len(raw) < 13:
                    raise Stop('truncated DX7 acknowledgement')
                if (raw[5] != op or raw[6:8] != bytes((nonce & 127, nonce >> 7)) or
                    raw[9:11] != bytes((index & 127, index >> 7))):
                    continue
                try:
                    has_data = op == wire.READ and len(raw) == 77
                    status, data = wire.parse_reply(_reply_body_to_full(raw, wire),
                                                    op=op, nonce=nonce, index=index,
                                                    with_data=has_data)
                except (ValueError, wire.BankError) as exc:
                    raise Stop('DX7 acknowledgement invalid: ' + str(exc)) from exc
                if status == wire.MISSING and missing_ok:
                    return status, b''
                require(status in (wire.OK, wire.ACCEPT, wire.VERIFIED),
                        f'Device refused DX7 op {op:02x} at chunk {index}: status {status}. '
                        'No automatic restart after partial NOR writing.')
                if op == wire.READ:
                    require(has_data and len(data) == wire.CHUNK, 'missing DX7 readback bytes')
                return status, data
            time.sleep(.006)
    raise Stop(f'DX7 ACK timeout op {op:02x} chunk {index}. '
               'Check cable/connection; do not restart a partially written bank automatically.')


def _read_bank(rx, tx, mido, wire, progress=None):
    nonce = secrets.randbelow(16383) + 1
    status, _ = _exchange(rx, tx, mido, wire, wire.READ_BEGIN, nonce,
                          timeout=15.0, missing_ok=True)
    if status == wire.MISSING:
        return None  # The firmware must independently reject nonblank foreign data on BEGIN.
    require(status == wire.ACCEPT, 'DX7 bank read not accepted')
    result = bytearray()
    for index in range(wire.CHUNKS):
        status, data = _exchange(rx, tx, mido, wire, wire.READ, nonce,
                                 index=index, retry=True)
        require(status == wire.ACCEPT, 'DX7 bank READ was not acknowledged')
        result.extend(data)
        if progress and (index + 1) % 16 == 0:
            progress('Reading DX7', index + 1, wire.CHUNKS)
    status, _ = _exchange(rx, tx, mido, wire, wire.READ_END, nonce, timeout=12.0)
    require(status == wire.VERIFIED and len(result) == wire.SIZE,
            'DX7 readback did not complete or match flash CRC')
    wire.inspect_bank(bytes(result))
    return bytes(result)


def _save_backup(data: bytes, directory: Path, wire):
    wire.inspect_bank(data)
    directory = Path(directory).expanduser()
    require(not directory.is_symlink(), 'backup folder cannot be a symlink')
    directory.mkdir(parents=True, exist_ok=True)
    folder = directory / ('DX7_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    folder.mkdir(mode=0o700, exist_ok=False)
    target = folder / 'dx7_bank.bin'
    # Exclusive creation, no old backup overwritten.
    with target.open('xb') as file:
        file.write(data)
        file.flush()
    manifest = {
        'format': 'BBOY-BETA-1.1.0-DX7-NOR-BACKUP',
        'source_firmware': IDENTITY,
        'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest(),
        'crc32': f'{zlib.crc32(data) & 0xffffffff:08x}',
        'two_independent_device_reads_matched': True,
        'physical_nor_readback_verified': True,
    }
    (folder / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    require(target.read_bytes() == data and
            hashlib.sha256(target.read_bytes()).hexdigest() == manifest['sha256'],
            'stored DX7 bank backup not verified; refusing erase')
    return folder


def send(filename: Path, port: str, typed: str, *, progress=None,
         confirm=None, backup_dir: Path=BACKUPS):
    """A destructive BEGIN can occur ONLY after identity, local validation and consent.

    Existing bank is double-read, SHA/CRC verified, saved on Mac; firmware's
    per-boot READ_END gate is also satisfied. No overwrite-anyway option for DX7.
    """
    require(typed == 'REPLACE DX7 BANK', 'exact confirmation phrase required')
    wire, usb = _wire_and_usb()
    data = wire.read_bank(Path(filename).expanduser())
    expected_previous_bank = None
    if Path(filename).name == 'prepared_dx7_bank.bin':
        import bboy_dx7_patch_prep as patches
        expected_previous_bank = patches.verify_prepared(Path(filename), data)
    port = str(port)
    available = usb.list_ports()
    require(port and port in available.inputs and port in available.outputs,
            'select an exact FM-1 MIDI input/output port')
    identity = usb.probe_identity(port, port, timeout=3.0)
    require(identity == IDENTITY,
            f'connected {identity!r}; physical DX7 transfer requires {IDENTITY}. '
            'FM808/FM810 must not receive bank writes.')
    mido = usb._mido()
    saved = None
    with mido.open_input(port) as rx, mido.open_output(port) as tx:
        # Read BEFORE any erase; two complete reads must agree.
        current = _read_bank(rx, tx, mido, wire, progress)
        if expected_previous_bank is not None and current is not None:
            require(hashlib.sha256(current).hexdigest() == expected_previous_bank,
                    'The DX7 bank on the FM-1 has changed since this patch was '
                    'prepared. Read the current DX7 bank and prepare the patch again '
                    'to avoid losing previously changed voices.')
        if current is not None:
            again = _read_bank(rx, tx, mido, wire, progress)
            require(again == current, 'existing DX7 NOR bank readbacks disagree')
            saved = _save_backup(current, backup_dir, wire)
        # Device also checks idle state, physical HOME+SELECT and region ownership.
        if confirm is None:
            print('On FM-1: STOP transport, open HOME, hold HOME+SELECT for BEGIN.')
            input('While holding HOME+SELECT, press ENTER to send. ')
        else:
            confirm()
        nonce = secrets.randbelow(16383) + 1
        status, _ = _exchange(rx, tx, mido, wire, wire.CAPS, nonce)
        require(status == wire.OK, 'DX7 bank transfer CAPS locked/unavailable')
        status, _ = _exchange(rx, tx, mido, wire, wire.BEGIN, nonce,
                              payload=(zlib.crc32(data) & 0xffffffff).to_bytes(4, 'little'),
                              timeout=18.0)
        require(status == wire.ACCEPT, 'device rejected DX7 BEGIN')
        print('DX7 BEGIN ACCEPTED; release HOME+SELECT.', flush=True)
        for index in range(wire.CHUNKS):
            status, _ = _exchange(rx, tx, mido, wire, wire.DATA, nonce, index=index,
                                  payload=data[index*32:(index+1)*32], retry=True)
            require(status == wire.ACCEPT, 'device rejected DX7 DATA')
            if progress and (index + 1) % 16 == 0:
                progress('Sending DX7', index + 1, wire.CHUNKS)
        status, _ = _exchange(rx, tx, mido, wire, wire.VERIFY, nonce, timeout=18.0)
        require(status == wire.VERIFIED, 'firmware NOR CRC/BK11 validation failed')
        restored = _read_bank(rx, tx, mido, wire, progress)
        require(restored == data, 'post-write physical DX7 NOR readback differs from source')
    return {'result': 'DX7_BANK_BYTE_EXACT_VERIFIED', 'firmware': IDENTITY,
            'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data),
            'previous_bank_backup': str(saved) if saved else None,
            'reboot_required': True}


def snapshot_current(port: str, *, progress=None, backup_dir: Path=BACKUPS):
    """Read and archive the CURRENT valid custom DX7 bank, never erase/write."""
    wire, usb = _wire_and_usb()
    available = usb.list_ports()
    require(port and port in available.inputs and port in available.outputs,
            'select an exact FM-1 MIDI input/output port')
    identity = usb.probe_identity(port, port, timeout=3.0)
    require(identity == IDENTITY, f'DX7 live readback requires {IDENTITY}; got {identity!r}')
    mido = usb._mido()
    with mido.open_input(port) as rx, mido.open_output(port) as tx:
        first = _read_bank(rx, tx, mido, wire, progress)
        require(first is not None,
                'No valid custom DX7 bank is installed yet. '
                'Start with the original offline Lean50 BK11 fixture instead.')
        again = _read_bank(rx, tx, mido, wire, progress)
        require(first == again, 'physical DX7 bank readbacks disagree')
    saved = _save_backup(first, backup_dir, wire)
    return {'kind': 'dx7_snapshot', 'bank_file': str(saved / 'dx7_bank.bin'),
            'sha256': hashlib.sha256(first).hexdigest(), 'bytes': len(first),
            'read_only': True, 'device_untouched': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bank', type=Path, required=True)
    parser.add_argument('--port', default='Felucca')
    parser.add_argument('--send', action='store_true')
    parser.add_argument('--confirm', default='')
    args = parser.parse_args()
    try:
        info = inspect_file(args.bank)
        if not args.send:
            print(json.dumps({**info, 'device_untouched': True}, indent=2))
        else:
            result = send(args.bank, args.port, args.confirm)
            print(json.dumps(result, indent=2))
        return 0
    except (Stop, OSError, ValueError, ImportError, EOFError, KeyboardInterrupt) as exc:
        print('STOP Beta 1.1.0 DX7:', exc, file=sys.stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
