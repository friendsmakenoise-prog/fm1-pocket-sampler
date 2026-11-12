"""FM816 QUICK READ-ONLY PROFILE COMPARISON (no physical writes).

The previous Restore Profile preview double-reads ~29k 32-byte USB-MIDI
frames. For everyday lookups, the CURRENT BBD1/BN25 metadata already
includes length, rate, name and per-pad CRC32.

This quick check reads each A/B/C sample ONCE (no 2nd physical copy),
DX7+Bass ONCE, and ONLY the two drum metadata sectors ONCE, giving
approximately 7712 READ frames rather than 29248 for an all-present
profile. It checks the two hardware metadata sector CRCs/BN25 pairs,
the 16 pad geometries and the saved, independently fully verified
snapshot. A match is a fast content-fingerprint comparison, NOT a
full readback-verified physical backup.

Restore Profile does NOT call this module: it still double-reads
every audio byte and creates a fully validated before-write backup.
Future firmware-side bank hashes could provide a larger speedup.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import secrets
import struct

import bboy_beta130_restore_profile as existing
import bboy_beta129_profiles as profiles
import bboy_beta124_drum_bank as drums
import beta125_crc_neutral_drum as neutral
import bboy_beta126_drum_wire as wire

PASSES=1
HEADER_SECTORS=(0,1)
ONE_PASS_READ_FRAMES=3*2400+256+2*128
FULL_DOUBLE_READ_FRAMES=2*(3*2400+256+56*128)

class Stop(ValueError):pass
def need(ok,reason):
    if not ok:raise Stop("Quick Compare stopped: "+reason)

@dataclass(frozen=True)
class QuickResult:
    source:Path
    firmware_identity:str
    changed_samples:tuple[str,...]
    changed_dx7:bool
    changed_drums:tuple[int,...]
    drum_headers_valid:bool
    method:str="one USB read per A/B/C/DX7 bank; metadata-only drum CRC32"
    physically_double_read_verified:bool=False
    physical_writes:int=0

    @property
    def has_changes(self):
        return bool(self.changed_samples or self.changed_dx7 or self.changed_drums)

    def summary(self):
        if not self.has_changes:
            return ("No sound differences detected (quick read-only check). "
                    "Restore Profile always double-reads all physical data "
                    "before any write.")
        segments=[]
        if self.changed_samples:segments.append("Samples "+", ".join(self.changed_samples))
        if self.changed_dx7:segments.append("DX7 + Bass")
        if self.changed_drums:segments.append("Drums "+", ".join(
            "%02d"%k for k in self.changed_drums))
        return ("Differences detected: "+"; ".join(segments)+". "
                "These are fingerprint checks, not a verified write plan. "
                "Restore Profile performs full double-read preflight.")

def _decoded_meta_sector(raw:bytes,index:int)->bytes:
    need(type(raw) is bytes and len(raw)==wire.SECTOR,
         "incomplete physical drum header sector "+str(index))
    out=bytearray()
    for offset in range(0,wire.SECTOR,32):
        flash_addr=wire.BASE+index*wire.SECTOR+offset
        seed=profiles.fw.KEY^((flash_addr-0x4000)>>2)
        out.extend(profiles.fw.crypt(raw[offset:offset+32],seed))
    return bytes(out)

def _validate_headers(a,b):
    """Authenticity/consistency of metadata ONLY, not a full audio audit."""
    need(len(a)==len(b)==drums.SECTOR and a[:4]==drums.MAGIC,
         "physical drum metadata geometry missing")
    geometry=struct.unpack_from("<6I",a,0)
    expected=(0x31444242,1,16,drums.HEADER_SECTORS,
              sum(drums.CAPACITY)//drums.SECTOR,drums.TOTAL_BYTES)
    need(geometry==expected and
         struct.unpack_from("<6I",b,0)==expected,
         "physical 16-drum header geometry changed")
    have_bn25=(a[neutral.MARKER_OFFSET:neutral.MARKER_OFFSET+4]==neutral.MARKER,
               b[neutral.MARKER_OFFSET:neutral.MARKER_OFFSET+4]==neutral.MARKER)
    need(have_bn25==(True,True) or have_bn25==(False,False),
         "one of two drum BN25 markers missing")
    if have_bn25[0]:
        need(all(a[i]==b[i] for i in range(drums.SECTOR)
                 if i not in range(28,36)),
             "BN25 redundant drum metadata disagree")
    else:
        need(a==b,"legacy redundant drum header copies disagree")
    for idx,m in enumerate((a,b)):
        need(drums.crc(m[:28]+m[32:])==
             struct.unpack_from("<I",m,28)[0],
             "physical drum header %d CRC32 invalid"%idx)
    result=[]
    pos=drums.HEADER_BYTES
    for voice in range(16):
        record=struct.unpack_from(drums.HEADER_RECORD,a,64+voice*40)
        index,base,capacity,used,rate,crc32,name=record
        need(index==voice and base==pos and capacity==drums.CAPACITY[voice] and
             0<used<=capacity and rate==drums.RATES[voice] and
             name.rstrip(b"\0").isascii(),
             "drum metadata voice %d has invalid size, rate or identity"%voice)
        result.append((used,rate,crc32,name.rstrip(b"\0")))
        pos+=capacity
    need(pos==drums.TOTAL_BYTES,"physical drum header length drift")
    return tuple(result)

def compare_headers(saved_bank:bytes,physical_headers:tuple[bytes,bytes]):
    """Return CHANGED PHYSICAL PAD IDs using verified original CRC fields.

    Metadata CRC32 is a change detector, NOT a cryptographic checksum
    of all current 16 sounds and not evidence of recovery-safe writes.
    """
    need(type(saved_bank) is bytes and len(saved_bank)==wire.SIZE,
         "saved BBD1 bank must be an independently verified full archive")
    saved=_validate_headers(saved_bank[:drums.SECTOR],
                            saved_bank[drums.SECTOR:drums.HEADER_BYTES])
    live=_validate_headers(*physical_headers)
    return tuple(key for key,voice in enumerate(drums.KEY_TO_VOICE,1)
                 if saved[voice]!=live[voice])

def quick_compare_connected(folder,port,progress=None):
    """Physical READ only: one-pass samples/synth + two drum metadata sectors."""
    source,_=existing._verified_snapshot(folder)
    need(type(port) is str and bool(port.strip()),"select the connected FM-1 port")
    usb=profiles.usb
    ports=usb.list_ports()
    need(port in ports.inputs and port in ports.outputs,
         "chosen MIDI port is not available for input and output")
    identity=usb.probe_identity(port,port,timeout=4.0)
    need(identity==profiles.IDENTITY,
         "this quick reader is only for installed FM-1_816")
    # Never trust a selected source without full independent original
    # file SHA, actual raw encrypted drum parity and 16-pad validation.
    saved={slot:(source/(slot+".ulaw")).read_bytes() for slot in "ABC"}
    synth=(source/"dx7_bass_bank.bin").read_bytes()
    saved_bank=(source/"drums.bbd1").read_bytes()
    if progress:progress("Reading A/B/C (one pass)",0,5)
    changes=[]
    with usb._mido().open_input(port) as rx,usb._mido().open_output(port) as tx:
        codec,_=profiles.abc.modules()
        need(codec.PFX==b"\x7d\x42\x42\x03" and codec.BYTES==76800,
             "A/B/C USB service changed")
        for number,slot in enumerate("ABC",1):
            actual=profiles.abc._read(rx,tx,usb._mido(),codec,slot)
            need(actual is None or len(actual)==76800,
                 "incomplete physical A/B/C slot "+slot)
            if actual!=saved[slot]:changes.append(slot)
            if progress:progress("Comparing Sample "+slot,number,5)
        dx_codec,_=profiles.dx7._wire_and_usb()
        need(dx_codec.PFX==b"\x7d\x42\x42\x04" and dx_codec.SIZE==8192,
             "DX7+Bass USB service changed")
        actual_dx=profiles.dx7._read_bank(rx,tx,usb._mido(),dx_codec)
        if actual_dx is not None:
            result=profiles.bass.inspect_bank(actual_dx,require_bass=True)
            need(result["dx7_voices"]==50 and result["bass_voices"]==10,
                 "on-device DX7+Bass format invalid")
        changed_dx=actual_dx!=synth
        if progress:progress("Comparing DX7 + Bass",4,5)
        nonce=secrets.randbelow(16383)+1
        status,_=profiles.drum._exchange(rx,tx,usb._mido(),wire.CAPS,nonce)
        need(status==wire.OK,"FM816 drum read-only CAPS refused")
        physical=[]
        for idx in HEADER_SECTORS:
            raw=profiles.drum._read_sector(rx,tx,usb._mido(),idx,nonce)
            physical.append(_decoded_meta_sector(raw,idx))
        changed_drums=compare_headers(saved_bank,tuple(physical))
    if progress:progress("Quick comparison complete",5,5)
    return QuickResult(source,identity,tuple(changes),changed_dx,
                       changed_drums,True)
