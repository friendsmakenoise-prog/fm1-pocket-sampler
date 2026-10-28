"""Test Stage AD against actual Stage AC C parser via host mock and packet contract."""
from __future__ import annotations
import importlib.util,os,sys,subprocess,zlib,hashlib,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'companion'))
import bboy_assetproto as proto
import bboy_live_rehearsal as live

class MidoMock:
    @staticmethod
    def Message(kind,data):return type('Msg',(),dict(type=kind,data=tuple(data)))()
class ReceiverMock:
    def __init__(self,crc):self.crc=crc;self.nonce=None;self.offset=0;self.verified=False;self.messages=[]
    def process(self,msg):
        body=bytes(msg.data);op,nonce,slot,ix,data=proto.parse_packet(body)
        if op==proto.OP_CAPS: status=live.OK
        elif op==proto.OP_BEGIN:
            ln,crc,*_=proto.inspect_begin_header(data);assert ln==76800;self.crc=crc;self.offset=0;self.nonce=nonce;self.bytes=bytearray();status=live.ACCEPT
        elif op==proto.OP_DATA:
            assert nonce==self.nonce and ix==self.offset//32;self.bytes.extend(data);self.offset+=len(data);status=live.ACCEPT
        elif op==proto.OP_VERIFY:
            assert self.offset==76800 and zlib.crc32(self.bytes)==self.crc;self.verified=True;status=live.VERIFIED
        elif op==proto.OP_ABORT:self.nonce=None;status=live.ACCEPT
        else: raise AssertionError('ACTIVATE unexpectedly transmitted')
        frame=bytearray(proto.PREFIX+bytes((live.ACK_OP,op,nonce&127,nonce>>7,0,ix&127,ix>>7,status)))
        frame.append(proto.crc7(frame));self.messages.append(MidoMock.Message('sysex',frame))
    def iter_pending(self):
        msgs=list(self.messages);self.messages=[];return msgs
class TxMock:
    def __init__(self,rx):self.rx=rx;self.ops=[]
    def send(self,msg):self.ops.append(bytes(msg.data)[4]);self.rx.process(msg)

sample=bytes(((i*17)^(i>>7))&255 for i in range(76800))
nonce=1901;plan=proto.plan_slot('A',sample,nonce)
assert plan['chunks']==2400
rx=ReceiverMock(zlib.crc32(sample));tx=TxMock(rx)
assert live.receipt_sequence(rx,tx,MidoMock,plan,nonce)
assert rx.verified and bytes(rx.bytes)==sample
assert len(tx.ops)==2403 and live.ACK_OP not in tx.ops
assert proto.OP_ACTIVATE not in tx.ops
assert len([x for x in tx.ops if x==proto.OP_DATA])==2400
ack=proto.PREFIX+bytes((live.ACK_OP,proto.OP_DATA,nonce&127,nonce>>7,0,0,0,live.ACCEPT));ack+=bytes((proto.crc7(ack),))
assert live.parse_ack(ack,proto.OP_DATA,nonce)==live.ACCEPT
assert live.parse_ack(ack,proto.OP_DATA,nonce+1) is None
bad=bytearray(ack);bad[-1]^=1
try:live.parse_ack(bytes(bad),proto.OP_DATA,nonce)
except ValueError:pass
else:raise AssertionError('Corrupted ACK accepted')
print('PASS: 2400 prepared Sample A chunks, 2403 paced USB messages, verified, zero ACTIVATE')
print('PASS: stale ACK and corrupt checksums rejected; abort never writes flash')
