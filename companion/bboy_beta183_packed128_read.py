"""Injected offline transport only; never opens a MIDI port or writes NOR.

Abort on any matching corrupt ACK or timeout; a partial USB send may
leave the host parser mid-frame, so no blind retries or fallback.
"""
import secrets
import time
import bboy_beta183_drum_bulk_read as base
import bboy_beta183_drum_bulk_wire as old
import bboy_beta183_packed128_wire as wire

def exchange(rx,tx,mido,op,nonce,sector=0,index=0,*,monotonic=None,sleep=None):
    monotonic=monotonic or time.monotonic
    sleep=sleep or time.sleep
    req=wire.packet(op,nonce,sector,index)
    tuple(rx.iter_pending())
    tx.send(mido.Message("sysex",data=req))
    deadline=monotonic()+4.
    while monotonic()<deadline:
        for msg in rx.iter_pending():
            if getattr(msg,"type",None)!="sysex":continue
            raw=bytes(msg.data)
            if not old.belongs_to_session(raw,op=op,nonce=nonce,
                                          sector=sector,index=index):continue
            try:return wire.parse_reply(raw,op=op,nonce=nonce,sector=sector,index=index)
            except ValueError as exc:raise base.Stop("invalid packed ACK: "+str(exc)) from exc
        sleep(.002)
    raise base.Stop("packed reply timeout: abort capture; no automatic retry")

def capture_with_virtual_transport(rx,tx,mido):
    nonce=secrets.randbelow(16383)+1
    exchange(rx,tx,mido,wire.CAPS,nonce)
    reads=0
    def read_sector(sector):
        nonlocal reads
        blocks=[]
        for index in range(32):
            blocks.append(exchange(rx,tx,mido,wire.READ,nonce,sector,index))
            reads+=1
        return b"".join(blocks)
    result=base.capture_two_passes(read_sector)
    base.need(reads==3584,"incomplete packed read")
    result["packed_profile"]={"reads":reads,"raw_bytes":reads*128,
        "framed_reply_bytes":162,"native_delivery_proven":False}
    return result
