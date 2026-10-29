from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'companion'))
import bboy_capability_status as cap

checks=[]
def ok(x,label):
    assert x,label
    checks.append(label)
def reject(f,label):
    try: f()
    except ValueError:checks.append(label);return
    raise AssertionError(label)
def ack(op,nonce,index,status):
    b=bytearray([0xf0,0x7d,0x42,0x42,0x02,0x60,op,nonce&127,nonce>>7,0,index&127,index>>7,status])
    b.append((127-(sum(b[1:])&127))&127);b.append(0xf7)
    return bytes(b)

for op in (cap.OP_A_STATUS,cap.OP_ABC_CAPS):
    q=cap.request(op,313)
    ok(len(q)==12 and (sum(q)&127)==127 and q[4]==op,'read-only request '+hex(op))
for a,flag in ((6,False),(7,True)):
    result=cap.parse_ack(ack(0x17,313,a,3),0x17,313)
    ok(result['sample_a_runtime_crc_ok']==flag and not result['write_capability'],'ABC capabilities '+str(a))
for i,status in ((0,cap.R_CRC),(1,cap.R_VERIFIED)):
    result=cap.parse_ack(ack(0x16,313,i,status),0x16,313)
    ok(result['sample_a_runtime_crc_ok']==bool(i),'A CRC '+str(i))
reject(lambda:cap.parse_ack(ack(0x17,312,7,3),0x17,313),'stale nonce rejected')
reject(lambda:cap.parse_ack(ack(0x17,313,7,2),0x17,313),'unlocked status rejected')
bad=bytearray(ack(0x17,313,7,3));bad[10]^=1
reject(lambda:cap.parse_ack(bytes(bad),0x17,313),'bad checksum rejected')
reject(lambda:cap.parse_ack(ack(0x17,313,0,3),0x17,313),'false ABC mask rejected')
reject(lambda:cap.request(0x11,313),'asset writer request unavailable')
print('STAGE AT CAPABILITY CONTRACT:',len(checks),'PASS')
