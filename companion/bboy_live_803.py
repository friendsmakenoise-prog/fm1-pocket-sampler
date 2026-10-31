"""FM-1_803 Stage AZ three-slot BBX1 USB rehearsal, *no sound installation*.

The firmware only accumulates a 32-byte/chunk CRC; it does not persist the
payload, and its 0x14 ACTIVATE opcode is hard locked. This module has no
flash/write/firmware-upload APIs. This is NOT a device backup or hot swap.
"""
from __future__ import annotations
from dataclasses import dataclass
import secrets
import time
from pathlib import Path
import bboy_assetproto as proto

IDENTITY = 'FM-1_803'
SUPPORTED_IDENTITIES = ('FM-1_803', 'FM-1_804')
ACK_OP = 0x60
OK, ACCEPT, VERIFIED, LOCKED, BUSY, BAD, SESSION, ORDER, CRC, TIMEOUT = range(10)

@dataclass(frozen=True)
class Receipt:
    identity: str
    slot: str
    packets: int
    audio_bytes: int
    crc32: str
    sha256: str
    activated: bool = False
    persisted: bool = False


def ack_status(frame: bytes, *, op: int, nonce: int, slot: str, index: int = 0) -> int | None:
    """Reject corruption; silently ignore stale/other-session SysEx."""
    if not isinstance(frame, bytes) or len(frame) != 13 or frame[:5] != proto.PREFIX + bytes((ACK_OP,)):
        return None
    if any(b > 127 for b in frame) or (sum(frame) & 127) != 127:
        raise ValueError('FM-1_803 BBX1 reply checksum invalid')
    if (slot not in proto.SLOTS or frame[5] != op or
        frame[6:8] != bytes((nonce & 127, nonce >> 7)) or
        frame[8] != proto.SLOTS.index(slot) or
        frame[9:11] != bytes((index & 127, index >> 7))):
        return None
    if frame[11] > TIMEOUT:
        raise ValueError('Unknown FM-1_803 BBX1 receipt status')
    return frame[11]


def exchange(rx, tx, mido, packet: bytes, *, op: int, nonce: int,
             slot: str, index: int = 0, timeout: float = 2.0) -> int:
    if op not in (proto.OP_CAPS, proto.OP_BEGIN, proto.OP_DATA, proto.OP_VERIFY, proto.OP_ABORT):
        raise ValueError('Destructive BBX1 command not implemented in Companion')
    if not .3 <= timeout <= 5:
        raise ValueError('Invalid timeout')
    # Read back our own actual outbound command to rule out accidental activate.
    cmd, packet_nonce, packet_slot, packet_index, _ = proto.parse_packet(packet)
    if (cmd, packet_nonce, packet_slot, packet_index) != (op, nonce, slot, index):
        raise ValueError('Out-of-session BBX1 packet refused')
    tuple(rx.iter_pending())  # discard stale acknowledgements
    tx.send(mido.Message('sysex', data=packet))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        for msg in rx.iter_pending():
            if getattr(msg, 'type', None) != 'sysex':
                continue
            result = ack_status(bytes(msg.data), op=op, nonce=nonce, slot=slot, index=index)
            if result is not None:
                return result
        time.sleep(.005)
    raise TimeoutError(f'FM-1_803 acknowledgement missing for {slot} op {op:02X} index {index}')


def receipt_sequence(rx, tx, mido, plan: dict, nonce: int, progress=None):
    slot = plan['slot']
    if slot not in proto.SLOTS or plan.get('chunks') != 2400 or plan.get('length') != 76800:
        raise ValueError('Only a complete A/B/C 76,800-byte rehearsal is supported')
    def send(op, packet, index=0, expected=(ACCEPT,)):
        status = exchange(rx, tx, mido, packet, op=op, nonce=nonce, slot=slot,index=index)
        if status not in expected:
            raise RuntimeError(f'Device refused {slot} op {op:02X} packet {index}: status {status}; no sound installed')
    done = False
    try:
        send(proto.OP_CAPS, proto.make_packet(proto.OP_CAPS, nonce, slot), expected=(OK,))
        send(proto.OP_BEGIN, plan['begin_packet'])
        for i, packet in enumerate(plan['packets']):
            send(proto.OP_DATA, packet, i)
            if progress and ((i + 1) % 100 == 0 or i + 1 == 2400):
                progress(i + 1, 2400)
        send(proto.OP_VERIFY, plan['verify_packet'], expected=(VERIFIED,))
        done = True
    finally:
        if not done:
            try:
                exchange(rx, tx, mido, plan['abort_packet'], op=proto.OP_ABORT,
                         nonce=nonce, slot=slot, timeout=.5)
            except Exception:
                pass
    return True


def rehearse_live(folder: Path, slot: str, input_name: str, output_name: str,
                  progress=None) -> Receipt:
    """Opt-in USB receipt; NEVER sends 0x14 or activates/writes sound."""
    import bboy_usb
    if slot not in proto.SLOTS:
        raise ValueError('Choose Sample A, B or C')
    if not input_name or not output_name:
        raise ValueError('Select MIDI IN/OUT on Projects / Sync')
    ports = bboy_usb.list_ports()
    if input_name not in ports.inputs or output_name not in ports.outputs:
        raise ValueError('MIDI port disappeared; refresh Projects / Sync')
    # Probe live identity BEFORE reading/audio transmission; 790/791 not interchangeable.
    identity = bboy_usb.probe_identity(input_name, output_name, timeout=3.0)
    if identity not in SUPPORTED_IDENTITIES:
        raise RuntimeError(f'STOP: requires FM-1_803/804, connected device identifies as {identity}')
    root = Path(folder).expanduser()
    info = proto.staged_manifest(root)
    if info['slots'][slot] is None:
        raise ValueError(f'Sample {slot} has not been prepared')
    data = (root / (slot + '.ulaw')).read_bytes()
    nonce = secrets.randbelow(16384)
    plan = proto.plan_slot(slot, data, nonce)
    mido = bboy_usb._mido()
    with mido.open_input(input_name) as rx, mido.open_output(output_name) as tx:
        receipt_sequence(rx, tx, mido, plan, nonce, progress)
    return Receipt(identity, slot, 2400, len(data), plan['crc32'], plan['sha256'])
