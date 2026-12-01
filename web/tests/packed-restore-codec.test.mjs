import test from "node:test";
import assert from "node:assert/strict";
import {CAPS,BEGIN,DATA,FINISH,packet,parseReply,buildOfflinePlan} from "../packed-restore-codec.mjs";
test("B195 canonical occupied BEGIN matches C fixture",()=>{
  const p=packet(BEGIN,11,0,0,{newCRC:0x87654321,proof:{bank:0,crc:0x12345678,nonce:9}});
  assert.equal(p.length,34);
  assert.deepEqual([...p.slice(12,-2)],[2,1,4,3,6,5,8,7,7,8,5,6,3,4,1,2,0,9,0,0]);
  assert.equal(p.slice(1,-1).reduce((a,v)=>a+v,0)&127,127);
  assert.throws(()=>packet(BEGIN,11,1,0,{newCRC:0,proof:{bank:0,crc:1,nonce:9}}));
});
test("packed upload frame and status validation",()=>{
  const p=packet(DATA,11,0,599,new Uint8Array(128).fill(165));
  assert.equal(p.length,161);assert.equal(p[12],127);assert.equal(p[156],3);
  assert.throws(()=>packet(DATA,11,0,600,new Uint8Array(128)));
  const b=[125,66,66,7,96,FINISH,11,0,0,0,0,9];b.push(127-(b.reduce((a,v)=>a+v,0)&127));
  assert.equal(parseReply([240,...b,247],FINISH,11),true);
  assert.equal(parseReply([240,...b,247],FINISH,12),null);
  b[11]=1;b[12]=127-(b.slice(0,12).reduce((a,v)=>a+v,0)&127);
  assert.throws(()=>parseReply([240,...b,247],FINISH,11));
  assert.equal(buildOfflinePlan(3,new Uint8Array(8192)).blocks,64);
});
