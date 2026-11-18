"""B170 0x06 device-authorised restore: PURE host packet codec, no I/O.

IMPORTANT: this is a review-only counterpart to the hardware C receiver,
not an activated full Companion 1.3.12 Restore button. The installed
FM821 / Companion 1.3.11 DO NOT support the B170 capability and always
require the original physical HOME+SELECT per BEGIN.

All future transfers still need a genuine device identity read, a
verified before-restore backup, one physical hardware ARM, genuine
bank/NOR acknowledgments and full physical readback after each item.
This module cannot authenticate or authorise hardware on its own.
"""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
from typing import Sequence
import zlib

PFX=bytes((0x7d,0x42,0x42,0x06))
SERVICE03=0x03
SERVICE04=0x04
SERVICE05=0x05
CAPS=0x40
START=0x41
ITEM=0x42
ARM=0x43
NEXT=0x44
ABORT=0x45
STATUS=0x46
ACCEPT=1
OK=0
MAX_ITEMS=20
ITEM_LEN=12
CURRENT_INSTALLED_FIRMWARE="FM-1_821"
CAPABILITY="B170_USB06_ONE_GESTURE_RESTORE_NATIVE"

class Stop(ValueError):
    pass

def need(ok,why):
    if not ok:raise Stop("STOP B170 USB06 RESTORE: "+why)

@dataclass(frozen=True)
class ItemSpec:
    service:int
    target:int
    begin_opcode:int
    begin_crc32:int
    after_crc32:int

    def wire(self):
        svc,slot,op=self.service,self.target,self.begin_opcode
        if svc==SERVICE03:
            need(slot in (0,1,2) and op in (0x21,0x29) and
                 self.begin_crc32==self.after_crc32,
                 "0x03 A/B/C only with original safe-ownership BEGIN")
        elif svc==SERVICE04:
            need(slot==0 and op==0x31 and
                 self.begin_crc32==self.after_crc32,
                 "0x04 verified DX7+Bass bank only")
        elif svc==SERVICE05:
            need(1<=slot<=16 and op==0x21 and
                 self.begin_crc32!=self.after_crc32,
                 "0x05 single changed 16-pad drum bank")
        else:
            raise Stop("unknown service; only the three existing NOR services allowed")
        for v in (self.begin_crc32,self.after_crc32):
            need(type(v) is int and 0<=v<=0xffffffff,
                 "original and after CRC32 must be unsigned 32-bit")
        return bytes((svc,slot,op,0))+self.begin_crc32.to_bytes(4,"little")+\
               self.after_crc32.to_bytes(4,"little")

def manifest(items:Sequence[ItemSpec]):
    need(type(items) in (tuple,list) and 1<=len(items)<=MAX_ITEMS,
         "one to twenty exact requested targets required")
    encoded=[];prev=None
    for item in items:
        need(type(item) is ItemSpec,"invalid manifest row")
        raw=item.wire()
        if prev is not None:
            need((prev.service,prev.target)<(item.service,item.target),
                 "plans must be strictly ordered without duplicate target")
            if prev.service==SERVICE05 and item.service==SERVICE05:
                need(item.begin_crc32==prev.after_crc32,
                     "next drum must use actual preceding whole BBD1 CRC")
        encoded.append(raw);prev=item
    raw=b"".join(encoded)
    return {
        "rows":tuple(encoded),
        "crc32":zlib.crc32(raw)&0xffffffff,
        "sha256":sha256(raw).hexdigest(),
        "count":len(encoded),
    }

def packet(op:int,nonce:int,*,slot:int=0,payload:bytes=b""):
    need(type(op) is int and op in (CAPS,START,ITEM,ARM,NEXT,ABORT,STATUS),
         "unrecognised 0x06 operation")
    need(type(nonce) is int and 1<=nonce<=16383,
         "session nonce must be 1..16383, not a host approval token")
    need(type(slot) is int and 0<=slot<=127,"invalid packet target")
    need(type(payload) is bytes and len(payload)<=12,
         "only 12 raw payload bytes allowed")
    if op==START:
        need(1<=slot<=MAX_ITEMS and len(payload)==4,
             "START needs count and immutable manifest CRC32")
    elif op==ITEM:
        need(slot<MAX_ITEMS and len(payload)==ITEM_LEN,
             "ITEM needs sequential index and a 12-byte descriptor")
    elif op==NEXT:
        need(slot==0 and len(payload)==4,"NEXT needs expected verified after CRC32")
    else:
        need(slot==0 and not payload,"only START, ITEM, NEXT carry payload")
    body=bytearray(PFX+bytes((op,nonce&127,(nonce>>7)&127,slot,0,0,len(payload))))
    for b in payload:
        body.extend((b>>4,b&15))
    body.append((127-(sum(body)&127))&127)
    need(all(x<128 for x in body) and
         (sum(body)&127)==127 and len(body)==12+len(payload)*2,
         "7bit SysEx body/checksum invalid")
    return bytes(body)

def plan_packets(items:Sequence[ItemSpec],nonce:int):
    """Offline packets only: NO network/USB access and no ARM frame.

    ARM must be produced separately AFTER an operator explicitly
    confirms the exact source, physical backup and on-device HOME chord.
    The full live Companion handler is not implemented here.
    """
    m=manifest(items)
    return (packet(START,nonce,slot=m["count"],
                   payload=m["crc32"].to_bytes(4,"little")),)+tuple(
        packet(ITEM,nonce,slot=i,payload=row)
        for i,row in enumerate(m["rows"]))

@dataclass(frozen=True)
class Reply:
    op:int
    nonce:int
    phase:int
    index:int
    count:int
    status:int

def parse_reply(raw:bytes,*,expected_op:int,expected_nonce:int):
    need(type(raw) is bytes,"foreign USB06 reply type")
    if len(raw)==15 and raw[:1]==b"\xf0" and raw[-1:]==b"\xf7":
        body=raw[1:-1]
    else:body=raw
    need(len(body)==13 and body[:4]==PFX and body[4]==0x60 and
         all(b<128 for b in body) and (sum(body)&127)==127,
         "foreign/truncated/unchecksummed 0x06 response")
    op,nonce=body[5],body[6]|(body[7]<<7)
    need(op==expected_op and nonce==expected_nonce,
         "wrong/stale USB06 op or nonce; do not advance bank")
    need(body[8]<=7 and body[9]<=MAX_ITEMS and
         body[10]<=MAX_ITEMS and body[11]<=7,
         "invalid device lease status/index/count")
    return Reply(op,nonce,body[8],body[9],body[10],body[11])

def current_fm821_requires_each_home_select(*args,**kwargs):
    """Live FM821 cannot be software-unlocked by fabricated capabilities."""
    return True
