"""B-Boy FM-1 Beta 6.9.4 GET_CAPS — non-commercial, read-only USB MIDI.

Only command implemented here is F0 7D 42 42 01 01 n0 n1 F7.
No updater, memory reader, write command, or arbitrary message sender.
All reported limits except existing JEDEC match are STATIC stock layout claims,
not measurements of available writable storage.
"""
from __future__ import annotations
import dataclasses,secrets,time
import bboy_usb

PREFIX=bytes((0x7d,0x42,0x42,0x01))
GET_CAPS=0x01
CAPS_REPLY=0x41
CODEC_ULAW=1

@dataclasses.dataclass(frozen=True)
class DeviceCapabilities:
    flash_chip_matches_at_boot:bool
    codec:str
    fixed_rom_bank_count:int
    write_enabled:bool
    declared_flash_bytes:int
    embedded_rom_sample_bytes:int
    reserved_vm_start:int
    reserved_vm_end:int
    verified_writable_sample_bytes:int

    @property
    def embedded_audio_seconds(self)->float:
        return self.embedded_rom_sample_bytes/14400.0


def request_bytes(nonce:int)->bytes:
    if not 0<=nonce<=0x3fff:raise ValueError('Nonce must use exactly two seven-bit bytes')
    return PREFIX+bytes((GET_CAPS, nonce & 0x7f,(nonce>>7)&0x7f))


def _decode_u32_7(data:bytes)->int:
    if len(data)!=5 or any(v>127 for v in data):raise ValueError('Invalid packed u32')
    value=sum(int(d)<<(7*i) for i,d in enumerate(data))
    if value>0xffffffff:raise ValueError('Overflow 32-bit capacity field')
    return value


def parse_caps_reply(data:bytes,nonce:int)->DeviceCapabilities|None:
    """Strict frame, nonce, checksum and bounded values. No guesses on failure."""
    if len(data)!=37 or data[:5]!=PREFIX+bytes((CAPS_REPLY,)) or any(v>127 for v in data):
        return None
    if data[5]!=nonce&0x7f or data[6]!=(nonce>>7)&0x7f:return None
    if sum(data)&0x7f!=0x7f:return None
    if (data[7] not in (0,1) or data[8]!=CODEC_ULAW or data[9]!=3 or
        data[10]!=0):return None
    try:parts=[_decode_u32_7(data[11+i*5:16+i*5]) for i in range(5)]
    except ValueError:return None
    flash_total,rom_bytes,vm_start,vm_end,verified_free=parts
    # This is the ONLY phase-1 schema. Reject corrupted frames that would
    # otherwise claim arbitrary free space or misrepresent the frozen V15 map.
    if ((flash_total,rom_bytes,vm_start,vm_end,verified_free)!=
        (0x100000,230400,0x97000,0xED000,0)):
        return None
    return DeviceCapabilities(bool(data[7]),'G.711 mu-law / 14,400 Hz mono',3,
        False,flash_total,rom_bytes,vm_start,vm_end,verified_free)


def probe_capabilities(input_name:str,output_name:str,timeout:float=3.0)->DeviceCapabilities:
    if not input_name or not output_name:raise ValueError('Select MIDI input and output')
    if not 0.2<=timeout<=10.0:raise ValueError('Timeout must be 0.2–10 seconds')
    nonce=secrets.randbelow(1<<14)
    mido=bboy_usb._mido()
    with mido.open_input(input_name) as midi_in, mido.open_output(output_name) as midi_out:
        tuple(midi_in.iter_pending())
        midi_out.send(mido.Message('sysex',data=tuple(request_bytes(nonce))))
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            for msg in midi_in.iter_pending():
                if msg.type=='sysex':
                    result=parse_caps_reply(bytes(msg.data),nonce)
                    if result:return result
            time.sleep(0.02)
    raise TimeoutError('No read-only capability reply. This requires audited Beta 6.9.4 (FM-1_991); older firmware answers identity only.')
