"""Stage AA read-only FM-1 capability handshake.

Uses the existing FM-1_790 BB694 read-only SysEx service (legacy namespace
7D 42 42 01, command 01). This module has no asset upload, flash or firmware
update API. It intentionally does not implement BBX1 BEGIN/DATA/ACTIVATE.
"""
from __future__ import annotations
from dataclasses import dataclass
import secrets
import time

PREFIX = bytes((0x7D, 0x42, 0x42, 0x01))
REQUEST = 0x01
REPLY = 0x41
RESPONSE_BYTES = 37  # mido strips the F0 and F7 delimiters
EXPECTED_FLASH = 0x100000
EXPECTED_ROM_BYTES = 230400
EXPECTED_VM_START = 0x97000
EXPECTED_VM_END = 0xED000

@dataclass(frozen=True)
class DeviceCapabilities:
    identity: str
    flash_present: bool
    codec: str
    slots: int
    sample_bytes: int
    sample_seconds: float
    declared_flash_bytes: int
    vm_start: int
    vm_end: int
    writable_sample_bytes: int
    sample_upload_enabled: bool

    def report(self) -> str:
        return (f'{self.identity} — verified read-only USB link\n'
                f'Samples: {self.slots} × {self.sample_seconds / self.slots:.3f}s  '
                f'({self.sample_bytes:,} bytes, {self.codec})\n'
                f'Flash: {self.declared_flash_bytes:,} bytes  |  '
                f'Firmware legacy VM window: 0x{self.vm_start:X}–0x{self.vm_end:X} (not free space)\n'
                f'Sample hot-swap: LOCKED  |  Verified writable audio: '
                f'{self.writable_sample_bytes:,} bytes\n'
                'Project SAVE/LOAD and Companion backup are unchanged.')


def request_caps(nonce: int) -> bytes:
    """7-bit SysEx body (no F0/F7); read-only BB694 request."""
    if type(nonce) is not int or not 0 <= nonce < 16384:
        raise ValueError('Invalid nonce')
    return PREFIX + bytes((REQUEST, nonce & 127, nonce >> 7))


def get_u32_7(data: bytes) -> int:
    if len(data) != 5 or any(b > 127 for b in data) or data[4] > 15:
        raise ValueError('Invalid five-byte 7-bit counter')
    return sum(b << (7 * i) for i, b in enumerate(data))


def parse_caps(raw: bytes, nonce: int, identity: str = 'FM-1_790') -> DeviceCapabilities:
    """Strictly accept only the documented FM-1_790 BB694 reply."""
    if type(raw) is not bytes or len(raw) != RESPONSE_BYTES:
        raise ValueError('Bad capability response length')
    if (raw[:4] != PREFIX or raw[4] != REPLY or any(b >= 128 for b in raw)
            or raw[5:7] != bytes((nonce & 127, nonce >> 7))
            or (sum(raw) & 127) != 127):
        raise ValueError('Foreign, stale or corrupted capabilities')
    if identity not in ('FM-1_790','FM-1_791'):
        raise ValueError('Only the audited FM-1_790/791 capability layout is supported')
    flash, codec, slots, enabled = raw[7:11]
    size = get_u32_7(raw[11:16])
    audio = get_u32_7(raw[16:21])
    vm_start = get_u32_7(raw[21:26])
    vm_end = get_u32_7(raw[26:31])
    writable = get_u32_7(raw[31:36])
    if (flash != 1 or codec != 1 or slots != 3 or enabled != 0 or writable != 0
            or size != EXPECTED_FLASH or audio != EXPECTED_ROM_BYTES
            or vm_start != EXPECTED_VM_START or vm_end != EXPECTED_VM_END):
        raise ValueError('Unknown capability layout or unexpected sample-write advertisement')
    return DeviceCapabilities(identity, True, 'G.711 µ-law / 14,400 Hz mono',
                              slots, audio, audio / 14400, size,
                              vm_start, vm_end, writable, False)


def exchange_caps(rx, tx, mido, nonce: int, timeout: float = 2.5, identity: str = "FM-1_790") -> DeviceCapabilities:
    """Send a single read-only request; ignore unrelated/stale SysEx."""
    if not 0.3 <= timeout <= 8:
        raise ValueError('Capability timeout out of bounds')
    tuple(rx.iter_pending())
    tx.send(mido.Message('sysex', data=request_caps(nonce)))
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        for message in rx.iter_pending():
            if getattr(message, 'type', None) != 'sysex':
                continue
            raw = bytes(message.data)
            if len(raw) < 7 or raw[:5] != PREFIX + bytes((REPLY,)):
                continue
            if raw[5:7] != bytes((nonce & 127, nonce >> 7)):
                continue  # a stale response must never satisfy this request
            return parse_caps(raw, nonce, identity)
        time.sleep(.012)
    raise TimeoutError('No BB694 read-only capability reply. Check that the FM-1 is on and that the exact MIDI ports are selected.')


def probe_live(input_name: str, output_name: str, timeout: float = 2.5) -> DeviceCapabilities:
    """Prove the actual USB identity first; never open a write transaction."""
    import bboy_usb
    if not input_name or not output_name:
        raise ValueError('Select USB MIDI IN and OUT in Projects / Sync first')
    ports = bboy_usb.list_ports()
    if input_name not in ports.inputs or output_name not in ports.outputs:
        raise ValueError('Selected MIDI input/output is no longer available. Refresh USB ports.')
    identity = bboy_usb.probe_identity(input_name, output_name, timeout=timeout)
    if identity not in ('FM-1_790','FM-1_791'):
        raise ValueError(f'Expected FM-1_790 or FM-1_791, got {identity}. No asset action permitted.')
    mido = bboy_usb._mido()
    with mido.open_input(input_name) as rx, mido.open_output(output_name) as tx:
        result = exchange_caps(rx, tx, mido, secrets.randbelow(16384), timeout, identity)
    if result.identity != identity or result.sample_upload_enabled:
        raise ValueError('Capability or identity disagreement; stopped')
    return result
