"""B185 full-bank capture integration for the B183 packed native candidate.

Injected endpoints only. No port opening, no connected-device entrypoint.
The installed FM821 does not support this protocol. This module is not
included in the production 1.3.18 installer. Identity allocation, native
delivery and recovery remain separate release gates.
"""
from __future__ import annotations
import secrets
import time
import bboy_beta179_fm821_readonly_backup as original
import bboy_beta183_packed128_read as packed
import bboy_beta183_packed128_wire as wire

def capture_review(rx,tx,mido,read_sample,read_dx7,progress=None):
    """Replace only the B179 drum-sector reader with negotiated packed READ128.

    The exact original full capture validator still reads A/B/C, DX7+Bass
    and each of 56 drum sectors twice. No retries/fallback after packed
    timeout or corruption. The callback readers are virtual/injected.
    """
    nonce=secrets.randbelow(16383)+1
    start=time.monotonic()
    packed.exchange(rx,tx,mido,wire.CAPS,nonce)
    acks=0
    drum_elapsed=0.
    def sector(index):
        nonlocal acks,drum_elapsed
        t=time.monotonic()
        result=bytearray()
        for block in range(32):
            part=packed.exchange(rx,tx,mido,wire.READ,nonce,index,block)
            original.need(len(part)==128,"short packed block")
            result.extend(part)
            acks+=1
        original.need(len(result)==4096,"short packed sector")
        drum_elapsed+=time.monotonic()-t
        return bytes(result)
    data=original.capture_from_readers(read_sample,read_dx7,sector,progress)
    original.need(acks==3584,"incomplete packed drum double-read")
    original.validate(data)
    data["packed_capture_review"]={
        "drum_read_acks":acks,
        "drum_payload_bytes":acks*128,
        "legacy_drum_read_acks":14336,
        "drum_read_roundtrip_reduction_percent":75,
        "framed_read_reply_bytes":162,
        "host_test_elapsed_seconds":round(time.monotonic()-start,3),
        "host_test_drum_seconds":round(drum_elapsed,3),
        "native_delivery_proven":False,
        "physical_speedup_measured":False,
        "firmware_install_approved":False,
        "read_only":True,
    }
    return data
