"""Beta126 FM816 drum physical USB 0x05 codec and CRC-neutral sector planner.

A real device-side 0x05 engine exists in hardware/ac791n/project. This
module prepares the exact encrypted, address-whitelisted physical sectors
needed for ONE existing physical drum key. It sends NO MIDI by itself.

Warning: one-copy app.bin rewrites are NOT power-loss atomic. A valid final
JLFS checksum does not prove recoverability during an interrupted transfer.
"""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import struct
import zlib

PFX=b"\x7d\x42\x42\x05"
ACK=0x60
SIZE=229376
BASE=0x5A000
END=0x92000
SECTOR=4096
CHUNK=32
CAPS,BEGIN,SELECT,DATA,SEAL,VERIFY,ABORT,READ=range(0x20,0x28)
OK,ACCEPT,LOCKED,BUSY,ORDER,CRC,IO,INVALID,SESSION,VERIFIED=range(10)
COUNTS=(2,3,2,4,1,3,2,2,5,2,2,3,13,6,2,2)
VOICES=(7,6,4,3,2,5,1,0,8,9,10,11,12,13,14,15)

class DrumWireError(ValueError):
    pass

def require(v,why):
    if not v:raise DrumWireError(why)

def crc(raw:bytes)->int:
    return zlib.crc32(raw)&0xffffffff

def sha(raw:bytes)->str:
    return hashlib.sha256(raw).hexdigest()

def sector_for_voice(voice:int)->range:
    require(type(voice) is int and 0<=voice<16,"invalid internal voice")
    start=2+sum(COUNTS[:voice])
    return range(start,start+COUNTS[voice])

def allowed(key:int,sector:int)->bool:
    return (type(key) is int and 1<=key<=16 and
            type(sector) is int and 0<=sector<56 and
            (sector in (0,1) or sector in sector_for_voice(VOICES[key-1])))

def packet(op:int,nonce:int,slot:int=0,index:int=0,
           payload:bytes=b"")->bytes:
    require(type(nonce) is int and 1<=nonce<16384,"invalid 14-bit nonce")
    require(op in range(CAPS,READ+1),"unknown USB drum operation")
    require(type(slot) is int and 0<=slot<128,
            "invalid byte slot/key/sector")
    require(type(index) is int and 0<=index<128,
            "only 128 chunks per 4KiB physical sector")
    count={BEGIN:4,SELECT:8,DATA:32}.get(op,0)
    require(isinstance(payload,bytes) and len(payload)==count,
            "wrong 0x05 payload size")
    require(index==0 or op in (DATA,READ),"unexpected chunk index")
    body=bytearray(PFX+bytes((op,nonce&127,nonce>>7,
                              slot,index&127,index>>7,count)))
    for byte in payload:body.extend((byte>>4,byte&15))
    body.append((127-(sum(body)&127))&127)
    require(len(body)==12+2*count,"wrong packet size")
    return bytes(body)

def parse_reply(body:bytes,*,op:int,nonce:int,slot:int=0,
                index:int=0,with_data:bool=False)->tuple[int,bytes]:
    expected=77 if with_data else 13
    require(isinstance(body,bytes) and len(body)==expected and
            body[:5]==PFX+bytes((ACK,)) and all(x<=127 for x in body),
            "not a 0x05 reply")
    require((sum(body)&127)==127 and body[5]==op and
            body[6]==(nonce&127) and body[7]==(nonce>>7) and
            body[8]==slot and body[9]==index and body[10]==0,
            "wrong nonce/sector/index or checksum")
    status=body[11]
    require(status in range(10),"unknown 0x05 device status")
    if not with_data:return status,b""
    nibbles=body[12:76]
    require(len(nibbles)==64 and all(x<16 for x in nibbles),
            "invalid 4-bit readback payload")
    return status,bytes((nibbles[2*i]<<4)|nibbles[2*i+1]
                        for i in range(32))

@dataclass(frozen=True)
class SectorChange:
    index:int
    old:bytes
    new:bytes
    @property
    def address(self)->int:return BASE+self.index*SECTOR
    @property
    def expected_old_crc(self)->int:return crc(self.old)
    @property
    def expected_new_crc(self)->int:return crc(self.new)

@dataclass(frozen=True)
class DrumTransition:
    key:int
    old_bank:bytes
    new_bank:bytes
    modified:tuple[SectorChange,...]
    proof:dict

    def upload_frames(self,nonce:int):
        """Yield frames only: authorisation/USB send is intentionally separate."""
        yield packet(CAPS,nonce)
        yield packet(BEGIN,nonce,slot=self.key,
                     payload=struct.pack("<I",crc(self.old_bank)))
        for sector in self.modified:
            yield packet(SELECT,nonce,slot=sector.index,
                         payload=struct.pack("<II",sector.expected_old_crc,
                                             sector.expected_new_crc))
            for i in range(128):
                yield packet(DATA,nonce,slot=sector.index,index=i,
                             payload=sector.new[i*CHUNK:(i+1)*CHUNK])
            yield packet(SEAL,nonce,slot=sector.index)
        yield packet(VERIFY,nonce)

def build_transition(current_plain:bytes,target_kit,key:int):
    """Build from fully decrypted FM816 0x93000 physical JLFS flash image.

    Host recreates exact target ciphertext, not plaintext pages. All
    old/new sectors are fixed in an immutable transfer plan, with audio
    first and two metadata sectors LAST; other drum bytes must not change.
    """
    import sys
    from pathlib import Path
    root=Path(__file__).resolve().parents[1]
    sys.path[:0]=[str(root/"scripts"),str(root/"companion")]
    import beta125_crc_neutral_drum as neutral
    import stageaz_fwsc as fw
    import bboy_beta124_drum_bank as drum
    require(isinstance(current_plain,bytes) and len(current_plain)==fw.FLASH,
            "exact decrypted 0x93000-byte reviewed firmware required")
    require(type(key) is int and 1<=key<=16,"physical pad must be 1–16")
    require(isinstance(target_kit,drum.Kit),"verified .bbdk Kit required")
    app=current_plain[neutral.APP:neutral.APP_END]
    fresh,proof=neutral.make_crc_neutral(app,target_kit,key)
    new_plain=current_plain[:neutral.APP]+fresh+current_plain[neutral.APP_END:]
    old_enc=fw.encrypt_flash(current_plain)
    new_enc=fw.encrypt_flash(new_plain)
    changes=[]
    for i in range(56):
        addr=BASE+i*SECTOR
        a=old_enc[addr:addr+SECTOR]
        b=new_enc[addr:addr+SECTOR]
        if a!=b:
            require(allowed(key,i),"transaction modified a different voice")
            changes.append(SectorChange(i,a,b))
    ordered=tuple(sorted((x for x in changes if x.index>=2),
                         key=lambda x:x.index)+
                  [x for i in (0,1) for x in changes if x.index==i])
    require(len(changes)>=3 and len(ordered)==len(changes) and
            [x.index for x in ordered[-2:]]==[0,1] and
            any(x.index>=2 for x in ordered) and
            old_enc[:BASE]==new_enc[:BASE] and
            old_enc[END:]==new_enc[END:],
            "unexpected physical program area or missing BN25 compensation")
    old_bank=current_plain[BASE:END]
    new_bank=new_plain[BASE:END]
    neutral.inspect_compatible(old_bank)
    neutral.inspect_neutral(new_bank)
    require(crc(old_bank)!=crc(new_bank),"no actual drum replacement")
    return DrumTransition(key,old_bank,new_bank,ordered,proof)
