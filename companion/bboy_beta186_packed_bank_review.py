"""B186 virtual A/B/C and DX7+Bass packed read sessions; no MIDI port opening."""
import secrets
import time
import bboy_beta183_drum_bulk_wire as old
import bboy_beta183_packed128_codec as codec
import bboy_beta185_packed_capture_review as drums

CAPS,OPEN,READ,END=0x2a,0x2b,0x2c,0x2d
VERIFIED=9
COUNTS=(600,600,600,64)
def packet(op,nonce,bank=0,index=0):
    old.need(type(op) is int and op in (CAPS,OPEN,READ,END),"B186 read-only op")
    old.need(type(nonce) is int and 1<=nonce<16384,"nonce")
    old.need(type(bank) is int and type(index) is int and
             (bank==index==0 if op==CAPS else
              0<=bank<4 and (0<=index<COUNTS[bank] if op==READ else index==0)),
             "B186 bank/index")
    body=old.PREFIX+bytes((op,nonce&127,nonce>>7,bank,index&127,index>>7,0))
    return body+bytes((old.checksum(body),))
def status_for(op):return {CAPS:old.OK,OPEN:old.ACCEPT,READ:old.ACCEPT,END:VERIFIED}[op]
def encode_reply(op,nonce,bank=0,index=0,data=b"",status=None):
    packet(op,nonce,bank,index)
    status=status_for(op) if status is None else status
    old.need(type(status) is int and 0<=status<128 and type(data) is bytes and
             len(data)==(128 if op==READ and status==old.ACCEPT else 0),"reply data")
    body=old.PREFIX+bytes((old.ACK,op,nonce&127,nonce>>7,bank,index&127,index>>7,status))
    if data:body+=codec.pack(data)
    return body+bytes((old.checksum(body),))
def parse_reply(data,op,nonce,bank=0,index=0):
    packet(op,nonce,bank,index)
    raw=bytes(data)
    old.need(old.belongs_to_session(raw,op=op,nonce=nonce,sector=bank,index=index)
             and len(raw)>=13 and all(x<128 for x in raw)
             and sum(raw)&127==127,"malformed B186 reply")
    old.need(raw[11]==status_for(op),"B186 read refused")
    old.need(len(raw)==(160 if op==READ else 13),"wrong B186 reply length")
    return codec.unpack(raw[12:-1]) if op==READ else b""
def exchange(rx,tx,mido,op,nonce,bank=0,index=0,*,monotonic=None,sleep=None):
    monotonic=monotonic or time.monotonic;sleep=sleep or time.sleep
    req=packet(op,nonce,bank,index)
    tuple(rx.iter_pending());tx.send(mido.Message("sysex",data=req))
    deadline=monotonic()+4.
    while monotonic()<deadline:
        for msg in rx.iter_pending():
            if getattr(msg,"type",None)!="sysex":continue
            raw=bytes(msg.data)
            if old.belongs_to_session(raw,op=op,nonce=nonce,sector=bank,index=index):
                return parse_reply(raw,op,nonce,bank,index)
        sleep(.002)
    raise RuntimeError("B186 packed timeout; abort, no retry/fallback")
def capture_review(rx,tx,mido,progress=None):
    """All sound banks packed; use the original double-read archive validator."""
    nonce=secrets.randbelow(16383)+1
    exchange(rx,tx,mido,CAPS,nonce)
    count=0
    def bank(which):
        nonlocal count
        token=secrets.randbelow(16383)+1
        exchange(rx,tx,mido,OPEN,token,which)
        parts=[]
        for index in range(COUNTS[which]):
            parts.append(exchange(rx,tx,mido,READ,token,which,index));count+=1
        exchange(rx,tx,mido,END,token,which)
        return b"".join(parts)
    data=drums.capture_review(rx,tx,mido,lambda slot:bank("ABC".index(slot)),
                             lambda:bank(3),progress)
    old.need(count==3728,"incomplete ABC/DX7 double read")
    data["packed_all_bank_review"]={"sample_synth_replies":count,"drum_replies":3584,
        "total_data_replies":7312,"legacy_data_replies":29248,
        "physical_speedup_measured":False,"native_delivery_proven":False}
    return data
