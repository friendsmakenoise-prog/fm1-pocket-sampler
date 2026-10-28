"""Stage AC: real Stage AB producer -> exact Stage AC firmware C receiver.
All tests are OFFLINE; not a USB writer or device flasher.
"""
from __future__ import annotations
import importlib.util,subprocess,sys,struct,zlib,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('bbx_stageab',HERE/'fixtures/bboy_assetproto.py')
bbx=importlib.util.module_from_spec(spec);spec.loader.exec_module(bbx)
BIN=ROOT/'hardware/ac791n/build'/'stageAC_receiver_native'

def run(frames):
 data=b''.join(struct.pack('<HIB',len(p),ms,int(idle))+p for p,ms,idle in frames)
 r=subprocess.run([str(BIN)],input=data,capture_output=True,timeout=30)
 if r.returncode:raise AssertionError('C receiver failed '+r.stderr.decode()[:600])
 return [list(map(int,line.split(','))) for line in r.stdout.decode().strip().splitlines() if line]

def pkt(op,nonce=11,index=0,payload=b'',slot='A'):
 return bbx.make_packet(op,nonce,slot,index,payload)

def check(cond,reason):
 if not cond:raise AssertionError(reason)

original=bytes((i*67+23)&255 for i in range(bbx.SLOT_SIZE))
plan=bbx.plan_slot('A',original,nonce=11)
checks=0
# 2,400 real nibble-pair packets, consumed by C code rather than Python emulator.
frames=([(plan['begin_packet'],1000,1)] +
 [(packet,1001+i*3,1) for i,packet in enumerate(plan['packets'])] +
 [(plan['verify_packet'],8202,1),(plan['activate_packet'],8203,1)])
out=run(frames)
check(len(out)==2403,'wrong ACK count')
check(out[0][5]==1,'BEGIN must ACK')
check(all(row[5]==1 and row[0]==1 for row in out[1:-2]),'DATA not accepted')
check(out[-2][5]==2 and out[-2][6]==76800 and out[-2][8]==1,'CRC verify failed')
check(out[-1][5]==3,'ACTIVATE must always remain LOCKED')
checks+=1
# Foreign project SysEx never consumed.
check(run([(bytes((0x7d,0x42,0x42,0x01,0x01,1,2)),1000,1)])[0][0]==0,'project protocol consumed');checks+=1
# Wrong nonce/session; reject without modifying offset.
out=run([(plan['begin_packet'],1000,1),(pkt(0x12,12,0,original[:32]),1001,1)])
check(out[-1][5]==6 and out[-1][6]==0,'foreign nonce accepted');checks+=1
# Duplicates fail, no offset corruption.
out=run([(plan['begin_packet'],1000,1),(plan['packets'][0],1001,1),(plan['packets'][0],1002,1)])
check(out[-1][5]==7 and out[-1][6]==32,'duplicate accepted');checks+=1
# Missing data must not VERIFY.
out=run([(plan['begin_packet'],1000,1),(plan['packets'][0],1001,1),(plan['verify_packet'],1002,1)])
check(out[-1][5]==8 and out[-1][8]==0,'partial payload verified');checks+=1
# Bad nibble (but checksum recomputed) rejected.
tampered=bytearray(plan['packets'][0]);tampered[11]=31;tampered[-1]=bbx.crc7(tampered[:-1])
out=run([(plan['begin_packet'],1000,1),(bytes(tampered),1001,1)])
check(out[-1][5]==5 and out[-1][6]==0,'malformed nibble accepted');checks+=1
# Bad CRC7 and wrong slot refused.
tampered=bytearray(plan['packets'][0]);tampered[12]^=1
out=run([(plan['begin_packet'],1000,1),(bytes(tampered),1001,1)])
check(out[-1][5]==5,'corrupt packet accepted');checks+=1
out=run([(pkt(0x10,slot='B'),1000,1)])
check(out[-1][5]==5,'slot B unexpectedly enabled');checks+=1
# Active transport/notes -> BUSY, no bytes counted.
out=run([(plan['begin_packet'],1000,0)])
check(out[-1][5]==4,'busy BEGIN accepted');checks+=1
# Stale session expires; no late sample chunk allowed.
out=run([(plan['begin_packet'],1000,1),(plan['packets'][0],9000,1)])
check(out[-1][5]==9 and out[-1][7]==0,'timeout not enforced');checks+=1
# Explicit ABORT frees state. ACTIVATE remains forbidden even after a verified session.
out=run([(plan['begin_packet'],1000,1),(pkt(0x15),1001,1),(plan['packets'][0],1002,1),(plan['activate_packet'],1003,1)])
check(out[1][5]==1 and out[2][5]==6 and out[3][5]==3,'abort/activation safety failure');checks+=1
# Deliberate payload mutation with valid packet checksums must fail aggregate CRC32.
broken=bytearray(plan['packets'][55]);broken[11]=(broken[11]^1)&15;broken[-1]=bbx.crc7(broken[:-1]);frames2=list(frames)
frames2[56]=(bytes(broken),frames2[56][1],1)
out=run(frames2)
check(out[-2][5]==8 and out[-2][8]==0 and out[-1][5]==3,'full stream corruption accepted');checks+=1
print('PASS: %d Stage AC checks; %d real Stage AB packets consumed; firmware CRC32 matched original %08x' % (checks,2400,zlib.crc32(original)))
print('PASS: locked sample activation, project SysEx isolation, timeout, busy, CRC, duplicate, ABORT, nonce and slot protection')
