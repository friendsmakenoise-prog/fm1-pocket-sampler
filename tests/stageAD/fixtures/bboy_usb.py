"""FM-1 read-only USB-MIDI identity query (existing OTA command 0x11).

The identity handshake is documented by the pinned SLOOP firmware OTA module.
It does not request update mode, upload any sample, read private flash, erase,
or write storage. No other request type is implemented in this file.

The request is F0 + pack7([00 59 11 00 00 00 FF]) + F7.
Reply is an OTA identity response containing a 27-byte identity string.
This is the first safe host USB connectivity diagnostic, NOT sample transfer.
"""
from __future__ import annotations
import argparse
import dataclasses
import time
from typing import Optional

_ID_REQ=bytes((0x00,0x59,0x11,0x00,0x00,0x00,0xFF))


def pack7(data:bytes)->bytes:
    a=0;n=0;out=bytearray()
    for v in data:
        a |= v<<n;n+=8
        while n>=7:
            out.append(a&0x7f);a>>=7;n-=7
    if n:out.append(a&0x7f)
    return bytes(out)


def unpack7(data:bytes)->bytes:
    a=0;n=0;out=bytearray()
    for v in data:
        if v>127:raise ValueError('Non-7-bit SysEx payload')
        a |= v<<n;n+=7
        if n>=8:
            out.append(a&255);a>>=8;n-=8
    return bytes(out)


def identity_sysex_data()->tuple[int,...]:
    return tuple(pack7(_ID_REQ))


def parse_identity_reply(sysex_data:bytes)->str|None:
    """Return device identity only for valid OTA identity command 0x11 replies."""
    if not sysex_data or len(sysex_data)>80:return None
    try:raw=unpack7(sysex_data)
    except ValueError:return None
    if len(raw)<7 or raw[:3]!=b'\x00\x59\x11':return None
    length=raw[3]|raw[4]<<8|raw[5]<<16
    if length!=27 or len(raw)!=length+7:return None
    body=raw[6:6+length]
    if raw[-1]!=((~sum(body))&0xff):return None
    try:
        identity=body.split(b'\x00',1)[0].decode('ascii')
    except UnicodeDecodeError:return None
    # On the inherited boot/recovery stack this is an FM-1 product identifier;
    # don't accept a response from some unrelated MIDI instrument as a pass.
    if not identity.startswith('FM-1_') or len(identity)>27:return None
    return identity


@dataclasses.dataclass(frozen=True)
class MidiPorts:
    inputs:tuple[str,...]
    outputs:tuple[str,...]


def _mido():
    try:
        import mido
        # Force RtMidi backend; CoreMIDI works on Python 3.13 Apple Silicon.
        mido.set_backend('mido.backends.rtmidi')
        return mido
    except (ImportError,AttributeError) as e:
        raise RuntimeError('USB test needs MIDI libraries: python3.13 -m pip install --user mido python-rtmidi') from e


def list_ports()->MidiPorts:
    mido=_mido()
    return MidiPorts(tuple(mido.get_input_names()),tuple(mido.get_output_names()))


def likely_pair(ports:MidiPorts)->tuple[str,str]|None:
    """Only suggest matching unique FM-1/Felucca endpoints; never auto-send."""
    terms=('felucca','fm-1','fm1','b-boy','b_boy')
    ins=[x for x in ports.inputs if any(k in x.lower() for k in terms)]
    outs=[x for x in ports.outputs if any(k in x.lower() for k in terms)]
    return (ins[0],outs[0]) if len(ins)==len(outs)==1 else None


def probe_identity(input_name:str,output_name:str,timeout:float=3.0)->str:
    """Send *only* the existing read-only OTA identity query; no other commands."""
    if not input_name or not output_name:raise ValueError('Select MIDI input and output ports')
    if not 0.2<=timeout<=10.0:raise ValueError('Timeout must be 0.2–10 seconds')
    mido=_mido()
    with mido.open_input(input_name) as midi_in, mido.open_output(output_name) as midi_out:
        # Discard any queued messages from before the request so a stale
        # identity is never mistaken for a current response.
        tuple(midi_in.iter_pending())
        midi_out.send(mido.Message('sysex',data=identity_sysex_data()))
        deadline=time.monotonic()+timeout
        while time.monotonic()<deadline:
            for msg in midi_in.iter_pending():
                if msg.type=='sysex':
                    value=parse_identity_reply(bytes(msg.data))
                    if value:return value
            time.sleep(0.02)
    raise TimeoutError('No valid FM-1 identity reply. Check MIDI ports, USB connection and firmware identity service.')


def main():
    parser=argparse.ArgumentParser(description='B-Boy FM-1 safe identity-only MIDI diagnostic')
    parser.add_argument('--list',action='store_true',help='List CoreMIDI inputs/outputs, send nothing')
    parser.add_argument('--input',help='Selected MIDI input endpoint')
    parser.add_argument('--output',help='Selected MIDI output endpoint')
    parser.add_argument('--probe',action='store_true',help='Send one harmless device-identity request (requires both ports)')
    args=parser.parse_args()
    ports=list_ports()
    if args.list or not args.probe:
        print('Inputs:',*['  '+x for x in ports.inputs],sep='\n')
        print('Outputs:',*['  '+x for x in ports.outputs],sep='\n')
        pair=likely_pair(ports)
        if pair:print('Suggested:',pair)
        if not args.probe:return
    if not args.input or not args.output:
        parser.error('--probe requires explicit --input and --output')
    print('Read-only FM-1 identity:',probe_identity(args.input,args.output))

if __name__=='__main__':main()

@dataclasses.dataclass(frozen=True)
class IdentityStability:
    """Read-only identity round-trips; this is NOT USB data throughput."""
    identity: str | None
    passes: int
    requested: int
    roundtrip_ms: tuple[float,...]
    errors: tuple[str,...]


def probe_identity_stability(input_name:str,output_name:str,rounds:int=3,timeout:float=3.0)->IdentityStability:
    """Perform a few identity-only queries, no OTA, storage or sample commands.

    Each request opens/closes the CoreMIDI endpoint using the already-proven
    identity API. This verifies repeated host responses but does not measure
    packet throughput, performance during audio, or flash-map accessibility.
    """
    if not 1<=rounds<=5:raise ValueError('1–5 identity rounds allowed')
    if not 0.2<=timeout<=5.0:raise ValueError('Timeout must be 0.2–5 seconds')
    times=[];failures=[];expected=None
    for i in range(rounds):
        start=time.monotonic()
        try:
            got=probe_identity(input_name,output_name,timeout=timeout)
            if expected is not None and got!=expected:
                failures.append(f'Round {i+1}: identity changed from {expected} to {got}')
            else:
                expected=got
                times.append(round((time.monotonic()-start)*1000,1))
        except (TimeoutError,RuntimeError,OSError,ValueError) as e:
            failures.append(f'Round {i+1}: {e}')
        if i+1<rounds:time.sleep(0.20)
    return IdentityStability(expected,len(times),rounds,tuple(times),tuple(failures))
