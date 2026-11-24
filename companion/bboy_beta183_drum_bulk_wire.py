"""B183 REVIEW ONLY — 128-byte BBD1 0x06 bulk READ wire codec.

New namespace intentionally isolates all existing 0x05 drum write+restore
operations. No device command except CAPS and READ128 is supported.
This module does not access USB/MIDI. Requires an independently linked
B183-enabled firmware; the owner's FM-1_821 does NOT support this wire.
"""
from __future__ import annotations

PREFIX=b"\x7d\x42\x42\x06"
ACK=0x60
CAPS=0x20
READ128=0x27
OK=0
ACCEPT=1
LOCKED=2
IO=6
INVALID=7
BLOCK=128
SECTORS=56
BLOCKS_PER_SECTOR=32
BANK_BYTES=SECTORS*4096
REQ=12
CAPS_RESP=13          # Mido SysEx data without F0/F7
READ_RESP=13+BLOCK*2  # 269 data bytes; 271 framed including F0/F7

class BulkWireError(ValueError):
    pass

def need(ok,msg):
    if not ok:raise BulkWireError("STOP B183 0x06 bulk READ: "+msg)

def checksum(data):
    return (127-(sum(data)&127))&127

def packet(op,nonce,sector=0,index=0):
    need(type(op) is int and op in (CAPS,READ128),
         "only read-only CAPS or READ128 is allowed")
    need(type(nonce) is int and 1<=nonce<16384,
         "invalid 14-bit nonce")
    need(type(sector) is int and type(index) is int and
         ((op==CAPS and sector==0 and index==0) or
          (op==READ128 and 0<=sector<SECTORS and
           0<=index<BLOCKS_PER_SECTOR)),
         "sector/index outside exact original BBD1 geometry")
    body=bytearray(PREFIX+bytes(
        (op,nonce&127,nonce>>7,sector,index&127,index>>7,0)))
    body.append(checksum(body))
    need(len(body)==REQ,"B183 request size drift")
    return bytes(body)

def parse_reply(data,*,op,nonce,sector=0,index=0):
    need(op in (CAPS,READ128) and type(nonce) is int and
         1<=nonce<16384,"invalid expected response")
    raw=bytes(data)
    want=CAPS_RESP if op==CAPS else READ_RESP
    need(len(raw)==want,"wrong response length")
    need(all(x<128 for x in raw),"SysEx response contains invalid byte")
    need(raw[:5]==PREFIX+bytes((ACK,)) and
         raw[5]==op and raw[6:8]==bytes((nonce&127,nonce>>7)) and
         raw[8]==sector and
         raw[9:11]==bytes((index&127,index>>7)),
         "response belongs to another session/sector/chunk")
    need((sum(raw)&127)==127,"incorrect response CRC7/checksum")
    status=raw[11]
    want_status=OK if op==CAPS else ACCEPT
    need(status==want_status,"firmware refused CAPS or READ128 (status "+
         str(status)+")")
    if op==CAPS:
        return b""
    nibbles=raw[12:-1]
    need(len(nibbles)==BLOCK*2 and all(x<16 for x in nibbles),
         "bad 128-byte payload nibble encoding")
    return bytes((nibbles[n]<<4)|nibbles[n+1]
                 for n in range(0,len(nibbles),2))

def belongs_to_session(data,*,op,nonce,sector=0,index=0):
    """Drop unrelated OLD sessions; matching corrupt ACK is never ignored."""
    raw=bytes(data)
    return bool(len(raw)>=11 and raw[:5]==PREFIX+bytes((ACK,)) and
                raw[5]==op and
                raw[6:8]==bytes((nonce&127,nonce>>7)) and
                raw[8]==sector and raw[9:11]==bytes((index&127,index>>7)))

def encode_reply(op,nonce,sector,index,payload=b"",status=None):
    """Synthetic native-FW ACK builder. NEVER part of device writer."""
    need(op in (CAPS,READ128),"not a read-only response opcode")
    need(type(payload) is bytes and len(payload)==(0 if op==CAPS else BLOCK),
         "response must contain full 128B or none")
    if status is None:status=OK if op==CAPS else ACCEPT
    need(type(status) is int and 0<=status<128,"invalid result status")
    body=bytearray(PREFIX+bytes(
        (ACK,op,nonce&127,nonce>>7,sector,index&127,index>>7,status)))
    for byte in payload:
        body.extend((byte>>4,byte&15))
    body.append(checksum(body))
    return bytes(body)
