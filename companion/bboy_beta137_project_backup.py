"""Firmware-neutral, STRICTLY READ-ONLY FM-1 BBP1 project download.

The historic Projects/Sync client has an explicit FM790-era allow-list.
That policy is still important for *upload* (RAM replacement), but it
unnecessarily prevents reading valid project snapshots on newer devices.

This module is ONLY for "Save FM-1 song to Mac": read-only BBP1 opcodes
0x10 STATUS and 0x11 READ_CHUNK. It does not use sync._open(),
sync.get_from_device(), sync._upload() or any transaction BEGIN/COMMIT.
A well-formed FM-1_### identity is NOT write permission. The returned
project must independently pass pinned BBP1 length, tag, CRC32, bank
fingerprint and FX payload parsing. Future record formats fail closed.
"""
from __future__ import annotations

import re
import secrets

import bboy_usb
import bboy_projectsync as sync
import bboy_fxproject_783 as fx

FM_ID = re.compile(r"FM-1_[0-9]{3,5}\Z", re.ASCII)
READ_STATUS = 0x10
READ_CHUNK = 0x11
ALLOWED_READ_OPCODES = (READ_STATUS, READ_CHUNK)


def _trusted_fm_identity(identity: str) -> str:
    """Model identity proves namespace only; the data proves format."""
    if not isinstance(identity, str) or not FM_ID.fullmatch(identity):
        raise ValueError("STOP: unfamiliar FM-1 identity; read-only project backup refused")
    return identity


def _ports(input_name: str, output_name: str) -> None:
    if not input_name or not output_name:
        raise ValueError("Select both FM-1 MIDI input and output")
    ports = bboy_usb.list_ports()
    if input_name not in ports.inputs or output_name not in ports.outputs:
        raise ValueError("FM-1 USB ports unavailable; refresh and select exact port names")


def _read_only_exchange(rx, tx, opcode: int, nonce: int, *, index=None):
    # Hard safety boundary: never delegate a write opcode to the legacy client.
    if opcode not in ALLOWED_READ_OPCODES:
        raise ValueError("STOP: project backup may only request READ STATUS/CHUNK")
    return sync.exchange(rx, tx, opcode, nonce, index=index)


def _read_bbp1(rx, tx, progress):
    nonce = secrets.randbelow(16384)
    size, bank = _read_only_exchange(rx, tx, READ_STATUS, nonce)
    if (type(size) is not int or not 56 <= size <= sync.LIMIT or
            type(bank) is not bytes or len(bank) != 32):
        raise ValueError("STOP: project offered invalid BBP1 size/bank header")
    chunk_size = sync.CHUNK
    if chunk_size != 32:
        raise ValueError("STOP: unsupported BBP1 USB chunk geometry")
    buffer = bytearray()
    for chunk in range((size + chunk_size - 1) // chunk_size):
        ack, data = _read_only_exchange(rx, tx, READ_CHUNK, nonce, index=chunk)
        if (ack != chunk or type(data) is not bytes or len(data) != chunk_size):
            raise ValueError("STOP: out-of-order or incomplete project data block")
        buffer.extend(data)
        progress(min(len(buffer), size), size)
    record = bytes(buffer[:size])
    # CRC, canonical sections and sample-bank SHA are authenticated here.
    parsed = sync.parse_bbp1(record, bank)
    # The known 36-/78-byte FX schema is checked by content, not by device
    # version. This does NOT grant cross-version upload compatibility.
    fx.inspect_record(record, parsed["sections"])
    return record, bank


def get_from_device(input_name: str, output_name: str,
                    progress=lambda done, total: None) -> tuple[bytes, bytes]:
    """Read a snapshot to Mac, preserving the original BBP1 bytes exactly.

    Any failure (including identity changing mid-read) happens BEFORE the UI
    publishes the new .bboyproj; saved files are never overwritten.
    """
    _ports(input_name, output_name)
    original = _trusted_fm_identity(
        bboy_usb.probe_identity(input_name, output_name, timeout=3.0))
    mido = bboy_usb._mido()
    with mido.open_input(input_name) as rx, mido.open_output(output_name) as tx:
        # Discard stale packets; every read request uses a fresh nonce.
        tuple(rx.iter_pending())
        record, bank = _read_bbp1(rx, tx, progress)
    afterwards = _trusted_fm_identity(
        bboy_usb.probe_identity(input_name, output_name, timeout=3.0))
    if original != afterwards:
        raise RuntimeError("STOP: FM-1 identity changed during project backup; no project saved")
    return record, bank
