"""Candidate negotiated packed read-only wire; no real device entrypoint."""
import bboy_beta183_drum_bulk_wire as old
import bboy_beta183_packed128_codec as codec

CAPS=0x28
READ=0x29

def packet(op,nonce,sector=0,index=0):
    old.need(type(op) is int and op in (CAPS,READ),"packed read-only opcode")
    body=bytearray(old.packet(old.CAPS if op==CAPS else old.READ128,
                              nonce,sector,index))
    body[4]=op
    body[-1]=old.checksum(body[:-1])
    return bytes(body)

def encode_reply(op,nonce,sector=0,index=0,payload=b"",status=None):
    packet(op,nonce,sector,index)
    if status is None:status=old.OK if op==CAPS else old.ACCEPT
    old.need(type(status) is int and 0<=status<128,"invalid status")
    success=(op==READ and status==old.ACCEPT)
    old.need(type(payload) is bytes and len(payload)==(128 if success else 0),
             "wrong packed payload length")
    body=bytearray(old.PREFIX+bytes((old.ACK,op,nonce&127,nonce>>7,
                                   sector,index&127,index>>7,status)))
    if success:body.extend(codec.pack(payload))
    body.append(old.checksum(body))
    return bytes(body)

def parse_reply(data,*,op,nonce,sector=0,index=0):
    packet(op,nonce,sector,index)
    raw=bytes(data)
    old.need(len(raw)>=13 and all(v<128 for v in raw),"invalid packed frame")
    old.need(old.belongs_to_session(raw,op=op,nonce=nonce,sector=sector,index=index),
             "wrong packed reply identity")
    old.need(sum(raw)&127==127,"packed checksum mismatch")
    old.need(raw[11]==(old.OK if op==CAPS else old.ACCEPT),"packed request refused")
    old.need(len(raw)==(13 if op==CAPS else 160),"wrong packed reply length")
    return b"" if op==CAPS else codec.unpack(raw[12:-1])
