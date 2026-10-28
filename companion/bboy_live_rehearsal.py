"""FM-1_791 BBX1 RAM receipt test: accepts all bytes, NEVER activates or writes samples.

This is *not* a sample uploader. A successful result means the device's volatile
CRC/counter accepted the prepared Sample A stream. Power-cycle persistence is NOT
claimed. Identity and the firmware's read-only CAPS response are mandatory.
"""
from __future__ import annotations
import dataclasses
import secrets
import time
from pathlib import Path
import bboy_assetproto as proto

EXPECTED = 'FM-1_791'
ACK_OP=0x60
OK,ACCEPT,VERIFIED,LOCKED,BUSY,BAD,SESSION,ORDER,CRC,TIMEOUT = range(10)

@dataclasses.dataclass(frozen=True)
class LiveResult:
    identity:str
    packets:int
    size:int
    crc32:str
    sha256:str
    verified:bool
    activated:bool=False


def parse_ack(frame:bytes, op:int, nonce:int, index:int=0) -> int | None:
    """Return ack status for matching BBX1 reply; None for unrelated/stale MIDI."""
    if not isinstance(frame,bytes) or len(frame)!=13 or frame[:5]!=proto.PREFIX+bytes((ACK_OP,)):
        return None
    if any(x>=128 for x in frame) or sum(frame)&127!=127:
        raise ValueError('Corrupt BBX1 acknowledgement checksum')
    if frame[5]!=op or frame[6]!=(nonce&127) or frame[7]!=(nonce>>7) or frame[8]!=0 or \
        frame[9]!=(index&127) or frame[10]!=(index>>7):
        return None
    if frame[11]>TIMEOUT:
        raise ValueError('Unsupported BBX1 receipt status')
    return frame[11]


def exchange(rx,tx,mido,packet:bytes, *, nonce:int, op:int,index:int=0,timeout:float=2.0):
    # Only one packet on the wire at a time. Acknowledged pacing is deliberate:
    # the device's existing USB FIFO has a single pending SysEx slot.
    if not .3<=timeout<=5.0:raise ValueError('Invalid receipt timeout')
    tuple(rx.iter_pending())  # stale replies never count
    tx.send(mido.Message('sysex',data=packet))
    deadline=time.monotonic()+timeout
    while time.monotonic()<deadline:
        for msg in rx.iter_pending():
            if getattr(msg,'type',None)!='sysex':continue
            status=parse_ack(bytes(msg.data),op,nonce,index)
            if status is not None:
                return status
        time.sleep(.005)
    raise TimeoutError(f'Missing BBX1 ACK op={op:02X} index={index}. No sample was activated.')


def receipt_sequence(rx,tx,mido,plan:dict,nonce:int,progress=None):
    def send(op,packet,index=0,expected=(ACCEPT,)):
        status=exchange(rx,tx,mido,packet,nonce=nonce,op=op,index=index)
        if status not in expected:
            raise RuntimeError(f'FM-1 rejected BBX1 op {op:02X}, packet {index}: status {status}. NO FLASH WRITE.')
    verified=False
    try:
        send(proto.OP_CAPS,proto.make_packet(proto.OP_CAPS,nonce,'A'),expected=(OK,))
        send(proto.OP_BEGIN,plan['begin_packet'])
        for i,frame in enumerate(plan['packets']):
            send(proto.OP_DATA,frame,index=i)
            if progress is not None and ((i+1)%100==0 or i+1==len(plan['packets'])):
                progress(i+1,len(plan['packets']))
        send(proto.OP_VERIFY,plan['verify_packet'],expected=(VERIFIED,))
        verified=True
    finally:
        if not verified:
            try:
                # Recovery command only resets volatile receipt state.
                exchange(rx,tx,mido,plan['abort_packet'],nonce=nonce,op=proto.OP_ABORT,timeout=.5)
            except Exception:pass
    return verified


def rehearse_live(folder:Path, input_name:str, output_name:str,progress=None) -> LiveResult:
    """Live RAM-only receipt, *without* ACTIVATE, flash writes, or a sample switch."""
    import bboy_usb
    if not input_name or not output_name:raise ValueError('Select both FM-1 MIDI ports in Projects / Sync')
    available=bboy_usb.list_ports()
    if input_name not in available.inputs or output_name not in available.outputs:
        raise ValueError('Selected MIDI ports not found; refresh them in Projects / Sync')
    # No sample-bearing command is sent to unknown firmware, including 790.
    identity=bboy_usb.probe_identity(input_name,output_name,timeout=3.0)
    if identity!=EXPECTED:
        raise RuntimeError(f'Requires {EXPECTED}, got {identity}. Nothing transmitted.')
    folder=Path(folder).expanduser()
    info=proto.staged_manifest(folder)
    if info['slots']['A'] is None:raise ValueError('Prepare Sample A and its matching metadata first')
    audio=(folder/'A.ulaw').read_bytes()
    nonce=secrets.randbelow(16384)
    plan=proto.plan_slot('A',audio,nonce)
    mido=bboy_usb._mido()
    with mido.open_input(input_name) as rx, mido.open_output(output_name) as tx:
        if not receipt_sequence(rx,tx,mido,plan,nonce,progress):raise RuntimeError('Receipt not verified')
    return LiveResult(identity,len(plan['packets']),len(audio),plan['crc32'],plan['sha256'],True)
