"""Read-only host contract for Stage AW's BBX1 progress query."""
from pathlib import Path
import sys
R=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(R/'companion'))
from bboy_abc_readonly_status import *

checks=0
def ok(v):
    global checks
    assert v
    checks+=1

def fails(f):
    try:f()
    except ValueError:ok(True)
    else:raise AssertionError("Expected refusal")

def fake_reply(op,nonce,slot,mask,status=1):
    msg=bytearray([0xF0,0x7D,0x42,0x42,0x02,0x60,op,nonce&127,nonce>>7,slot,mask&127,mask>>7,status])
    msg.append(checksum7(msg[1:]));msg.append(0xF7)
    return bytes(msg)

nonce=678
for op in OPS:
    q=make_query(op,nonce)
    ok(len(q)==12 and q[:4]==PREFIX and sum(q)%128==127)
    rep=parse_reply(fake_reply(op,nonce,0,1),nonce=nonce,op=op)
    ok(rep.nonce==nonce and rep.opcode==op)
    fails(lambda:parse_reply(fake_reply(op,nonce+1,0,1),nonce=nonce,op=op))
    fails(lambda:parse_reply(fake_reply(op,nonce,0,1),nonce=nonce,op=QUERY_A if op!=QUERY_A else QUERY_ABC))
    corrupt=bytearray(fake_reply(op,nonce,0,1));corrupt[-2]^=1
    fails(lambda:parse_reply(bytes(corrupt),nonce=nonce,op=op))
for k in (0x10,0x15,0x19,128,-1):fails(lambda k=k:make_query(k,1))
for k in (-1,16384,1.1,True):fails(lambda k=k:make_query(QUERY_ABC,k))
a=parse_reply(fake_reply(QUERY_ABC,nonce,0,0x3),nonce=nonce,op=QUERY_ABC)
b=parse_reply(fake_reply(QUERY_PROGRESS,nonce,2,0x23),nonce=nonce,op=QUERY_PROGRESS)
r=summarize(a,b)
ok(r['samples']=={'A':'valid','B':'valid','C':'invalid'})
ok(r['read_only'] and not r['flash_write_authorised'])
fails(lambda:parse_reply(fake_reply(QUERY_PROGRESS,nonce,4,1),nonce=nonce,op=QUERY_PROGRESS))
fails(lambda:parse_reply(fake_reply(QUERY_ABC,nonce,0,0x8),nonce=nonce,op=QUERY_ABC))
fails(lambda:summarize(a,parse_reply(fake_reply(QUERY_PROGRESS,nonce,1,0x2),nonce=nonce,op=QUERY_PROGRESS)))
print(f'Stage AW read-only Companion protocol: {checks} checks PASS')
