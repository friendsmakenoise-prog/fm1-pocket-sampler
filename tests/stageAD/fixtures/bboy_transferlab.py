"""Stage AB: full 76,800-byte BBX1 Sample A OFFLINE transfer rehearsal.

No MIDI import, no real transport, no flash calls. The memory-only receiver
is a specification exerciser, not a substitute for future hardware validation.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import hashlib
import zlib
import bboy_assetproto as proto

@dataclass(frozen=True)
class Rehearsal:
    slot: str
    size: int
    frames: int
    crc32: str
    sha256: str
    wire_bytes: int

class Receiver:
    def __init__(self):
        self.nonce=None;self.slot=None;self.crc=None;self.sha=None
        self.offset=0;self.verified=False;self.activated=False
        self.buf=bytearray()
    def accept(self,raw:bytes):
        op,nonce,slot,index,payload=proto.parse_packet(raw)
        if op==proto.OP_BEGIN:
            if self.nonce is not None:raise ValueError('BEGIN while session active')
            ln,crc,sha,rate,codec=proto.inspect_begin_header(payload)
            if index or ln!=proto.SLOT_SIZE:raise ValueError('Bad begin sequence')
            self.nonce,self.slot,self.crc,self.sha=nonce,slot,crc,sha
            return
        if self.nonce is None or nonce!=self.nonce or slot!=self.slot:
            raise ValueError('Stale or foreign session')
        if op==proto.OP_DATA:
            if self.verified or index!=self.offset//proto.CHUNK or not payload:
                raise ValueError('Out of order, duplicate or late chunk')
            if self.offset+len(payload)>proto.SLOT_SIZE:raise ValueError('Payload exceeds slot')
            self.buf.extend(payload);self.offset+=len(payload)
            return
        if op==proto.OP_ABORT:
            self.nonce=None;self.buf.clear();return
        if op==proto.OP_VERIFY:
            if len(self.buf)!=proto.SLOT_SIZE or zlib.crc32(self.buf)!=self.crc or hashlib.sha256(self.buf).digest()[:16]!=self.sha:
                raise ValueError('VERIFY mismatch or incomplete transfer')
            self.verified=True;return
        if op==proto.OP_ACTIVATE:
            if not self.verified:raise ValueError('Unverified transfer cannot activate')
            self.activated=True;return
        raise ValueError('Unsupported receiver operation')

def rehearse(folder:Path,slot:str='A',nonce:int=1037)->Rehearsal:
    if slot!='A':raise ValueError('Stage AB is Sample A only')
    info=proto.staged_manifest(Path(folder))
    if info['slots']['A'] is None:
        raise ValueError('Prepare Sample A in Companion before rehearsing')
    audio=(Path(folder)/'A.ulaw').read_bytes()
    plan=proto.plan_slot('A',audio,nonce)
    receiver=Receiver();size=0
    for packet in (plan['begin_packet'],*plan['packets'],plan['verify_packet'],plan['activate_packet']):
        receiver.accept(packet);size+=len(packet)+2  # F0/F7 framing
    if not receiver.activated or bytes(receiver.buf)!=audio:raise AssertionError('Rehearsal did not reconstruct audio')
    return Rehearsal(slot,len(audio),plan['chunks'],plan['crc32'],plan['sha256'],size)
