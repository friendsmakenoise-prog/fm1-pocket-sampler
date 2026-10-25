"""Beta 8.9.2 OFFLINE ONLY: guarded two-copy project journal prototype.

No USB, MIDI, hardware flash APIs, firmware builder, or physical I/O. All
operations modify a synthetic 16 KiB Python bytearray only. No storage rights
are implied by these exercises.
"""
from __future__ import annotations
import binascii
import hashlib
import struct
from dataclasses import dataclass

SECTOR=4096
PAGE=256
SLOT=8192
GAP=2*SLOT
HEADER=64
FIRST_CAP=SECTOR-PAGE-HEADER
SECOND_CAP=SECTOR-PAGE
CAP=FIRST_CAP+SECOND_CAP # 7616
MAGIC=b'BBJ2'
COMMIT=b'DONE'
RECORD_MAGIC=b'BBP1'
BANK_HEX='98ca2c82ba5af4e4e2d2367a649a52fb511fc61951990087baea1b05448bba62'

class Stop(ValueError):pass

def crc(data:bytes)->int:return binascii.crc32(data)&0xFFFFFFFF

def validate_bbp1(data:bytes, expected_bank:bytes|None=None):
    if not (56 <= len(data) <= CAP) or data[:4]!=RECORD_MAGIC:
        raise Stop('Invalid or oversized BBP1 record')
    ver,hdr,size,gen,checksum=struct.unpack_from('<HHIII',data,4)
    if (ver,hdr,size)!=(1,56,len(data)) or struct.unpack_from('<H',data,54)[0]!=0:
        raise Stop('Unexpected BBP1 format/length/flags')
    temp=bytearray(data);temp[16:20]=b'\x00'*4
    if crc(temp)!=checksum:raise Stop('BBP1 CRC invalid')
    bank=data[20:52]
    if expected_bank is not None and bank!=expected_bank:raise Stop('Sample-bank mismatch')
    count=struct.unpack_from('<H',data,52)[0]
    if count not in (7,8):raise Stop('Expected 7 or 8 sections')
    sections={};at=56
    for target in range(1,count+1):
        if at+4>len(data):raise Stop('Truncated section header')
        tag,size=struct.unpack_from('<HH',data,at);at+=4
        if tag!=target or size==0 or at+size>len(data):
            raise Stop('Section order/size invalid')
        sections[tag]=data[at:at+size];at+=size
    if at!=len(data):raise Stop('Trailing bytes in BBP1')
    if len(sections[5]) not in (36,78):
        raise Stop('Unknown mixer/FX layout')
    if len(sections[5])==78:
        v=sections[5][36:]
        def signed(x):return x-256 if x>127 else x
        if any(not -100<=signed(x)<=100 for x in v[:6]+v[38:42]) or \
            any(x>100 for x in v[6:30]) or v[30]>5 or v[31]>78 or \
            v[32]>100 or v[33]>100 or v[34]>=16 or v[35]>250 or \
            not 40<=v[36]<=250 or v[37]>1:
            raise Stop('FM-1_783 FX control bounds invalid')
    if count==8:
        arp=sections[8]
        if len(arp)<12 or arp[0]!=1:
            raise Stop('ARP section header invalid')
        fm,bass=struct.unpack_from('<HH',arp,1)
        if fm>256 or bass>256 or len(arp)!=12+5*fm+4*bass or arp[5]>6:
            raise Stop('ARP section size/count invalid')
    return {'generation':gen,'bank':bank,'record_bytes':len(data),
            'mixer_bytes':len(sections[5]),'sections':count}

def make_bbp1(generation:int, mixer_len:int=78, total:int=4500,bank:bytes=bytes.fromhex(BANK_HEX)):
    """Valid synthetic records; deliberately not musical fixtures."""
    if mixer_len not in (36,78) or not 56<=total<=CAP or len(bank)!=32:
        raise Stop('Synthetic fixture arguments invalid')
    count=8;reserved=56+count*4+7+mixer_len+11
    if total<reserved:raise Stop('Not enough room for fixture')
    lengths=[total-reserved+1,1,1,1,mixer_len,1,1,12]
    if lengths[0]>65535:raise Stop('Section too large')
    out=bytearray(56)
    out[:4]=RECORD_MAGIC
    struct.pack_into('<HHIII',out,4,1,56,total,generation&0xFFFFFFFF,0)
    out[20:52]=bank
    struct.pack_into('<H',out,52,count)
    for tag,size in enumerate(lengths,1):
        out+=struct.pack('<HH',tag,size)
        if tag==5 and mixer_len==78:
            fx=bytes([0]*6+[60]*24+[2,32,62,0,0,10,120,0]+[0]*4)
            out+=bytes(size-42)+fx
        elif tag==8:out+=bytes([1])+bytes(11)
        else:out+=bytes((tag*11+i*13)%256 for i in range(size))
    if len(out)!=total:raise Stop('Internal fixture size error')
    struct.pack_into('<I',out,16,crc(out))
    validate_bbp1(bytes(out),bank)
    return bytes(out)

def record_data_offset(index:int)->int:
    if not 0<=index<CAP:raise Stop('Record offset past journal cap')
    if index<FIRST_CAP:return HEADER+index
    return SECTOR+index-FIRST_CAP

def guarded_offsets(slot_index:int):
    base=slot_index*SLOT
    return [base+SECTOR-PAGE,base+SLOT-PAGE]

@dataclass(frozen=True)
class Operation:
    kind:str
    offset:int
    data:bytes=b''

class SyntheticNor:
    """Strict 1->0 NOR flash *model*. Hardware transport intentionally absent."""
    def __init__(self):self.mem=bytearray(b'\xFF'*GAP)
    def copy(self):
        out=SyntheticNor();out.mem[:]=self.mem;return out
    def apply(self,op:Operation,n_bytes:int|None=None):
        if op.kind=='erase':
            if n_bytes is not None:raise Stop('Partial sector erase is undefined')
            if op.offset not in (0,SECTOR,SLOT,SLOT+SECTOR):
                raise Stop('Erase outside approved MODEL sectors')
            self.mem[op.offset:op.offset+SECTOR]=b'\xFF'*SECTOR
        elif op.kind=='program':
            data=op.data if n_bytes is None else op.data[:n_bytes]
            if not data:return
            if len(data)>PAGE or op.offset<0 or op.offset+len(data)>GAP or \
                op.offset//PAGE!=(op.offset+len(data)-1)//PAGE:
                raise Stop('NOR page/bounds violation')
            # Guards MUST never be targeted, including partial-page writes.
            for begin in [x for slot in (0,1) for x in guarded_offsets(slot)]:
                if op.offset<begin+PAGE and begin<op.offset+len(data):
                    raise Stop('Writes to OTA scan guard page blocked')
            for i,new in enumerate(data):
                if self.mem[op.offset+i]&new!=new:raise Stop('NOR 0->1 write blocked')
            for i,new in enumerate(data):self.mem[op.offset+i]&=new
        elif op.kind=='verify':
            if n_bytes is not None:raise Stop('Partial verification not supported')
            if bytes(self.mem[op.offset:op.offset+len(op.data)])!=op.data:
                raise Stop('Readback verification failed: abort before commit')
        else:raise Stop('Unknown operation')

def _split_program(offset:int,data:bytes):
    while data:
        span=min(len(data),PAGE-offset%PAGE)
        yield Operation('program',offset,data[:span]);offset+=span;data=data[span:]

def make_save_ops(slot_index:int, record:bytes,bank:bytes|None=None):
    """Returns proposed NOR operations (synthetic ONLY), commit last.

    Importantly the preexisting journal slot is NEVER a target. A caller must
    inspect the currently valid slot and choose the other one.
    """
    if slot_index not in (0,1):raise Stop('Slot outside proposed journal')
    info=validate_bbp1(record,bank)
    base=slot_index*SLOT
    ops=[Operation('erase',base),Operation('erase',base+SECTOR)]
    # Program data first, split at real 256-byte page boundaries and at the
    # first-sector guard window. There is no cross-guard write.
    for start,n in ((0,min(len(record),FIRST_CAP)),
                    (FIRST_CAP,max(0,len(record)-FIRST_CAP))):
        if not n:continue
        phys=base+record_data_offset(start)
        ops+=list(_split_program(phys,record[start:start+n]))
    meta=bytearray(b'\xFF'*HEADER)
    meta[:4]=MAGIC
    struct.pack_into('<III',meta,4,len(record),info['generation'],crc(record))
    struct.pack_into('<I',meta,16,crc(meta[:16]))
    meta[20:52]=info['bank']
    ops.append(Operation('program',base,bytes(meta[:60])))
    # Confirm all serialized bytes, including the metadata header, BEFORE
    # the final irreversible commit marker. All reads are synthetic.
    ops += [Operation('verify',op.offset,op.data) for op in ops if op.kind=='program']
    ops.append(Operation('program',base+60,COMMIT)) # NEVER write this before readback verification in a future real driver.
    return ops

def validate_slot(nor:SyntheticNor,slot_index:int,bank:bytes):
    base=slot_index*SLOT;view=nor.mem[base:base+SLOT]
    if view[:4]!=MAGIC or view[60:64]!=COMMIT:return None
    if any(view[start-base:start-base+PAGE]!=b'\xFF'*PAGE for start in guarded_offsets(slot_index)):
        return None
    try:
        size,gen,check=struct.unpack_from('<III',view,4)
        if not 56<=size<=CAP or struct.unpack_from('<I',view,16)[0]!=crc(view[:16]):return None
        if view[20:52]!=bank or view[52:60]!=b'\xFF'*8:return None
        data=bytes(view[record_data_offset(i)] for i in range(size))
        if crc(data)!=check or validate_bbp1(data,bank)['generation']!=gen:return None
        if any(view[record_data_offset(i)]!=255 for i in range(size,CAP)):return None
        return gen,data
    except (Stop,IndexError,struct.error):return None

def latest(nor:SyntheticNor,bank:bytes):
    a=validate_slot(nor,0,bank);b=validate_slot(nor,1,bank)
    if a is None and b is None:return None
    if a is None:return (1,b)
    if b is None:return (0,a)
    diff=(b[0]-a[0])&0xFFFFFFFF
    return (1,b) if 0<diff<0x80000000 else (0,a)

def assert_guards(nor:SyntheticNor):
    for s in (0,1):
        for off in guarded_offsets(s):
            assert nor.mem[off:off+PAGE]==b'\xFF'*PAGE
